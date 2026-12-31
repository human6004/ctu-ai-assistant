import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type MouseEvent,
  type ReactNode,
} from "react";
import {
  ArrowLeft,
  BookOpen,
  ChevronRight,
  Clock,
  Eye,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Files,
  ScrollText,
  Shield,
  ShieldAlert,
  UserRound,
  X,
} from "lucide-react";
import { Account, roles, type AccountProps } from "../account/Account";
import { isApk, server } from "../transport/android";
import { BackendUrlPreview } from "../account/BackendUrlPreview";
import { Settings } from "../account/Settings";
import { Audit } from "../admin/Audit";
import { Accounts } from "../admin/Accounts";
import { MemorySettings } from "../account/MemorySettings";
import { SettingsPreview } from "../account/SettingsPreview";
import { ChatMain, sourceLabel, ChatRecents, useChat } from "../chat/Chat";
import { ExportHistory, HistoryPage, HistoryPreview } from "../chat/HistoryPage";
import { Knowledge } from "../legal/Knowledge";
import { Documents, createDocumentViews } from "../documents/Documents";
import type { AppChannel } from "./channel";
import { uiPreview } from "./preview";
import {
  groupedNavItems,
  normalizeHashPath,
  isUserModeActive,
  resolveRoute,
  type RouteId,
} from "./navigation";
import { StateView } from "./StateView";
import "./shell.css";
import "./user.css";

const ROUTE_ICONS: Record<RouteId, ReactNode> = {
  chat: <MessageSquare />,
  history: <Clock />,
  documents: <BookOpen />,
  account: <UserRound />,
  legal: <Files />,
  audit: <ScrollText />,
  admin: <Shield />,
};

type ActiveModal = "drawer" | "account" | null;

function isBackdropClick(event: MouseEvent<HTMLDialogElement>) {
  if (event.target !== event.currentTarget) return false;
  const rect = event.currentTarget.getBoundingClientRect();
  return (
    event.clientX < rect.left ||
    event.clientX > rect.right ||
    event.clientY < rect.top ||
    event.clientY > rect.bottom
  );
}

export function AppShell(props: AccountProps & { channel?: AppChannel }) {
  const { user, onChange, onExit, channel = "web" } = props;
  const accountProps: AccountProps = { user, onChange, onExit };
  const isMobile = channel === "mobile";
  const [desktop, setDesktop] = useState(() => matchMedia("(min-width: 901px) and (hover: hover)").matches);
  const navChannel = desktop ? channel : "mobile";
  const [hash, setHash] = useState(() => window.location.hash);
  const [collapsed, setCollapsed] = useState(false);
  const [viewAsUser, setViewAsUser] = useState(() => history.state?.viewAsUser === true);
  const [activeModal, setActiveModal] = useState<ActiveModal>(null);

  const mainRef = useRef<HTMLElement>(null);
  const drawerRef = useRef<HTMLDialogElement>(null);
  const accountRef = useRef<HTMLDialogElement>(null);
  const menuTriggerRef = useRef<HTMLButtonElement>(null);
  const headerAccountRef = useRef<HTMLButtonElement>(null);
  const returnFocusRef = useRef<HTMLElement | null>(null);
  const expectedClosesRef = useRef({ drawer: 0, account: 0 });

  const showDrawer = activeModal === "drawer";
  const showAccount = activeModal === "account";
  const modalOpen = activeModal !== null;

  const userMode = isUserModeActive(user.role, viewAsUser, channel);
  const userModeRef = useRef(userMode);
  userModeRef.current = userMode;
  const resolution = resolveRoute(hash, user.role, userMode, navChannel);
  const activeRouteId = resolution.kind === "allowed" ? resolution.item.id : null;
  const isChat = activeRouteId === "chat";
  const groups = groupedNavItems(user.role, userMode, navChannel);
  if (!uiPreview) {
    const personal = groups.find(g => g.group === "user");
    if (personal) personal.items = personal.items.filter(i => i.id !== "documents");
  }
  const avatar = <span className="avatar" role="img" aria-label="Hồ sơ cá nhân">{user.email[0].toUpperCase()}</span>;

  function syncUserModeState() {
    const active = userModeRef.current;
    if (active === (history.state?.viewAsUser === true)) return;
    const state = { ...history.state };
    if (active) state.viewAsUser = true;
    else delete state.viewAsUser;
    history.replaceState(state, "");
  }

  const documentViews = useMemo(() => createDocumentViews(user.login_session_id), [user.login_session_id]);
  const lastDocument = useRef<string | undefined>(undefined);
  useEffect(() => () => documentViews.invalidate(), [documentViews]);
  const chatView = isChat || activeRouteId === "history" ? activeRouteId : null;
  const chatController = useChat(accountProps, chatView, focusTarget => {
    if (activeModal === "drawer") {
      closeModal(focusTarget ?? undefined);
    }
  });

  // Chat can replace history.state in its own effect without changing the hash.
  // Reconcile after useChat's effects so viewAsUser survives reload.
  useEffect(syncUserModeState);

  useEffect(() => {
    let mounted = true;
    const sync = () => setHash(window.location.hash);
    const onPopState = () => {
      sync();
      queueMicrotask(() => { if (mounted) syncUserModeState(); });
    };
    sync();
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", onPopState);
    return () => {
      mounted = false;
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", onPopState);
    };
  }, [user.id]);

  useEffect(() => {
    if (isMobile || typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(min-width: 901px) and (hover: hover)");
    const handleResize = (event: MediaQueryListEvent) => {
      setDesktop(event.matches);
      if (event.matches) {
        setActiveModal(current => {
          if (current !== "drawer") return current;
          returnFocusRef.current = null;
          return null;
        });
      }
    };
    query.addEventListener("change", handleResize);
    return () => query.removeEventListener("change", handleResize);
  }, [isMobile]);

  useLayoutEffect(() => {
    const drawer = drawerRef.current;
    const account = accountRef.current;

    if (activeModal !== "drawer" && drawer?.open) {
      expectedClosesRef.current.drawer += 1;
      drawer.close();
    }
    if (activeModal !== "account" && account?.open) {
      expectedClosesRef.current.account += 1;
      account.close();
    }

    if (activeModal === "drawer" && drawer && !drawer.open) drawer.showModal();
    if (activeModal === "account" && account && !account.open) account.showModal();

    if (activeModal === null && returnFocusRef.current) {
      const target = returnFocusRef.current;
      returnFocusRef.current = null;
      if (target.isConnected && target.getClientRects().length > 0) {
        target.focus();
      } else if (headerAccountRef.current?.isConnected) {
        headerAccountRef.current.focus();
      }
    }
  }, [activeModal]);

  function handleDialogClose(kind: "drawer" | "account", dialog: HTMLDialogElement) {
    if (expectedClosesRef.current[kind] > 0) {
      expectedClosesRef.current[kind] -= 1;
      return;
    }
    if (dialog.open) return;
    setActiveModal(current => (current === kind ? null : current));
  }

  function navigate(path: string, replace = false) {
    const nextHash = `#${path}`;
    if (window.location.hash !== nextHash) {
      if (history.state?.documentView) lastDocument.current = history.state.documentView;
      const state = isChat && path === "/chat" ? history.state : {
        ...(userMode && { viewAsUser: true }),
        ...(path.startsWith("/documents") && { documentView: lastDocument.current }),
      };
      if (replace) history.replaceState(state, "", nextHash);
      else history.pushState(state, "", nextHash);
    }
    setHash(nextHash);
  }

  function openDrawer() {
    returnFocusRef.current = menuTriggerRef.current;
    setActiveModal("drawer");
  }

  function openAccountModal(source: "header" | "drawer") {
    returnFocusRef.current =
      source === "drawer" ? menuTriggerRef.current : headerAccountRef.current;
    setActiveModal("account");
  }

  function closeModal(nextFocus?: HTMLElement | null) {
    if (nextFocus !== undefined) {
      returnFocusRef.current = nextFocus;
    }
    setActiveModal(null);
  }

  function enterUserMode() {
    if (user.role !== "ADMIN") return;
    setViewAsUser(true);
    navigate("/chat");
    history.replaceState({ ...history.state, viewAsUser: true }, "");
  }

  function exitUserMode() {
    setViewAsUser(false);
    navigate("/admin");
  }

  const headerTitle =
    resolution.kind === "allowed"
      ? resolution.item.label
      : resolution.kind === "denied"
        ? resolution.reason === "user-mode"
          ? "Khu vực đang ẩn"
          : resolution.reason === "channel"
            ? "Chỉ dùng trên máy tính"
            : "Không có quyền truy cập"
        : "Không tìm thấy khu vực";

  function renderNav(inDrawer: boolean) {
    const rail = collapsed && !inDrawer;
    return (
      <nav aria-label="Điều hướng chính" className={rail ? "shell-nav rail" : "shell-nav"}>
        <div className="shell-brand">
          <img src="/ctu.png" alt={rail ? "CTU AI Assistant" : ""} />
          {!rail && (
            <div className="shell-brand-text">
              CTU AI Assistant
              <small>Đại học Cần Thơ</small>
            </div>
          )}
          {inDrawer && (
            <button
              type="button"
              className="icon drawer-close"
              aria-label="Đóng điều hướng"
              onClick={() => closeModal()}
            >
              <X />
            </button>
          )}
        </div>

        <div className="nav-groups">
          {groups.map((section, index) => (
            <div className="nav-group" key={section.group}>
              {rail ? (
                index > 0 && <div className="nav-divider" aria-hidden="true" />
              ) : (
                <p className="nav-group-label">{section.label}</p>
              )}
              {section.items.map(item => {
                const current = activeRouteId === item.id;
                return (
                  <a
                    key={item.id}
                    href={`#${item.path}`}
                    className="nav-item"
                    aria-current={current ? "page" : undefined}
                    aria-label={rail ? item.label : undefined}
                    title={rail ? item.label : undefined}
                    onClick={event => {
                      event.preventDefault();
                      navigate(item.path);
                      if (inDrawer) closeModal();
                    }}
                  >
                    {ROUTE_ICONS[item.id]}
                    {!rail && <span>{item.label}</span>}
                  </a>
                );
              })}
            </div>
          ))}
        </div>

        {isChat && (
          <>
            <div className="nav-divider" aria-hidden="true" />
            <ChatRecents controller={chatController} collapsed={rail} />
          </>
        )}

        {inDrawer && (
          <button
            type="button"
            className="drawer-profile"
            onClick={() => openAccountModal("drawer")}
          >
            {avatar}
            <span className="identity">
              <span>{user.email}</span>
              <small>{roles[user.role]}</small>
            </span>
            <ChevronRight />
          </button>
        )}
      </nav>
    );
  }

  function renderMainContent() {
    if (resolution.kind === "allowed") {
      const { item } = resolution;
      if (item.id === "chat") {
        return <ChatMain controller={chatController} />;
      }
      if (item.id === "history") {
        return <HistoryPage controller={chatController} onChat={() => navigate("/chat")} />;
      }
      if (item.id === "documents") {
        return uiPreview ? <Documents views={documentViews} hash={hash} navigate={navigate} /> : (
          <div className="shell-page">
            <section className="shell-card">
              <StateView kind="empty" title="Chưa kết nối nguồn văn bản cho màn hình tra cứu" icon={<BookOpen />}
                description="Bạn có thể mở từng đoạn nguồn từ trích dẫn trong Hỏi đáp."
                actions={<button type="button" className="btn-secondary" onClick={() => navigate("/chat")}>Về Hỏi đáp</button>} />
            </section>
          </div>
        );
      }
      if (item.id === "account") {
        return (
          <div className="shell-page">
            <div className="shell-account-grid">
              <section className="shell-card">
                <Account {...accountProps} />
                <div className="account-history">
                  <a className="user-link" href="#/history">Xem lịch sử hội thoại</a>
                  <ExportHistory sessionId={user.login_session_id} />
                </div>
              </section>
              {uiPreview ? <SettingsPreview /> : <Settings {...accountProps} />}
              <MemorySettings key={user.login_session_id} {...accountProps} />
              {uiPreview && isMobile && <BackendUrlPreview />}
              {isApk && <section className="shell-card backend-url-settings">
                <h3>Địa chỉ máy chủ Backend</h3><p className="server-choice">{server}</p>
                <p>Đăng xuất để đổi máy chủ.</p>
              </section>}
              {uiPreview && <HistoryPreview account />}
            </div>
          </div>
        );
      }
      if (item.id === "legal" && !isApk) {
        return <Knowledge key={user.login_session_id + hash} sid={user.login_session_id}
          path={normalizeHashPath(hash)} admin={user.role === "ADMIN"} />;
      }
      if (item.id === "audit") {
        return <Audit {...accountProps} />;
      }
      if (!isApk && item.id === "admin") {
        return (
          <div className="shell-page">
            <div className="shell-stack">
              <Accounts {...accountProps} />
              <section className="shell-card shell-mode-card">
                <div className="shell-mode-copy">
                  <h2>Giao diện cá nhân</h2>
                  <p>Ẩn các mục quản trị khi sử dụng Hỏi đáp. Quyền tài khoản được giữ nguyên.</p>
                </div>
                <button type="button" className="btn-primary" onClick={enterUserMode}>
                  <Eye />Ẩn mục quản trị
                </button>
              </section>
            </div>
          </div>
        );
      }
    }

    if (resolution.kind === "denied") {
      if (resolution.reason === "user-mode") {
        return (
          <div className="shell-page">
            <section className="shell-card">
              <StateView
                kind="error"
                badge="Các mục quản trị đang ẩn"
                title={`Khu vực "${resolution.item.label}" đang ẩn`}
                description="Bật lại các mục quản trị để tiếp tục."
                icon={<ShieldAlert />}
                actions={
                  <>
                    <button type="button" className="btn-primary" onClick={exitUserMode}>
                      <ArrowLeft />Hiện mục quản trị
                    </button>
                    <button type="button" className="btn-secondary" onClick={() => navigate("/chat")}>
                      Về Hỏi đáp
                    </button>
                  </>
                }
              />
            </section>
          </div>
        );
      }
      if (resolution.reason === "channel") {
        return (
          <div className="shell-page">
            <section className="shell-card">
              <StateView
                kind="error"
                title="Hãy mở trang này trên máy tính"
                description="Bạn vẫn có thể đặt câu hỏi và xem nguồn trích dẫn trên điện thoại."
                icon={<ShieldAlert />}
                actions={
                  <button type="button" className="btn-secondary" onClick={() => navigate("/chat")}>
                    Về Hỏi đáp
                  </button>
                }
              />
            </section>
          </div>
        );
      }
      return (
        <div className="shell-page">
          <section className="shell-card">
            <StateView
              kind="error"
              badge="Giới hạn vai trò"
              title="Không có quyền truy cập"
              description={`Vai trò ${roles[user.role]} không có quyền truy cập khu vực "${resolution.item.label}".`}
              icon={<ShieldAlert />}
              actions={
                <button type="button" className="btn-primary" onClick={() => navigate("/chat")}>
                  Về Hỏi đáp
                </button>
              }
            />
          </section>
        </div>
      );
    }

    return (
      <div className="shell-page">
        <section className="shell-card">
          <StateView
            kind="empty"
            badge="404"
            title="Không tìm thấy khu vực"
            description="Liên kết này không còn khả dụng."
            actions={
              <button type="button" className="btn-primary" onClick={() => navigate("/chat")}>
                Về Hỏi đáp
              </button>
            }
          />
        </section>
      </div>
    );
  }

  return (
    <div className={isMobile ? "shell shell-mobile" : "shell"} data-channel={channel}>
      <a
        className="skip-link"
        href="#main-content"
        tabIndex={modalOpen ? -1 : undefined}
        onClick={event => {
          event.preventDefault();
          mainRef.current?.focus();
        }}
      >
        Bỏ qua tới nội dung chính
      </a>

      <aside
        id="app-sidebar"
        className={collapsed ? "shell-sidebar collapsed" : "shell-sidebar"}
        inert={modalOpen}
        aria-hidden={modalOpen || undefined}
      >
        {renderNav(false)}
      </aside>

      <dialog
        className="shell-drawer"
        ref={drawerRef}
        aria-label="Điều hướng"
        onCancel={event => {
          event.preventDefault();
          closeModal();
        }}
        onClose={event => handleDialogClose("drawer", event.currentTarget)}
        onClick={event => {
          if (isBackdropClick(event)) closeModal();
        }}
      >
        {showDrawer && renderNav(true)}
      </dialog>

      <dialog
        className="settings panel"
        ref={accountRef}
        aria-label="Tài khoản"
        onCancel={event => {
          event.preventDefault();
          closeModal();
        }}
        onClose={event => handleDialogClose("account", event.currentTarget)}
        onClick={event => {
          if (isBackdropClick(event)) closeModal();
        }}
      >
        <button
          type="button"
          className="icon dismiss"
          onClick={() => closeModal()}
          aria-label="Đóng hồ sơ"
        >
          <X />
        </button>
        {showAccount && <Account {...accountProps} />}
      </dialog>

      <div
        className="shell-column"
        inert={modalOpen}
        aria-hidden={modalOpen || undefined}
      >
        <header className="shell-header">
          <button
            type="button"
            className="icon shell-collapse"
            aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
            aria-expanded={!collapsed}
            aria-controls="app-sidebar"
            onClick={() => setCollapsed(prev => !prev)}
          >
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>

          <button
            type="button"
            ref={menuTriggerRef}
            className="icon shell-menu"
            aria-label={isChat ? "Mở điều hướng và danh sách hội thoại" : "Mở điều hướng"}
            aria-expanded={showDrawer}
            aria-haspopup="dialog"
            onClick={openDrawer}
          >
            <Menu />
          </button>

          <div className="shell-title">
            <h1>{headerTitle}</h1>
            {isChat && chatController.active?.title && (
              <>
                <span className="shell-title-sep" aria-hidden="true">/</span>
                <span className="shell-title-topic">{chatController.active.title}</span>
              </>
            )}
          </div>

          <div className="shell-header-actions">
            {isChat && (
              <span className="source shell-source-desktop">
                {sourceLabel(chatController)}
              </span>
            )}
            <button
              type="button"
              ref={headerAccountRef}
              className="shell-account"
              title={`${user.email} (${roles[user.role]})`}
              onClick={() => openAccountModal("header")}
            >
              {avatar}
              <span className="shell-account-meta">
                <span className="shell-account-email">{user.email}</span>
                <small>{roles[user.role]}</small>
              </span>
            </button>
          </div>
        </header>

        {userMode && desktop && (
          <div className="shell-mode-bar" role="status">
            <span className="shell-mode-text">
              <span className="shell-mode-dot" aria-hidden="true" />
              Các mục quản trị đang ẩn.
            </span>
            <button type="button" className="shell-mode-return" onClick={exitUserMode}>
              <ArrowLeft />Hiện mục quản trị
            </button>
          </div>
        )}

        <main id="main-content" ref={mainRef} className="shell-main" tabIndex={-1}>
          {renderMainContent()}
        </main>
      </div>
    </div>
  );
}
