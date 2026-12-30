import { expect, test as base, type Locator, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

// Failure snapshots can contain filled inputs, headers and conversation text.
process.env.PLAYWRIGHT_NO_COPY_PROMPT = "1";

const project = process.env.COMPOSE_PROJECT_NAME ?? "";
if (!/^ctu01-check-[a-f0-9]{32}$/.test(project) || process.env.CTU_PORT !== "9443") {
  throw new Error("Chỉ chạy trên Compose thử riêng bằng deploy/test-web.ps1.");
}
export const password = readFileSync(`../.secrets/${project.replace("ctu01-", "")}/admin_password`, "utf8").trim();
export type TestRole = "ADMIN" | "LEGAL_OFFICER" | "USER";

// The bootstrap account stays untouched. Each test gets fresh consent and credentials.
export function provision(role: TestRole = "ADMIN") {
  const email = `test-${role.toLowerCase().replace("_", "-")}-${crypto.randomUUID().slice(0, 8)}@example.org`;
  execFileSync("docker", ["compose", "-f", "../deploy/compose.yaml", "-p", project,
    "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "ctu", "-v", "ON_ERROR_STOP=1",
    "-c", `INSERT INTO app.users (email, password_hash, role)
      SELECT '${email}', password_hash, '${role}' FROM app.users WHERE email = 'admin@example.org'`]);
  return email;
}

export const test = base.extend<{ email: string }>({
  baseURL: "https://localhost:9443",
  ignoreHTTPSErrors: true,
  email: async ({}, use) => use(provision()),
});

export const signIn = (page: Page) => page.getByRole("button", { name: "Đăng nhập", exact: true });

// APIRequestContext and route.fetch include raw headers in network errors.
export function requestFailed(): never {
  throw new Error("Yêu cầu kiểm thử thất bại. Đã ẩn nội dung và header.");
}

// Locator.fill and keyboard.insertText both include their arguments in logs.
export async function fillPassword(field: Locator, secret: string) {
  await field.click();
  await field.evaluate((input, value) => {
    if (!(input instanceof HTMLInputElement) || !input.matches('input[type=password]:focus')) {
      throw new Error("Không thể nhập mật khẩu an toàn.");
    }
    // Use the native setter so React observes the change on the input event.
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
    input.dispatchEvent(new Event("input", {bubbles:true}));
  }, secret);
}

export async function enterAccount(page: Page, email: string, secret = password) {
  await page.getByLabel("Email", { exact: true }).fill(email);
  await fillPassword(page.getByLabel("Mật khẩu", { exact: true }), secret);
  await signIn(page).click();
}

export async function enterAndAccept(page: Page, email: string) {
  await enterAccount(page, email);
  await page.getByRole("button", { name: "Tôi đồng ý", exact: true }).click();
}

export async function signInAndAccept(page: Page, email: string) {
  await page.goto("/");
  await enterAndAccept(page, email);
}

// Capture events as they happen. A late page.requests() snapshot may omit earlier requests.
export function checkPreviewTraffic() {
  const checks = new WeakMap<Page, () => void>();
  test.beforeEach(({ page }) => {
    const traffic: string[] = [];
    let navigations = 0;
    page.on("request", request => {
      if (request.isNavigationRequest()) navigations++;
      const url = new URL(request.url());
      if (url.origin !== "https://localhost:9443" || url.pathname.startsWith("/api/") || request.method() !== "GET") {
        const allowed = url.origin === "https://localhost:9443" && !url.search &&
          /^\/api\/v1\/(auth\/(login|refresh)|me(\/(terms|session-key))?|conversations)$/.test(url.pathname);
        traffic.push(allowed ? request.method() + " " + url.pathname : "unexpected");
      }
    });
    // Keep the request listener across reloads. Only the existing session may write.
    page.on("pageerror", error => traffic.push("pageerror " + error.name));
    checks.set(page, () => {
      expect(traffic.filter(entry => entry === "GET /api/v1/me/session-key")).toHaveLength(
        traffic.filter(entry => entry === "GET /api/v1/me").length,
      );
      expect(traffic.filter(item => item === "POST /api/v1/auth/refresh").length).toBeLessThanOrEqual(navigations);
      expect(traffic.filter(item => !["POST /api/v1/auth/refresh", "GET /api/v1/me", "GET /api/v1/me/session-key", "GET /api/v1/conversations"].includes(item)))
        .toEqual(["POST /api/v1/auth/login", "POST /api/v1/me/terms"]);
    });
  });
  test.afterEach(({ page }) => checks.get(page)!());
}
