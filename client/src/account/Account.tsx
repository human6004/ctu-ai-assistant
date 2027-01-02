import { when } from "../app/date";
import { Check, KeyRound, LogOut } from "lucide-react";
import { useState, type SubmitEvent } from "react";
import { accept, changePassword, signOut, Unauthorized, ProfileUnavailable, type UserProfile } from "../transport/session";
import { PasswordField } from "./Login";

export const roles = { ADMIN: "Quản trị viên", USER: "Người dùng", LEGAL_OFFICER: "Người duyệt tài liệu" };

export type AccountProps = {
  user: UserProfile;
  onChange: (user: UserProfile | ProfileUnavailable) => void;
  onExit: (notice: string, success?: boolean) => void;
};

export function Account({ user, onChange, onExit, onProfile }: AccountProps & { onProfile?: () => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);

  async function run(action: () => Promise<void>) {
    setError("");
    setPending(true);
    try {
      await action();
    } catch (err) {
      if (err instanceof ProfileUnavailable) onChange(err);
      else if (err instanceof Unauthorized) onExit(err.message);
      else setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const current_password = String(data.get("current"));
    const new_password = String(data.get("replacement"));
    if (new_password !== data.get("confirmation")) {
      setError("Mật khẩu xác nhận chưa khớp.");
      return;
    }
    void run(async () => {
      const cleared = await changePassword(user.login_session_id, { current_password, new_password });
      onExit(cleared ? "Đã đổi mật khẩu. Vui lòng đăng nhập lại."
        : "Đã đổi mật khẩu và thu hồi phiên. Chưa xóa được phiên trên thiết bị.", cleared);
    });
  }

  if (editing) {
    return (
      <form onSubmit={submit} aria-busy={pending}>
        <h2>Đổi mật khẩu</h2>
        <p className="intro">Sau khi lưu, bạn cần đăng nhập lại trên tất cả thiết bị.</p>
        <input type="hidden" autoComplete="username" value={user.email} />
        <PasswordField name="current" label="Mật khẩu hiện tại" />
        <PasswordField name="replacement" label="Mật khẩu mới" fresh />
        <PasswordField name="confirmation" label="Xác nhận mật khẩu mới" fresh />
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={pending}>{pending ? "Đang lưu…" : "Lưu mật khẩu"}</button>
        <button type="button" className="secondary" disabled={pending}
          onClick={() => { setError(""); setEditing(false); }}>Hủy</button>
      </form>
    );
  }

  return (
    <div aria-busy={pending}>
      {!user.terms_accepted_at ? <>
        <h2>Xử lý dữ liệu cá nhân</h2>
        <div className="privacy">
          <p><strong>Mục đích.</strong> Trợ lý dùng hồ sơ, câu hỏi và nội dung hội thoại để tra cứu, trả lời theo ngữ cảnh và dùng thông tin công việc khi tính năng ghi nhớ được bật.</p>
          <p><strong>Thời hạn dự kiến.</strong> Hội thoại 180 ngày từ lần hoạt động cuối, bộ nhớ 365 ngày từ lần cập nhật cuối. Hệ thống chưa tự động xóa khi đến hạn.</p>
          <p>Nếu bạn báo sai, người xử lý có thể xem lượt hỏi đáp đã chọn, căn cứ và ghi chú. Hệ thống ghi nhật ký thao tác để bảo vệ tài khoản.</p>
          <p><strong>Quyền của bạn.</strong> Bạn có quyền xem, xuất và xóa lịch sử hội thoại, xem và xóa thông tin đã ghi nhớ.</p>
        </div>
        <button className="primary" disabled={pending}
          onClick={() => run(async () => onChange(await accept(user.login_session_id)))}>
          <Check /> Tôi đồng ý
        </button>
      </> : <>
        <h2>Hồ sơ cá nhân</h2>
        {onProfile ? <>
          <p className="intro">{user.email} · {roles[user.role]}</p>
          <button type="button" className="primary" onClick={onProfile}>Quản lý tài khoản</button>
        </> : <dl>
          {user.full_name && <><dt>Họ và tên</dt><dd>{user.full_name}</dd></>}
          <dt>Email</dt><dd>{user.email}</dd>
          <dt>Vai trò</dt><dd>{roles[user.role]}</dd>
          <dt>Đã đồng ý xử lý dữ liệu</dt>
          <dd>{when(user.terms_accepted_at)}</dd>
        </dl>}
        <button className={onProfile ? "secondary" : "primary"} disabled={pending}
          onClick={() => { setError(""); setEditing(true); }}>
          <KeyRound /> Đổi mật khẩu
        </button>
      </>}
      {error && <p role="alert">{error}</p>}
      <button type="button" className="secondary" disabled={pending}
        onClick={() => run(async () => {
          const cleared = await signOut(user.login_session_id);
          onExit(cleared ? "" : "Đã đăng xuất. Chưa xóa được phiên trên thiết bị.");
        })}>
        <LogOut /> Đăng xuất
      </button>
    </div>
  );
}
