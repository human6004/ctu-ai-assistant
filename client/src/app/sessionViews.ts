export type SessionKey = { loginSessionId: string; handle: object };
export interface SessionKeyProvider {
  current(): Promise<SessionKey | undefined>;
}
export interface EncryptedSessionStore {
  write(ref: string, key: SessionKey, value: unknown): Promise<void>;
  read(ref: string, key: SessionKey): Promise<unknown>;
}

// Cache entries belong to one authenticated shell. Only verified reads repopulate it.
export class SessionViews<T> {
  private readonly cache = new Map<string, T>();
  private readonly valid: (value: unknown) => value is T;
  private readonly session?: string;
  private readonly provider?: SessionKeyProvider;
  private readonly store?: EncryptedSessionStore;
  private closed = false;

  constructor(valid: (value: unknown) => value is T, session?: string,
    provider?: SessionKeyProvider, store?: EncryptedSessionStore) {
    this.valid = valid;
    this.session = session;
    this.provider = provider;
    this.store = store;
  }

  invalidate() {
    this.closed = true;
    this.cache.clear();
  }

  get(ref: string) {
    return this.cache.get(ref);
  }

  bind(ref: string, value: T) {
    if (!this.closed) this.cache.set(ref, value);
  }

  save(value: T) {
    const ref = crypto.randomUUID();
    this.bind(ref, value);
    return ref;
  }

  private async key() {
    if (this.closed || !this.session) return;
    const key = await this.provider?.current();
    if (!this.closed && key?.loginSessionId === this.session) return key;
  }

  private readonly writes = new Map<string, Promise<boolean>>();

  async flush(ref: string) {
    const previous = this.writes.get(ref);
    const value = this.get(ref);
    const commit = async () => {
      if (previous) await previous;
      if (value !== this.get(ref)) return false;
      return this.persist(ref);
    };
    const pending = commit();
    this.writes.set(ref, pending);
    const result = await pending;
    if (this.writes.get(ref) === pending) this.writes.delete(ref);
    return result;
  }

  private async persist(ref: string) {
    try {
      const value = this.get(ref);
      const key = await this.key();
      if (!key || !value || this.closed || !this.store) return false;
      await this.store.write(ref, key, value);
      return !this.closed;
    } catch {
      return false;
    }
  }

  async restore(ref: string) {
    try {
      const key = await this.key();
      if (!key || this.closed || !this.store) return;
      const value = await this.store.read(ref, key);
      if (!this.valid(value) || !(await this.key()) || this.closed) return;
      this.cache.set(ref, value);
      return value;
    } catch {
      return;
    }
  }
}
