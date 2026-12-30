import type { EncryptedSessionStore, SessionKey, SessionKeyProvider } from "../app/sessionViews";

const encoder = new TextEncoder();

export async function fingerprint(text: string) {
  const bytes = await crypto.subtle.digest("SHA-256", encoder.encode(text));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}

// A successful request can still be rolled back (quota, cancellation, disk error).
function transaction<T>(mode: IDBTransactionMode, execute: (store: IDBObjectStore) => IDBRequest<T>) {
  return new Promise<T>((resolve, reject) => {
    const open = indexedDB.open("ctu-session", 1);
    let blocked = false;
    open.onblocked = () => { blocked = true; reject(); };
    open.onupgradeneeded = () => open.result.createObjectStore("items");
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      try {
        if (blocked) return;
        const tx = db.transaction("items", mode, { durability: "strict" });
        tx.onabort = () => reject(tx.error);
        try {
          const request = execute(tx.objectStore("items"));
          tx.oncomplete = () => resolve(request.result);
        } catch (error) {
          // A synchronous exception does not roll back earlier requests by itself.
          tx.abort();
          reject(error);
        }
      } catch (error) {
        reject(error);
      } finally {
        db.close();
      }
    };
  });
}

function range(prefix: string) {
  return IDBKeyRange.bound(prefix, prefix + "\uffff");
}

type Sealed = { iv: Uint8Array<ArrayBuffer>; ciphertext: ArrayBuffer };
type Pending = { id: string; key: string; digest: string; refs?: string[]; recorded?: boolean; retain?: boolean };

export class SessionVault implements SessionKeyProvider {
  private key?: Promise<SessionKey | undefined>;
  private readonly prefix: string;
  private closed = false;

  constructor(readonly id: string, readonly scope: string, private readonly fetchKey: () => Promise<string>) {
    this.prefix = scope + "/";
  }

  close(purge: boolean) {
    this.closed = true;
    this.key = undefined;
    if (purge) void transaction("readwrite", store => store.delete(range(this.prefix))).catch(() => undefined);
  }

  private async load() {
    try {
      const raw = Uint8Array.from(atob(await this.fetchKey()), c => c.charCodeAt(0));
      if (this.closed || raw.length !== 32) throw new Error();
      const handle = await crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
      raw.fill(0);
      return { loginSessionId: this.id, handle };
    } catch {
      this.key = undefined;
    }
  }

  async current() {
    if (this.closed) return;
    const key = await (this.key ??= this.load());
    if (!this.closed) return key;
  }

  private parameters(name: string, iv: Uint8Array<ArrayBuffer>) {
    const additionalData = encoder.encode(JSON.stringify([1, location.origin, this.id, name]));
    return {name: "AES-GCM", iv, additionalData};
  }

  private verify(key?: SessionKey) {
    if (this.closed || key?.loginSessionId !== this.id || !(key.handle instanceof CryptoKey)) {
      throw new Error("Không có khóa phiên.");
    }
    return key.handle;
  }

  private async seal(name: string, key: SessionKey | undefined, value: unknown) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ciphertext = await crypto.subtle.encrypt(this.parameters(name, iv), this.verify(key),
      encoder.encode(JSON.stringify(value)));
    return {iv, ciphertext};
  }

  private async write(name: string, key: SessionKey | undefined, value: unknown, guard?: string) {
    const sealed = await this.seal(name, key, value);
    // A tab can navigate away before history gets a marker. Detect partial eviction
    // even in that case. No second copy of the idempotency key or question digest.
    const witness = guard && await this.seal(guard, key, true);
    await transaction("readwrite", store => {
      this.verify(key);
      if (guard) store.put(witness, this.prefix + guard);
      return store.put(sealed, this.prefix + name);
    });
  }

  private async read(name: string, key: SessionKey | undefined): Promise<unknown> {
    const path = this.prefix + name;
    const sealed: Sealed | undefined = await transaction("readonly", store => store.get(path));
    if (!sealed) return;
    const raw = await crypto.subtle.decrypt(this.parameters(name, sealed.iv), this.verify(key), sealed.ciphertext);
    this.verify(key);
    return JSON.parse(new TextDecoder().decode(raw));
  }

  views(kind: "documents" | "chat"): EncryptedSessionStore {
    return {
      write: (ref, key, value) => this.write(kind + "/" + ref, key, value),
      read: (ref, key) => this.read(kind + "/" + ref, key),
    };
  }

  private async group(id: string) {
    return "requests/" + await fingerprint(this.id + ":" + id) + "/";
  }

  // Serialize read-modify-write for a destination across tabs. Never lock the HTTP request.
  async withReceipts<T>(id: string, work: () => Promise<T>, signal?: AbortSignal) {
    if (!navigator.locks) throw new Error("Không thể khóa kho đối soát.");
    return navigator.locks.request("ctu-send-" + await fingerprint(this.id + ":" + id), {signal}, work);
  }

  async prepare(pending: Pending, ref?: string) {
    const marker = await fingerprint(pending.key);
    const group = await this.group(pending.id);
    const name = group + "pending/" + marker;
    const key = await this.current();
    if (ref) {
      const previous = await this.read(name, key) as Pending | undefined;
      pending.retain = previous?.retain;
      pending.refs = [...new Set([...(previous?.refs ?? []), ref])];
    }
    await this.write(name, key, pending, ref ? group + "guard/" + marker : undefined);
    return marker;
  }

  retire(id: string, key: string, ref?: string, retain = false) {
    return this.withReceipts(id, () => this.removeReference(id, key, retain, ref));
  }

  private async removeReference(id: string, key: string, retain: boolean, ref?: string) {
    const marker = await fingerprint(key);
    const group = await this.group(id);
    const name = group + "pending/" + marker;
    const sessionKey = await this.current();
    const pending = await this.read(name, sessionKey) as Pending | true | undefined;
    if (pending === true) return;
    const refs = pending?.refs?.filter(other => other !== ref);
    retain ||= !!pending?.retain;
    // A different tab may still need the original key after a reload.
    if (pending && refs?.length) {
      await this.write(name, sessionKey, {...pending, refs, recorded: true, retain});
      return;
    }
    // A hidden history entry cannot drop its marker yet. Keep only a sealed acknowledgement.
    if (retain) {
      await this.write(name, sessionKey, true);
      return;
    }
    const path = this.prefix + name;
    await transaction("readwrite", store => {
      store.delete(this.prefix + group + "guard/" + marker);
      return store.delete(path);
    });
  }

  async pending(id: string, ref?: string) {
    const prefix = this.prefix;
    const group = prefix + await this.group(id);
    const paths = await transaction("readonly", store => store.getAllKeys(range(group)));
    const records = new Map<string, {digest: string; marker: string}>();
    const confirmed = new Set<string>();
    let damaged = false;
    if (paths.length) {
      const key = await this.current();
      this.verify(key);
      const index = new Set(paths);
      for (const path of paths) {
        const relative = String(path).slice(group.length);
        if (relative.startsWith("guard/")) {
          if (!index.has(group + "pending/" + relative.slice("guard/".length))) damaged = true;
          continue;
        }
        const name = String(path).slice(prefix.length);
        try {
          const marker = relative.slice("pending/".length);
          const record = await this.read(name, key) as Pending | true | undefined;
          if (record === true) confirmed.add(marker);
          else if (record?.id === id) {
            if (record.recorded && !(ref && record.refs?.includes(ref))) confirmed.add(marker);
            else records.set(record.key, {digest: record.digest, marker});
          }
        } catch {
          // One unreadable receipt must not hide the others.
          damaged = true;
        }
      }
    }
    return { records, damaged, confirmed };
  }
}
