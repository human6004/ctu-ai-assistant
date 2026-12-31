export type AppChannel = "web" | "mobile";

export type NativeBridge = {
  isNativePlatform?: () => boolean;
  getPlatform?: () => string;
};

type RuntimeWithBridge = typeof globalThis & {
  Capacitor?: NativeBridge;
};

export function detectChannel(options: {
  nativeBridge?: NativeBridge;
  buildChannel?: string;
  browser?: Pick<Navigator, "userAgent" | "platform" | "maxTouchPoints"> & {
    userAgentData?: { mobile?: boolean; platform?: string };
  };
  touchOnly?: boolean;
}): AppChannel {
  const { nativeBridge, buildChannel } = options;
  if (nativeBridge?.isNativePlatform?.() === true) return "mobile";
  const platform = nativeBridge?.getPlatform?.();
  if (platform === "android" || platform === "ios") return "mobile";
  if (buildChannel === "mobile") return "mobile";
  const browser = options.browser;
  if (browser) {
    const hints = browser.userAgentData;
    if (hints?.mobile || /^(Android|iOS)$/i.test(hints?.platform ?? "")) return "mobile";
    if (/Android|iPhone|iPad|iPod|Mobile/i.test(browser.userAgent)) return "mobile";
    // iPadOS can identify itself as a Mac, including with a keyboard attached.
    if (browser.maxTouchPoints > 1 && (browser.platform === "MacIntel" ||
      (options.touchOnly && !/^Win/.test(browser.platform)))) return "mobile";
  }
  return "web";
}

export function readNativeBridge(): NativeBridge | undefined {
  return (globalThis as RuntimeWithBridge).Capacitor;
}
