import { expect, type Locator, type Page } from "@playwright/test";
import { requestFailed, enterAccount, provision, signInAndAccept, test } from "./browser";

const shot = (name: string) => `test-results/mobile-${name}.png`;
const input = (page: Page) => page.getByRole("textbox", { name: "Câu hỏi" });
const thread = (page: Page) => page.getByRole("log", { name: "Tin nhắn" });
const menuButton = (page: Page) => page.getByRole("button", { name: /Mở điều hướng/ });
const sendButton = (page: Page) => page.getByRole("button", { name: "Gửi câu hỏi" });

async function enableNativeMobileChannel(page: Page) {
  await page.addInitScript(() => {
    (window as unknown as {
      Capacitor?: { isNativePlatform: () => boolean; getPlatform: () => string };
    }).Capacitor = {
      isNativePlatform: () => true,
      getPlatform: () => "android",
    };
  });
}

async function installVisualViewportHarness(page: Page) {
  await page.addInitScript(() => {
    const target = new EventTarget();
    let overrideHeight: number | null = null;
    let overrideOffsetTop = 0;
    const mockViewport = {
      get height() {
        return overrideHeight ?? window.innerHeight;
      },
      get width() {
        return window.innerWidth;
      },
      get offsetTop() {
        return overrideOffsetTop;
      },
      get offsetLeft() {
        return 0;
      },
      get pageTop() {
        return overrideOffsetTop;
      },
      get pageLeft() {
        return 0;
      },
      get scale() {
        return 1;
      },
      addEventListener: target.addEventListener.bind(target),
      removeEventListener: target.removeEventListener.bind(target),
      dispatchEvent: target.dispatchEvent.bind(target),
    };
    Object.defineProperty(window, "visualViewport", {
      configurable: true,
      get: () => mockViewport,
    });
    (window as unknown as {
      __setMockVisualViewport?: (height: number | null, offsetTop?: number) => void;
    }).__setMockVisualViewport = (height: number | null, offsetTop = 0) => {
      overrideHeight = height;
      overrideOffsetTop = offsetTop;
      target.dispatchEvent(new Event("resize"));
      target.dispatchEvent(new Event("scroll"));
    };
  });
}

async function setSafeArea(
  page: Page,
  insets: { top?: number; right?: number; bottom?: number; left?: number },
) {
  await page.evaluate(({ top = 0, right = 0, bottom = 0, left = 0 }) => {
    const root = document.documentElement.style;
    root.setProperty("--safe-top", `${top}px`);
    root.setProperty("--safe-right", `${right}px`);
    root.setProperty("--safe-bottom", `${bottom}px`);
    root.setProperty("--safe-left", `${left}px`);
  }, insets);
}

async function resizeVisualViewport(page: Page, height: number | null, offset = 0) {
  await page.evaluate(([h, y]) => {
    (window as unknown as { __setMockVisualViewport: (h: number | null, y: number) => void })
      .__setMockVisualViewport(h, y);
    // Read geometry after ResizeObserver has restored the transcript position.
    return new Promise<void>(done => requestAnimationFrame(() => requestAnimationFrame(() => done())));
  }, [height, offset] as const);
}

async function expectNoHorizontalOverflow(page: Page, width: number) {
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth, `no horizontal scroll at width ${width}`).toBe(width);
}

async function expectTouchTarget(locator: Locator, label: string, minSize = 44) {
  await expect(locator, `${label} visible`).toBeVisible();
  const box = await locator.boundingBox();
  expect(box, `${label} boundingBox`).not.toBeNull();
  expect(box!.width, `${label} width >= ${minSize}`).toBeGreaterThanOrEqual(minSize - 0.5);
  expect(box!.height, `${label} height >= ${minSize}`).toBeGreaterThanOrEqual(minSize - 0.5);
  return box!;
}

async function expectBoxInside(
  box: { x: number; y: number; width: number; height: number },
  bounds: { left: number; top: number; right: number; bottom: number },
  label: string,
) {
  expect(box.x, `${label} left >= ${bounds.left}`).toBeGreaterThanOrEqual(bounds.left - 1);
  expect(box.y, `${label} top >= ${bounds.top}`).toBeGreaterThanOrEqual(bounds.top - 1);
  expect(box.x + box.width, `${label} right <= ${bounds.right}`).toBeLessThanOrEqual(bounds.right + 1);
  expect(box.y + box.height, `${label} bottom <= ${bounds.bottom}`).toBeLessThanOrEqual(bounds.bottom + 1);
}

function boxesOverlap(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
) {
  return (
    a.x < b.x + b.width - 1 &&
    a.x + a.width > b.x + 1 &&
    a.y < b.y + b.height - 1 &&
    a.y + a.height > b.y + 1
  );
}

async function signInMobile(page: Page) {
  const email = provision("USER");
  await signInAndAccept(page, email);
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  await expect(page.locator(".shell")).toHaveAttribute("data-channel", "mobile");
  return email;
}

async function askByTap(page: Page, question: string, expectedReply: string) {
  await input(page).fill(question);
  await sendButton(page).tap();
  await expect(thread(page).getByRole("article").last()).toContainText(expectedReply);
  await expect(input(page)).toBeEditable();
}

test.describe("Web điện thoại", () => {
  test.use({ hasTouch: true, isMobile: true, userAgent: "Mozilla/5.0 (Linux; Android 16) Mobile" });

  test("Chỉ USER đăng nhập được, kể cả khi mở URL quản trị và tải lại", async ({ page }) => {
    await page.setViewportSize({width:390, height:844});
    const calls: string[] = [];
    page.on("request", r => { if (/api\/v1\/(admin|knowledge|feedback|releases)/.test(r.url())) calls.push(r.url()); });
    for (const role of ["ADMIN", "LEGAL_OFFICER"] as const) {
      await page.goto("/#/admin/overview");
      const response = page.waitForResponse("**/auth/login");
      await enterAccount(page, provision(role));
      expect((await response).status()).toBe(403);
      await expect(page.getByRole("alert")).toContainText("máy tính");
      await page.reload();
      await expect(page.locator("#email")).toBeVisible();
    }
    await signInMobile(page);
    await menuButton(page).tap();
    await expect(page.getByRole("dialog").getByRole("link")).toHaveText(["Hỏi đáp", "Lịch sử", "Tài khoản"]);
    await page.keyboard.press("Escape");
    for (const path of ["legal","feedback","admin","admin/overview","admin/models","admin/audit"]) {
      await page.goto("/#/" + path);
      await expect(page.getByRole("heading", {level:1})).toHaveText("Không có quyền truy cập");
    }
    await page.reload();
    await expect(page.getByRole("heading", {level:1})).toHaveText("Không có quyền truy cập");
    expect(calls).toEqual([]);
  });

  test("AC2 · Drawer cảm ứng, chọn và tạo hội thoại, Back/Forward/F5 và không cuộn ngang với tiêu đề dài", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);

    const longFirst = "Trợ lý làm được gì? " + "QuyĐịnhChiTiếtVềThanhToánCôngTácPhíHộiThảoKhoaHọcCTU2026".repeat(2);
    const firstIdResponse = page.waitForResponse(r => r.url().endsWith("/conversations") && r.status() === 201);
    await askByTap(page, longFirst, "chưa thể kiểm tra căn cứ");
    const firstId = (await (await firstIdResponse).json()).conversation_id;
    expect(await page.evaluate(() => JSON.stringify(history.state))).not.toContain(firstId);
    expect(firstId).toBeTruthy();

    // Open drawer by touch, close by X button, reopen and close by backdrop tap
    await menuButton(page).tap();
    const drawer = page.getByRole("dialog", { name: "Điều hướng" });
    await expect(drawer).toBeVisible();
    await drawer.getByRole("button", { name: "Đóng điều hướng" }).tap();
    await expect(drawer).toHaveCount(0);

    await menuButton(page).tap();
    await expect(drawer).toBeVisible();
    await page.touchscreen.tap(370, 420);
    await expect(drawer).toHaveCount(0);

    // Start new conversation via drawer touch
    await menuButton(page).tap();
    await drawer.getByRole("button", { name: "Hội thoại mới" }).tap();
    await expect(drawer).toHaveCount(0);
    await expect(thread(page)).toHaveCount(0);

    const secondIdResponse = page.waitForResponse(r => r.url().endsWith("/conversations") && r.status() === 201);
    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    const secondId = (await (await secondIdResponse).json()).conversation_id;
    expect(await page.evaluate(() => JSON.stringify(history.state))).not.toContain(secondId);
    expect(secondId).not.toBe(firstId);

    // Select previous conversation via drawer touch
    await menuButton(page).tap();
    await drawer.locator(".recents button").filter({ hasText: "QuyĐịnhChiTiết" }).tap();
    await expect(drawer).toHaveCount(0);
    await expect(thread(page)).toContainText("QuyĐịnhChiTiết");

    // Back -> Forward -> F5 keeps exact selected conversation
    await page.goBack();
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    await page.goForward();
    await expect(thread(page)).toContainText("QuyĐịnhChiTiết");
    const restored = page.waitForRequest("**/conversations/*/messages");
    await page.reload();
    await expect(thread(page)).toContainText("QuyĐịnhChiTiết");
    expect(new URL((await restored).url()).pathname).toBe("/api/v1/conversations/" + firstId + "/messages");
    expect(await page.evaluate(() => JSON.stringify(history.state))).not.toContain(firstId);

    // Zero horizontal scroll across 320×640, 390×844, 844×390
    for (const [width, height] of [[320, 640], [390, 844], [844, 390]] as const) {
      await page.setViewportSize({ width, height });
      await expectNoHorizontalOverflow(page, width);
      expect(await thread(page).evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: shot("chat-390"), animations: "disabled" });
    await page.setViewportSize({ width: 320, height: 640 });
    await page.screenshot({ path: shot("chat-320"), animations: "disabled" });
    await page.setViewportSize({ width: 844, height: 390 });
    await page.screenshot({ path: shot("chat-844x390"), animations: "disabled" });
  });

  test("AC2 · Nháp và vị trí đọc riêng cho từng hội thoại trong phiên", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 320, height: 640 });
    await signInMobile(page);
    const drawer = page.getByRole("dialog", { name: "Điều hướng" });
    const first = "Quy định công tác phí";
    await askByTap(page, first + "\nNội dung dài".repeat(36), "chưa thể kiểm tra căn cứ");
    await input(page).fill("Nháp riêng A");
    await thread(page).evaluate(el => { el.scrollTop = 115; });
    await menuButton(page).tap();
    await drawer.getByRole("button", { name: "Hội thoại mới" }).tap();
    await expect(input(page)).toHaveValue("");
    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    await input(page).fill("Nháp riêng B");
    await menuButton(page).tap();
    await drawer.locator(".recents button").filter({ hasText: first }).tap();
    await expect(thread(page)).toContainText(first);
    expect.soft(await input(page).inputValue()).toBe("Nháp riêng A");
    expect.soft(await thread(page).evaluate(el => el.scrollTop)).toBe(115);
    await page.goBack();
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    expect.soft(await input(page).inputValue()).toBe("Nháp riêng B");
    expect(await page.evaluate(() => JSON.stringify([localStorage, sessionStorage, history.state])))
      .not.toContain("Nháp riêng");
    await page.reload();
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    await expect(input(page)).toHaveValue("");
  });

  test("AC3 · Không gửi qua form hoặc chạm Gửi khi IME đang ghép dấu", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);
    const writes: string[] = [];
    await page.route("**/api/v1/conversations", route => {
      if (route.request().method() !== "POST") return route.continue();
      writes.push(route.request().method());
      return route.abort();
    });
    await input(page).fill("Tiếng Việt");
    await input(page).evaluate(el => {
      el.dispatchEvent(new CompositionEvent("compositionstart", { bubbles: true }));
      el.closest("form")!.requestSubmit();
    });
    const send = await sendButton(page).boundingBox();
    await page.touchscreen.tap(send!.x + 20, send!.y + 20);
    expect(writes).toEqual([]);
    await expect(input(page)).toHaveValue("Tiếng Việt");
  });

  test("AC3 · Tiếng Việt IME composition không tự gửi, ô nhập nhiều dòng tự giãn có giới hạn và cuộn được", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);

    const posts: string[] = [];
    page.on("request", request => {
      if (request.method() === "POST" && request.url().includes("/api/v1/conversations")) {
        posts.push(request.url());
      }
    });

    const box = input(page);
    await box.tap();
    await box.fill("Nghỉ phép năm của giảng viên Trường Đại học Cần Thơ");
    const singleHeight = (await box.boundingBox())!.height;

    // 1. Composition active: Enter must NOT submit (both synthetic compositionstart and isComposing=true)
    await box.evaluate(el => {
      el.dispatchEvent(new CompositionEvent("compositionstart", { data: "ơ", bubbles: true, cancelable: true }));
      el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
      el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", isComposing: true, bubbles: true, cancelable: true }));
      el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", keyCode: 229, bubbles: true, cancelable: true }));
    });
    await page.waitForTimeout(150);
    expect(posts).toEqual([]);
    await box.evaluate(el => {
      el.dispatchEvent(new CompositionEvent("compositionend", { data: "ơ", bubbles: true, cancelable: true }));
    });

    // 2. Real Chromium CDP IME composition must NOT submit on Enter while composing
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Input.imeSetComposition", {
      text: "tiếng Việt",
      selectionStart: 10,
      selectionEnd: 10,
    });
    await box.evaluate(el => {
      el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", isComposing: true, bubbles: true, cancelable: true }));
    });
    await page.waitForTimeout(150);
    expect(posts).toEqual([]);
    await cdp.send("Input.insertText", { text: " có dấu" });
    await cdp.detach();

    // 3. Multiline auto-grow with cap and internal scroll
    const fourLines = [
      "Dòng 1: Chế độ nghỉ phép năm của viên chức giảng dạy",
      "Dòng 2: Thời hạn nộp đơn xin nghỉ phép tại đơn vị",
      "Dòng 3: Hồ sơ cần chuẩn bị khi đi công tác trong nước",
      "Dòng 4: Đơn vị phụ trách giải quyết thủ tục",
    ].join("\n");
    await box.fill(fourLines);
    const fourHeight = (await box.boundingBox())!.height;
    expect(fourHeight).toBeGreaterThan(singleHeight + 20);

    const twentyLines = Array.from({ length: 20 }, (_, i) => `Dòng ${i + 1}: Quy định công tác phí Đại học Cần Thơ`).join("\n");
    await box.fill(twentyLines);
    const capped = await box.evaluate(el => ({
      clientHeight: el.clientHeight,
      scrollHeight: el.scrollHeight,
      maxHeight: parseFloat(getComputedStyle(el).maxHeight),
    }));
    expect(capped.clientHeight).toBeLessThanOrEqual(capped.maxHeight + 2);
    expect(capped.scrollHeight).toBeGreaterThan(capped.clientHeight);
    await box.evaluate(el => { el.scrollTop = 120; });
    expect(await box.evaluate(el => el.scrollTop)).toBeGreaterThan(0);

    // Draft must NOT be persisted in Web Storage or history.state
    expect(await page.evaluate(() => ({
      local: localStorage.length,
      session: sessionStorage.length,
      stateText: JSON.stringify(history.state ?? null),
    }))).toEqual({
      local: 0,
      session: 0,
      stateText: expect.not.stringContaining("Quy định công tác phí"),
    });
    expect(posts).toEqual([]);
  });

  test("AC3 · Bàn phím (dvh & visualViewport), safe area khác 0, xoay máy giữ nháp và không che tin cuối", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await installVisualViewportHarness(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);

    // Build a scrollable conversation
    for (let i = 1; i <= 4; i++) {
      await askByTap(page, `Tôi hỏi về quy định nghỉ phép lần ${i}`, "chưa thể kiểm tra căn cứ");
    }
    const selected = await page.evaluate(() => history.state);
    expect(selected.chatView).toBeTruthy();
    expect(selected.chatMatch).toBeTruthy();

    const draftText = "Bản nháp tiếng Việt nhiều dòng\nGiữ nguyên khi xoay và bật bàn phím";
    await input(page).fill(draftText);

    const postsAfterDraft: string[] = [];
    page.on("request", request => {
      if (request.method() === "POST" && request.url().includes("/messages")) {
        postsAfterDraft.push(request.url());
      }
    });

    // 1. Non-zero safe area on portrait 390×844
    await setSafeArea(page, { top: 44, bottom: 34, left: 0, right: 0 });
    const headerMenuBox = await expectTouchTarget(menuButton(page), "menu portrait safe-area");
    const sendBoxSafe = await expectTouchTarget(sendButton(page), "send portrait safe-area");
    expect(headerMenuBox.y).toBeGreaterThanOrEqual(43);
    expect(sendBoxSafe.y + sendBoxSafe.height).toBeLessThanOrEqual(844 - 34 + 1);
    await page.screenshot({ path: shot("safe-area-390"), animations: "disabled" });

    // 2. Virtual keyboard simulation Mode B: visualViewport shrinks to 460px while layout remains 844px
    await page.evaluate(() => {
      (window as unknown as { __setMockVisualViewport: (h: number | null, o?: number) => void }).__setMockVisualViewport(460, 0);
    });
    await expect(page.locator("html")).toHaveAttribute("data-keyboard", "open");
    await expect(input(page)).toHaveValue(draftText);
    await page.evaluate(() => new Promise<void>(r => requestAnimationFrame(() => requestAnimationFrame(() => r()))));

    const inputBoxKb = (await input(page).boundingBox())!;
    const sendBoxKb = await expectTouchTarget(sendButton(page), "send keyboard open");
    const lastArticleBoxKb = (await thread(page).getByRole("article").last().boundingBox())!;
    await expectBoxInside(inputBoxKb, { left: 0, top: 44, right: 390, bottom: 460 }, "input above visualViewport keyboard");
    await expectBoxInside(sendBoxKb, { left: 0, top: 44, right: 390, bottom: 460 }, "send above visualViewport keyboard");
    expect(lastArticleBoxKb.y + lastArticleBoxKb.height).toBeLessThanOrEqual(inputBoxKb.y + 1);
    expect(boxesOverlap(lastArticleBoxKb, sendBoxKb)).toBe(false);
    await page.screenshot({ path: shot("keyboard-390"), animations: "disabled" });

    // Close visualViewport keyboard -> draft and conversation intact
    await page.evaluate(() => {
      (window as unknown as { __setMockVisualViewport: (h: number | null, o?: number) => void }).__setMockVisualViewport(null, 0);
    });
    await expect(page.locator("html")).not.toHaveAttribute("data-keyboard", "open");
    await expect(input(page)).toHaveValue(draftText);

    // 3. Virtual keyboard simulation Mode A: dynamic viewport height shrink on 320×640 -> 320×380
    await setSafeArea(page, { top: 24, bottom: 0, left: 0, right: 0 });
    await page.setViewportSize({ width: 320, height: 380 });
    await expect(input(page)).toHaveValue(draftText);
    const inputBox320 = (await input(page).boundingBox())!;
    const sendBox320 = await expectTouchTarget(sendButton(page), "send 320×380");
    await expectBoxInside(inputBox320, { left: 0, top: 24, right: 320, bottom: 380 }, "input 320×380");
    await expectBoxInside(sendBox320, { left: 0, top: 24, right: 320, bottom: 380 }, "send 320×380");
    await expectNoHorizontalOverflow(page, 320);

    // 4. Scroll UP to read earlier message, then rotate 390×844 -> 844×390 with landscape notch safe-area
    await page.setViewportSize({ width: 390, height: 844 });
    await setSafeArea(page, { top: 0, bottom: 21, left: 44, right: 44 });
    await thread(page).evaluate(el => { el.scrollTop = 90; });
    await page.waitForTimeout(80);

    await page.setViewportSize({ width: 844, height: 390 });
    await expect(input(page)).toHaveValue(draftText);
    expect(await page.evaluate(() => history.state)).toEqual(selected);
    const scrollAfterRotate = await thread(page).evaluate(el => el.scrollTop);
    expect(scrollAfterRotate).toBeGreaterThan(0);
    expect(scrollAfterRotate).toBeLessThan(await thread(page).evaluate(el => el.scrollHeight - el.clientHeight));

    const landMenu = await expectTouchTarget(menuButton(page), "menu landscape safe-area");
    const landSend = await expectTouchTarget(sendButton(page), "send landscape safe-area");
    expect(landMenu.x).toBeGreaterThanOrEqual(43);
    expect(landSend.x + landSend.width).toBeLessThanOrEqual(844 - 44 + 1);
    expect(landSend.y + landSend.height).toBeLessThanOrEqual(390 - 21 + 1);
    await expectNoHorizontalOverflow(page, 844);
    await page.screenshot({ path: shot("safe-area-844x390"), animations: "disabled" });

    // No accidental POST and no draft leaked to storage
    expect(postsAfterDraft).toEqual([]);
    expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
  });

  test("AC3 · Bàn phím ngang khi mất SSE và vùng nhìn bị dịch trên Mobile", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await installVisualViewportHarness(page);
    await page.setViewportSize({ width: 844, height: 390 });
    await signInMobile(page);
    await setSafeArea(page, { left: 44, right: 44, bottom: 21 });
    await page.route("**/runs/*/events", async route => {
      await route.fetch().catch(requestFailed);
      await route.abort();
    }, { times: 1 });
    await input(page).fill("Trợ lý làm được gì?");
    await sendButton(page).tap();
    await expect(page.getByRole("alert")).toContainText("Mất kết nối");
    await input(page).fill("Nháp dòng một\nDòng hai");
    await resizeVisualViewport(page, 220);
    const send = await expectTouchTarget(sendButton(page), "Gửi khi mất SSE");
    expect.soft(send.y + send.height).toBeLessThanOrEqual(220 - 21 + 1);
    const last = (await thread(page).getByRole("article").last().boundingBox())!;
    const log = (await thread(page).boundingBox())!;
    expect.soft(last.y + last.height).toBeLessThanOrEqual(log.y + log.height + 1);
    expect.soft(last.y + last.height).toBeGreaterThan(log.y);
    await setSafeArea(page, {});
    await resizeVisualViewport(page, null);
    await page.setViewportSize({ width: 390, height: 844 });
    await resizeVisualViewport(page, 460, 100);
    expect.soft((await menuButton(page).boundingBox())!.y).toBeGreaterThanOrEqual(100);
    await menuButton(page).tap();
    const close = page.getByRole("button", { name: "Đóng điều hướng" });
    expect.soft((await close.boundingBox())!.y).toBeGreaterThanOrEqual(100);
    await page.keyboard.press("Tab");
    await page.keyboard.press("Escape");
    await expect(menuButton(page)).toBeFocused();
    await expect(input(page)).toHaveValue("Nháp dòng một\nDòng hai");
  });

  test("AC4 · Luồng thật 02 một lần gửi, tiến trình SSE, dừng thật, mất kết nối và chưa xác nhận 202", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);

    const messagePosts: string[] = [];
    page.on("request", request => {
      if (request.method() === "POST" && request.url().endsWith("/messages")) {
        messagePosts.push(request.url());
      }
    });

    // 1. Single real turn via 02 with SSE progress & active Stop control
    await page.route("**/runs/*/events", async route => {
      await expect(page.getByRole("status")).toContainText("Đang chờ Trợ lý");
      await expect(page.getByRole("button", { name: "Dừng" })).toBeEnabled();
      await route.continue();
    }, { times: 1 });

    await input(page).fill("Trợ lý làm được gì?");
    // Interrupted IME composition followed by blur must not leave Enter permanently blocked
    await input(page).evaluate(el => {
      el.focus();
      el.dispatchEvent(new CompositionEvent("compositionstart", { data: "ơ", bubbles: true, cancelable: true }));
      el.blur();
      el.focus();
    });
    await input(page).press("Enter");
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    expect(messagePosts).toHaveLength(1);

    const firstReply = thread(page).getByRole("article").last();
    await expect(firstReply).not.toContainText(/ANSWERED|Graph Release|Xem tiến trình/);
    await expect(thread(page)).not.toContainText(/Dữ liệu mẫu|Trích dẫn mẫu/);

    await page.reload();
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    expect(messagePosts).toHaveLength(1);

    // 2. Offline SSE -> reload history without re-POSTing
    await page.route("**/runs/*/events", async route => {
      await route.fetch().catch(requestFailed);
      await route.abort();
    }, { times: 1 });
    await input(page).fill("Tôi được nghỉ phép bao nhiêu ngày?");
    await sendButton(page).tap();
    await expect(page.getByRole("alert")).toContainText("Mất kết nối");
    await page.getByRole("button", { name: "Tải lại hội thoại" }).tap();
    await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
    await expect(thread(page)).toContainText("Nguồn hoặc mô hình chưa sẵn sàng");
    expect(messagePosts).toHaveLength(2);

    // 3. Lost 202 response -> unconfirmed notice, keeps draft, no auto-rePOST
    await page.route("**/conversations/*/messages", async route => {
      if (route.request().method() !== "POST") return route.continue();
      expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
      await route.abort();
    }, { times: 1 });
    await input(page).fill("Hôm nay thời tiết thế nào?");
    await sendButton(page).tap();
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận lượt gửi");
    await expect(input(page)).toHaveValue("Hôm nay thời tiết thế nào?");
    expect(messagePosts).toHaveLength(3);
    await page.getByRole("button", { name: "Tải lại hội thoại" }).tap();
    await expect(thread(page)).toContainText("Ngoài phạm vi hỗ trợ");
    expect(messagePosts).toHaveLength(3);
    await input(page).fill("Chào trợ lý");
    await sendButton(page).tap();
    await expect(page.getByRole("status")).toContainText("soạn câu trả lời");
    await page.getByRole("button",{name:"Dừng"}).tap();
    await expect(thread(page)).toContainText("Đã dừng");
    expect(messagePosts).toHaveLength(4);
  });

  test("AC6 · Hộp thoại trong vùng nhìn khi bàn phím đẩy trang hoặc giảm chiều cao chưa tới 100px", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await installVisualViewportHarness(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);
    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    await thread(page).getByRole("button", { name: "Báo sai" }).tap();
    const dialog = page.getByRole("dialog", { name: "Báo sai câu trả lời" });
    const note = dialog.getByLabel("Ghi chú");
    await note.fill("Ghi chú nhiều dòng\nDòng hai\nDòng ba");
    await resizeVisualViewport(page, 460, 350);
    expect.soft((await dialog.boundingBox())!.y).toBeGreaterThanOrEqual(350);
    await page.setViewportSize({ width: 844, height: 390 });
    await setSafeArea(page, { left: 44, right: 44, bottom: 21 });
    for (const height of [300, 220]) {
      await resizeVisualViewport(page, height);
      const cancel = await expectTouchTarget(dialog.getByRole("button", { name: "Hủy" }), "Hủy");
      expect.soft(cancel.y + cancel.height).toBeLessThanOrEqual(height - 21 + 1);
      const dismiss = await expectTouchTarget(dialog.getByRole("button", { name: "Đóng" }), "Đóng");
      const content = (await dialog.locator(".preview-content").boundingBox())!;
      expect.soft(boxesOverlap(dismiss, content)).toBe(false);
      await expect.soft(note).toBeInViewport({ ratio: 0.95 });
    }
    await dialog.getByRole("button", { name: "Hủy" }).tap();
    await expect(dialog).toHaveCount(0);
    await resizeVisualViewport(page, null);
    await setSafeArea(page, {});
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Hồ sơ cá nhân" }).tap();
    await resizeVisualViewport(page, 460, 350);
    const close = page.getByRole("button", { name: "Đóng hồ sơ" });
    expect((await close.boundingBox())!.y).toBeGreaterThanOrEqual(350);
    await close.tap();
    await expect(close).toHaveCount(0);
  });

  test("AC6 · Kiểm hình học, vùng chạm >= 44px và không chồng lấn ở 320×640, 390×844 và 844×390", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);
    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");

    for (const [width, height] of [[320, 640], [390, 844], [844, 390]] as const) {
      await page.setViewportSize({ width, height });
      await expectNoHorizontalOverflow(page, width);

      const menuBox = await expectTouchTarget(menuButton(page), `menu ${width}×${height}`);
      const accountBox = await expectTouchTarget(page.getByRole("button", { name: "Hồ sơ cá nhân" }), `account ${width}×${height}`);
      const sendBox = await expectTouchTarget(sendButton(page), `send ${width}×${height}`);

      await expectBoxInside(menuBox, { left: 0, top: 0, right: width, bottom: height }, `menu ${width}×${height}`);
      await expectBoxInside(accountBox, { left: 0, top: 0, right: width, bottom: height }, `account ${width}×${height}`);
      await expectBoxInside(sendBox, { left: 0, top: 0, right: width, bottom: height }, `send ${width}×${height}`);
      expect(boxesOverlap(menuBox, accountBox), `menu/account no overlap ${width}×${height}`).toBe(false);

      // Drawer open & close touch target check
      await menuButton(page).tap();
      const drawer = page.getByRole("dialog", { name: "Điều hướng" });
      const closeBox = await expectTouchTarget(drawer.getByRole("button", { name: "Đóng điều hướng" }), `drawer close ${width}×${height}`);
      await expectBoxInside(closeBox, { left: 0, top: 0, right: width, bottom: height }, `drawer close ${width}×${height}`);
      await drawer.getByRole("button", { name: "Đóng điều hướng" }).tap();

      await page.goto("/#/chat");
      await expect(input(page)).toBeVisible();
    }
  });
});
