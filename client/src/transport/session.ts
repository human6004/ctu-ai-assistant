import * as api from "./generated";
import { client } from "./generated/client.gen";

export type { UserProfile } from "./generated";

let accessToken: string | undefined;
client.setConfig({
  baseUrl: window.location.origin,
  credentials: "same-origin",
  auth: () => accessToken,
  headers: { "X-CTU-Client": "web" },
});

client.interceptors.error.use((error, response) => {
  if (response?.status === 401) {
    return new Unauthorized((error as api.LoginError).detail);
  }
  if (response?.status === 429) {
    const wait = response.headers.get("Retry-After");
    return new Error(`Quá nhiều lần thử. Vui lòng thử lại sau ${wait} giây.`);
  }
  if (response && typeof error === "object" && error && "detail" in error) {
    return new Error(String(error.detail));
  }
  return new Error("Không thể kết nối đến hệ thống. Vui lòng thử lại.");
});

export class Unauthorized extends Error {}

async function openProfile(token: api.Token) {
  accessToken = token.access_token;
  return (await api.getProfile({ throwOnError: true })).data;
}

export async function signIn(body: api.CredentialsWritable) {
  return openProfile((await api.login({ body, throwOnError: true })).data);
}

export async function restore() {
  return openProfile((await api.refresh({ throwOnError: true })).data);
}

async function authorized<T>(owner: string, send: () => Promise<T>): Promise<T> {
  try {
    return await send();
  } catch (error) {
    if (!(error instanceof Unauthorized)) throw error;
    // A different account may have signed in from another tab.
    if ((await restore()).id !== owner) {
      accessToken = undefined;
      throw new Unauthorized("Tài khoản đã thay đổi. Vui lòng tải lại trang.");
    }
    return send();
  }
}

export function accept(owner: string) {
  return authorized(owner, async () =>
    (await api.acceptTerms({ body: { accepted: true }, throwOnError: true })).data
  );
}

export async function signOut(owner: string) {
  await authorized(owner, () => api.logout({ throwOnError: true }));
  accessToken = undefined;
}

export async function changePassword(owner: string, body: api.PasswordChange) {
  await authorized(owner, () => api.changePassword({ body, throwOnError: true }));
  accessToken = undefined;
}
