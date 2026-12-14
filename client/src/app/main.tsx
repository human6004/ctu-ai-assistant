import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "./tokens.css";
import "./page.css";
import { useEffect, useLayoutEffect, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { createRoot } from "react-dom/client";
import { Account } from "../account/Account";
import { Login } from "../account/Login";
import { AppShell } from "./AppShell";
import { visitHistoryEntry } from "./navigation";
import { detectChannel, parsePreviewChannel, previewChannelSearch, readNativeBridge } from "./channel";
import { uiPreview } from "./preview";
import { Stars } from "./Stars";
import { bindVisualViewport } from "./viewport";
import { ProfileUnavailable, restore, Unauthorized, watchSession, type UserProfile } from "../transport/session";

function currentChannel() {
  return detectChannel({
    nativeBridge: readNativeBridge(),
    buildChannel: import.meta.env.VITE_APP_CHANNEL,
    previewChannel: uiPreview ? parsePreviewChannel(window.location.search, true) : undefined,
  });
}

function resetLocationState() {
  const keepSearch = uiPreview ? previewChannelSearch(window.location.search, true) : "";
  history.replaceState(null, "", window.location.pathname + keepSearch);
}

function App() {
  const channel = currentChannel();
  const [user, setUser] = useState<UserProfile | ProfileUnavailable | null>();
  const [message, setMessage] = useState<{ text: string; success: boolean }>();
  const signedOut = user === null || (user !== undefined && !(user instanceof ProfileUnavailable) && !user.terms_accepted_at);
  useLayoutEffect(() => {
    const visit = (event?: PopStateEvent) => visitHistoryEntry(signedOut, event);
    visit();
    window.addEventListener("popstate", visit, true);
    return () => window.removeEventListener("popstate", visit, true);
  }, [signedOut]);
  useEffect(() => bindVisualViewport(document.documentElement), []);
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
      resetLocationState();
      if (signedIn) resume();
      else {
        setMessage(undefined);
        setUser(null);
      }
    });
    resume();
    return unsubscribe;
  }, []);
  function exit(text: string, success = false) {
    resetLocationState();
    setMessage(text ? { text, success } : undefined);
    setUser(null);
  }
  if (user && !(user instanceof ProfileUnavailable) && user.terms_accepted_at) {
    return <AppShell key={user.id} channel={channel} user={user} onChange={setUser} onExit={exit} />;
  }
  return (
    <main className="page" data-channel={channel}>
      <header className="brand">
        <img src="/ctu.png" alt="Logo Đại học Cần Thơ" />
        <div>ĐẠI HỌC CẦN THƠ<span>CAN THO UNIVERSITY</span></div>
      </header>
      <div className="hero">
        <h1>CTU <span>AI</span> Assistant
          <Stars />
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
          : user ? <Account key={user.id} user={user} onChange={setUser} onExit={exit} />
          : <Login onLogin={next => { resetLocationState(); setUser(next); }} message={message} />}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
