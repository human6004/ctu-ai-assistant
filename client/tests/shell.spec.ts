import { expect, type Page } from "@playwright/test";
import { enterAccount, enterAndAccept, provision, signIn, signInAndAccept, test, type TestRole } from "./browser";

const shot = (name: string) => `test-results/${name}`;

async function signInAs(page: Page, role: TestRole) {
  const email = provision(role);
  await signInAndAccept(page, email);
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  return email;
}

async function expectSingleShellLandmarks(page: Page, expectVisibleNav: boolean) {
  await expect(page.locator("header")).toHaveCount(1);
  await expect(page.locator("main")).toHaveCount(1);
  if (expectVisibleNav) {
    await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(1);
    await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible();
  }
}

test("Điều hướng theo 3 vai trò và chặn truy cập trực tiếp ngoài quyền", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  // 1. USER
  const userEmail = await signInAs(page, "USER");
  await expectSingleShellLandmarks(page, true);
  await expect(page.locator("header")).toContainText(userEmail);
  await expect(page.locator("header")).toContainText("Cán bộ, giảng viên");
  const nav = page.getByRole("navigation", { name: "Điều hướng chính" });
  for (const label of ["Hỏi đáp", "Lịch sử", "Tra cứu văn bản", "Tài khoản"]) {
    await expect(nav.getByRole("link", { name: label })).toBeVisible();
  }
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Hỏi đáp" })).toHaveAttribute("aria-current", "page");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: shot("user-desktop-1440.png"), animations: "disabled" });

  await nav.getByRole("link", { name: "Lịch sử" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Lịch sử" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("main").getByText("Chưa có hội thoại nào.")).toBeVisible();

  await nav.getByRole("link", { name: "Tra cứu văn bản" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tra cứu văn bản" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Tra cứu văn bản" })).toHaveAttribute("aria-current", "page");
  await page.screenshot({ path: shot("user-documents-1440.png"), animations: "disabled" });

  await nav.getByRole("link", { name: "Tài khoản" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tài khoản" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Hồ sơ cá nhân" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đổi mật khẩu", exact: true })).toBeVisible();
  await expectSingleShellLandmarks(page, true);
  await page.screenshot({ path: shot("user-account-1440.png"), animations: "disabled" });

  // Direct navigation outside USER role
  await page.goto("/#/legal");
  await expect(page.getByRole("heading", { level: 1, name: "Không có quyền truy cập" })).toBeVisible();
  await expect(page.getByText("Chưa có giao diện · Ticket 53")).toHaveCount(0);
  await expect(page.getByRole("alert")).toContainText("không có quyền truy cập");
  await page.screenshot({ path: shot("user-denied-1440.png"), animations: "disabled" });

  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { level: 1, name: "Không có quyền truy cập" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toHaveCount(0);

  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();

  // 2. LEGAL_OFFICER
  const legalEmail = await signInAs(page, "LEGAL_OFFICER");
  await expect(page.locator("header")).toContainText(legalEmail);
  await expect(page.locator("header")).toContainText("Cán bộ pháp chế");
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  await nav.getByRole("link", { name: "Pháp chế" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Pháp chế" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveAttribute("aria-current", "page");
  if (process.env.VITE_UI_PREVIEW === "1") {
    await expect(page.getByRole("heading", { name: "Tổng quan pháp chế" })).toBeVisible();
    await expect(page.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
    await expect(page.getByText("Chưa có giao diện · Ticket 53")).toHaveCount(0);
  } else {
    await expect(page.getByText("Chưa có giao diện · Ticket 53")).toBeVisible();
  }
  await page.screenshot({ path: shot("legal-desktop-1440.png"), animations: "disabled" });

  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { level: 1, name: "Không có quyền truy cập" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toHaveCount(0);

  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();

  // 3. ADMIN
  const adminEmail = await signInAs(page, "ADMIN");
  await expect(page.locator("header")).toContainText(adminEmail);
  await expect(page.locator("header")).toContainText("Quản trị viên");
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Quản trị" })).toBeVisible();
  await page.screenshot({ path: shot("admin-desktop-1440.png"), animations: "disabled" });

  await nav.getByRole("link", { name: "Quản trị" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Quản trị" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveAttribute("aria-current", "page");
  if (process.env.VITE_UI_PREVIEW === "1") {
    await expect(page.getByRole("heading", { name: "Tổng quan quản trị" })).toBeVisible();
    await expect(page.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
    await expect(page.getByText("Chưa có giao diện · Ticket 54")).toHaveCount(0);
  } else {
    await expect(page.getByText("Chưa có giao diện · Ticket 54")).toBeVisible();
  }
  await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toBeVisible();
  await expectSingleShellLandmarks(page, true);
  await page.screenshot({ path: shot("admin-panel-1440.png"), animations: "disabled" });
});

test("ADMIN chuyển sang chế độ USER và quay lại không gọi API đổi vai trò", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const production = process.env.VITE_UI_PREVIEW === "0";
  // Establish a fully loaded chat before measuring requests made by the mode switch.
  // Leaving during the initial GET intentionally causes chat to read the list on return.
  const recents = page.waitForResponse("**/api/v1/conversations");
  const adminEmail = await signInAs(page, "ADMIN");
  expect((await recents).ok()).toBe(true);
  await expect(page.locator(".recents")).toContainText("Chưa có hội thoại nào.");
  const nav = page.getByRole("navigation", { name: "Điều hướng chính" });

  await nav.getByRole("link", { name: "Quản trị" }).click();
  await expect(page.getByRole("button", { name: "Chuyển sang chế độ USER" })).toBeVisible();

  const search = "**/api/v1/admin/users/search";
  if (production) await expect(page.getByRole("list", { name: "Tài khoản" })).toBeVisible();
  const apiRequests: string[] = [];
  const track = (request: { url: () => string; method: () => string }) => {
    if (request.url().includes("/api/")) apiRequests.push(`${request.method()} ${request.url()}`);
  };
  page.on("request", track);

  await page.getByRole("button", { name: "Chuyển sang chế độ USER" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  for (const label of ["Hỏi đáp", "Lịch sử", "Tra cứu văn bản", "Tài khoản"]) {
    await expect(nav.getByRole("link", { name: label })).toBeVisible();
  }
  await expect(page.locator("header")).toContainText(adminEmail);
  await expect(page.locator("header")).toContainText("Quản trị viên");
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();
  await page.screenshot({ path: shot("admin-user-mode-1440.png"), animations: "disabled" });

  // Direct navigation to hidden areas stays blocked while in USER mode
  await page.evaluate(() => { window.location.hash = "#/admin"; });
  await expect(page.getByRole("heading", { level: 1, name: "Khu vực đang ẩn" })).toBeVisible();
  await expect(page.getByText("Chưa có giao diện · Ticket 54")).toHaveCount(0);

  await page.evaluate(() => { window.location.hash = "#/legal"; });
  await expect(page.getByRole("heading", { level: 1, name: "Khu vực đang ẩn" })).toBeVisible();
  await expect(page.getByText("Chưa có giao diện · Ticket 53")).toHaveCount(0);

  // Tablet 820 & Mobile 390 responsive check in USER mode (B3)
  await page.setViewportSize({ width: 820, height: 1180 });
  await page.evaluate(() => { window.location.hash = "#/chat"; });
  const modeBar = page.locator(".shell-mode-bar");
  await expect(modeBar).toHaveCSS("padding-left", "12px");
  await expect(modeBar).toHaveCSS("padding-right", "12px");

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeInViewport();
  await expect(modeBar).toHaveCSS("padding-left", "12px");
  await expect(modeBar).toHaveCSS("padding-right", "12px");
  await expect(modeBar).toHaveCSS("font-size", "12px");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.screenshot({ path: shot("admin-user-mode-mobile-390.png"), animations: "disabled" });

  // No API request can change the role. Returning to the real account list only reads its first page.
  expect(apiRequests).toEqual([]);
  const reload = production ? page.waitForResponse(search) : undefined;
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("button", { name: "Quay lại chế độ Quản trị" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Quản trị" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Quản trị" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toHaveCount(0);
  await expect(page.locator("header")).toContainText(adminEmail);
  await expect(page.locator("header")).toContainText("Quản trị viên");

  const response = await reload;
  page.off("request", track);
  if (production) {
    expect(response?.status()).toBe(200);
    expect(response?.request().postDataJSON()).toEqual({});
    expect(apiRequests).toEqual(["POST " + new URL("/api/v1/admin/users/search", page.url()).href]);
  } else expect(apiRequests).toEqual([]);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
});

test("Responsive 320–1440, thu gọn sidebar, ngăn kéo, bàn phím, focus và giảm chuyển động", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const email = await signInAs(page, "ADMIN");
  const fullName = `Hồ sơ cá nhân ${email} Quản trị viên`;
  const profile = page.locator(".shell-account");
  await expect(profile).toHaveAccessibleName(fullName);

  // B1: Skip link moves focus to #main-content without changing hash or causing 404
  await page.keyboard.press("Tab");
  const skipLink = page.getByRole("link", { name: "Bỏ qua tới nội dung chính" });
  await expect(skipLink).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
  expect(await page.evaluate(() => window.location.hash)).not.toBe("#main-content");
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  await expect(page.getByText("Không tìm thấy khu vực")).toHaveCount(0);

  await profile.focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("dialog", { name: "Tài khoản" }).locator(":focus")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(profile).toBeFocused();

  // Hash navigation keeps working after skip link, and skip link preserves non-chat hash
  const nav = page.getByRole("navigation", { name: "Điều hướng chính" });
  await nav.getByRole("link", { name: "Tra cứu văn bản" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tra cứu văn bản" })).toBeVisible();
  expect(await page.evaluate(() => window.location.hash)).toBe("#/documents");
  await skipLink.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
  expect(await page.evaluate(() => window.location.hash)).toBe("#/documents");
  await expect(page.getByRole("heading", { level: 1, name: "Tra cứu văn bản" })).toBeVisible();
  await expect(page.getByText("Không tìm thấy khu vực")).toHaveCount(0);

  await nav.getByRole("link", { name: "Hỏi đáp" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();

  // Desktop collapse and expand
  const collapseBtn = page.getByRole("button", { name: "Thu gọn thanh bên" });
  await expect(collapseBtn).toHaveAttribute("aria-expanded", "true");
  await collapseBtn.click();
  const expandBtn = page.getByRole("button", { name: "Mở rộng thanh bên" });
  await expect(expandBtn).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator("#app-sidebar")).toHaveCSS("width", "72px");
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name: "Quản trị" })).toBeVisible();
  await page.screenshot({ path: shot("shell-collapsed-1440.png"), animations: "disabled" });

  await expandBtn.click();
  await expect(page.getByRole("button", { name: "Thu gọn thanh bên" })).toHaveAttribute("aria-expanded", "true");

  // Desktop 1024
  await page.setViewportSize({ width: 1024, height: 768 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(1024);
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible();
  await page.screenshot({ path: shot("shell-desktop-1024.png"), animations: "disabled" });

  // Tablet 820 & 768
  for (const [width, height] of [[820, 1180], [768, 1024]] as const) {
    await page.setViewportSize({ width, height });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const menuBtn = page.getByRole("button", { name: /Mở điều hướng/ });
    await expect(menuBtn).toBeInViewport();
    await expect(page.getByRole("button", { name: "Hồ sơ cá nhân" })).toBeInViewport();
    await expect(profile).toHaveAccessibleName(fullName);
    if (width === 820) {
      await menuBtn.focus();
      await page.keyboard.press("Enter");
      await expect(page.getByRole("dialog", { name: "Điều hướng" })).toBeVisible();
      await expect(page.locator(".drawer-profile")).toHaveAccessibleName(fullName);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog", { name: "Điều hướng" })).toHaveCount(0);
      await expect(menuBtn).toBeFocused();
    }
    if (width === 768) {
      await page.screenshot({ path: shot("shell-tablet-768.png"), animations: "disabled" });
    }
  }

  // Mobile 390: keyboard Tab, Escape, X, backdrop, focus return on drawer and account modal
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.screenshot({ path: shot("shell-mobile-390.png"), animations: "disabled" });

  const shellColumn = page.locator(".shell-column");
  const menuBtn = page.getByRole("button", { name: /Mở điều hướng/ });
  const accountBtn = page.getByRole("button", { name: "Hồ sơ cá nhân" });
  await expect(accountBtn).toHaveAccessibleName("Hồ sơ cá nhân");
  const drawer = page.getByRole("dialog", { name: "Điều hướng" });
  const accountDialog = page.getByRole("dialog", { name: "Tài khoản" });

  // Drawer open -> Tab -> Escape
  await menuBtn.focus();
  await page.keyboard.press("Enter");
  await expect(drawer).toBeVisible();
  await expect(drawer.locator(".drawer-profile")).toHaveAccessibleName(fullName);
  await expect(shellColumn).toHaveAttribute("inert", "");
  await page.screenshot({ path: shot("shell-drawer-390.png"), animations: "disabled" });
  await page.keyboard.press("Tab");
  await expect(drawer.locator(":focus")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(drawer).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(menuBtn).toBeFocused();

  // Drawer open -> X close -> focus returns to menuBtn
  await menuBtn.click();
  await expect(drawer).toBeVisible();
  await drawer.getByRole("button", { name: "Đóng điều hướng" }).click();
  await expect(drawer).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(menuBtn).toBeFocused();

  // Stale focus check: immediately open header Account -> close via X -> focus MUST return to accountBtn
  await accountBtn.click();
  await expect(accountDialog).toBeVisible();
  await accountDialog.getByRole("button", { name: "Đóng hồ sơ" }).click();
  await expect(accountDialog).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(accountBtn).toBeFocused();

  // Header account dialog Escape and backdrop focus return
  await accountBtn.focus();
  await page.keyboard.press("Enter");
  await expect(accountDialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(accountDialog).toHaveCount(0);
  await expect(accountBtn).toBeFocused();

  await accountBtn.click();
  await expect(accountDialog).toBeVisible();
  await page.mouse.click(4, 4);
  await expect(accountDialog).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(accountBtn).toBeFocused();

  // Drawer open -> backdrop close -> focus returns to menuBtn
  await menuBtn.click();
  await expect(drawer).toBeVisible();
  await page.mouse.click(380, 400);
  await expect(drawer).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(menuBtn).toBeFocused();

  // Drawer -> Account modal -> close via X, Escape, and backdrop -> focus returns to menuBtn
  for (const closeVia of ["x", "escape", "backdrop"] as const) {
    await menuBtn.click();
    await expect(drawer).toBeVisible();
    await drawer.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
    await expect(drawer).toHaveCount(0);
    await expect(accountDialog).toBeVisible();
    if (closeVia === "x") await accountDialog.getByRole("button", { name: "Đóng hồ sơ" }).click();
    else if (closeVia === "escape") await page.keyboard.press("Escape");
    else await page.mouse.click(4, 4);
    await expect(accountDialog).toHaveCount(0);
    await expect(shellColumn).not.toHaveAttribute("inert", "");
    await expect(menuBtn).toBeFocused();
  }

  // Drawer -> Hội thoại mới (after prior account closes) -> inert cleared and chat input focused
  await menuBtn.click();
  await expect(drawer).toBeVisible();
  await drawer.getByRole("button", { name: "Hội thoại mới" }).click();
  await expect(drawer).toHaveCount(0);
  await expect(shellColumn).not.toHaveAttribute("inert", "");
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).toBeFocused();

  // Drawer -> nav link -> focus returns to menuBtn + StateView mobile CSS & .btn-secondary contrast (B3)
  await menuBtn.click();
  await expect(drawer).toBeVisible();
  await drawer.getByRole("link", { name: "Pháp chế" }).click();
  await expect(drawer).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1, name: "Pháp chế" })).toBeVisible();
  await expect(menuBtn).toBeFocused();
  if (process.env.VITE_UI_PREVIEW === "1") {
    await page.getByLabel("Tình huống mẫu").selectOption({ label: "Lỗi tải" });
    await expect(page.getByRole("alert")).toContainText("Không tải được tổng quan");
  }
  await expect(page.locator(".state-view")).toHaveCSS("padding-top", "20px");
  await expect(page.locator(".state-view")).toHaveCSS("padding-left", "8px");

  const secondaryBtn = page.getByRole("button", { name: "Về Hỏi đáp" });
  for (const state of ["normal", "hover"] as const) {
    if (state === "hover") await secondaryBtn.hover();
    const ratio = await secondaryBtn.evaluate(element => {
      const rgb = getComputedStyle(element).borderColor.match(/\d+/g)!.map(c => Number(c) / 255);
      const [r, g, b] = rgb.map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
      return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05);
    });
    expect(ratio, `btn-secondary border ${state}`).toBeGreaterThanOrEqual(3);
  }

  // Navigate back to chat for Mobile 320 screenshot
  await secondaryBtn.click();
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();

  // Mobile 320
  await page.setViewportSize({ width: 320, height: 640 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await expect(menuBtn).toBeInViewport();
  await expect(accountBtn).toBeInViewport();
  await page.screenshot({ path: shot("shell-mobile-320.png"), animations: "disabled" });

  // Reduced motion check
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const locator of [
    page.locator("#app-sidebar"),
    page.getByRole("link", { name: "Hỏi đáp" }),
    page.getByRole("button", { name: "Hồ sơ cá nhân" }),
  ]) {
    await expect(locator).toHaveCSS("transition-duration", "0s");
  }
});

test("Trạng thái lỗi tải chat và cách ly hoàn toàn giữa hai tài khoản", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const adminEmail = provision("ADMIN");

  // Blocking chat load error + recovery
  await page.goto("/");
  await enterAccount(page, adminEmail);
  await page.route("**/api/v1/conversations", route => route.abort(), { times: 1 });
  await page.getByRole("button", { name: "Tôi đồng ý" }).click();
  await expect(page.getByRole("alert")).toContainText("Không thể tải hội thoại");
  await page.screenshot({ path: shot("shell-chat-error-1440.png"), animations: "disabled" });
  await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
  await expect(page.getByText("Xin chào Anh/Chị!")).toBeVisible();

  // Send a question as ADMIN, enter USER mode, then log out
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Trợ lý làm được gì?");
  await input.press("Enter");
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toContainText("Đại học Cần Thơ");

  const nav = page.getByRole("navigation", { name: "Điều hướng chính" });
  await nav.getByRole("link", { name: "Quản trị" }).click();
  await page.getByRole("button", { name: "Chuyển sang chế độ USER" }).click();
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();

  // Regression: navigating Account -> History plain link -> Chat with active conversation must keep USER mode across F5
  await nav.getByRole("link", { name: "Tài khoản" }).click();
  await page.getByRole("link", { name: "Xem lịch sử hội thoại" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeVisible();
  await nav.getByRole("link", { name: "Hỏi đáp" }).click();
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toContainText("Đại học Cần Thơ");
  await page.reload();
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);

  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  expect(await page.evaluate(() => [history.state, window.location.hash])).toEqual([null, ""]);

  // Sign in as another USER account -> verify clean state
  const userEmail = provision("USER");
  await enterAndAccept(page, userEmail);
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  await expect(page.locator("header")).toContainText(userEmail);
  await expect(page.locator("header")).toContainText("Cán bộ, giảng viên");
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toHaveCount(0);
});

test("ADMIN giữ chế độ USER sau F5 khi quay về Hỏi đáp đang có hội thoại", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const adminEmail = await signInAs(page, "ADMIN");
  const nav = page.getByRole("navigation", { name: "Điều hướng chính" });

  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Trợ lý làm được gì?");
  await input.press("Enter");
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toContainText("Đại học Cần Thơ");

  await nav.getByRole("link", { name: "Quản trị" }).click();
  await page.getByRole("button", { name: "Chuyển sang chế độ USER" }).click();
  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();

  await page.goto("/#/legal/feedback/PH-101");
  await expect(page.getByRole("heading", { level: 1, name: "Khu vực đang ẩn" })).toBeVisible();
  await page.getByRole("button", { name: "Về Hỏi đáp" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hỏi đáp" })).toBeVisible();
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toContainText("Đại học Cần Thơ");

  const reloaded = page.waitForResponse(response => response.url().endsWith("/api/v1/conversations"));
  await page.reload();
  await reloaded;

  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  await expect(page.locator("header")).toContainText(adminEmail);

  await nav.getByRole("link", { name: "Tài khoản" }).click();
  await page.getByRole("link", { name: "Xem lịch sử hội thoại" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeVisible();
  await nav.getByRole("link", { name: "Hỏi đáp" }).click();
  await expect(page.getByRole("log", { name: "Tin nhắn" })).toContainText("Đại học Cần Thơ");

  const reloaded2 = page.waitForResponse(response => response.url().endsWith("/api/v1/conversations"));
  await page.reload();
  await reloaded2;

  await expect(page.getByRole("button", { name: "Quay lại chế độ Quản trị" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Pháp chế" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
});
