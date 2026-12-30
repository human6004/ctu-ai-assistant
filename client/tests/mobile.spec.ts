import { expect, type Locator, type Page } from "@playwright/test";
import { requestFailed, enterAndAccept, provision, signIn, signInAndAccept, test, type TestRole } from "./browser";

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

async function signInMobile(page: Page, role: TestRole = "USER") {
  const email = provision(role);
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

test.describe("Web thu hẹp giữ nguyên quyền và điều hướng Web", () => {
  test("Web thu hẹp 390×844 và 320×640 vẫn giữ điều hướng Pháp chế, Quản trị và chế độ USER", async ({ page }) => {
    for (const [role, expectedLinks] of [
      ["LEGAL_OFFICER", ["Hỏi đáp", "Lịch sử", "Tra cứu văn bản", "Tài khoản", "Pháp chế"]],
      ["ADMIN", ["Hỏi đáp", "Lịch sử", "Tra cứu văn bản", "Tài khoản", "Pháp chế", "Quản trị"]],
    ] as const) {
      await page.setViewportSize({ width: 390, height: 844 });
      const email = provision(role);
      await signInAndAccept(page, email);
      await expect(page.locator(".shell")).toHaveAttribute("data-channel", "web");

      await menuButton(page).click();
      const drawer = page.getByRole("dialog", { name: "Điều hướng" });
      await expect(drawer).toBeVisible();
      for (const label of expectedLinks) {
        await expect(drawer.getByRole("link", { name: label, exact: true })).toBeVisible();
      }
      if (role === "LEGAL_OFFICER") {
        await expect(drawer.getByRole("link", { name: "Quản trị", exact: true })).toHaveCount(0);
      }

      if (role === "ADMIN") {
        await drawer.getByRole("link", { name: "Quản trị", exact: true }).click();
        await expect(page.getByRole("heading", { level: 1, name: "Quản trị" })).toBeVisible();
        await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toBeVisible();
        await page.screenshot({ path: shot("web-narrow-admin-390"), animations: "disabled" });

        await page.getByRole("button", { name: "Chuyển sang chế độ USER" }).click();
        await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();
        await page.getByRole("button", { name: "Quay lại chế độ Quản trị" }).click();
        await expect(page.getByRole("heading", { level: 1, name: "Quản trị" })).toBeVisible();

        await page.setViewportSize({ width: 320, height: 640 });
        await expectNoHorizontalOverflow(page, 320);
        await expect(page.locator(".shell")).toHaveAttribute("data-channel", "web");
      } else {
        await drawer.getByRole("link", { name: "Pháp chế", exact: true }).click();
        await expect(page.getByRole("heading", { level: 1, name: "Pháp chế" })).toBeVisible();
      }

      await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
      await page.getByRole("button", { name: "Đăng xuất" }).click();
      await expect(signIn(page)).toBeVisible();
    }
  });
});

test.describe("Mobile · Giao diện cảm ứng và năm nhóm UI", () => {
  test.use({ hasTouch: true, isMobile: true });

  test("AC1 · Kênh Mobile cho cả 3 vai trò chỉ mở 4 mục cá nhân và chặn truy cập trực tiếp pháp chế/quản trị", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });

    const restrictedChunks: string[] = [];
    page.on("request", request => {
      const url = request.url();
      if (/\/assets\/(Legal|Admin|ReleaseOperations)/i.test(url)) {
        restrictedChunks.push(url);
      }
    });

    for (const role of ["USER", "LEGAL_OFFICER", "ADMIN"] as const) {
      const email = await signInMobile(page, role);
      await expect(page.locator(".shell-account")).toHaveAccessibleName("Hồ sơ cá nhân");

      await menuButton(page).tap();
      const drawer = page.getByRole("dialog", { name: "Điều hướng" });
      await expect(drawer).toBeVisible();
      const roleLabel = await drawer.locator(".drawer-profile small").innerText();
      await expect(drawer.locator(".drawer-profile")).toHaveAccessibleName(`Hồ sơ cá nhân ${email} ${roleLabel}`);
      for (const label of ["Hỏi đáp", "Lịch sử", "Tra cứu văn bản", "Tài khoản"]) {
        await expect(drawer.getByRole("link", { name: label, exact: true })).toBeVisible();
      }
      await expect(drawer.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
      await expect(drawer.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toHaveCount(0);

      if (role === "USER") {
        await page.evaluate(() => document.fonts.ready);
        await page.screenshot({ path: shot("drawer-390"), animations: "disabled" });
      }

      // Open all 4 personal areas via touch
      await drawer.getByRole("link", { name: "Lịch sử", exact: true }).tap();
      await expect(page.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeVisible();

      await menuButton(page).tap();
      await drawer.getByRole("link", { name: "Tra cứu văn bản", exact: true }).tap();
      await expect(page.getByRole("heading", { level: 1, name: "Tra cứu văn bản" })).toBeVisible();

      await menuButton(page).tap();
      await drawer.getByRole("link", { name: "Tài khoản", exact: true }).tap();
      await expect(page.getByRole("heading", { level: 1, name: "Tài khoản" })).toBeVisible();
      await expect(page.getByRole("heading", { level: 2, name: "Hồ sơ cá nhân" })).toBeVisible();

      // Direct restricted routes must be denied and never load Legal/Admin content
      for (const path of ["#/legal", "#/legal/releases", "#/admin", "#/admin/models", "#/admin/audit"]) {
        await page.goto(`/${path}`);
        const expectedTitle =
          role === "USER" || (role === "LEGAL_OFFICER" && path.startsWith("#/admin"))
            ? "Không có quyền truy cập"
            : "Không khả dụng trên Mobile";
        await expect(page.getByRole("heading", { level: 1, name: expectedTitle })).toBeVisible();
        await expect(page.getByRole("alert")).toBeVisible();
        await expect(page.getByText(/Tổng quan pháp chế|Tổng quan quản trị|Cấu hình mô hình|Nhật ký kiểm toán/)).toHaveCount(0);
        await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toHaveCount(0);
      }

      if (role === "ADMIN") {
        await page.screenshot({ path: shot("denied-admin-390"), animations: "disabled" });
        // Landscape Mobile (844×390) still stays Mobile channel and hides desktop sidebar
        await page.setViewportSize({ width: 844, height: 390 });
        await expect(page.locator(".shell")).toHaveAttribute("data-channel", "mobile");
        await expect(page.locator("#app-sidebar")).toBeHidden();
        await expect(menuButton(page)).toBeVisible();
        await page.setViewportSize({ width: 390, height: 844 });
      }

      await page.getByRole("button", { name: "Về Hỏi đáp" }).tap();
      await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();

      await page.getByRole("button", { name: "Hồ sơ cá nhân" }).tap();
      await page.getByRole("button", { name: "Đăng xuất" }).tap();
      await expect(signIn(page)).toBeVisible();
    }

    expect(restrictedChunks).toEqual([]);
  });

  test("AC1 · Kênh mô phỏng preview ?channel=mobile cô lập và giữ nguyên qua đăng nhập, F5", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const adminEmail = provision("ADMIN");
    await page.goto("/?channel=mobile");
    await enterAndAccept(page, adminEmail);
    await expect(page.locator(".shell")).toHaveAttribute("data-channel", "mobile");
    await page.reload();
    await expect(page.locator(".shell")).toHaveAttribute("data-channel", "mobile");
    await menuButton(page).tap();
    const drawer = page.getByRole("dialog", { name: "Điều hướng" });
    await expect(drawer.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
    await expect(drawer.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  });

  test("AC2 · Drawer cảm ứng, chọn và tạo hội thoại, Back/Forward/F5 và không cuộn ngang với tiêu đề dài", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page, "USER");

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
    await signInMobile(page, "USER");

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
    await signInMobile(page, "USER");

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
    await signInMobile(page, "USER");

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
    await firstReply.getByLabel("Xem tiến trình").tap();
    await expect(firstReply).toContainText(/tìm hiểu câu hỏi.*soạn câu trả lời.*kiểm tra câu trả lời/i);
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

  test("AC5 · Tra cứu văn bản, trích dẫn, vị trí đọc, đổi ngày độc lập và đủ trạng thái đang tải/trống/lỗi/thiếu nguồn", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page, "USER");

    const apiWrites: string[] = [];
    page.on("request", request => {
      if (request.url().includes("/api/") && request.method() !== "GET" && !request.url().endsWith("/auth/refresh")) {
        apiWrites.push(`${request.method()} ${request.url()}`);
      }
    });

    // 1. Chat reading position preserved when visiting Documents and returning to Chat
    for (let i = 1; i <= 4; i++) {
      await askByTap(page, `Quy định công tác phí lượt ${i}`, "chưa thể kiểm tra căn cứ");
    }
    const writeCountBeforePreview = apiWrites.length;
    await thread(page).evaluate(el => { el.scrollTop = 110; });
    await page.waitForTimeout(80);
    const savedChatScroll = await thread(page).evaluate(el => el.scrollTop);
    expect(savedChatScroll).toBeGreaterThan(50);

    // 2. Navigate to Documents: test loading -> error -> empty -> real sample data
    let releaseLoading!: () => void;
    const loadingGate = new Promise<void>(resolve => { releaseLoading = resolve; });
    let docAttempt = 0;
    await page.route("**/documents.sample*.json*", async route => {
      docAttempt += 1;
      if (docAttempt === 1) {
        await loadingGate;
        await route.fulfill({ status: 503, body: "unavailable" });
      } else if (docAttempt === 2) {
        await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
      } else {
        await route.continue();
      }
    });

    await menuButton(page).tap();
    await page.getByRole("dialog", { name: "Điều hướng" }).getByRole("link", { name: "Tra cứu văn bản" }).tap();
    await expect(page.getByText("Đang tải văn bản…")).toBeVisible();
    releaseLoading();
    await expect(page.getByRole("alert")).toContainText("Không thể tải văn bản");
    await page.getByRole("button", { name: "Thử lại" }).tap();
    await expect(page.getByText("Chưa có văn bản đã phát hành")).toBeVisible();
    await page.getByRole("button", { name: "Tải lại" }).tap();
    await expect(page.getByRole("heading", { level: 2, name: "Văn bản đã phát hành" })).toBeVisible();

    // 3. Apply all 5 filters -> open detail -> change date -> return keeps all 5 filters
    await page.getByLabel("Từ khóa").fill("hội thảo");
    await page.getByLabel("Số hiệu văn bản").fill("01/");
    await page.getByLabel("Lĩnh vực").selectOption("Cơ sở vật chất");
    await page.getByLabel("Tình trạng hiệu lực").selectOption("effective");
    await page.getByLabel("Ngày xét hiệu lực").fill("2025-06-30");
    await expect(page.getByRole("status")).toContainText("1 văn bản");
    await page.screenshot({ path: shot("documents-390"), animations: "disabled" });

    await page.getByRole("button", { name: /Quy định sử dụng phòng hội thảo/ }).tap();
    await expect(page.getByText("Phiên bản 1")).toBeVisible();
    await expect(page.locator("blockquote")).toContainText("05 ngày làm việc");
    await page.screenshot({ path: shot("detail-390"), animations: "disabled" });

    // Change lookup date inside detail -> version 2
    await page.getByLabel("Ngày xét hiệu lực").fill("2025-07-01");
    await expect(page.getByText("Phiên bản 2")).toBeVisible();
    await expect(page.locator("blockquote")).toContainText("03 ngày làm việc");

    // Return keeps all 5 filters including original search date 2025-06-30
    await page.getByRole("button", { name: "Quay lại kết quả" }).tap();
    await expect(page.getByLabel("Từ khóa")).toHaveValue("hội thảo");
    await expect(page.getByLabel("Số hiệu văn bản")).toHaveValue("01/");
    await expect(page.getByLabel("Lĩnh vực")).toHaveValue("Cơ sở vật chất");
    await expect(page.getByLabel("Tình trạng hiệu lực")).toHaveValue("effective");
    await expect(page.getByLabel("Ngày xét hiệu lực")).toHaveValue("2025-06-30");

    // Missing source file state (03/HD-MẪU)
    await page.getByRole("button", { name: "Bỏ lọc" }).tap();
    await page.getByLabel("Ngày xét hiệu lực").fill("2024-06-01");
    await page.getByRole("button", { name: /Hướng dẫn đăng ký đề tài/ }).tap();
    await expect(page.getByText("Chưa có tệp gốc để đối chiếu nguyên văn.")).toBeVisible();
    await expect(page.locator(".file-link")).toHaveCount(0);

    // 4. Citation tap in landscape 844×390 -> opens exact version -> return restores reading scroll position & independent date
    await page.setViewportSize({ width: 844, height: 390 });
    await page.getByRole("button", { name: "Quay lại kết quả" }).tap();
    await page.getByRole("link", { name: "Xem trích dẫn mẫu" }).tap();
    await expect(page.getByRole("heading", { level: 2, name: "Hội thoại minh họa" })).toBeVisible();
    await expect(page.getByText("Căn cứ tại ngày 15/03/2025")).toBeVisible();

    const shellPage = page.locator(".shell-page");
    await page.locator(".citation-link").scrollIntoViewIfNeeded();
    await page.waitForTimeout(80);
    const citationScroll = await shellPage.evaluate(el => el.scrollTop);
    expect(citationScroll).toBeGreaterThan(80);
    await page.screenshot({ path: shot("citation-844x390"), animations: "disabled" });

    await page.locator(".citation-link").tap();
    await expect(page.getByText("Phiên bản 1")).toBeVisible();
    await expect(page.locator("blockquote")).toContainText("05 ngày làm việc");
    expect(await shellPage.evaluate(el => el.scrollTop)).toBe(0);

    // Change date inside detail opened from citation -> return still shows original 15/03/2025 & restores reading position
    await page.getByLabel("Ngày xét hiệu lực").fill("2025-07-01");
    await expect(page.getByText("Phiên bản 2")).toBeVisible();
    await page.getByRole("button", { name: "Quay lại trích dẫn" }).tap();
    await expect(page.getByText("Căn cứ tại ngày 15/03/2025")).toBeVisible();
    await expect(page.locator(".citation-link")).toContainText("05 ngày làm việc");
    const restoredCitationScroll = await shellPage.evaluate(el => el.scrollTop);
    expect(Math.abs(restoredCitationScroll - citationScroll)).toBeLessThanOrEqual(4);

    // 5. Return to Chat restores exact conversation and reading scroll position
    await page.setViewportSize({ width: 390, height: 844 });
    await menuButton(page).tap();
    await page.getByRole("dialog", { name: "Điều hướng" }).getByRole("link", { name: "Hỏi đáp" }).tap();
    await expect(thread(page)).toContainText("Quy định công tác phí lượt 1");
    const restoredChatScroll = await thread(page).evaluate(el => el.scrollTop);
    expect(Math.abs(restoredChatScroll - savedChatScroll)).toBeLessThanOrEqual(4);

    // Zero extra API write requests during all preview browsing
    expect(apiWrites.length).toBe(writeCountBeforePreview);
  });

  test("Nhóm 3–5 · Tình huống trả lời mẫu, Lịch sử, Feedback khi mở bàn phím, Hồ sơ, Memory, Địa chỉ Backend và đổi tài khoản", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await installVisualViewportHarness(page);
    await page.setViewportSize({ width: 390, height: 844 });
    const firstUser = await signInMobile(page, "USER");

    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    await askByTap(page, "Tôi đi công tác 3 ngày", "chưa thể kiểm tra căn cứ");

    const previewWrites: string[] = [];
    page.on("request", request => {
      const url = request.url();
      if (
        url.includes("assistant.ctu.example") ||
        url.includes("api.ctu.example") ||
        url.includes("evil.example") ||
        (url.includes("/api/") && request.method() !== "GET" && !url.endsWith("/auth/refresh") && !url.endsWith("/auth/logout"))
      ) {
        previewWrites.push(`${request.method()} ${url}`);
      }
    });

    // 1. Feedback J5 with virtual keyboard open: scrollable content, Cancel reachable, no note leakage between turns
    const reports = thread(page).getByRole("button", { name: "Báo sai" });
    await expect(reports).toHaveCount(2);
    await reports.first().tap();
    const dialog = page.getByRole("dialog", { name: /Phản hồi/ });
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText("Trợ lý làm được gì?");
    await expect(dialog).not.toContainText("công tác 3 ngày");
    await dialog.getByLabel("Ghi chú").fill("Ghi chú riêng của lượt 1");

    // Simulate overlay keyboard open (height 380px on 390×844)
    await page.evaluate(() => {
      (window as unknown as { __setMockVisualViewport: (h: number | null, o?: number) => void }).__setMockVisualViewport(380, 0);
    });
    const contentScrollable = await dialog.locator(".preview-content").evaluate(el => el.scrollHeight > el.clientHeight);
    expect(contentScrollable).toBe(true);
    await expect.soft(dialog.getByLabel("Ghi chú")).toBeInViewport({ ratio: 0.95 });
    const cancelBtn = dialog.getByRole("button", { name: "Hủy" });
    const cancelBox = await expectTouchTarget(cancelBtn, "feedback cancel above keyboard");
    await expectBoxInside(cancelBox, { left: 0, top: 0, right: 390, bottom: 380 }, "feedback cancel above keyboard");
    await expect(dialog.getByRole("button", { name: "Gửi phản hồi" })).toBeDisabled();
    await page.screenshot({ path: shot("feedback-keyboard-390"), animations: "disabled" });

    await cancelBtn.tap();
    await expect(dialog).toHaveCount(0);
    await expect(reports.first()).toBeFocused();

    await page.evaluate(() => {
      (window as unknown as { __setMockVisualViewport: (h: number | null, o?: number) => void }).__setMockVisualViewport(null, 0);
    });

    // Open Feedback on turn 2 -> previous note cleared, exact Q&A pair
    await reports.last().tap();
    await expect(dialog).toContainText("Tôi đi công tác 3 ngày");
    await expect(dialog).not.toContainText("Trợ lý làm được gì?");
    await expect(dialog.getByLabel("Ghi chú")).toHaveValue("");
    await dialog.getByLabel("Loại phản hồi").selectOption("Thiếu căn cứ");
    for (const [key, result] of [["found", "Đã tìm đủ"], ["missing", "Chưa đủ"], ["error", "Không đọc được"]]) {
      await dialog.getByLabel("Tìm lại căn cứ").selectOption(key);
      await expect(dialog.getByRole("status")).toContainText(result);
    }
    await dialog.getByRole("button", { name: "Hủy" }).tap();

    // 2. History page + all 12 ScenarioPreview states (CLARIFY, PARTIAL, conflict, procedure, etc.)
    await menuButton(page).tap();
    await page.getByRole("dialog", { name: "Điều hướng" }).getByRole("link", { name: "Lịch sử" }).tap();
    await expect(page.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeVisible();
    const search = page.getByRole("searchbox", { name: "Tìm theo tiêu đề" });
    await search.tap();
    await search.fill("Không khớp");
    await page.getByRole("button", { name: "Bỏ lọc" }).tap();
    await expect(page.getByRole("button", { name: /Trợ lý làm được gì/ })).toBeVisible();
    for (const name of ["Đổi tên", "Xuất", "Xóa"]) {
      const opener = page.getByRole("button", { name, exact: true });
      await opener.tap();
      const sample = page.getByRole("dialog", { name: name + " hội thoại" });
      if (name === "Đổi tên") await sample.getByLabel("Tên mới").fill("Tên nhập thử");
      if (name === "Xuất") await sample.getByLabel("Phạm vi").selectOption("Toàn bộ lịch sử");
      await expect(sample.getByRole("button", { name, exact: true })).toBeDisabled();
      await sample.getByRole("button", { name: "Hủy" }).tap();
      await expect(opener).toBeFocused();
    }
    await page.getByText("Thử tình huống hỏi đáp").tap();
    const scenarioSelect = page.getByRole("combobox", { name: "Tình huống", exact: true });
    const scenario = page.getByRole("region", { name: "Tình huống mẫu" });
    for (const key of ["waiting", "overload", "offline", "stopped", "clarify", "expired", "answered",
      "partial", "conflict", "procedure", "abstain", "unavailable"]) {
      await scenarioSelect.selectOption(key);
      await expect(scenario.getByRole("status")).toHaveText(await scenarioSelect.locator("option:checked").innerText());
      if (key === "answered") {
        for (const [mode, text] of [["assigned", "Đơn vị được giao"], ["suggested", "Đầu mối gợi ý"], ["unknown", "Chưa xác định đơn vị"]]) {
          await scenario.getByLabel("Thông tin liên hệ").selectOption(mode);
          await expect(scenario).toContainText(text);
        }
      }
      if (key === "clarify") {
        await page.getByRole("button", { name: "Đơn vị khác" }).tap();
        await page.getByRole("button", { name: "Xem trước bổ sung" }).tap();
        await expect(page.getByText("Nội dung bổ sung · Đơn vị khác")).toBeVisible();
      }
      if (key === "partial") {
        await expect(page.getByText(/Vế 1.*Vế 2/)).toBeVisible();
      }
      if (key === "procedure") {
        await expect(page.getByText(/Hồ sơ chưa đầy đủ/)).toBeVisible();
      }
    }

    // 3. Account + SettingsPreview + Memory + Nhóm 5 Backend URL proposal
    await menuButton(page).tap();
    await page.getByRole("dialog", { name: "Điều hướng" }).getByRole("link", { name: "Tài khoản" }).tap();
    await expect(page.getByRole("main").getByText(firstUser)).toBeVisible();
    await page.getByLabel("Đơn vị công tác").tap();
    await page.getByLabel("Đơn vị công tác").fill("Đơn vị thử");
    await page.getByLabel("Chức danh").fill("Giảng viên");
    await page.getByLabel("Cách xưng hô").selectOption("Thầy/Cô");
    await expect(page.getByRole("button", { name: "Lưu thay đổi" })).toBeDisabled();
    await page.getByRole("checkbox").first().tap();
    await expect(page.getByRole("button", { name: "Xóa 1 mục" })).toBeDisabled();
    await page.getByRole("button", { name: "Chọn tất cả" }).tap();
    await expect(page.getByRole("button", { name: "Xóa 2 mục" })).toBeDisabled();

    const backendCard = page.locator(".backend-url-settings");
    await expect(backendCard).toBeVisible();
    await expect(backendCard).toContainText("Dữ liệu mẫu · Đề xuất vị trí");
    const urlInput = backendCard.getByLabel("Địa chỉ máy chủ mẫu");
    await expect(urlInput).toHaveValue("https://assistant.ctu.example");
    await expect(backendCard.getByRole("button", { name: "Áp dụng địa chỉ" })).toBeDisabled();

    // Invalid URL validation (non-https and embedded credentials)
    await urlInput.fill("http://evil.example");
    await expect(backendCard.getByRole("alert")).toContainText("https://");
    await urlInput.fill("https://user:pass@evil.example");
    await expect(backendCard.getByRole("alert")).toContainText("không hợp lệ");
    await urlInput.fill("https:evil.example");
    await expect.soft(backendCard.getByRole("alert")).toContainText("https://");

    // Valid sample URL + error sample status + cancel edit resets cleanly
    await urlInput.fill("https://api.ctu.example");
    await backendCard.getByLabel("Trạng thái kết nối mẫu").selectOption("error");
    await expect(backendCard.getByRole("status")).toContainText("Không kết nối được tới máy chủ mẫu");
    await backendCard.scrollIntoViewIfNeeded();
    await page.screenshot({ path: shot("account-390"), animations: "disabled" });

    await backendCard.getByRole("button", { name: "Hủy chỉnh sửa" }).tap();
    await expect(urlInput).toHaveValue("https://assistant.ctu.example");
    await expect(backendCard.getByLabel("Trạng thái kết nối mẫu")).toHaveValue("disconnected");
    await expect(urlInput).toBeFocused();
    await expectNoHorizontalOverflow(page, 390);

    expect(previewWrites).toEqual([]);

    // 4. Sign out and switch to a second account on Mobile -> clean isolation
    await page.getByRole("button", { name: "Đăng xuất" }).tap();
    await expect(signIn(page)).toBeVisible();
    const secondUser = provision("USER");
    await enterAndAccept(page, secondUser);
    await expect(page.locator(".shell")).toHaveAttribute("data-channel", "mobile");
    await expect(page.getByText("Xin chào Anh/Chị!")).toBeVisible();
    await expect(thread(page)).toHaveCount(0);
    await menuButton(page).tap();
    await expect(page.getByRole("dialog", { name: "Điều hướng" })).toContainText("Chưa có hội thoại nào.");
    await expect(page.getByRole("dialog", { name: "Điều hướng" })).not.toContainText("công tác 3 ngày");
  });

  test("AC6 · Hộp thoại trong vùng nhìn khi bàn phím đẩy trang hoặc giảm chiều cao chưa tới 100px", async ({ page }) => {
    await enableNativeMobileChannel(page);
    await installVisualViewportHarness(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await signInMobile(page);
    await askByTap(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    await thread(page).getByRole("button", { name: "Báo sai" }).tap();
    const dialog = page.getByRole("dialog", { name: /Phản hồi/ });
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
    await signInMobile(page, "USER");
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

      // Document detail back button touch target check
      await page.goto("/#/documents/phong-hop");
      await expect(page.getByRole("heading", { level: 2, name: /Quy định sử dụng phòng hội thảo/ })).toBeVisible();
      await expectNoHorizontalOverflow(page, width);
      const backBtn = page.getByRole("button", { name: "Quay lại kết quả" });
      const backBox = await expectTouchTarget(backBtn, `detail back ${width}×${height}`);
      await expectBoxInside(backBox, { left: 0, top: 0, right: width, bottom: height }, `detail back ${width}×${height}`);

      await page.goto("/#/chat");
      await expect(input(page)).toBeVisible();
    }
  });
});
