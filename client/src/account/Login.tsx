import { ArrowRight, CircleHelp, Eye, EyeOff, LoaderCircle, LockKeyhole, Mail } from "lucide-react";
import { useState, type SubmitEvent } from "react";
import { isMobileClient, passwordRules, ProfileUnavailable, signIn, type UserProfile } from "../transport/session";

export function PasswordField({ label, name, fresh = false }: {
  label: string; name: string; fresh?: boolean;
}) {
  const [visible, setVisible] = useState(false);
  const { minLength, maxLength } = fresh ? passwordRules.new_password : passwordRules.current_password;
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      <div className="input">
        <LockKeyhole />
        <input id={name} name={name} type={visible ? "text" : "password"}
          required minLength={minLength} maxLength={maxLength}
          autoComplete={fresh ? "new-password" : "current-password"}
          placeholder={name === "confirmation" ? "Nhập lại mật khẩu mới" : fresh ? `Ít nhất ${minLength} ký tự` : "Nhập mật khẩu"} />
        <button type="button" className="reveal" onClick={() => setVisible(!visible)}
          aria-label={`${visible ? "Ẩn" : "Hiện"} ${label.toLowerCase()}`}>
          {visible ? <EyeOff /> : <Eye />}
        </button>
      </div>
    </div>
  );
}

export function Login({ onLogin, message }: {
  onLogin: (user: UserProfile | ProfileUnavailable) => void;
  message?: { text: string; success: boolean };
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setError("");
    setPending(true);
    try {
      onLogin(await signIn({ email: String(data.get("email")).trim(), password: String(data.get("password")) }));
    } catch (err) {
      if (err instanceof ProfileUnavailable) onLogin(err);
      else setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} aria-busy={pending}>
      <h2>Đăng nhập</h2>
      <p className="intro">{isMobileClient
        ? "Điện thoại chỉ hỗ trợ tài khoản Người dùng. Vui lòng dùng máy tính để đăng nhập với vai trò khác."
        : "Sử dụng tài khoản được cấp để tiếp tục."}</p>
      {message && !error && !pending && (
        <p className="notice" role={message.success ? "status" : "alert"}>{message.text}</p>
      )}
      <div className="field">
        <label htmlFor="email">Email</label>
        <div className="input">
          <Mail />
          <input type="email" id="email" name="email" required autoComplete="username"
            placeholder="Nhập địa chỉ email" maxLength={254} spellCheck={false} />
        </div>
      </div>
      <PasswordField name="password" label="Mật khẩu" />
      {error && <p role="alert">{error}</p>}
      <button className="primary" disabled={pending}>
        {pending ? <>Đang đăng nhập <LoaderCircle className="spin" /></> : <>Đăng nhập <ArrowRight /></>}
      </button>
      <p className="help"><CircleHelp /> Quên mật khẩu? Vui lòng liên hệ quản trị viên.</p>
    </form>
  );
}
