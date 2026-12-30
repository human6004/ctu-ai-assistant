export type ViewportMetrics = {
  readonly height: number | null;
  readonly offsetTop: number;
  readonly keyboardOpen: boolean;
};

const KEYBOARD_THRESHOLD_PX = 100;

export function computeViewportMetrics(
  layoutHeight: number,
  visualHeight: number,
  offsetTop: number,
  scale = 1,
): ViewportMetrics {
  if (!(layoutHeight > 0) || !(visualHeight > 0) || scale > 1.05) {
    return { height: null, offsetTop: 0, keyboardOpen: false };
  }
  const safeOffset = Math.max(0, Math.round(offsetTop));
  const diff = layoutHeight - visualHeight;
  if (diff <= 1 && safeOffset === 0) {
    return { height: null, offsetTop: 0, keyboardOpen: false };
  }
  const keyboardInset = Math.max(0, Math.round(layoutHeight - visualHeight - safeOffset));
  return {
    height: Math.round(visualHeight),
    offsetTop: safeOffset,
    keyboardOpen: keyboardInset >= KEYBOARD_THRESHOLD_PX,
  };
}

export function bindVisualViewport(root: HTMLElement): () => void {
  if (typeof window === "undefined") return () => {};
  const vv = window.visualViewport;
  const sync = () => {
    if (!vv) {
      root.style.removeProperty("--app-height");
      root.style.removeProperty("--app-offset-top");
      delete root.dataset.keyboard;
      return;
    }
    const metrics = computeViewportMetrics(window.innerHeight, vv.height, vv.offsetTop, vv.scale);
    if (metrics.height !== null) root.style.setProperty("--app-height", `${metrics.height}px`);
    else root.style.removeProperty("--app-height");
    if (metrics.offsetTop > 0) root.style.setProperty("--app-offset-top", `${metrics.offsetTop}px`);
    else root.style.removeProperty("--app-offset-top");
    if (metrics.keyboardOpen) root.dataset.keyboard = "open";
    else delete root.dataset.keyboard;
  };
  sync();
  vv?.addEventListener("resize", sync);
  vv?.addEventListener("scroll", sync);
  window.addEventListener("resize", sync);
  window.addEventListener("orientationchange", sync);
  return () => {
    vv?.removeEventListener("resize", sync);
    vv?.removeEventListener("scroll", sync);
    window.removeEventListener("resize", sync);
    window.removeEventListener("orientationchange", sync);
    root.style.removeProperty("--app-height");
    root.style.removeProperty("--app-offset-top");
    delete root.dataset.keyboard;
  };
}
