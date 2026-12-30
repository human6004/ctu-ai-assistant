import { useEffect, useState, type SubmitEvent } from "react";
import { StateView } from "../app/StateView";
import { Conflict, profile, saveProfile, units, type Preferences } from "../transport/accounts";
import { ProfileUnavailable, Unauthorized } from "../transport/session";
import type { AccountProps } from "./Account";

export function accountError(props: AccountProps, error: unknown, report: (error: Error) => void) {
  if (error instanceof ProfileUnavailable) props.onChange(error);
  else if (error instanceof Unauthorized) props.onExit(error.message);
  else report(error as Error);
}

export function useAccountData<T, Q>(props: AccountProps, read: (sid: string, query: Q) => Promise<T>, query: Q) {
  const sid = props.user.login_session_id;
  const [generation, retry] = useState(0);
  const [result, setResult] = useState<{ value: T } | { error: Error }>();
  useEffect(() => {
    let active = true;
    setResult(undefined);
    read(sid, query).then(value => {
      if (active) setResult({ value });
    }).catch(error => {
      if (active) accountError(props, error, error => setResult({ error }));
    });
    return () => { active = false; };
  }, [sid, read, query, generation]);

  if (!result) return { state: <StateView kind="loading" compact title="Đang tải…" /> };
  if ("error" in result) return { state: <StateView kind="error" compact title={result.error.message}
    actions={<button type="button" className="btn-secondary" onClick={() => retry(generation + 1)}>Thử lại</button>} /> };
  return { value: result.value };
}

export function WorkFields({ position, address }: { position: string; address: string }) {
  return <>
    <label>Chức danh<input className="control" name="position" defaultValue={position} maxLength={150} autoComplete="off" /></label>
    <label>Cách xưng hô
      <select className="control" name="address" defaultValue={address}>
        <option>Anh/Chị</option><option>Thầy/Cô</option><option>Trung tính</option>
      </select>
    </label>
  </>;
}

async function loadSettings(sid: string) {
  const user = await profile(sid);
  return { user, offices: await units(sid) };
}

export function Settings(props: AccountProps) {
  const [revision, reload] = useState(0);
  const { value, state } = useAccountData(props, loadSettings, revision);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<Error>();
  const [pending, setPending] = useState(false);
  const user = value && value.user.version > props.user.version ? value.user : props.user;

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || error instanceof Conflict) return;
    const data = new FormData(event.currentTarget);
    setError(undefined);
    setSaved(false);
    setPending(true);
    try {
      const updated = await saveProfile(user.login_session_id, {
        version: user.version, unit_id: String(data.get("unit")) || null,
        position: String(data.get("position")).trim() || null,
        form_of_address: data.get("address") as Preferences["form_of_address"],
      });
      props.onChange(updated);
      setSaved(true);
    } catch (error) {
      accountError(props, error, setError);
    } finally {
      setPending(false);
    }
  }

  return <section className="shell-card work-settings">
    <h2>Thông tin công tác và xưng hô</h2>
    <p className="intro">Đơn vị chỉ dùng cho tài khoản. Thông tin công tác gợi ý ngữ cảnh, không cấp quyền.</p>
    {state ?? <form key={user.version} onSubmit={submit} inert={pending} aria-busy={pending} onChange={() => setSaved(false)}>
      <label>Đơn vị công tác
        <select className="control" name="unit" defaultValue={user.unit?.id ?? ""}>
          <option value="">Chưa chọn</option>
          {value?.offices.map(unit => <option key={unit.id} value={unit.id}>{unit.name}</option>)}
        </select>
      </label>
      <WorkFields position={user.position ?? ""} address={user.form_of_address} />
      {error && <p role="alert">{error.message}</p>}
      {saved && <p role="status">Đã lưu hồ sơ.</p>}
      <div className="preview-actions">
        {error instanceof Conflict ?
          <button type="button" className="btn-secondary" onClick={event => { event.preventDefault(); setError(undefined); reload(revision + 1); }}>Tải lại hồ sơ</button> :
          <button className="btn-primary" disabled={pending}>{pending ? "Đang lưu…" : "Lưu thay đổi"}</button>}
      </div>
    </form>}
  </section>;
}
