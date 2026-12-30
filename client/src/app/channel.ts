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
  previewChannel?: AppChannel;
}): AppChannel {
  const { nativeBridge, buildChannel, previewChannel } = options;
  if (nativeBridge?.isNativePlatform?.() === true) return "mobile";
  const platform = nativeBridge?.getPlatform?.();
  if (platform === "android" || platform === "ios") return "mobile";
  if (buildChannel === "mobile") return "mobile";
  if (previewChannel === "mobile") return "mobile";
  return "web";
}

export function parsePreviewChannel(search: string, previewEnabled: boolean): AppChannel | undefined {
  if (!previewEnabled || !search) return undefined;
  return new URLSearchParams(search).get("channel") === "mobile" ? "mobile" : undefined;
}

export function previewChannelSearch(search: string, previewEnabled: boolean): string {
  return parsePreviewChannel(search, previewEnabled) === "mobile" ? "?channel=mobile" : "";
}

export function readNativeBridge(): NativeBridge | undefined {
  return (globalThis as RuntimeWithBridge).Capacitor;
}
