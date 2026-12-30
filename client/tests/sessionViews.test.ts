import { test } from "node:test";
import assert from "node:assert/strict";
import { SessionViews, type SessionKeyProvider, type EncryptedSessionStore } from "../src/app/sessionViews.ts";

const snapshot = { keyword:"k", field:"f", status:"effective", number:"01", date:"2026-01-01", detailDate:"" };
const validate = (value: unknown): value is typeof snapshot =>
  !!value && typeof value === "object" && Object.keys(snapshot).every(k => typeof Reflect.get(value,k) === "string");

for (const fault of ["ok","missing","wrong","blocked","corrupt","quota","expired","relogin","switch"]) {
  test("Khôi phục bộ lọc · " + fault, async () => {
    let session = "first";
    const handle = {};
    const provider: SessionKeyProvider = {
      async current() {
        if (fault === "missing") return;
        return {loginSessionId: fault === "wrong" ? "wrong" : session, handle};
      },
    };
    let reads = 0;
    let saved: unknown;
    const store: EncryptedSessionStore = {
      async write(_ref, key, value) {
        if (fault === "quota") throw new DOMException("quota","QuotaExceededError");
        assert.equal(key.handle, handle);
        saved = structuredClone(value);
      },
      async read() {
        reads++;
        if (fault === "blocked") throw new Error("blocked");
        return fault === "corrupt" ? {} : saved;
      },
    };
    const views = new SessionViews(validate, "first", provider, store);
    const ref = views.save(snapshot);
    await views.flush(ref);
    const afterReload = new SessionViews(validate, "first", provider, store);
    if (["relogin","switch"].includes(fault)) session = "second";
    const pending = afterReload.restore(ref);
    if (fault === "expired") afterReload.invalidate();
    assert.deepEqual(await pending, fault === "ok" ? snapshot : undefined);
    if (["wrong","missing","expired","relogin","switch"].includes(fault)) assert.equal(reads,0);
    views.invalidate();
    assert.equal(views.get(ref), undefined);
  });
}

test("E1 E2 liên kết tạo muộn khôi phục đúng B, không lưu lời hỏi",async () => {
  const data = new Map<string, unknown>();
  const provider = {async current(){return {loginSessionId:"login",handle:{}};}};
  const store: EncryptedSessionStore = {
    async write(ref,_key,value){data.set(ref,value);},
    async read(ref){return data.get(ref);},
  };
  const create = () => new SessionViews((v): v is string => typeof v === "string","login",provider,store);
  const before = create();
  const ref = crypto.randomUUID();
  before.bind(ref,"B");
  assert.equal(await before.flush(ref),true);
  before.invalidate();
  const after = create();
  assert.equal(await after.restore(crypto.randomUUID()),undefined);
  assert.equal(await after.restore(ref),"B");
  assert.deepEqual([...data.values()],["B"]);
});

test("29 · ghi bộ lọc chậm không được ghi đè giá trị cuối của mục lịch sử",async () => {
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let started!: () => void;
  const ready = new Promise<void>(resolve => { started = resolve; });
  let value: unknown;
  const views = new SessionViews(validate,"login",
    {async current(){return {loginSessionId:"login",handle:{}};}},
    {
      async write(_ref,_key,next){
        if(next === snapshot) {
          started();
          await gate;
        }
        value = next;
      },
      async read(){return value;},
    });
  const ref = views.save(snapshot);
  const first = views.flush(ref);
  await ready;
  const last = {...snapshot,keyword:"cuối"};
  views.bind(ref,last);
  const second = views.flush(ref);
  await new Promise<void>(resolve => setImmediate(resolve));
  release();
  await Promise.all([first,second]);
  assert.deepEqual(value,last);
});
