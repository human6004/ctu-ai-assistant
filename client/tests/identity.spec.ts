import { expect, type Page } from "@playwright/test";
import { requestFailed, fillPassword, enterAccount, password, provision, signIn, signInAndAccept, test } from "./browser";

async function openProfile(page: Page) {
  if ((page.viewportSize()?.width ?? 1280) <= 900) {
    await page.getByRole("button", { name: "Danh sách hội thoại" }).click();
  }
  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
}

test("Web di động không khôi phục phiên quản trị từ máy tính", async ({ page, email }) => {
  await signInAndAccept(page, email);
  await expect(page.locator(".shell")).toHaveAttribute("data-channel", "web");
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "userAgentData", { value: { mobile: true } });
  });
  const refresh = page.waitForResponse("**/auth/refresh");
  await page.reload();
  expect((await refresh).status()).toBe(401);
  await expect(signIn(page)).toBeVisible();
  await expect(page.locator(".shell")).toHaveCount(0);
  await enterAccount(page, email);
  await expect(page.getByRole("alert")).toContainText("chỉ đăng nhập được trên máy tính");
  await expect(page.locator(".shell")).toHaveCount(0);
});

test("Bố cục đăng nhập khi thay đổi kích thước cửa sổ máy tính", async ({ page, email }) => {
  await page.goto("/");
  await expect(signIn(page)).toBeVisible();
  await expect(page.getByText("Đăng ký")).toHaveCount(0);
  for (const [width, height] of [[1440, 900], [1024, 768], [820, 1180], [768, 1024], [390, 844], [320, 640]]) {
    await page.setViewportSize({ width, height });
    await page.evaluate(() => document.fonts.ready);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    await expect(signIn(page)).toBeInViewport();
    await page.screenshot({ path: `test-results/login-${width}.png`, fullPage: true, animations: "disabled" });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  const emailInput = page.getByLabel("Email", { exact: true });
  await page.keyboard.press("Tab");
  await expect(emailInput).toBeFocused();
  await emailInput.fill(email);
  const field = page.getByLabel("Mật khẩu", { exact: true });
  await field.fill("incorrect");
  await page.getByRole("button", { name: "Hiện mật khẩu" }).click();
  await expect(field).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Ẩn mật khẩu" }).click();
  await page.route("**/api/v1/auth/login", async (route) => {
    await expect(page.getByRole("button", { name: "Đang đăng nhập" })).toBeDisabled();
    await page.screenshot({ path: "test-results/loading.png", animations: "disabled" });
    await route.continue();
  }, { times: 1 });
  await field.press("Enter");
  await expect(page.getByRole("alert")).toContainText("Email hoặc mật khẩu không đúng");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "test-results/login-error.png", fullPage: true });
});

test("Chỉ lưu đồng ý sau xác nhận, khôi phục hồ sơ và đăng xuất", async ({ page, email }) => {
  await page.goto("/");
  await enterAccount(page, email);
  const accept = page.getByRole("button", { name: "Tôi đồng ý" });
  await expect(accept).toBeVisible();
  await page.reload();
  await expect(accept).toBeVisible();
  for (const text of ["180 ngày", "365 ngày", "xem, xuất và xóa"]) {
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible();
  }
  await page.screenshot({ path: "test-results/notice.png", fullPage: true, animations: "disabled" });
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await enterAccount(page, email);
  await accept.click();
  await expect(page.getByText("Quản trị viên", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText(email)).toBeVisible();
  await expect(accept).toHaveCount(0);
  await openProfile(page);
  await expect(page.getByRole("dialog").getByText(email)).toBeVisible();
  await page.screenshot({ path: "test-results/profile.png", fullPage: true, animations: "disabled" });
  const storage = await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie.length]);
  expect(storage).toEqual([0, 0, 0]);
  const [cookie] = await page.context().cookies();
  expect(cookie.httpOnly && cookie.secure && cookie.sameSite === "Strict").toBe(true);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  await page.reload();
  await expect(signIn(page)).toBeVisible();
});

test("Đổi mật khẩu, chấm dứt phiên và dùng mật khẩu mới", async ({ page, email }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await enterAccount(page, email);
  const change = page.getByRole("button", { name: "Đổi mật khẩu", exact: true });
  const accept = page.getByRole("button", { name: "Tôi đồng ý" });
  await accept.click();
  const other = await page.context().newPage();
  await other.goto("/");
  await expect(other.getByText(email)).toBeVisible();
  await openProfile(page);
  await change.click();
  await page.screenshot({ path: "test-results/password.png", fullPage: true, animations: "disabled" });
  const current = page.getByLabel("Mật khẩu hiện tại", { exact: true });
  await expect(current).toHaveAttribute("maxlength", "256");
  for (const label of ["Mật khẩu mới", "Xác nhận mật khẩu mới"]) {
    const field = page.getByLabel(label, { exact: true });
    await expect(field).toHaveAttribute("minlength", "15");
    await expect(field).toHaveAttribute("maxlength", "256");
  }
  const replacement = crypto.randomUUID();
  await current.fill("incorrect");
  await fillPassword(page.getByLabel("Mật khẩu mới", { exact: true }), replacement);
  await fillPassword(page.getByLabel("Xác nhận mật khẩu mới", { exact: true }), replacement);
  await page.getByRole("button", { name: "Lưu mật khẩu" }).click();
  await expect(page.getByRole("alert")).toHaveText("Mật khẩu hiện tại không đúng.");
  await fillPassword(current, password);
  await page.getByRole("button", { name: "Lưu mật khẩu" }).click();
  await expect(signIn(page)).toBeVisible();
  await expect(signIn(other)).toBeVisible();
  await expect(other.getByText(email)).toHaveCount(0);
  await page.reload();
  await enterAccount(page, email);
  await expect(page.getByRole("alert")).toContainText("Email hoặc mật khẩu không đúng");
  await enterAccount(page, email, replacement);
  await openProfile(page);
  await expect(change).toBeVisible();
});

test("Proxy trả lỗi có mã yêu cầu khi nội dung quá lớn", async ({ request, email }) => {
  const response = await request.post("/api/v1/auth/login", {
    headers: { Origin: "https://localhost:9443", "X-CTU-Client": "web" },
    data: { email, password: "x".repeat(17000) },
  }).catch(requestFailed);
  expect(response.status()).toBe(413);
  expect(response.headers()["content-type"]).toContain("application/problem+json");
  const problem = await response.json();
  expect(problem.status).toBe(413);
  expect(problem.request_id).toBeTruthy();
  expect(problem.request_id).toBe(response.headers()["x-request-id"]);
});

test("Lỗi khôi phục phiên được thông báo cho trình đọc màn hình", async ({ page }) => {
  await page.route("**/api/v1/auth/refresh", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await expect(signIn(page)).toBeEnabled();
});

async function failOnce(page: Page, path: string, failure: string) {
  await page.route(`**/api/v1/${path}`, route => failure === "offline"
    ? route.abort()
    : route.fulfill({ status: 429, headers: { "Retry-After": "2" }, json: {} }), { times: 1 });
}

for (const failure of ["offline", "429"]) {
  test(`Ẩn hồ sơ cũ khi xác minh lại phiên lỗi ${failure}`, async ({ page, context, email }) => {
    await page.goto("/");
    await enterAccount(page, email);
    await page.getByRole("button", { name: "Tôi đồng ý" }).click();
    await expect(page.getByText(email)).toBeVisible();
    const other = await context.newPage();
    await other.goto("/");
    await expect(other.getByText(email)).toBeVisible();
    await failOnce(page, "auth/refresh", failure);
    await openProfile(page);
    await page.getByRole("button", { name: "Đăng xuất" }).click();
    const expected = failure === "offline" ? "Không thể kết nối" : "2 giây";
    await expect(page.getByRole("alert")).toContainText(expected);
    await expect(page.getByText(email)).toHaveCount(0);
    await expect(other.getByText(email)).toBeVisible();
    if (failure === "429") {
      await openProfile(other);
      await other.getByRole("button", { name: "Đăng xuất" }).click();
      await expect(signIn(page)).toBeVisible();
    } else {
      await page.getByRole("button", { name: "Thử tải lại hồ sơ" }).click();
      await expect(page.getByText(email)).toBeVisible();
    }
  });
}

test("Viền ô nhập đủ tương phản và tôn trọng giảm chuyển động", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const input = page.getByLabel("Email", { exact: true });
  const border = input.locator("..");
  await expect(input).toBeVisible();
  for (const state of ["normal", "hover", "focus"]) {
    if (state === "hover") await input.hover();
    if (state === "focus") await input.focus();
    const ratio = await border.evaluate(element => {
      const rgb = getComputedStyle(element).borderColor.match(/\d+/g)!.map(c => Number(c) / 255);
      const [r, g, b] = rgb.map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
      return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05);
    });
    expect.soft(ratio, state).toBeGreaterThanOrEqual(3);
  }
  for (const control of [border, signIn(page)]) {
    await expect.soft(control).toHaveCSS("transition-duration", "0s", { timeout: 500 });
  }
});

test("Đồng bộ đăng nhập và đổi tài khoản mà không truyền dữ liệu riêng", async ({ page, context, email }) => {
  const second = await context.newPage();
  await Promise.all([page.goto("/"), second.goto("/")]);
  await expect(signIn(second)).toBeVisible();
  const events: string[] = [];
  await second.exposeFunction("recordEvent", (event: string) => events.push(event));
  await second.evaluate(() => {
    const channel = new BroadcastChannel("ctu-session");
    channel.onmessage = ({ data }) => {
      const record = (window as Window & { recordEvent?: (value: string) => void }).recordEvent;
      record?.(["signed-in", "signed-out", "password-changed"].includes(data) ? data : "unexpected");
    };
  });
  await enterAccount(page, email);
  const consent = second.getByRole("button", { name: "Tôi đồng ý" });
  await expect(consent).toBeVisible();
  await consent.click();
  await expect(second.getByText(email)).toBeVisible();
  // Simulate another tab opening the login form while its initial restore is offline.
  await page.route("**/api/v1/auth/refresh", route => route.abort(), { times: 1 });
  await page.reload();
  const replacement = provision();
  await enterAccount(page, replacement);
  await expect(consent).toBeVisible();
  await expect(second.getByText(email)).toHaveCount(0);
  await consent.click();
  await expect(second.getByText(replacement)).toBeVisible();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(second)).toBeVisible();
  expect(events).toEqual(["signed-in", "signed-in", "signed-out"]);
});

for (const role of ["USER", "LEGAL_OFFICER", "ADMIN"] as const) {
  test(`Mất phản hồi refresh khi F5 từ chối cookie cũ và cho đăng nhập lại · ${role}`, async ({ page, context, request }) => {
    const email = provision(role);
    const initialList = page.waitForResponse("**/api/v1/conversations");
    await signInAndAccept(page, email);
    await expect(page.locator("header")).toContainText(email);
    expect((await initialList).status()).toBe(200);
    const path = "**/api/v1/auth/refresh";
    const [original] = await context.cookies();
    const protectedReads: string[] = [];
    page.on("request", req => {
      const path = new URL(req.url()).pathname;
      if (path === "/api/v1/me" || path.startsWith("/api/v1/conversations")) protectedReads.push(path);
    });
    const held = page.waitForRequest(path);
    await page.route(path, () => {}, { times: 1 });
    await page.reload();
    const first = await held;
    // Separate cookie jar: the server rotates, but the old document never gets Set-Cookie.
    const rotated = await request.fetch(first, { headers: await first.allHeaders() }).catch(requestFailed);
    expect(rotated.status()).toBe(200);
    expect(Boolean(rotated.headers()["set-cookie"])).toBe(true);
    expect((await context.cookies())[0].value === original.value).toBe(true);
    const locked = await page.evaluate(async () =>
      (await navigator.locks.query()).held?.some(lock => lock.name === "ctu-session"));
    expect(locked).toBe(true);
    const next = page.waitForResponse(path);
    await page.reload();
    expect((await next).status()).toBe(401);
    await expect(signIn(page)).toBeVisible();
    await expect(page.getByText(email)).toHaveCount(0);
    expect(protectedReads).toEqual([]);
    await enterAccount(page, email);
    await expect(page.locator("header")).toContainText(email);
    await page.reload();
    await expect(page.locator("header")).toContainText(email);
  });
}

test("Hai tab cùng tải vẫn khôi phục đúng hồ sơ", async ({ page, context, email }) => {
  await page.goto("/");
  await enterAccount(page, email);
  await page.getByRole("button", { name: "Tôi đồng ý" }).click();
  await expect(page.getByText(email)).toBeVisible();
  const second = await context.newPage();
  // Let overlapping requests reach the proxy together. A serialized request proceeds alone.
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let first = true;
  await context.route("**/api/v1/auth/refresh", async route => {
    if (first) {
      first = false;
      await Promise.race([gate, new Promise(resolve => setTimeout(resolve, 500))]);
    } else release();
    await route.continue();
  });
  await Promise.all([page.reload(), second.goto("/")]);
  for (const tab of [page, second]) await expect(tab.getByText(email)).toBeVisible();
  await openProfile(page);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  await expect(signIn(second)).toBeVisible();
  await expect(second.getByText(email)).toHaveCount(0);
  await second.reload();
  await expect(signIn(second)).toBeVisible();
});

test("Đã đăng nhập nhưng mất kết nối khi tải hồ sơ thì được thử lại", async ({ page, email }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.route("**/api/v1/me", route => route.abort(), { times: 1 });
  await enterAccount(page, email);
  await expect(page.getByRole("alert")).toContainText("Không thể tải hồ sơ");
  await expect(signIn(page)).toHaveCount(0);
  await page.screenshot({ path: "test-results/profile-retry.png", fullPage: true, animations: "disabled" });
  await page.getByRole("button", { name: "Thử tải lại hồ sơ" }).click();
  await expect(page.getByRole("button", { name: "Tôi đồng ý" })).toBeVisible();
});

for (const failure of ["offline", "429"]) {
  test(`Không xác nhận thay tài khoản khác khi tải hồ sơ lỗi ${failure}`, async ({ page, context, email }) => {
    await page.goto("/");
    await enterAccount(page, email);
    const agree = page.getByRole("button", { name: "Tôi đồng ý" });
    await expect(agree).toBeVisible();
    // A change of cookie missed by this tab, for example after suspension.
    const other = await context.request.post("/api/v1/auth/login", {
      headers: { Origin: "https://localhost:9443", "X-CTU-Client": "web" },
      data: { email: provision(), password },
    }).catch(requestFailed);
    expect(other.status()).toBe(200);
    await failOnce(page, "me", failure);
    await agree.click();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(agree).toHaveCount(0);
    await page.getByRole("button", { name: "Thử tải lại hồ sơ" }).click();
    await expect(page.getByRole("alert")).toContainText("Tài khoản đã thay đổi");
    await expect(agree).toHaveCount(0);
    await page.reload();
    await expect(agree).toBeVisible();
  });
}
