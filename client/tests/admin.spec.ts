import { expect, type Page } from "@playwright/test";
import { provision, signInAndAccept, test } from "./browser";

const heading = (page: Page, name: string) => page.getByRole("heading", { name, exact: true });
const link = (page: Page, name: string | RegExp) => page.getByRole("link", { name, exact: typeof name === "string" });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const select = (page: Page, name: string) => page.getByRole("combobox", { name, exact: true });
const field = (page: Page, name: string) => page.getByLabel(name, { exact: true });
const shot = (page: Page, name: string) => page.screenshot({ path: "test-results/admin-" + name + ".png", animations: "disabled" });

test.beforeEach(async ({ page }) => {
  const traffic: string[] = [];
  let navigations = 0;
  page.on("request", request => {
    if (request.isNavigationRequest()) navigations++;
    const url = new URL(request.url());
    if (url.origin !== "https://localhost:9443" || url.pathname.startsWith("/api/") || request.method() !== "GET") {
      traffic.push(request.method() + " " + request.url().replace("https://localhost:9443", ""));
    }
  });
  // Keep the request listener across reloads. Only the existing session may write.
  page.on("pageerror", error => traffic.push("pageerror " + error.name));
  checks.set(page, () => {
    expect(traffic.filter(item => item === "POST /api/v1/auth/refresh").length).toBeLessThanOrEqual(navigations);
    expect(traffic.filter(item => !["POST /api/v1/auth/refresh", "GET /api/v1/me", "GET /api/v1/conversations"].includes(item)))
      .toEqual(["POST /api/v1/auth/login", "POST /api/v1/me/terms"]);
  });
});
const checks = new WeakMap<Page, () => void>();
test.afterEach(({ page }) => checks.get(page)!());

async function openAdmin(page: Page, email: string) {
  await signInAndAccept(page, email);
  await link(page, "Quản trị").click();
  await expect(heading(page, "Tổng quan quản trị")).toBeVisible();
  await expect(page.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
}

test("54 · Tổng quan, trạng thái và lối vào J5, J6 của Pháp chế", async ({ page, email }) => {
  await openAdmin(page, email);
  await shot(page, "overview");
  const scenario = field(page, "Tình huống mẫu");
  await scenario.selectOption({ label: "Đang tải" });
  await expect(page.getByRole("status")).toContainText("Đang tải");
  await scenario.selectOption({ label: "Danh sách trống" });
  await expect(heading(page, "Chưa có dữ liệu quản trị")).toBeVisible();
  await scenario.selectOption({ label: "Lỗi tải" });
  await expect(page.getByRole("alert")).toContainText("Không tải được");
  await button(page, "Thử lại").click();
  for (const [path] of adminPages) {
    await expect(page.locator('main a[href="#/admin/' + path + '"]')).toBeVisible();
  }
  const feedback = page.locator('main a[href="#/legal/feedback/admin"]');
  await expect(feedback).toContainText("Phản hồi");
  await expect(feedback).not.toContainText(/\d/);
  await feedback.click();
  await expect(heading(page, "Hàng đợi phản hồi")).toBeVisible();
  await expect(select(page, "Đầu mối")).toHaveValue("ADMIN");
  await expect(link(page, /PH-101/)).toBeVisible();
  await expect(link(page, /PH-103/)).toHaveCount(0);
  await page.goBack();
  await page.locator('main a[href="#/legal/releases"]').click();
  await expect(heading(page, "Graph Release")).toBeVisible();
  await expect(select(page, "Trạng thái release")).toBeVisible();
});


async function preview(page: Page, action: string) {
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
  await expect(dialog.getByRole("button", { name: action, exact: true })).toBeDisabled();
  return dialog;
}

test("54 · Tài khoản, hai bộ lọc, cấp thử, đổi vai trò và khóa có thể hủy", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Quản lý tài khoản/).click();
  const list = page.getByRole("list", { name: "Tài khoản mẫu" });
  const role = select(page, "Vai trò");
  const status = select(page, "Trạng thái");
  await role.selectOption("LEGAL_OFFICER");
  await expect(list).toContainText("phapche@example.org");
  await expect(list).not.toContainText("giangvien@example.org");
  await status.selectOption("Đã khóa");
  await expect(heading(page, "Không có tài khoản phù hợp")).toBeVisible();
  await button(page, "Bỏ lọc").click();
  await status.selectOption("Đã khóa");
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await button(page, "Mở khóa").click();
  await expect(await preview(page, "Mở khóa")).toContainText("tamngung@example.org");
  await page.keyboard.press("Escape");
  await expect(button(page, "Mở khóa")).toBeFocused();
  await status.selectOption("Đang hoạt động");
  await role.selectOption("USER");
  await button(page, "Khóa").click();
  await expect(await preview(page, "Khóa")).toContainText("giangvien@example.org");
  await button(page, "Hủy").click();
  await button(page, "Đổi vai trò").click();
  await expect(await preview(page, "Đổi vai trò")).toContainText("USER → LEGAL_OFFICER");
  await button(page, "Hủy").click();
  await expect(list).toContainText("USER");
  await button(page, "Bỏ lọc").click();
  await shot(page, "accounts");

  const create = button(page, "Cấp tài khoản");
  await create.click();
  const dialog = await preview(page, "Cấp tài khoản");
  const check = button(page, "Kiểm tra biểu mẫu");
  await field(page, "Email mẫu").fill("sai");
  await check.click();
  await expect(dialog.getByRole("alert")).toContainText("Email");
  await expect(field(page, "Email mẫu")).toBeFocused();
  await expect(field(page, "Email mẫu")).toHaveAccessibleDescription(/Email không hợp lệ/);
  await field(page, "Email mẫu").fill("giangvien@example.org");
  await check.click();
  await expect(dialog.getByRole("alert")).toContainText("trùng");
  await field(page, "Email mẫu").fill("moi@example.org");
  const password = field(page, "Mật khẩu ban đầu minh họa");
  await expect(password).toHaveAttribute("type", "password");
  await password.fill("123");
  await check.click();
  await expect(dialog.getByRole("alert")).toContainText("Mật khẩu");
  await password.fill("Chi-minh-hoa-12345");
  await check.click();
  await expect(field(page, "Chức danh")).toBeFocused();
  await expect(field(page, "Chức danh")).toHaveAccessibleDescription(/chức danh/);
  await field(page, "Chức danh").fill("Chuyên viên");
  await select(page, "Đơn vị").selectOption({ label: "Ban hội trường" });
  const assigned = select(page, "Vai trò cấp");
  await expect(assigned.locator("option")).toHaveText(["USER", "LEGAL_OFFICER"]);
  for (const value of ["USER", "LEGAL_OFFICER"]) {
    await assigned.selectOption(value);
    await check.click();
    await expect(dialog.getByRole("status")).toContainText("moi@example.org · " + value);
    await expect(dialog.getByRole("status")).toBeInViewport({ ratio: 1 });
    await expect(dialog).not.toContainText("Chi-minh-hoa");
  }
  await shot(page, "create");
  await button(page, "Hủy").click();
  await expect(create).toBeFocused();
  await create.click();
  await expect(password).toHaveValue("");
  await expect(field(page, "Email mẫu")).toHaveValue("");
  await page.keyboard.press("Escape");
  await page.reload();
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(list).not.toContainText("moi@example.org");
  await expect(page.getByRole("banner")).toContainText(email);
});

test("54 · Cây theo ngày, đầu mối và cùng đề xuất CC-04 trên màn xác minh", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Đơn vị và đầu mối/).click();
  const tree = page.getByRole("region", { name: "Cơ cấu pháp lý" });
  await expect(tree.getByRole("textbox")).toHaveCount(0);
  await expect(tree).toContainText("Ban hội trường");
  await expect(tree).not.toContainText("Ban sự kiện");
  await select(page, "Thời điểm").selectOption("2025-01-01");
  await expect(tree).toContainText("Tổ thiết bị");
  await expect(tree).not.toContainText("Ban thiết bị");
  await select(page, "Thời điểm").selectOption("2026-12-10");
  await expect(tree).toContainText("Ban thiết bị");
  await expect(tree).not.toContainText("Tổ thiết bị");
  await button(page, "Sửa thông tin vận hành").click();
  await preview(page, "Lưu thông tin");
  await field(page, "Tên hiển thị").fill("Hội trường A");
  await field(page, "Liên hệ").fill("thu@example.org");
  await select(page, "Đầu mối gợi ý").selectOption("Ban thiết bị");
  await button(page, "Hủy").click();
  await expect(page.getByRole("main")).not.toContainText(/Hội trường A|thu@example/);
  await expect(page.getByRole("main")).toContainText("Chờ xác minh");
  await shot(page, "organization");
  await button(page, "Tạo đề xuất mẫu").click();
  const basis = page.getByRole("textbox", { name: "Căn cứ", exact: true });
  await basis.fill("  ");
  await button(page, "Xem trước đề xuất").click();
  await expect(page.getByRole("alert")).toContainText("Thiếu căn cứ");
  await expect(page.getByText("Chờ xác minh", { exact: true })).toHaveCount(0);
  await expect(basis).toBeFocused();
  await expect(basis).toHaveAccessibleDescription(/Thiếu căn cứ/);
  await button(page, "Hủy").click();
  await expect(button(page, "Tạo đề xuất mẫu")).toBeFocused();
  await expect(page.getByText("Chờ xác minh", { exact: true })).toBeVisible();
  await button(page, "Tạo đề xuất mẫu").click();
  await expect(basis).not.toHaveValue("  ");
  await field(page, "Tên đề xuất").fill("Ban hội trường");
  await button(page, "Xem trước đề xuất").click();
  await expect(field(page, "Tên đề xuất")).toBeFocused();
  await expect(page.getByRole("alert")).toContainText("tên mới");
  await basis.fill("Điều 1 · 04/QĐ-M · nguồn thử");
  await field(page, "Tên đề xuất").fill("Ban sự kiện thử");
  await button(page, "Xem trước đề xuất").click();
  await expect(tree).not.toContainText("Ban sự kiện");
  await expect(button(page, "Hủy đề xuất mẫu")).toBeFocused();
  await expect(page.getByRole("main")).toContainText("Chờ xác minh");
  await link(page, /Đối chiếu CC-04/).click();
  await expect(page).toHaveURL(/#\/legal\/review\/co-cau$/);
  await expect(heading(page, "Lịch sử đề xuất CC-04")).toBeVisible();
  await expect(page.getByRole("main")).toContainText("Ban sự kiện thử");
  await expect(page.getByRole("main")).toContainText("04/QĐ-M · nguồn thử");
  await expect(button(page, "Xem trước chấp nhận")).toBeDisabled();
  await shot(page, "proposal-review");
  await page.goBack();
  await button(page, "Hủy đề xuất mẫu").click();
  await expect(page.getByRole("main")).not.toContainText("Ban sự kiện thử");
  await link(page, /Đối chiếu CC-04/).click();
  await expect(heading(page, "Lịch sử đề xuất CC-04")).toBeVisible();
  await expect(page.getByRole("main")).not.toContainText("nguồn thử");
  await page.goBack();
  await page.getByText("Kết quả xác minh mẫu", { exact: true }).click();
  await expect(page.getByText(/Chấp nhận mẫu/)).toBeVisible();
  await expect(page.getByText(/Bác bỏ mẫu/)).toBeVisible();
});

test("54 · Model theo nhiệm vụ, kết quả mẫu, lỗi và hủy trong lúc thử", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Cấu hình model/).click();
  const task = select(page, "Nhiệm vụ");
  const profile = select(page, "Profile model");
  const endpoint = field(page, "Endpoint mẫu");
  const result = page.getByRole("status");
  await expect(task.locator("option")).toHaveText(["Router", "Planner", "Generator", "Judge", "Embedding", "Reranker"]);
  await task.selectOption("Generator");
  await expect(profile).toHaveValue("local");
  await expect(result).toContainText("Chưa kiểm tra");
  for (const invalid of ["sai", "file:///x", "https://example.invalid/?q=abc", "https://a:b@example.invalid"]) {
    await endpoint.fill(invalid);
    await expect(page.getByRole("alert")).toContainText("Endpoint");
    await expect(button(page, "Mô phỏng kiểm tra")).toBeDisabled();
  }
  await endpoint.fill("http://localhost:8500/demo");
  await button(page, "Mô phỏng kiểm tra").click();
  await expect(result).toContainText("Đang kiểm tra mẫu");
  await expect(result).toContainText("Thành công mẫu");
  await select(page, "Kịch bản").selectOption("Thất bại");
  await expect(result).toContainText("Chưa kiểm tra");
  await button(page, "Mô phỏng kiểm tra").click();
  await expect(result).toContainText("Thất bại mẫu");
  await expect(result).toHaveCSS("color", "rgb(163, 44, 44)");
  await expect(result).toBeInViewport({ ratio: 1 });
  await expect(profile).toHaveValue("local");
  await shot(page, "models");
  await button(page, "Mô phỏng kiểm tra").click();
  await expect(result).toContainText("Đang kiểm tra mẫu");
  await expect(result).toHaveCSS("color", "rgb(73, 97, 124)");
  await expect(result).toContainText("Thất bại mẫu");
  await profile.selectOption("api");
  await expect(page.getByRole("main")).toContainText("bộ thử riêng được phép");
  await expect(result).toContainText("Chưa kiểm tra");
  await button(page, "Mô phỏng kiểm tra").click();
  await expect(result).toContainText("Đang kiểm tra mẫu");
  await button(page, "Hủy chỉnh sửa").click();
  await expect(profile).toHaveValue("local");
  await expect(endpoint).toHaveValue("http://local.example.invalid/v1");
  await expect(result).toContainText("Chưa kiểm tra");
  await task.selectOption("Embedding");
  await expect(profile).toHaveValue("embedding");
  await profile.selectOption("api");
  await button(page, "Mô phỏng kiểm tra").click();
  await expect(result).toContainText("Đang kiểm tra mẫu");
  await task.selectOption("Generator");
  await expect(profile).toHaveValue("local");
  await expect(endpoint).toHaveValue("http://local.example.invalid/v1");
  await page.reload();
  await expect(result).toContainText("Chưa kiểm tra");
});

test("54 · J6 dùng chung release, tách duyệt, kích hoạt, rollback và lý do chặn", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, "Graph Release").click();
  const list = page.getByRole("list", { name: "Các Graph Release" });
  const filter = select(page, "Trạng thái release");
  const operations = page.getByRole("region", { name: "Vận hành Graph Release" });
  for (const [state, id, action] of [["Approved", "GR-03", "kích hoạt"], ["Retired", "GR-04", "rollback"]]) {
    await filter.selectOption(state);
    await list.getByRole("link", { name: new RegExp(id) }).click();
    await expect(heading(page, id)).toBeVisible();
    await expect(button(page, "Xem trước phê duyệt")).toHaveCount(0);
    await expect(operations).toContainText(/Phê duyệt.*Pháp chế 01/);
    await expect(operations).toContainText("Tình huống mẫu độc lập");
    const trigger = button(page, "Xem trước " + action);
    await trigger.click();
    const dialog = await preview(page, state === "Approved" ? "Kích hoạt" : "Rollback");
    await expect(dialog).toContainText(id + " · " + state + " → Active");
    await expect(dialog).toContainText("Giả sử");
    await expect(dialog).toContainText("GR-06");
    await shot(page, state);
    await button(page, "Hủy").click();
    await expect(trigger).toBeFocused();
    await page.reload();
    await expect(trigger).toBeEnabled();
    await link(page, "Danh sách Graph Release").click();
    await expect(list.getByRole("link").filter({ hasText: "Active" })).toHaveText([/GR-06/]);
  }
  for (const [id, reason] of [
    ["GR-02", "đã bị ghi đè"], ["GR-05", "Dựng thất bại"], ["GR-08", "Đang dựng"],
    ["GR-07", "Chưa phê duyệt"], ["GR-06", "đang phục vụ"],
  ]) {
    await link(page, new RegExp(id)).click();
    await expect(operations).toContainText(reason);
    await expect(operations.getByRole("button")).toHaveCount(0);
    if (id === "GR-07") await expect(button(page, "Xem trước phê duyệt")).toBeEnabled();
    if (id === "GR-06") {
      await expect(operations).toContainText(/Phê duyệt.*Quản trị 01.*08:15.*10\/12\/2026/);
      await expect(operations).toContainText(/Kích hoạt.*Quản trị 01.*09:00.*10\/12\/2026/);
    }
    await link(page, "Danh sách Graph Release").click();
  }
});

test("54 · Tác vụ từ tổng quan, tiến độ và log kỹ thuật đã che", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /2 đang chạy/).click();
  const list = page.getByRole("list", { name: "Tác vụ mẫu" });
  const state = select(page, "Trạng thái");
  const group = select(page, "Loại tác vụ");
  await expect(list.getByRole("listitem")).toHaveCount(2);
  await expect(list).toContainText("Builder");
  await expect(list).toContainText("Embedding");
  await expect(list.getByRole("progressbar").first()).toHaveAttribute("value", "64");
  await expect(list).not.toContainText("Thất bại");
  await page.goBack();
  await link(page, /2 thất bại/).click();
  await expect(state).toHaveValue("Thất bại");
  await group.selectOption("Builder");
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await page.getByText("Log kỹ thuật", { exact: true }).click();
  await expect(list).toContainText("Thiếu đích quan hệ");
  await expect(list).toContainText("[đã che]");
  await expect(list).not.toContainText(/@|password|token|api.?key|memory|hội thoại|request_id/i);
  await shot(page, "jobs-failed");
  await group.selectOption("Embedding");
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await state.selectOption("Hoàn thành");
  await expect(list.getByRole("progressbar")).toHaveAttribute("value", "100");
  await expect(button(page, "Chạy Builder mẫu")).toHaveCount(0);
  await link(page, "Tổng quan quản trị").click();
  await page.locator('a[href="#/admin/jobs"]').click();
  await expect(list.getByRole("listitem")).toHaveCount(6);
});

test("54 · Giám sát phân biệt 0, thiếu số liệu, không có GPU và lỗi", async ({ page, email }) => {
  await openAdmin(page, email);
  await expect(page.getByRole("main")).toContainText("1 dịch vụ gặp lỗi");
  await link(page, /Giám sát/).click();
  const scenario = select(page, "Tình huống giám sát");
  const health = page.getByRole("region", { name: "Sức khỏe dịch vụ" });
  const resources = page.getByRole("region", { name: "Tài nguyên" });
  const latency = page.getByRole("region", { name: "Độ trễ" });
  await expect(health).toContainText(/Model server.*Gặp lỗi/);
  await expect(resources).toContainText(/GPU.*Chưa có số liệu/);
  await expect(resources).toContainText(/KV cache.*Chưa có số liệu/);
  await expect(latency).toContainText(/p50.*320 ms.*p95.*980 ms/);
  await expect(health).toContainText(/Hàng đợi.*0 lượt/);
  await shot(page, "monitoring-error");
  await scenario.selectOption("Không có GPU");
  await expect(resources).toContainText("Không có GPU");
  await expect(resources).not.toContainText("0%");
  await scenario.selectOption("Thiếu số liệu");
  for (const region of [health, resources, latency]) {
    await expect(region).toContainText("Chưa có số liệu");
    await expect(region).not.toContainText(/Hoạt động|Bình thường|0 lượt|0 ms|0%/);
  }
  await scenario.selectOption("Đủ số liệu");
  await expect(resources).toContainText(/GPU.*0%.*KV cache.*36%/);
  await expect(health).toContainText("Hoạt động");
  await expect(page.getByRole("main")).not.toContainText(/SLA/);
});

test("54 · Audit Log chỉ đọc, lọc kết hợp và chi tiết lỗi", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Audit Log/).click();
  const list = page.getByRole("list", { name: "Nhật ký thao tác" });
  const actor = select(page, "Người thực hiện");
  const date = field(page, "Ngày thực hiện");
  const action = select(page, "Hành động");
  await actor.selectOption("Pháp chế 01");
  await expect(list).not.toContainText("Quản trị 01");
  await date.fill("2026-12-10");
  await expect(heading(page, "Không có sự kiện phù hợp")).toBeVisible();
  await actor.selectOption("Quản trị 01");
  await expect(list.getByRole("listitem")).toHaveCount(2);
  await action.selectOption("Kích hoạt");
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await list.getByText(/Kích hoạt/).click();
  await expect(list.getByText(/req-gr06-act/)).toBeVisible();
  await expect(list).toContainText(/GR-06.*Thành công/);
  await button(page, "Bỏ lọc").click();
  await expect(date).toHaveValue("");
  await expect(actor).toHaveValue("");
  await expect(action).toHaveValue("");
  const failed = list.getByRole("listitem").filter({ hasText: "Thất bại" });
  await failed.getByText(/Đổi vai trò/).click();
  await expect(failed.getByText(/req-role-12/)).toBeVisible();
  await expect(failed).toContainText("TK-03");
  await expect(failed).toContainText("Tài khoản đang khóa");
  await expect(page.getByRole("main").getByRole("button", { name: /Sửa|Xóa|Ghi|Lưu/ })).toHaveCount(0);
  await expect(list).not.toContainText(/@|password|token|api.?key|memory|hội thoại|mật khẩu|log kỹ thuật/i);
  await shot(page, "audit");
});

const adminPages = [
  ["accounts", "Quản lý tài khoản"], ["organization", "Đơn vị và đầu mối"],
  ["models", "Cấu hình model"], ["jobs", "Tác vụ"], ["monitoring", "Giám sát"], ["audit", "Audit Log"],
];

for (const role of ["USER", "LEGAL_OFFICER"] as const) {
  test("54 · " + role + " không có công cụ hay dữ liệu quản trị", async ({ page }) => {
    await signInAndAccept(page, provision(role));
    await expect(link(page, "Quản trị")).toHaveCount(0);
    await expect(link(page, "Pháp chế")).toHaveCount(role === "USER" ? 0 : 1);
    for (const section of ["", ...adminPages.map(([path]) => "/" + path), "/jobs/failed"]) {
      await page.goto("/#/admin" + section);
      await expect(page.getByRole("alert")).toContainText("Không có quyền truy cập");
      await expect(page.getByRole("main")).not.toContainText(/Dữ liệu mẫu|Quản lý tài khoản|Audit Log|Cấu hình model|Giám sát/);
    }
    await page.reload();
    await expect(page.getByRole("alert")).toContainText("Không có quyền truy cập");
    for (const id of ["GR-03", "GR-04", "GR-06"]) {
      await page.goto("/#/legal/releases/" + id);
      if (role === "LEGAL_OFFICER") await expect(heading(page, id)).toBeVisible();
      else await expect(page.getByRole("alert")).toContainText("Không có quyền truy cập");
      await expect(page.getByRole("main")).not.toContainText(/vận hành|kích hoạt|rollback|req-gr|Quản trị 01/i);
    }
    const requests = await page.requests();
    expect(requests.filter(req => /assets\/(Admin|ReleaseOperations|releaseEvents)/.test(req.url()))).toHaveLength(0);
    const scripts = new Set(requests.filter(req => req.url().endsWith(".js")).map(req => req.url()));
    expect(scripts.size).toBeGreaterThan(0);
    for (const url of scripts) {
      const response = await page.request.get(url);
      expect(response.ok()).toBeTruthy();
      expect((await response.text()).match(/rollbackReady|req-gr06-act|req-role-12|giangvien@example|local\.example\.invalid/)).toBeNull();
    }
  });
}

test("54 · ADMIN giữ chế độ USER qua Back, Forward, F5 và trở lại đúng chủ", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Audit Log/).click();
  await link(page, "Tổng quan quản trị").click();
  await button(page, "Chuyển sang chế độ USER").click();
  const back = button(page, "Quay lại chế độ Quản trị");
  const hidden = async () => {
    await expect(back).toBeVisible();
    await expect(link(page, "Quản trị")).toHaveCount(0);
    await expect(link(page, "Pháp chế")).toHaveCount(0);
    await expect(page.getByRole("banner")).toContainText(email);
    await expect(page.getByRole("main")).not.toContainText(/Audit Log|Quản lý tài khoản|CC-04|Vận hành Graph Release/);
  };
  await hidden();
  await page.goBack();
  await expect(page.getByRole("alert")).toContainText("đang ẩn");
  await page.goBack();
  await expect(page).toHaveURL(/#\/admin\/audit$/);
  await hidden();
  await page.reload();
  await hidden();
  await page.goForward();
  await hidden();
  await page.goto("/#/legal/releases/GR-03");
  await expect(page.getByRole("alert")).toContainText("đang ẩn");
  await hidden();
  await button(page, "Về Hỏi đáp").click();
  await expect(heading(page, "Hỏi đáp")).toBeVisible();
  await page.reload();
  await hidden();
  await page.goto("/#/admin/models");
  await expect(page.getByRole("alert")).toContainText("đang ẩn");
  await page.reload();
  await hidden();
  await shot(page, "user-mode");
  await back.click();
  await expect(heading(page, "Tổng quan quản trị")).toBeVisible();
  await expect(link(page, "Pháp chế")).toBeVisible();
  await page.reload();
  await expect(heading(page, "Tổng quan quản trị")).toBeVisible();
  await expect(page.getByRole("banner")).toContainText(email);
  await expect(page.getByRole("banner")).toContainText("Quản trị viên");
});

test("54 · Lỗi nạp giao diện và đường dẫn lạ có lối về an toàn", async ({ page, email }) => {
  await signInAndAccept(page, email);
  const asset = /\/assets\/Admin-.*\.js$/;
  await page.route(asset, route => route.abort());
  await link(page, "Quản trị").click();
  await expect(page.getByRole("alert")).toContainText("Không tải được khu vực quản trị");
  await page.unroute(asset);
  await button(page, "Thử lại").click();
  await expect(heading(page, "Tổng quan quản trị")).toBeVisible();
  for (const path of ["//audit", "/legal", "/jobs/unknown", "/models/extra"]) {
    await page.goto("/#/admin" + path);
    await expect(page.getByRole("alert")).toContainText("Đường dẫn không hợp lệ");
    await link(page, "Tổng quan quản trị").click();
  }
});

test("54 · Bàn phím mở trang, Tab trong hộp thoại và trả focus", async ({ page, email }) => {
  await openAdmin(page, email);
  await link(page, /Quản lý tài khoản/).focus();
  await page.keyboard.press("Enter");
  await expect(heading(page, "Quản lý tài khoản")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(select(page, "Vai trò")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(select(page, "Trạng thái")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(button(page, "Cấp tài khoản")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(button(page, "Đóng")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(field(page, "Email mẫu")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(button(page, "Cấp tài khoản")).toBeFocused();
  await page.goBack();
  await expect(heading(page, "Tổng quan quản trị")).toBeFocused();
});

async function checkLayout(page: Page, title: string) {
  await page.evaluate(() => document.fonts.ready);
  const main = page.getByRole("main");
  const overflow = await main.evaluate(element =>
    [document.documentElement, element, ...element.querySelectorAll<HTMLElement>(
      "div,section,nav,ul,li,a,button,summary,details,dialog,label,select,dl,dd")]
      .filter(el => el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1)
      .map(el => [el.tagName, el.className, el.clientWidth, el.scrollWidth]));
  expect(overflow, title).toEqual([]);
  expect(await main.evaluate(element => element.getAnimations({ subtree: true }).length)).toBe(0);
}

for (const [width, height] of [[320, 640], [390, 844], [768, 1024], [820, 1180], [1024, 768], [1440, 900]]) {
  test("54 · Responsive và giảm chuyển động " + width, async ({ page, email }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await openAdmin(page, email);
    await page.setViewportSize({ width, height });
    await checkLayout(page, "Tổng quan");
    await shot(page, "dashboard-" + width);
    for (const [path, title] of adminPages) {
      await page.locator('a[href="#/admin/' + path + '"]').click();
      await expect(heading(page, title)).toBeInViewport();
      await checkLayout(page, title);
      if (width === 1440 || width === 390) await shot(page, path + "-" + width);
      if (path === "accounts" || path === "organization") {
        const trigger = button(page, path === "accounts" ? "Cấp tài khoản" : "Sửa thông tin vận hành");
        await trigger.click();
        await expect(page.getByRole("dialog")).toBeInViewport();
        await checkLayout(page, title + " · hộp thoại");
        await expect(button(page, "Hủy")).toBeInViewport();
        if (width === 320 || width === 1440) await shot(page, path + "-form-" + width);
        if (width === 320 && path === "accounts") {
          await button(page, "Kiểm tra biểu mẫu").click();
          await expect(field(page, "Email mẫu")).toBeFocused();
          await expect(page.getByRole("alert")).toBeInViewport({ ratio: 1 });
          await shot(page, "account-error-320");
        }
        await page.keyboard.press("Escape");
        await expect(trigger).toBeFocused();
      }
      await link(page, "Tổng quan quản trị").click();
    }
    await link(page, "Graph Release").click();
    await link(page, /GR-03/).click();
    await button(page, "Xem trước kích hoạt").click();
    await expect(button(page, "Hủy")).toBeInViewport();
    await checkLayout(page, "Kích hoạt");
    if (width === 390 || width === 1440) await shot(page, "activate-" + width);
    await page.keyboard.press("Escape");
    await expect(button(page, "Xem trước kích hoạt")).toBeFocused();
  });
}
