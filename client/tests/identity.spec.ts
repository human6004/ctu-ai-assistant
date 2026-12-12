import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

const project = process.env.COMPOSE_PROJECT_NAME;
if (!project?.match(/^ctu01-check-[a-f0-9]+$/) || process.env.CTU_PORT !== "9443") {
  throw new Error("Chỉ chạy trên Compose thử riêng bằng deploy/test-web.ps1.");
}
const email = "admin@example.org";
const password = readFileSync(`../.secrets/${project.replace("ctu01-", "")}/admin_password`, "utf8").trim();
test.use({ baseURL: "https://localhost:9443", ignoreHTTPSErrors: true });

const signIn = (page: Page) => page.getByRole("button", { name: "Đăng nhập", exact: true });

async function enterAccount(page: Page, secret = password) {
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(secret);
  await signIn(page).click();
}

test("Đăng nhập trên máy tính, tablet và điện thoại", async ({ page }) => {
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

test("Chỉ lưu đồng ý sau xác nhận, khôi phục hồ sơ và đăng xuất", async ({ page }) => {
  await page.goto("/");
  await enterAccount(page);
  const accept = page.getByRole("button", { name: "Tôi đồng ý" });
  await expect(accept).toBeVisible();
  await page.reload();
  await expect(accept).toBeVisible();
  for (const text of ["180 ngày", "365 ngày", "xem, xuất và xóa"]) {
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible();
  }
  await page.screenshot({ path: "test-results/notice.png", fullPage: true, animations: "disabled" });
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await enterAccount(page);
  await accept.click();
  await expect(page.getByText("Quản trị viên", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText(email)).toBeVisible();
  await expect(accept).toHaveCount(0);
  await page.screenshot({ path: "test-results/profile.png", fullPage: true, animations: "disabled" });
  const storage = await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie]);
  expect(storage).toEqual([0, 0, ""]);
  const [cookie] = await page.context().cookies();
  expect(cookie.httpOnly && cookie.secure && cookie.sameSite === "Strict").toBe(true);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  await page.reload();
  await expect(signIn(page)).toBeVisible();
});

test("Đổi mật khẩu, chấm dứt phiên và dùng mật khẩu mới", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await enterAccount(page);
  const change = page.getByRole("button", { name: "Đổi mật khẩu", exact: true });
  const accept = page.getByRole("button", { name: "Tôi đồng ý" });
  await expect(change.or(accept)).toBeVisible();
  if (await accept.isVisible()) await accept.click();
  await change.click();
  await page.screenshot({ path: "test-results/password.png", fullPage: true, animations: "disabled" });
  const current = page.getByLabel("Mật khẩu hiện tại", { exact: true });
  const replacement = crypto.randomUUID();
  await current.fill("incorrect");
  await page.getByLabel("Mật khẩu mới", { exact: true }).fill(replacement);
  await page.getByLabel("Xác nhận mật khẩu mới", { exact: true }).fill(replacement);
  await page.getByRole("button", { name: "Lưu mật khẩu" }).click();
  await expect(page.getByRole("alert")).toHaveText("Mật khẩu hiện tại không đúng.");
  await current.fill(password);
  await page.getByRole("button", { name: "Lưu mật khẩu" }).click();
  await expect(signIn(page)).toBeVisible();
  await page.reload();
  await enterAccount(page);
  await expect(page.getByRole("alert")).toContainText("Email hoặc mật khẩu không đúng");
  await enterAccount(page, replacement);
  await expect(change).toBeVisible();
});

test("Proxy trả lỗi có mã yêu cầu khi nội dung quá lớn", async ({ request }) => {
  const response = await request.post("/api/v1/auth/login", {
    headers: { Origin: "https://localhost:9443", "X-CTU-Client": "web" },
    data: { email, password: "x".repeat(17000) },
  });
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
