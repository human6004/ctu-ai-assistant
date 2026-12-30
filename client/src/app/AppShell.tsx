import {
  lazy,
  Suspense,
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
  Scale,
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
import { SettingsPreview } from "../account/SettingsPreview";
import { ChatMain, ChatRecents, useChat } from "../chat/Chat";
import { HistoryPage, HistoryPreview } from "../chat/HistoryPage";
import { Documents, createDocumentViews } from "../documents/Documents";
import type { ProposalDraft } from "../legal/legal.sample";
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
  legal: <Scale />,
  admin: <Shield />,
};

type ActiveModal = "drawer" | "account" | null;

function areaState(area: string, kind: "error" | "loading") {
  return <div className="shell-page">
    <section className="shell-card">
      <StateView kind={kind} title={(kind === "error" ? "Không tải được" : "Đang tải") + " khu vực " + area}
        actions={kind === "error" && <button type="button" className="btn-secondary" onClick={() => location.reload()}>Thử lại</button>} />
    </section>
  </div>;
}

function areaError(area: string) {
  return { default: () => areaState(area, "error") };
}

const loadLegal = uiPreview?.legal;
const Legal = loadLegal && lazy(() => loadLegal().catch(() => areaError("pháp chế")));
const loadAdmin = uiPreview?.admin;
const Admin = loadAdmin && lazy(() => loadAdmin().catch(() => areaError("quản trị")));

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
  const [proposal, setProposal] = useState<ProposalDraft>();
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
  const resolution = resolveRoute(hash, user.role, userMode, channel);
  const activeRouteId = resolution.kind === "allowed" ? resolution.item.id : null;
  const isChat = activeRouteId === "chat";
  const groups = groupedNavItems(user.role, userMode, channel);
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
    const query = window.matchMedia("(min-width: 901px)");
    const handleResize = (event: MediaQueryListEvent) => {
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
    setProposal(undefined);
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
            ? "Không khả dụng trên Mobile"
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
              <StateView kind="empty" title="Chưa kết nối nguồn văn bản" icon={<BookOpen />}
                description="Chưa thể tra cứu hoặc kiểm tra hiệu lực văn bản."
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
                </div>
              </section>
              {uiPreview ? <SettingsPreview /> : <Settings {...accountProps} />}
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
      if (item.id === "legal" && Legal) {
        return (
          <Suspense fallback={areaState("pháp chế", "loading")}>
            <Legal hash={hash} navigate={navigate} proposal={proposal} canOperate={user.role === "ADMIN"} />
          </Suspense>
        );
      }
      if (item.id === "admin" && Admin) {
        return (
          <Suspense fallback={areaState("quản trị", "loading")}>
            <Admin hash={hash} enterUserMode={enterUserMode} proposal={proposal} setProposal={setProposal} />
          </Suspense>
        );
      }
      if (!isApk && item.id === "admin" && normalizeHashPath(hash) === "/admin/audit") {
        return <Audit {...accountProps} />;
      }
      if (!isApk && item.id === "admin") {
        return (
          <div className="shell-page">
            <div className="shell-stack">
              <section className="shell-card admin page-tools">
                <h2>Nhật ký thao tác</h2>
                <a href="#/admin/audit">Audit Log <ChevronRight /></a>
              </section>
              <Accounts {...accountProps} />
              <section className="shell-card shell-mode-card">
                <div className="shell-mode-copy">
                  <span className="state-badge">Chế độ hiển thị · C-03</span>
                  <h2>Chế độ người dùng thường (USER)</h2>
                  <p>
                    Ẩn khu vực pháp chế và quản trị để dùng giao diện như cán bộ, giảng viên.
                    Tài khoản, vai trò Quản trị viên và quyền API vẫn giữ nguyên; không giả danh người dùng khác.
                  </p>
                </div>
                <button type="button" className="btn-primary" onClick={enterUserMode}>
                  <Eye />Chuyển sang chế độ USER
                </button>
              </section>
              <section className="shell-card">
                <StateView
                  kind="empty"
                  badge={`Chưa có giao diện · ${item.plannedTicket}`}
                  title="Công cụ quản trị khác"
                  description="Cấu hình hệ thống, đơn vị và tác vụ."
                  icon={ROUTE_ICONS[item.id]}
                  actions={
                    <button type="button" className="btn-secondary" onClick={() => navigate("/chat")}>
                      Về Hỏi đáp
                    </button>
                  }
                />
              </section>
            </div>
          </div>
        );
      }
      return (
        <div className="shell-page">
          <section className="shell-card">
            <StateView
              kind="empty"
              badge={`Chưa có giao diện · ${item.plannedTicket}`}
              title={item.label}
              description={item.summary}
              icon={ROUTE_ICONS[item.id]}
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

    if (resolution.kind === "denied") {
      if (resolution.reason === "user-mode") {
        return (
          <div className="shell-page">
            <section className="shell-card">
              <StateView
                kind="error"
                badge="Đang ở chế độ USER"
                title={`Khu vực "${resolution.item.label}" đang ẩn`}
                description="Thoát chế độ USER để mở lại khu vực pháp chế và quản trị. Tài khoản vẫn giữ nguyên vai trò Quản trị viên."
                icon={<ShieldAlert />}
                actions={
                  <>
                    <button type="button" className="btn-primary" onClick={exitUserMode}>
                      <ArrowLeft />Thoát chế độ USER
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
                badge="Chỉ hỗ trợ trên Web"
                title={`Khu vực "${resolution.item.label}" không khả dụng trên Mobile`}
                description="Giao diện Mobile chỉ hỗ trợ Hỏi đáp, Lịch sử, Tra cứu văn bản và Tài khoản cá nhân. Vui lòng dùng trình duyệt Web cho khu vực pháp chế và quản trị."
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
            description={`Đường dẫn "${resolution.rawPath}" không khớp với khu vực nào trong ứng dụng.`}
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
                <span />Chưa kết nối nguồn văn bản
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

        {userMode && (
          <div className="shell-mode-bar" role="status">
            <span className="shell-mode-text">
              <span className="shell-mode-dot" aria-hidden="true" />
              Đang ở chế độ USER — giữ nguyên tài khoản và quyền Quản trị viên.
            </span>
            <button type="button" className="shell-mode-return" onClick={exitUserMode}>
              <ArrowLeft />Quay lại chế độ Quản trị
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
