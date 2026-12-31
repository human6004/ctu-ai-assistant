import { execFileSync } from "node:child_process";
import { expect, type Page } from "@playwright/test";
import { enterAndAccept, password, provision, requestFailed, signInAndAccept, test } from "./browser";

const search = "**/api/v1/admin/audit/search";
const list = (page: Page) => page.getByRole("list", { name: "Nhật ký hoạt động" });

async function openAudit(page: Page, email: string) {
  await signInAndAccept(page, email);
  await page.getByRole("link", { name: "Quản lý tài khoản" }).click();
  await page.getByRole("link", { name: "Nhật ký hoạt động" }).press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: "Nhật ký hoạt động" })).toBeVisible();
}

test.describe("Nhật ký hoạt động", () => {
  for (const [ticket, path, action, target, summary] of [
    ["06", "jobs", "create_build", "build_job", "Chuẩn bị bản cập nhật · Tài liệu"],
    ["09", "invalid/approve", "approve_release", "release", "Duyệt bản cập nhật · Bản phát hành"],
    ["10", "invalid/activate", "activate_release", "release", "Áp dụng bản cập nhật · Bản phát hành"],
    ["10", "invalid/rollback", "rollback_release", "release", "Khôi phục bản trước · Bản phát hành"],
  ]) {
    test(`${ticket} · lọc ${action} bị từ chối theo request_id`, async ({ page, email, request, baseURL }) => {
      const denied = await request.post(`/api/v1/releases/${path}`, {
        headers: { Origin: baseURL!, "X-CTU-Client": "web" },
      }).catch(requestFailed);
      expect(denied.status()).toBe(422);
      await openAudit(page, email);
      await page.getByLabel("Hành động").selectOption(action);
      await page.getByLabel("Đối tượng").fill(target);
      await page.getByLabel("Mã yêu cầu").fill(denied.headers()["x-request-id"]);
      await page.getByRole("button", { name: "Tra cứu", exact: true }).click();
      await expect(list(page).locator("summary")).toContainText(summary);
      await expect(list(page)).toContainText("Thất bại");
    });
  }

  test("38 · đăng nhập, tra cứu và chi tiết chỉ đọc qua proxy", async ({ page, email }) => {
    const login = page.waitForResponse("**/auth/login").catch(requestFailed);
    await openAudit(page, email);
    const id = (await login).headers()["x-request-id"];
    await expect(list(page)).toBeVisible();
    await page.getByLabel("Mã yêu cầu").fill(id);
    await page.getByLabel("Mã yêu cầu").press("Enter");
    await expect(list(page).getByRole("listitem")).toHaveCount(1);
    const row = list(page).locator("summary");
    await expect(row).toContainText("Đăng nhập");
    const detail = page.waitForResponse("**/admin/audit/" + id);
    await row.press("Enter");
    expect((await detail).status()).toBe(200);
    await expect(list(page).getByText(id, { exact: true })).toBeVisible();
    await expect(row).toBeFocused();
    await expect(list(page)).not.toContainText(/@|password|token|api.?key|memory|hội thoại/i);
    await expect(page.getByRole("main").getByRole("button", { name: /Sửa|Xóa|Ghi|Lưu/ })).toHaveCount(0);
    await page.goBack();
    await expect(page).toHaveURL(/#\/admin$/);
    await page.goForward();
    await expect(list(page)).toBeVisible();
    const reload = page.waitForResponse(search);
    await page.reload();
    expect((await reload).status()).toBe(200);
    await expect(page.getByLabel("Mã yêu cầu")).toHaveValue("");
    await expect(list(page)).toBeVisible();
  });

  test("38 · lọc kết hợp, giờ Việt Nam, cùng thời điểm và trang trước", async ({ page, email }) => {
    const actor = crypto.randomUUID();
    execFileSync("docker", ["compose", "-p", process.env.COMPOSE_PROJECT_NAME!, "-f", "../deploy/compose.yaml",
      "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "ctu", "-v", "ON_ERROR_STOP=1", "-c",
      `INSERT INTO app.audit_log
       SELECT gen_random_uuid(), '2026-11-30 17:00:00Z', '${actor}', 'change_config', 'configuration', 'failure'
       FROM generate_series(1,21)`]);
    await openAudit(page, email);
    await page.getByLabel("Người thực hiện").fill(actor);
    await page.getByLabel("Đối tượng").fill("configuration");
    await page.getByLabel("Hành động").selectOption("change_config");
    await page.getByRole("combobox", { name: "Kết quả", exact: true }).selectOption("failure");
    await page.getByLabel("Từ ngày").fill("2026-12-01");
    await page.getByLabel("Đến ngày").fill("2026-12-01");
    const filter = page.getByRole("button", { name: "Tra cứu", exact: true });
    await filter.click();
    const rows = list(page).getByRole("listitem");
    await expect(rows).toHaveCount(20);
    await expect(rows.first()).toContainText("Đổi cấu hình");
    await expect(rows.first()).toContainText("01/12/2026");
    await expect(rows.first().locator("summary")).not.toContainText(actor);
    await rows.first().locator("summary").press("Enter");
    await expect(rows.first()).toContainText(actor);
    await expect(rows.first().locator("time")).toContainText("01/12/2026");
    await expect(rows.first().locator("time")).toContainText("00:00:00");
    await page.getByRole("button", { name: "Trang sau" }).click();
    await expect(rows).toHaveCount(1);
    await page.getByRole("button", { name: "Trang trước" }).click();
    await expect(rows).toHaveCount(20);
    await page.getByRole("combobox", { name: "Kết quả", exact: true }).selectOption("success");
    await filter.click();
    await expect(page.getByText("Không có sự kiện phù hợp")).toBeVisible();
    await page.getByRole("button", { name: "Bỏ lọc" }).click();
    await expect(page.getByLabel("Người thực hiện")).toHaveValue("");
    await expect(list(page)).toBeVisible();
  });

  test("38 · lỗi mạng, thử lại, bỏ kết quả truy vấn cũ về muộn", async ({ page, email }) => {
    await page.route(search, route => route.abort(), { times: 1 });
    await openAudit(page, email);
    await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
    await page.getByRole("button", { name: "Thử lại", exact: true }).click();
    await expect(list(page)).toBeVisible();
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route(search, async route => {
      const response = await route.fetch().catch(requestFailed);
      await gate;
      await route.fulfill({ response });
    }, { times: 1 });
    const filter = page.getByRole("button", { name: "Tra cứu", exact: true });
    await filter.click();
    await expect(page.getByText("Đang tải…", { exact: true })).toBeVisible();
    await page.getByLabel("Mã yêu cầu").fill(crypto.randomUUID());
    await filter.click();
    const empty = page.getByText("Không có sự kiện phù hợp");
    await expect(empty).toBeVisible();
    const late = page.waitForResponse(search);
    release();
    expect((await late).status()).toBe(200);
    await expect(empty).toBeVisible();
    await expect(list(page)).toHaveCount(0);
  });

  test("38 · đổi tài khoản ở thẻ khác khi chờ chi tiết", async ({ page, email, context }) => {
    await openAudit(page, email);
    await expect(list(page)).toBeVisible();
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route("**/admin/audit/*", async route => {
      const response = await route.fetch().catch(requestFailed);
      await gate;
      await route.fulfill({ response });
    }, { times: 1 });
    await list(page).locator("summary").first().click();
    await expect(list(page).getByRole("status")).toBeVisible();
    const other = await context.newPage();
    await other.goto("/#/account");
    await other.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
    await enterAndAccept(other, provision("USER"));
    await expect(other.locator(".shell")).toBeVisible();
    await expect(list(page)).toHaveCount(0);
    const late = page.waitForResponse("**/admin/audit/*");
    release();
    const response = await late;
    expect(response.status()).toBe(200);
    await response.finished();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    await expect(list(page)).toHaveCount(0);
    await expect(page.locator("body")).not.toContainText("request_id");
    await page.reload();
    await expect(page.locator(".shell")).toBeVisible();
    await page.goto("/#/admin/audit");
    await expect(page.getByRole("alert")).toContainText("Không có quyền");
    await expect(list(page)).toHaveCount(0);
    await expect(page.locator("main")).not.toContainText("request_id");
  });

  test("38 · REST trực tiếp qua HTTPS cấm cả hai vai trò", async ({ request, baseURL }) => {
    for (const role of ["USER", "LEGAL_OFFICER"] as const) {
      const headers = { Origin: baseURL!, "X-CTU-Client": "web" };
      const login = await request.post("/api/v1/auth/login", {
        headers, data: { email: provision(role), password },
      }).catch(requestFailed);
      expect(login.status()).toBe(200);
      const auth = { ...headers, Authorization: "Bearer " + (await login.json()).access_token };
      const terms = await request.post("/api/v1/me/terms", { headers: auth, data: { accepted: true } }).catch(requestFailed);
      expect(terms.status()).toBe(200);
      const path = "/api/v1/admin/audit/";
      const page = await request.post(path + "search", { headers: auth, data: {} }).catch(requestFailed);
      const detail = await request.get(path + login.headers()["x-request-id"], { headers: auth }).catch(requestFailed);
      expect([page.status(), detail.status()]).toEqual([403, 403]);
    }
  });

  test("38 · Chromium desktop, bàn phím và focus", async ({ page, email }) => {
    await openAudit(page, email);
    await expect(list(page)).toBeVisible();
    const row = list(page).locator("summary").first();
    await row.press("Enter");
    await expect(list(page).locator("code")).toBeVisible();
    await expect(row).toBeFocused();
    for (const width of [1440, 1024, 901]) {
      await page.setViewportSize({ width, height: width < 600 ? 1500 : 1040 });
      await expect(page.getByLabel("Người thực hiện")).toBeVisible();
      await expect(page.getByLabel("Mã yêu cầu")).toBeVisible();
      await expect.poll(() => page.locator(".shell-page").evaluate(node =>
        node.scrollWidth <= node.clientWidth && document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      expect(await row.evaluate(summary => {
        const style = getComputedStyle(summary);
        const edge = summary.getBoundingClientRect().bottom + parseFloat(style.outlineWidth) + parseFloat(style.outlineOffset);
        return summary.nextElementSibling!.getBoundingClientRect().top >= edge;
      })).toBe(true);
      if (process.env.CTU_AUDIT_SCREENSHOTS === "1") {
        await page.screenshot({
          path: "../.scratch/ctu-ai-assistant-mvp/evidence/38/audit-" + width + ".png",
          animations: "disabled", mask: [page.getByText(email, { exact: true })], maskColor: "#e6edf6",
        });
      }
    }
    await row.press("Space");
    await expect(list(page).locator("code")).toHaveCount(0);
    await page.keyboard.press("Shift+Tab");
    await expect(row).not.toBeFocused();
  });

  test("38 · đối chiếu mã yêu cầu và dấu riêng tư với DB, API, giao diện và log", async ({ page, email, baseURL }) => {
    const access = page.waitForRequest(search);
    await openAudit(page, email);
    await expect(list(page)).toBeVisible();
    const auth = (await access).headers().authorization;
    const headers = { Origin: baseURL!, "X-CTU-Client": "web", Authorization: auth };
    const session = await page.request.get("/api/v1/me/session-key", { headers }).catch(requestFailed);
    expect(session.status()).toBe(200);
    const cookie = (await page.context().cookies()).find(c => c.name === "__Host-ctu");
    if (!cookie) throw new Error("Thiếu cookie thử.");
    const markers = [email, password, auth.split(" ")[1], cookie.value, (await session.json()).key,
      "0900000038", "000038000038", "0000380000380000", "api-key-" + crypto.randomUUID(),
      "secret-" + crypto.randomUUID(), "chat-" + crypto.randomUUID(), "memory-" + crypto.randomUUID()];
    const rejected = await page.request.post("/api/v1/admin/users", {
      headers, data: { email, extra: markers },
    }).catch(requestFailed);
    expect(rejected.status()).toBe(422);
    const id = rejected.headers()["x-request-id"];
    await page.getByLabel("Mã yêu cầu").fill(id);
    const loaded = page.waitForResponse(search);
    await page.getByLabel("Mã yêu cầu").press("Enter");
    const response = await loaded;
    expect(response.status()).toBe(200);
    const detail = page.waitForResponse("**/admin/audit/" + id);
    await list(page).locator("summary").click();
    await expect(list(page).locator("code")).toHaveText(id);
    await expect(list(page)).toContainText("Thất bại");
    const docker = (...args: string[]) => execFileSync("docker", ["compose", "-p", process.env.COMPOSE_PROJECT_NAME!,
      "-f", "../deploy/compose.yaml", ...args], { encoding: "utf8", stdio: "pipe" });
    const database = docker("exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "ctu", "-Atc", "TABLE app.audit_log");
    const logs = docker("logs", "--no-color", "api", "proxy", "postgres");
    const surfaces = [database, logs, await response.text(), await (await detail).text(), await list(page).innerText()];
    for (const surface of surfaces) {
      if (!surface.includes(id)) throw new Error("Không tìm thấy mã yêu cầu thử.");
      if (markers.some(marker => surface.includes(marker)) || surface.includes("$argon2")) {
        throw new Error("Phát hiện dữ liệu nhạy cảm. Đã ẩn giá trị.");
      }
    }
  });
});
