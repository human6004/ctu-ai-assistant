import { client } from "./generated/client.gen";
import { backendOrigin } from "./backendOrigin";

export const isApk = import.meta.env.MODE === "android";

interface SessionPlugin {
  current(): Promise<{ origin: string }>;
  select(options: { origin: string }): Promise<void>;
  forget(options: { origin: string }): Promise<void>;
  request(options: { origin: string; path: string; authorization: string | null; body?: string }):
    Promise<{ status: number; data?: unknown; wait?: string }>;
}

let plugin: SessionPlugin;
export let server = "";

export async function startAndroid() {
  const { registerPlugin, Capacitor } = await import("@capacitor/core");
  if (Capacitor.getPlatform() !== "android") throw new Error();
  plugin = registerPlugin<SessionPlugin>("CtuSession");
  const { origin } = await plugin.current();
  if (origin && backendOrigin(origin) !== origin) throw new Error();
  server = origin;
  if (origin) {
    client.setConfig({
      baseUrl: origin, credentials: "omit", redirect: "error",
      headers: { "X-CTU-Client": "android" },
      fetch: async input => {
        const request = input as Request;
        const { origin: target, pathname } = new URL(request.url);
        if (target !== origin) throw new Error();
        if (!pathname.startsWith("/api/v1/auth/") && pathname !== "/api/v1/me/session-key") {
          return fetch(request);
        }
        request.signal.throwIfAborted();
        const result = await plugin.request({
          origin, path: pathname, authorization: request.headers.get("authorization"),
          body: request.body ? await request.text() : undefined,
        });
        // Let native finish rotating before releasing the session lock. Ignore late results.
        request.signal.throwIfAborted();
        return new Response(result.status === 204 ? null : JSON.stringify(result.data ?? {}), {
          status: result.status,
          headers: { "Content-Type": "application/json", ...(result.wait && {"Retry-After":result.wait}) },
        });
      },
    });
  }
  const { App } = await import("@capacitor/app");
  await App.addListener("backButton", ({ canGoBack }) => {
    const modal = document.querySelector<HTMLDialogElement>("dialog[open]");
    if (modal) {
      if (modal.dispatchEvent(new Event("cancel", { cancelable: true }))) modal.close();
    }
    else if (canGoBack && document.querySelector(".shell")) history.back();
    else void App.minimizeApp();
  });
  await App.addListener("resume", () => window.dispatchEvent(new Event("pageshow")));
  return origin;
}

export async function selectServer(origin: string) {
  if (backendOrigin(origin) !== origin) throw new Error();
  await plugin.select({ origin });
  // The active document and pending requests stay bound to their original server.
  history.replaceState(null, "", "/");
  location.reload();
}

export async function forgetAndroidSession() {
  if (!isApk) return true;
  // The server has already revoked the session. A storage error must not keep the profile open.
  try {
    await plugin.forget({ origin: server });
    return true;
  } catch {
    return false;
  }
}
