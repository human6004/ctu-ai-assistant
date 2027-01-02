import { forgetAndroidSession, isApk, server } from "./android";
import { detectChannel, readNativeBridge } from "../app/channel";
import { fingerprint, SessionVault } from "./sessionVault";
import * as api from "./generated";
import { client } from "./generated/client.gen";
import { PasswordChangeSchema } from "./generated/schemas.gen";

export type { UserProfile } from "./generated";
export const passwordRules = PasswordChangeSchema.properties;
export const isMobileClient = isApk || detectChannel({
  nativeBridge: readNativeBridge(),
  buildChannel: import.meta.env.VITE_APP_CHANNEL,
  browser: navigator,
  touchOnly: matchMedia("(pointer: coarse) and (hover: none)").matches,
}) === "mobile";

let session: { sid: string; auth: string } | undefined;
let vault: SessionVault | undefined;
let generation = 0;

export function storageFor(sid: string) {
  if (vault?.id !== sid) throw new Unauthorized("Phiên đã thay đổi.");
  return vault;
}

export function clearSession(purge: boolean) {
  generation++;
  session = undefined;
  vault?.close(purge);
  vault = undefined;
}

function checkGeneration(expected: number) {
  if (generation !== expected) throw new Unauthorized("Phiên đăng nhập đã thay đổi.");
}

let sessionFailure: ((error: Unauthorized | ProfileUnavailable) => void) | undefined;

function invalidate(epoch: number, error: unknown) {
  if (epoch === generation && (error instanceof Unauthorized || error instanceof ProfileUnavailable)) {
    clearSession(error instanceof Unauthorized);
    sessionFailure?.(error);
  }
}

async function unlock(profile: api.UserProfile) {
  const sid = profile.login_session_id;
  if (session?.sid !== sid) throw new Unauthorized("Phiên đăng nhập đã thay đổi.");
  if (!vault && profile.terms_accepted_at) {
    const epochAtUnlock = generation;
    const scope = await fingerprint(isApk ? JSON.stringify([server, sid]) : sid);
    checkGeneration(epochAtUnlock);
    vault = new SessionVault(sid, scope, async () => {
      const epoch = generation;
      try {
        const data = await authorizedChat(sid, async auth =>
          (await api.getSessionKey({auth, signal: AbortSignal.timeout(8000), throwOnError: true})).data);
        if (data.login_session_id !== sid) throw new Unauthorized("Khóa khác phiên.");
        return data.key;
      } catch (error) {
        invalidate(epoch, error);
        throw error;
      }
    });
    void vault.current();
  }
  return profile;
}
const changes = typeof BroadcastChannel === "undefined" ? undefined : new BroadcastChannel("ctu-session");

export function watchSession(update: (signedIn: boolean) => void, failed: typeof sessionFailure) {
  sessionFailure = failed;
  function receive({ data }: MessageEvent<unknown>) {
    if (data !== "signed-in" && data !== "signed-out" && data !== "password-changed") return;
    clearSession(true);
    update(data === "signed-in");
  }
  changes?.addEventListener("message", receive);
  return () => {
    sessionFailure = undefined;
    changes?.removeEventListener("message", receive);
  };
}

if (!isApk) client.setConfig({
  baseUrl: window.location.origin,
  credentials: "same-origin",
  headers: { "X-CTU-Client": isMobileClient ? "mobile-web" : "web" },
});

export function requestError(error: unknown, response?: Response) {
  if (response?.status === 401) {
    const detail = typeof error === "object" && error && "detail" in error
      ? String(error.detail)
      : "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.";
    return new Unauthorized(detail);
  }
  if (response?.status === 429) {
    const wait = response.headers.get("Retry-After");
    return new Error(`Quá nhiều lần thử. Vui lòng thử lại sau ${wait} giây.`);
  }
  if (response && typeof error === "object" && error && "detail" in error) {
    return Object.assign(new Error(String(error.detail)), { status: response.status });
  }
  return new Error("Không thể kết nối đến hệ thống. Vui lòng thử lại.");
}

client.interceptors.error.use(requestError);

export class Unauthorized extends Error {}
type ExpectedUser = Pick<api.UserProfile, "login_session_id"> | Pick<api.UserProfile, "email">;
export class ProfileUnavailable extends Error {
  constructor(message: string, readonly expected?: ExpectedUser) {
    super(`Không thể tải hồ sơ. ${message}`);
  }
}

async function readProfile(auth: string) {
  const { data } = await api.getProfile({ auth, signal: AbortSignal.timeout(10_000), throwOnError: true });
  if (isMobileClient && data.role !== "USER") {
    throw new Unauthorized("Tài khoản này chỉ đăng nhập được trên máy tính.");
  }
  return data;
}

async function openProfile(epoch: number, token: api.Token, expected?: ExpectedUser) {
  checkGeneration(epoch);
  const auth = token.access_token;
  const profile = await readProfile(auth).catch((error: Error) => {
    if (error instanceof Unauthorized) throw error;
    throw new ProfileUnavailable(error.message, expected);
  });
  checkGeneration(epoch);
  if (expected && ("login_session_id" in expected
    ? profile.login_session_id !== expected.login_session_id : profile.email !== expected.email)) {
    throw new Unauthorized("Tài khoản đã thay đổi. Vui lòng tải lại trang.");
  }
  session = { sid: profile.login_session_id, auth };
  return unlock(profile);
}

// The cookie is shared by tabs. Keep rotation, verification and any retry in one lock.
function withSessionLock<T>(work: () => Promise<T>): Promise<T> {
  return navigator.locks ? navigator.locks.request("ctu-session", work) : work();
}

export function signIn(body: api.CredentialsWritable) {
  return withSessionLock(async () => {
    clearSession(true);
    const epoch = generation;
    const { data } = await api.login({ body, throwOnError: true });
    checkGeneration(epoch);
    changes?.postMessage("signed-in");
    return openProfile(epoch, data, { email: body.email.toLowerCase() });
  });
}

async function refresh(expected?: ExpectedUser) {
  const epoch = generation;
  session = undefined;
  const { data } = await api.refresh({ signal: AbortSignal.timeout(10_000), throwOnError: true }).catch((error: Error) => {
    checkGeneration(epoch);
    if (!expected || error instanceof Unauthorized) throw error;
    throw new ProfileUnavailable(error.message, expected);
  });
  return openProfile(epoch, data, expected);
}

// Refresh belongs to the whole session, even when the initiating view unmounts.
async function renew(sid: string) {
  const epoch = generation;
  try {
    await refresh({login_session_id: sid});
  } catch (error) {
    invalidate(epoch, error);
    throw error;
  }
}

export function restore(expected?: ExpectedUser) {
  const epoch = generation;
  return withSessionLock(() => {
    checkGeneration(epoch);
    return refresh(expected);
  });
}

export function authorized<T>(sid: string, send: (auth: string) => Promise<T>) {
  return withSessionLock(async () => {
    if (session?.sid !== sid) throw new Unauthorized("Vui lòng xác minh lại phiên đăng nhập.");
    try {
      return await send(session.auth);
    } catch (error) {
      if (!(error instanceof Unauthorized)) throw error;
      await renew(sid);
      return send(session.auth);
    }
  });
}

// A slow chat POST must not hold the cookie rotation lock across its network round trip.
export async function authorizedChat<T>(sid: string, send: (auth: string, retry: boolean) => Promise<T>) {
  // A verified token can start another request while a retry holds the rotation lock.
  const token = session?.sid === sid ? session.auth : await withSessionLock(async () => {
    if (session?.sid !== sid) throw new Unauthorized("Vui lòng xác minh lại phiên đăng nhập.");
    return session.auth;
  });
  try {
    return await send(token, false);
  } catch (error) {
    if (!(error instanceof Unauthorized)) throw error;
    return withSessionLock(async () => {
      if (session?.sid !== sid) throw error;
      if (session.auth === token) await renew(sid);
      return send(session.auth, true);
    });
  }
}

// Discard a read completed after logout or an account switch, including a late retry.
export async function authorizedRead<T>(sid: string, send: (auth: string) => Promise<T>) {
  const epoch = generation;
  const data = await authorizedChat(sid, send);
  checkGeneration(epoch);
  return data;
}

export function accept(sid: string) {
  return authorized(sid, async (auth) =>
    unlock((await api.acceptTerms({ auth, body: { accepted: true }, throwOnError: true })).data)
  );
}

export function signOut(sid: string) {
  return authorized(sid, async (auth) => {
    await api.logout({ auth, throwOnError: true });
    clearSession(true);
    changes?.postMessage("signed-out");
    return forgetAndroidSession();
  });
}

export function changePassword(sid: string, body: api.PasswordChange) {
  return authorized(sid, async (auth) => {
    await api.changePassword({ auth, body, throwOnError: true });
    clearSession(true);
    changes?.postMessage("password-changed");
    return forgetAndroidSession();
  });
}

// Recheck active browser tabs after suspension and when another device revokes access.
export function observeAccess(sid: string, invalid: (error: Unauthorized | ProfileUnavailable) => void) {
  let active = true;
  let checking = false;
  async function check() {
    if (checking || !active || !navigator.onLine || session?.sid !== sid) return;
    checking = true;
    const epoch = generation;
    try {
      await authorizedChat(sid, readProfile);
    } catch (error) {
      if (!active || generation !== epoch) return;
      if (error instanceof Unauthorized || error instanceof ProfileUnavailable) invalid(error);
      else invalid(new ProfileUnavailable(
        error instanceof Error ? error.message : "Không thể xác minh phiên.",
        {login_session_id:sid},
      ));
    } finally {
      checking = false;
    }
  }
  const visible = () => { if (!document.hidden) void check(); };
  const timer = setInterval(check, 60_000);
  window.addEventListener("online", check);
  window.addEventListener("pageshow", check);
  document.addEventListener("visibilitychange", visible);
  return () => {
    active = false;
    clearInterval(timer);
    window.removeEventListener("online", check);
    window.removeEventListener("pageshow", check);
    document.removeEventListener("visibilitychange", visible);
  };
}
