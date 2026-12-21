import * as api from "./generated";
import { client } from "./generated/client.gen";
import { PasswordChangeSchema } from "./generated/schemas.gen";

export type { UserProfile } from "./generated";
export const passwordRules = PasswordChangeSchema.properties;

let session: { owner: string; auth: string } | undefined;
const changes = typeof BroadcastChannel === "undefined" ? undefined : new BroadcastChannel("ctu-session");

export function watchSession(update: (signedIn: boolean) => void) {
  function receive({ data }: MessageEvent<unknown>) {
    if (data !== "signed-in" && data !== "signed-out" && data !== "password-changed") return;
    session = undefined;
    update(data === "signed-in");
  }
  changes?.addEventListener("message", receive);
  return () => changes?.removeEventListener("message", receive);
}

client.setConfig({
  baseUrl: window.location.origin,
  credentials: "same-origin",
  headers: { "X-CTU-Client": "web" },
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
    return new Error(String(error.detail));
  }
  return new Error("Không thể kết nối đến hệ thống. Vui lòng thử lại.");
}

client.interceptors.error.use(requestError);

export class Unauthorized extends Error {}
type ExpectedUser = Pick<api.UserProfile, "id"> | Pick<api.UserProfile, "email">;
export class ProfileUnavailable extends Error {
  constructor(message: string, readonly expected?: ExpectedUser) {
    super(`Không thể tải hồ sơ. ${message}`);
  }
}

async function openProfile(token: api.Token, expected?: ExpectedUser) {
  session = undefined;
  const auth = token.access_token;
  const { data: profile } = await api.getProfile({ auth, throwOnError: true }).catch((error: Error) => {
    if (error instanceof Unauthorized) throw error;
    throw new ProfileUnavailable(error.message, expected);
  });
  if (expected && ("id" in expected ? profile.id !== expected.id : profile.email !== expected.email)) {
    throw new Unauthorized("Tài khoản đã thay đổi. Vui lòng tải lại trang.");
  }
  session = { owner: profile.id, auth };
  return profile;
}

// The cookie is shared by tabs. Keep rotation, verification and any retry in one lock.
function withSessionLock<T>(work: () => Promise<T>): Promise<T> {
  return navigator.locks ? navigator.locks.request("ctu-session", work) : work();
}

export function signIn(body: api.CredentialsWritable) {
  return withSessionLock(async () => {
    const { data } = await api.login({ body, throwOnError: true });
    changes?.postMessage("signed-in");
    return openProfile(data, { email: body.email.toLowerCase() });
  });
}

async function refresh(expected?: ExpectedUser) {
  session = undefined;
  const { data } = await api.refresh({ throwOnError: true }).catch((error: Error) => {
    if (!expected || error instanceof Unauthorized) throw error;
    throw new ProfileUnavailable(error.message, expected);
  });
  return openProfile(data, expected);
}

export function restore(expected?: ExpectedUser) {
  return withSessionLock(() => refresh(expected));
}

export function authorized<T>(owner: string, send: (auth: string) => Promise<T>) {
  return withSessionLock(async () => {
    if (session?.owner !== owner) throw new Unauthorized("Vui lòng xác minh lại phiên đăng nhập.");
    try {
      return await send(session.auth);
    } catch (error) {
      if (!(error instanceof Unauthorized)) throw error;
      await refresh({ id: owner });
      return send(session.auth);
    }
  });
}

// A slow chat POST must not hold the cookie rotation lock across its network round trip.
export async function authorizedChat<T>(owner: string, send: (auth: string, retry: boolean) => Promise<T>) {
  // A verified token can start another request while a retry holds the rotation lock.
  const token = session?.owner === owner ? session.auth : await withSessionLock(async () => {
    if (session?.owner !== owner) throw new Unauthorized("Vui lòng xác minh lại phiên đăng nhập.");
    return session.auth;
  });
  try {
    return await send(token, false);
  } catch (error) {
    if (!(error instanceof Unauthorized)) throw error;
    return withSessionLock(async () => {
      if (session?.owner !== owner) throw error;
      if (session.auth === token) await refresh({id:owner});
      return send(session.auth, true);
    });
  }
}

export function accept(owner: string) {
  return authorized(owner, async (auth) =>
    (await api.acceptTerms({ auth, body: { accepted: true }, throwOnError: true })).data
  );
}

export function signOut(owner: string) {
  return authorized(owner, async (auth) => {
    await api.logout({ auth, throwOnError: true });
    session = undefined;
    changes?.postMessage("signed-out");
  });
}

export function changePassword(owner: string, body: api.PasswordChange) {
  return authorized(owner, async (auth) => {
    await api.changePassword({ auth, body, throwOnError: true });
    session = undefined;
    changes?.postMessage("password-changed");
  });
}
