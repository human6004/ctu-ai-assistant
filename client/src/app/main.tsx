import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "./tokens.css";
import "./page.css";
import { useEffect, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { createRoot } from "react-dom/client";
import { Account } from "../account/Account";
import { Login } from "../account/Login";
import { ProfileUnavailable, restore, Unauthorized, watchSession, type UserProfile } from "../transport/session";

function App() {
  const [user, setUser] = useState<UserProfile | ProfileUnavailable | null>();
  const [message, setMessage] = useState<{ text: string; success: boolean }>();
  function resume(retry?: ProfileUnavailable) {
    setMessage(undefined);
    setUser(undefined);
    restore(retry?.expected).then(setUser).catch((error: Error) => {
      if (error instanceof ProfileUnavailable) return setUser(error);
      if (retry || !(error instanceof Unauthorized)) setMessage({ text: error.message, success: false });
      setUser(null);
    });
  }
  useEffect(() => {
    const unsubscribe = watchSession(signedIn => {
      if (signedIn) resume();
      else {
        setMessage(undefined);
        setUser(null);
      }
    });
    resume();
    return unsubscribe;
  }, []);
  return (
    <main className="page">
      <header className="brand">
        <img src="/ctu.png" alt="Logo Đại học Cần Thơ" />
        <div>ĐẠI HỌC CẦN THƠ<span>CAN THO UNIVERSITY</span></div>
      </header>
      <div className="hero">
        <h1>CTU <span>AI</span> Assistant
          <svg viewBox="0 0 44 50" aria-hidden="true">
            <path fill="var(--gold)" d="M16 10Q18 27 32 29Q18 31 16 48Q14 31 0 29Q14 27 16 10Z"/>
            <path fill="var(--ctu-cyan)" d="M34 0Q35 10 43 11Q35 12 34 22Q33 12 25 11Q33 10 34 0Z"/>
          </svg>
        </h1>
        <p>Trợ lý tra cứu văn bản và quy trình nghiệp vụ dành cho cán bộ, giảng viên.</p>
      </div>
      <section className="panel" aria-label="Tài khoản" aria-live="polite">
        {user === undefined ? <p className="loading"><LoaderCircle className="spin" /> Đang kiểm tra phiên…</p>
          : user instanceof ProfileUnavailable ? <>
              <h2>Hồ sơ chưa sẵn sàng</h2>
              <p role="alert">{user.message}</p>
              <button className="primary" onClick={() => resume(user)}>Thử tải lại hồ sơ</button>
            </>
          : user ? <Account key={user.id} user={user} onChange={setUser} onExit={(text, success = false) => {
              setMessage(text ? { text, success } : undefined);
              setUser(null);
            }} />
          : <Login onLogin={setUser} message={message} />}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
