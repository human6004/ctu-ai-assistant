import { expect, type Page } from "@playwright/test";
import { provision, signInAndAccept, test, type TestRole } from "./browser";

test.afterEach(async ({ page }) => {
  const requests = await page.requests();
  const traffic = requests.filter(request => {
    const url = new URL(request.url());
    return url.origin !== "https://localhost:9443" || url.pathname.startsWith("/api/") || request.method() !== "GET";
  }).map(request => request.method() + " " + request.url().replace("https://localhost:9443", ""));
  const refreshes = traffic.filter(entry => entry === "POST /api/v1/auth/refresh");
  expect(refreshes.length).toBeLessThanOrEqual(requests.filter(request => request.isNavigationRequest()).length);
  expect(traffic.filter(entry => ![
    "GET /api/v1/me", "GET /api/v1/conversations", "POST /api/v1/auth/refresh",
  ].includes(entry))).toEqual(["POST /api/v1/auth/login", "POST /api/v1/me/terms"]);
});

function shot(page: Page, name: string) {
  return page.screenshot({ path: "test-results/legal-" + name + ".png", animations: "disabled" });
}

const heading = (page: Page, name: string) => page.getByRole("heading", { name, exact: true });
const denied = (page: Page) => page.getByRole("heading", { name: "Không có quyền truy cập", exact: true, level: 1 });
const link = (page: Page, name: string | RegExp) => page.getByRole("link", { name, exact: typeof name === "string" });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const field = (page: Page, name: string) => page.getByLabel(name, { exact: true });
const select = (page: Page, name: string) => page.getByRole("combobox", { name, exact: true });

async function expectSampleDialog(page: Page) {
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
  await expect(dialog.getByRole("button", { disabled: true })).toHaveCount(1);
}

async function enterLegal(page: Page, role: TestRole = "LEGAL_OFFICER") {
  await signInAndAccept(page, provision(role));
  await link(page, "Pháp chế").click();
  await expect(heading(page, "Tổng quan pháp chế")).toBeVisible();
  await expect(page.getByText("Dữ liệu mẫu", { exact: true })).toBeVisible();
}

test("53 · Tổng quan phân biệt dữ liệu, lỗi, tải, trống và thiếu release", async ({ page }) => {
  await enterLegal(page);
  await expect(link(page, /5 Văn bản/)).toBeVisible();
  await expect(link(page, /1 Release đang hoạt động/)).toBeVisible();
  await expect(link(page, /7 Cảnh báo/)).toBeVisible();
  await expect(link(page, /2 Phản hồi chờ/)).toBeVisible();
  const scenario = field(page, "Tình huống mẫu");
  await scenario.selectOption({ label: "Đang tải" });
  await expect(page.getByRole("status")).toContainText("Đang tải tổng quan");
  await scenario.selectOption({ label: "Danh sách trống" });
  await expect(heading(page, "Chưa có dữ liệu pháp chế")).toBeVisible();
  await scenario.selectOption({ label: "Chưa có release" });
  await expect(heading(page, "Chưa có Graph Release")).toBeVisible();
  await expect(link(page, /1 Release đang hoạt động/)).toHaveCount(0);
  await scenario.selectOption({ label: "Lỗi tải" });
  await expect(page.getByRole("alert")).toContainText("Không tải được tổng quan");
  await button(page, "Thử lại").click();
  await expect(link(page, /5 Văn bản/)).toBeVisible();
});

test("53 · J4 lọc, mở hồ sơ, sửa metadata và khai báo thử có thể hủy", async ({ page }) => {
  await enterLegal(page);
  await link(page, /5 Văn bản/).click();
  const list = page.getByRole("list", { name: "Hồ sơ văn bản" });
  await expect(list.getByRole("link")).toHaveCount(5);
  const query = field(page, "Tìm văn bản");
  await query.fill("đơn vị");
  await expect(list.getByRole("link")).toHaveCount(1);
  await expect(list).toContainText("04/QĐ-M");
  await select(page, "Trạng thái văn bản").selectOption({ label: "Có lỗi" });
  await expect(heading(page, "Không có văn bản phù hợp")).toBeVisible();
  await button(page, "Bỏ lọc").click();
  await select(page, "Trạng thái văn bản").selectOption({ label: "Đã sửa, chưa phát hành" });
  await expect(list.getByRole("link")).toHaveCount(1);
  await link(page, /01\/QĐ-M/).click();
  await expect(heading(page, "Quy chế sử dụng phòng hội thảo")).toBeVisible();
  await expect(page.getByText("Đang phục vụ", { exact: true })).toBeVisible();
  await expect(page.getByText("Đã sửa, chưa phát hành", { exact: true })).toBeVisible();
  await page.getByText("Lịch sử khai báo").click();
  await expect(page.getByText(/Lý do xóa mềm/)).toContainText("trùng số hiệu");
  const original = {
    "Số hiệu": "01/QĐ-M", "Trích yếu": "Quy chế sử dụng phòng hội thảo",
    "Cơ quan ban hành": "Hội đồng mẫu", "Ngày ban hành": "2025-08-01",
    "Ngày có hiệu lực": "2025-09-01",
  };
  await button(page, "Sửa metadata").click();
  await expectSampleDialog(page);
  for (const key of Object.keys(original)) await field(page, key).fill(key.startsWith("Ngày") ? "2026-10-10" : "Nội dung thử");
  await button(page, "Hủy").click();
  await expect(button(page, "Sửa metadata")).toBeFocused();
  await button(page, "Sửa metadata").click();
  for (const [key, value] of Object.entries(original)) await expect(field(page, key)).toHaveValue(value);
  await page.keyboard.press("Escape");
  await link(page, "Danh sách văn bản").click();
  await button(page, "Khai báo văn bản").click();
  await expectSampleDialog(page);
  await expect(page.getByRole("dialog")).toContainText("chưa chốt");
  await expect(page.locator('input[type="file"]')).toHaveCount(0);
  await select(page, "Tệp minh họa").selectOption({ label: "de-nghi-mau.pdf" });
  await field(page, "Số hiệu").fill("006/THỬ");
  await button(page, "Hủy").click();
  await button(page, "Khai báo văn bản").click();
  await expect(field(page, "Số hiệu")).toHaveValue("");
  await expect(select(page, "Tệp minh họa")).toHaveValue("");
  await button(page, "Hủy").click();
  await page.reload();
  await expect(list.getByRole("link")).toHaveCount(5);
});

test("53 · Phiên bản, chuyển tiếp và quan hệ vào ra có nguồn, đích, ngày, căn cứ", async ({ page }) => {
  await enterLegal(page);
  await link(page, /5 Văn bản/).click();
  await link(page, /01\/QĐ-M/).click();
  await expect(heading(page, "Phiên bản và hiệu lực")).toBeVisible();
  await expect(page.getByText("Từ 01/06/2026")).toBeVisible();
  await expect(page.getByText(/Điều 2 · Khoản 1/)).toContainText("trước 3 ngày");
  await button(page, "01/09/2025 – 31/05/2026").click();
  await expect(page.getByText(/Điều 2 · Khoản 1/)).toContainText("trước 5 ngày");
  await expect(page.getByText(/Điều khoản chuyển tiếp/)).toContainText("hồ sơ");
  const incoming = page.getByRole("list", { name: "Tác động vào" });
  const outgoing = page.getByRole("list", { name: "Quan hệ đi ra" });
  await expect(incoming).toContainText("02/QĐ-M");
  await expect(incoming).toContainText("Sửa đổi");
  await expect(incoming).toContainText("01/06/2026");
  await expect(incoming).toContainText("Đã xác minh");
  for (const type of ["Căn cứ", "Dẫn chiếu", "Thay thế", "Bãi bỏ"]) await expect(outgoing).toContainText(type);
  await expect(outgoing).toContainText("05/QĐ-M");
  await expect(outgoing).toContainText("Chưa xác minh");
  await button(page, "Khai báo quan hệ").click();
  await expectSampleDialog(page);
  await select(page, "Loại quan hệ").selectOption({ label: "Thay thế" });
  await field(page, "Căn cứ").fill("Chỉ thử");
  await field(page, "Ngày áp dụng").fill("2026-04-10");
  await shot(page, "relation-form");
  await button(page, "Hủy").click();
  await button(page, "Khai báo quan hệ").click();
  await expect(field(page, "Căn cứ")).toHaveValue("");
  await page.keyboard.press("Escape");
  await incoming.getByRole("link", { name: "02/QĐ-M" }).first().click();
  await expect(outgoing).toContainText("Sửa đổi");
  await expect(outgoing).toContainText("Thiếu đích quan hệ");
  await expect(outgoing.getByRole("link", { name: "Đối chiếu Điều 3" })).toBeVisible();
});

test("53 · Đối chiếu đúng nguồn, đề xuất và cơ cấu, hủy quyết định", async ({ page }) => {
  await enterLegal(page);
  await link(page, /Nguyên văn không khớp/).click();
  await expect(heading(page, "Nguyên văn không khớp")).toBeVisible();
  await expect(link(page, /01\/QĐ-M/)).toBeVisible();
  await expect(page.getByText(/Gửi phiếu trước 3 ngày/)).toBeVisible();
  await expect(page.getByText(/Gửi phiếu trước 5 ngày/)).toBeVisible();
  await shot(page, "mismatch");
  await link(page, "Tổng quan").click();
  await link(page, /7 Cảnh báo/).click();
  const list = page.getByRole("list", { name: "Mục đối chiếu" });
  await expect(list.getByRole("link")).toHaveCount(7);
  await link(page, /Thiếu nguồn/).click();
  await expect(page.getByText(/Không có tệp gốc/)).toBeVisible();
  await shot(page, "missing-source");
  await expect(button(page, "Xem trước chấp nhận")).toBeDisabled();
  await link(page, "Đối chiếu").click();
  await expect(list.getByRole("link")).toHaveCount(8);
  await link(page, /Chưa xác minh/).click();
  await expect(page.getByText(/Đối tượng.*Đơn vị/)).toBeVisible();
  await expect(page.getByText(/Điều kiện.*hội thảo/)).toBeVisible();
  await expect(page.getByText(/Bước.*đăng ký/)).toBeVisible();
  await link(page, "Đối chiếu").click();
  await link(page, /Đã xác minh/).click();
  await expect(button(page, "Xem trước chấp nhận")).toHaveCount(0);
  await link(page, "Văn bản").click();
  await link(page, /02\/QĐ-M/).click();
  await link(page, "Đối chiếu Điều 3").click();
  await expect(heading(page, "Thiếu đích quan hệ")).toBeVisible();
  await expect(page.getByText(/Thay thế mẫu phiếu/)).toBeVisible();
  await link(page, "Đối chiếu").click();
  await link(page, /Cơ cấu tổ chức/).click();
  await expect(heading(page, "Đề xuất chờ xác minh")).toBeVisible();
  await expect(page.getByText(/ADMIN.*gửi đề xuất/)).toBeVisible();
  await expect(page.getByText(/Đơn vị.*Ban hội trường/)).toBeVisible();
  const accept = button(page, "Xem trước chấp nhận");
  const reject = button(page, "Xem trước bác bỏ");
  await expect(accept).toBeDisabled();
  await expect(reject).toBeDisabled();
  await field(page, "Căn cứ bổ sung").fill("    ");
  await expect(accept).toBeDisabled();
  await field(page, "Căn cứ bổ sung").fill("Điều 1, bản mẫu");
  await accept.click();
  await expectSampleDialog(page);
  await expect(page.getByRole("dialog")).toContainText("Điều 1, bản mẫu");
  await button(page, "Hủy").click();
  await expect(field(page, "Căn cứ bổ sung")).toHaveValue("");
  await field(page, "Lý do bác bỏ").fill("Thiếu căn cứ chi tiết");
  await reject.click();
  await expectSampleDialog(page);
  await expect(page.getByRole("dialog")).toContainText("Thiếu căn cứ chi tiết");
  await page.keyboard.press("Escape");
  await expect(field(page, "Lý do bác bỏ")).toHaveValue("");
  await expect(heading(page, "Đề xuất chờ xác minh")).toBeVisible();
  await field(page, "Căn cứ bổ sung").fill("Bỏ nội dung này");
  await button(page, "Hủy nhập").click();
  await expect(field(page, "Căn cứ bổ sung")).toHaveValue("");
});

test("53 · J6 cùng danh sách, báo cáo, so sánh, chỉ Verified cho xem Approved", async ({ page }) => {
  await enterLegal(page);
  await link(page, /1 Release đang hoạt động/).click();
  await expect(heading(page, "GR-06")).toBeVisible();
  const approve = button(page, "Xem trước phê duyệt");
  await expect(approve).toHaveCount(0);
  const comparison = page.getByRole("region", { name: "Chênh lệch" });
  await select(page, "Bản mốc").selectOption("GR-07");
  await expect(comparison).toContainText("04/QĐ-M");
  await expect(comparison).toContainText("Quan hệ mới");
  await link(page, "Danh sách Graph Release").click();
  const list = page.getByRole("list", { name: "Các Graph Release" });
  const filter = select(page, "Trạng thái release");
  await filter.selectOption({ label: "Active" });
  await expect(list.getByRole("link")).toHaveCount(1);
  await expect(list).toContainText("GR-06");
  await filter.selectOption({ label: "Verified" });
  await link(page, /GR-07/).click();
  await expect(heading(page, "Báo cáo kiểm tra")).toBeVisible();
  await expect(page.getByText(/Toàn vẹn.*Đạt/)).toBeVisible();
  await expect(select(page, "Bản mốc")).toHaveValue("GR-06");
  const diff = page.getByRole("region", { name: "Chênh lệch" });
  for (const change of ["Văn bản mới", "Phiên bản mới", "Tác động mới", "Quan hệ bị mất"]) await expect(diff).toContainText(change);
  await expect(diff).toContainText("04/QĐ-M");
  const againstActive = await diff.textContent();
  await select(page, "Bản mốc").selectOption("GR-04");
  expect(await diff.textContent()).not.toBe(againstActive);
  await approve.click();
  await expectSampleDialog(page);
  await expect(page.getByRole("dialog")).toContainText("Verified → Approved");
  await shot(page, "approval");
  await button(page, "Hủy").click();
  await expect(approve).toBeFocused();
  await page.reload();
  await expect(heading(page, "GR-07")).toBeVisible();
  await expect(approve).toBeEnabled();
  for (const state of ["Failed", "Writing", "Approved", "Retired"]) {
    await link(page, "Graph Release").click();
    await select(page, "Trạng thái release").selectOption({ label: state });
    await list.getByRole("link").first().click();
    await expect(heading(page, "Điều kiện duyệt")).toBeVisible();
    await expect(approve).toHaveCount(0);
    await expect(page.getByText(/Không thể duyệt/)).toBeVisible();
    if (state === "Failed") await expect(page.getByText(/Thiếu đích.*Điều 3/)).toBeVisible();
  }
  await link(page, "Graph Release").click();
  await button(page, "Chạy Builder mẫu").click();
  await expectSampleDialog(page);
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Đang dựng");
  await button(page, "Xem mẫu thất bại").click();
  await expect(dialog).toContainText("Thất bại mẫu");
  await shot(page, "builder-failed");
  await button(page, "Xem mẫu thành công").click();
  await expect(dialog).toContainText("Thành công mẫu");
  await button(page, "Hủy").click();
  await expect(list.getByRole("link").filter({ hasText: "Active" })).toHaveCount(1);
  await expect(page.getByText(/đã duyệt|đã phê duyệt|kích hoạt|rollback/i)).toHaveCount(0);
});

test("53 · J5 chỉ một lượt, bốn nhóm lỗi, ghi chú và chuyển đầu mối cục bộ", async ({ page }) => {
  await enterLegal(page);
  await link(page, /2 Phản hồi chờ/).click();
  const queue = page.getByRole("list", { name: "Hàng đợi phản hồi" });
  await expect(queue.getByRole("link")).toHaveCount(2);
  await expect(select(page, "Trạng thái xử lý")).toHaveValue("Chờ xử lý");
  await expect(queue).toContainText("Pháp chế 01");
  await select(page, "Nhóm lỗi").selectOption({ label: "Lỗi truy xuất" });
  await expect(queue.getByRole("link")).toHaveCount(1);
  await link(page, /PH-102/).click();
  const shared = page.getByRole("region", { name: "Lượt được chia sẻ" });
  await expect(shared.locator("dt")).toHaveText(["Câu hỏi gốc", "Câu hỏi viết lại", "Câu trả lời", "Căn cứ", "release_id", "Ghi chú"]);
  await expect(shared.locator("dd")).toHaveCount(6);
  await expect(shared).toContainText("GR-06");
  await expect(shared.getByRole("link")).toHaveCount(0);
  await expect(page.getByRole("main")).not.toContainText(/hội thoại|memory|bộ nhớ|PH-103|@example/i);
  await expect(page.getByRole("main").locator('a[href*="chat"], a[href*="history"]')).toHaveCount(0);
  await expect(heading(page, "Lịch sử xử lý")).toBeVisible();
  const group = select(page, "Phân loại");
  const note = field(page, "Ghi chú xử lý");
  for (const label of ["Lỗi dữ liệu", "Lỗi truy xuất", "Lỗi diễn giải", "Ngoài phạm vi"]) {
    await group.selectOption({ label });
    await expect(group).toHaveValue(label);
  }
  await note.fill("Chỉ tồn tại trong bản xem thử");
  await select(page, "Chuyển đến").selectOption({ label: "ADMIN" });
  await button(page, "Xem trước chuyển đầu mối").click();
  await expectSampleDialog(page);
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("ADMIN");
  await expect(dialog).toContainText("Ngoài phạm vi");
  await expect(dialog).toContainText("Chỉ tồn tại trong bản xem thử");
  await shot(page, "handoff");
  await button(page, "Hủy").click();
  await expect(group).toHaveValue("Lỗi truy xuất");
  await expect(note).toHaveValue("");
  await note.fill("Không lưu");
  await button(page, "Hủy nhập").click();
  await expect(note).toHaveValue("");
  await note.fill("Xóa sau F5");
  await page.reload();
  await expect(note).toHaveValue("");
  await expect(shared.locator("dd")).toHaveCount(6);
  await link(page, "Phản hồi").click();
  await expect(queue.getByRole("link")).toHaveCount(3);
  await select(page, "Đầu mối").selectOption({ label: "ADMIN" });
  await expect(queue.getByRole("link")).toHaveCount(1);
  await expect(queue).toContainText("PH-101");
  await select(page, "Trạng thái xử lý").selectOption({ label: "Chờ xử lý" });
  await expect(heading(page, "Không có phản hồi phù hợp")).toBeVisible();
  await button(page, "Bỏ lọc").click();
  await expect(queue.getByRole("link")).toHaveCount(3);
});

test("53 · ADMIN dùng chung J5, J6, chế độ USER chặn cả sau F5", async ({ page }) => {
  const email = provision("ADMIN");
  await signInAndAccept(page, email);
  await link(page, "Pháp chế").click();
  await expect(heading(page, "Tổng quan pháp chế")).toBeVisible();
  await link(page, "Văn bản").click();
  await link(page, /01\/QĐ-M/).click();
  await expect(heading(page, "Quan hệ pháp lý")).toBeVisible();
  await link(page, "Đối chiếu").click();
  await link(page, /Cơ cấu tổ chức/).click();
  await expect(heading(page, "Đề xuất chờ xác minh")).toBeVisible();
  await link(page, "Graph Release").click();
  await link(page, /GR-07/).click();
  await expect(button(page, "Xem trước phê duyệt")).toBeEnabled();
  await page.goto("/#/legal/feedback/admin");
  await expect(select(page, "Đầu mối")).toHaveValue("ADMIN");
  await link(page, /PH-101/).click();
  await expect(heading(page, "Lượt được chia sẻ")).toBeVisible();
  await link(page, "Quản trị").click();
  await button(page, "Chuyển sang chế độ USER").click();
  await expect(link(page, "Pháp chế")).toHaveCount(0);
  await expect(link(page, "Quản trị")).toHaveCount(0);
  for (let i = 0; i < 2; i++) {
    const loaded = page.waitForResponse(response => response.url().endsWith("/api/v1/conversations"));
    await page.reload();
    await loaded;
    await expect(button(page, "Quay lại chế độ Quản trị")).toBeVisible();
    await expect(link(page, "Pháp chế")).toHaveCount(0);
  }
  await page.goBack();
  await expect(heading(page, "Khu vực đang ẩn")).toBeVisible();
  await page.goto("/#/legal/feedback/PH-101");
  await expect(heading(page, "Khu vực đang ẩn")).toBeVisible();
  await expect(page.getByRole("main")).not.toContainText(/PH-101|Lượt được chia sẻ|Dữ liệu mẫu/);
  await page.reload();
  await expect(heading(page, "Khu vực đang ẩn")).toBeVisible();
  await expect(link(page, "Pháp chế")).toHaveCount(0);
  await expect(page.getByRole("banner")).toContainText(email);
  await shot(page, "admin-user-mode");
  await button(page, "Quay lại chế độ Quản trị").click();
  await expect(page.getByRole("banner")).toContainText("Quản trị viên");
  await expect(page.getByRole("banner")).toContainText(email);
  await link(page, "Pháp chế").click();
  await expect(heading(page, "Tổng quan pháp chế")).toBeVisible();
});

test("53 · USER bị chặn trước khi tải fixture pháp chế", async ({ page }) => {
  const legalRequests: string[] = [];
  page.on("request", request => {
    if (/\/assets\/Legal-/.test(request.url())) legalRequests.push(request.url());
  });
  await signInAndAccept(page, provision("USER"));
  await expect(heading(page, "Hỏi đáp")).toBeVisible();
  await expect(link(page, "Pháp chế")).toHaveCount(0);
  for (const path of ["", "/documents/quy-che", "/review/co-cau", "/releases/GR-07", "/feedback/PH-101"]) {
    await page.goto("/#/legal" + path);
    await expect(denied(page)).toBeVisible();
    await expect(page.getByRole("main")).not.toContainText(/Dữ liệu mẫu|PH-101|01\/QĐ-M|GR-07|Đề xuất chờ xác minh/);
  }
  await page.reload();
  await expect(denied(page)).toBeVisible();
  await shot(page, "user-denied");
  expect(legalRequests).toEqual([]);
});

test("53 · LEGAL_OFFICER không có thao tác ADMIN và tuyến lạ không mở nhầm mục", async ({ page }) => {
  await enterLegal(page);
  await expect(link(page, "Quản trị")).toHaveCount(0);
  for (const path of ["", "/review", "/documents", "/releases", "/releases/GR-07", "/feedback"]) {
    await page.goto("/#/legal" + path);
    await expect(page.getByRole("main")).not.toContainText(/kích hoạt|rollback|quản lý tài khoản|cấu hình (model|mô hình)/i);
  }
  await page.goto("/#/legal/feedback/PH-101/history");
  await expect(heading(page, "Không tìm thấy mục này")).toBeVisible();
  await expect(heading(page, "Lượt được chia sẻ")).toHaveCount(0);
  await expect(page.getByRole("navigation", { name: "Nghiệp vụ pháp chế" }).locator('[aria-current="page"]')).toHaveCount(0);
  await page.goto("/#/legal//documents");
  await expect(heading(page, "Không tìm thấy mục này")).toBeVisible();
  await expect(heading(page, "Tổng quan pháp chế")).toHaveCount(0);
  await page.goto("/#/admin/accounts");
  await expect(denied(page)).toBeVisible();
});

test("53 · Bàn phím chuyển trang, trả focus, Tab, Enter và Escape", async ({ page }) => {
  await enterLegal(page);
  await link(page, "Tổng quan").focus();
  await page.keyboard.press("Tab");
  await expect(link(page, "Văn bản")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(heading(page, "Quản lý văn bản")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(button(page, "Khai báo văn bản")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(button(page, "Đóng")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(select(page, "Tệp minh họa")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(button(page, "Khai báo văn bản")).toBeFocused();
  await page.goBack();
  await expect(heading(page, "Tổng quan pháp chế")).toBeFocused();
});

for (const [width, height] of [[320, 720], [390, 844], [768, 1024], [820, 1180], [1024, 768], [1440, 900]]) {
  test("53 · Responsive và giảm chuyển động " + width, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await enterLegal(page);
    await page.setViewportSize({ width, height });
    const main = page.getByRole("main");
    const screens = [
      ["", "Tổng quan pháp chế", "dashboard"],
      ["/documents", "Quản lý văn bản", "documents"],
      ["/documents/quy-che", "Quan hệ pháp lý", "versions"],
      ["/review", "Đối chiếu và xác minh", "checks"],
      ["/review/co-cau", "Đề xuất chờ xác minh", "review"],
      ["/releases", "Graph Release", "releases"],
      ["/releases/GR-07", "So sánh hai release", "release"],
      ["/feedback", "Hàng đợi phản hồi", "queue"],
      ["/feedback/PH-102", "Lượt được chia sẻ", "feedback"],
    ];
    for (const [path, title, name] of screens) {
      if (path) await page.goto("/#/legal" + path);
      await expect(heading(page, title)).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      const overflow = await main.evaluate(element =>
        [document.documentElement, element, ...element.querySelectorAll<HTMLElement>("div, section, nav, ul, a, button, label, select")]
          .filter(el => el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1)
          .map(el => [el.tagName, el.className, el.clientWidth, el.scrollWidth]));
      expect(overflow, title).toEqual([]);
      expect(await main.evaluate(element => element.getAnimations({ subtree: true }).length)).toBe(0);
      if (width === 1440 || width === 390 || !path) await shot(page, name + "-" + width);
      if (name === "releases") {
        const row = link(page, /GR-08/);
        const id = await row.getByText(/^GR-08/).boundingBox();
        const area = await row.boundingBox();
        expect(id!.x - area!.x).toBeLessThan(60);
        expect(id!.y - area!.y).toBeLessThan(20);
      }
      if (name === "versions") {
        await heading(page, title).scrollIntoViewIfNeeded();
        if (width === 1440 || width === 390) await shot(page, "relations-" + width);
        await button(page, "Sửa metadata").click();
        const dialog = page.getByRole("dialog");
        await expect(dialog).toBeInViewport();
        expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
        await expect(button(page, "Hủy")).toBeInViewport();
        if (width === 1440 || width === 390) await shot(page, "metadata-" + width);
        await page.keyboard.press("Escape");
        await expect(button(page, "Sửa metadata")).toBeFocused();
      }
    }
    await field(page, "Ghi chú xử lý").fill("Thử ở " + width);
    await button(page, "Xem trước chuyển đầu mối").click();
    await expect(page.getByRole("dialog")).toContainText("Thử ở " + width);
    await button(page, "Hủy").click();
    await expect(field(page, "Ghi chú xử lý")).toHaveValue("");
  });
}

test("53 · Lỗi tải mô-đun có lối thoát và thử lại", async ({ page }) => {
  await signInAndAccept(page, provision("LEGAL_OFFICER"));
  const asset = /\/assets\/Legal-.*\.js$/;
  await page.route(asset, route => route.abort());
  await link(page, "Pháp chế").click();
  await expect(page.getByRole("alert")).toContainText("Không tải được khu vực pháp chế");
  await page.unroute(asset);
  await button(page, "Thử lại").click();
  await expect(heading(page, "Tổng quan pháp chế")).toBeVisible();
});

test("53 · Chặn tuyến kể cả khi trình duyệt chặn sessionStorage", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "sessionStorage", { get: () => { throw new DOMException("Storage blocked", "SecurityError"); } });
  });
  await signInAndAccept(page, provision("ADMIN"));
  await expect(heading(page, "Hỏi đáp")).toBeVisible();
  await link(page, "Quản trị").click();
  await button(page, "Chuyển sang chế độ USER").click();
  await page.goto("/#/legal/review/co-cau");
  await expect(heading(page, "Khu vực đang ẩn")).toBeVisible();
  await page.reload();
  await expect(heading(page, "Khu vực đang ẩn")).toBeVisible();
  await button(page, "Thoát chế độ USER").click();
  await expect(page.getByRole("heading", { level: 1, name: "Quản trị", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Tổng quan quản trị", exact: true })).toBeVisible();
});

test("53 · Điều hướng 320px đủ năm mục trên một hàng và chạm tới hàng đợi", async ({ page }) => {
  await enterLegal(page);
  await page.setViewportSize({ width: 320, height: 720 });
  const nav = page.getByRole("navigation", { name: "Nghiệp vụ pháp chế" });
  const rows = await nav.getByRole("link").evaluateAll(links => links.map(link => link.getBoundingClientRect()));
  expect(rows).toHaveLength(5);
  expect(rows.every(item => item.top === rows[0].top && item.width >= 44 && item.height >= 44)).toBe(true);
  await link(page, "Phản hồi").click();
  await expect(heading(page, "Hàng đợi phản hồi")).toBeInViewport();
  await link(page, /PH-103/).click();
  await expect(heading(page, "Lượt được chia sẻ")).toBeInViewport();
});

test("53 · Căn cứ từng quan hệ khớp nguồn và tách đề xuất khác cùng văn bản", async ({ page }) => {
  await enterLegal(page);
  await link(page, /5 Văn bản/).click();
  await link(page, /01\/QĐ-M/).click();
  const outgoing = page.getByRole("list", { name: "Quan hệ đi ra" });
  const cites = outgoing.getByRole("listitem").filter({ hasText: "Dẫn chiếu" });
  await expect(cites).toContainText("05/QĐ-M");
  await cites.getByRole("link", { name: /Đối chiếu/ }).click();
  await expect(page.getByRole("blockquote")).toContainText("05/QĐ-M");
  await expect(page.getByText(/Dẫn chiếu.*01\/QĐ-M.*05\/QĐ-M/)).toBeVisible();
  await expect(page.getByText(/Đối tượng.*Đơn vị/)).toHaveCount(0);
  await link(page, "Văn bản").click();
  await link(page, /04\/QĐ-M/).click();
  const unknown = outgoing.getByRole("listitem").filter({ hasText: "Chưa phân loại" });
  await expect(unknown).toContainText("Chưa xác minh");
  await unknown.getByRole("link", { name: /Đối chiếu/ }).click();
  await expect(heading(page, "Cạnh nguồn chưa phân loại")).toBeVisible();
  await expect(page.getByRole("blockquote")).toContainText("01/QĐ-M");
  await expect(page.getByText(/ADMIN.*gửi đề xuất/)).toHaveCount(0);
  await expect(button(page, "Xem trước chấp nhận")).toBeDisabled();
});
