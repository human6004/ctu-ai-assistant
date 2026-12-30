import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "./tokens.css";
import "./page.css";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { createRoot } from "react-dom/client";
import { BackendUrl } from "../account/BackendUrl";
import { isApk, server, startAndroid } from "../transport/android";
import { Account } from "../account/Account";
import { Login } from "../account/Login";
import { AppShell } from "./AppShell";
import { visitHistoryEntry } from "./navigation";
import { detectChannel, parsePreviewChannel, previewChannelSearch, readNativeBridge } from "./channel";
import { uiPreview } from "./preview";
import { Stars } from "./Stars";
import { bindVisualViewport } from "./viewport";
import { clearSession, observeAccess, ProfileUnavailable, restore, Unauthorized, watchSession, type UserProfile } from "../transport/session";

function currentChannel() {
  if (isApk) return "mobile" as const;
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
  const [editing, setEditing] = useState(isApk && !server);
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
  const request = useRef(0);
  function resume(retry?: ProfileUnavailable) {
    setMessage(undefined);
    setUser(undefined);
    const ticket = ++request.current;
    restore(retry?.expected).then(profile => {
      if (ticket === request.current) setUser(profile);
    }).catch((error: Error) => {
      if (ticket !== request.current) return;
      clearSession(error instanceof Unauthorized);
      if (error instanceof ProfileUnavailable) return setUser(error);
      // Preserve opaque view references through a transient initial refresh failure.
      const state = history.state;
      if (!(error instanceof Unauthorized) && (state?.creationKey || state?.chatView || state?.documentView)) {
        return setUser(new ProfileUnavailable(error.message));
      }
      if (retry || !(error instanceof Unauthorized)) setMessage({ text: error.message, success: false });
      setUser(null);
    });
  }
  useEffect(() => {
    const unsubscribe = watchSession(signedIn => {
      request.current++;
      resetLocationState();
      if (signedIn) resume();
      else {
        setMessage(undefined);
        setUser(null);
      }
    }, handleFailure);
    if (!isApk || server) resume();
    return unsubscribe;
  }, []);
  function exit(text: string, success = false) {
    clearSession(true);
    request.current++;
    resetLocationState();
    setMessage(text ? { text, success } : undefined);
    setUser(null);
  }
  function handleFailure(error: ProfileUnavailable | Unauthorized) {
    if (error instanceof Unauthorized) exit(error.message);
    else {
      request.current++;
      clearSession(false);
      setUser(error);
    }
  }
  const sid = user && !(user instanceof ProfileUnavailable) && user.login_session_id;
  useEffect(() => {
    if (sid) return observeAccess(sid, handleFailure);
  }, [sid]);
  const ticket = request.current;
  function update(next: UserProfile | ProfileUnavailable) {
    if (request.current !== ticket) return;
    if (next instanceof ProfileUnavailable) handleFailure(next);
    else setUser(next);
  }
  const leave = (text: string, success?: boolean) => {
    if (request.current === ticket) exit(text, success);
  };
  if (user && !(user instanceof ProfileUnavailable) && user.terms_accepted_at) {
    return <AppShell key={user.login_session_id} channel={channel} user={user} onChange={update} onExit={leave} />;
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
        {editing ? <BackendUrl cancel={server ? () => setEditing(false) : undefined} />
          : user === undefined ? <p className="loading"><LoaderCircle className="spin" /> Đang kiểm tra phiên…</p>
          : user instanceof ProfileUnavailable ? <>
              <h2>Hồ sơ chưa sẵn sàng</h2>
              <p role="alert">{user.message}</p>
              <button className="primary" onClick={() => resume(user)}>Thử tải lại hồ sơ</button>
            </>
          : user ? <Account key={user.login_session_id} user={user} onChange={update} onExit={leave} />
          : <Login onLogin={next => { if (ticket === request.current) { resetLocationState(); update(next); } }} message={message} />}
        {isApk && !editing && (user === null || user instanceof ProfileUnavailable) &&
          <button className="secondary server-choice" onClick={() => setEditing(true)}>Đổi máy chủ · {server}</button>}
      </section>
    </main>
  );
}

const root = createRoot(document.getElementById("root")!);
if (isApk) {
  startAndroid().then(() => root.render(<App />)).catch(() =>
    root.render(<main className="page"><p role="alert">Không thể mở kho phiên Android. Vui lòng mở lại ứng dụng.</p></main>));
} else root.render(<App />);
