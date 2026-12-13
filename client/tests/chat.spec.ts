import { expect, type Page } from "@playwright/test";
import { enterAccount, password, provision, signIn, signInAndAccept, test } from "./browser";

const input = (page: Page) => page.getByRole("textbox", { name: "Câu hỏi" });
const thread = (page: Page) => page.getByRole("log", { name: "Tin nhắn" });
async function openChat(page: Page, email: string) {
  await signInAndAccept(page, email);
  await expect(input(page)).toBeVisible();
}

test("Hỏi, nhận SSE và đọc lại đúng hội thoại", async ({ page, email }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openChat(page, email);
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeDisabled();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/chat-empty.png" });
  await page.getByRole("button", { name: "Trợ lý làm được gì?" }).click();
  await expect(input(page)).toHaveValue("Trợ lý làm được gì?");
  const sse = page.waitForResponse(r => r.url().endsWith("/events"));
  await input(page).press("Enter");
  const response = await sse;
  expect(response.headers()["content-type"]).toContain("text/event-stream");
  expect(await response.request().headerValue("authorization")).toMatch(/^Bearer /);
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await input(page).fill("Tôi được nghỉ phép bao nhiêu ngày?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
  const saved = await thread(page).innerText();
  await page.reload();
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
  expect(await thread(page).innerText()).toEqual(saved);
  await page.screenshot({ path: "test-results/chat-desktop.png" });
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await expect(thread(page)).toHaveCount(0);
  await page.getByRole("navigation").getByText("Trợ lý làm được gì?").click();
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
});


test("Đọc tin nhắn an toàn trên tablet và điện thoại", async ({ page, email }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openChat(page, email);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/chat-mobile-empty.png" });
  await expect(input(page)).toHaveAttribute("maxlength", "2000");
  await input(page).fill("Xin chào!");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.screenshot({ path: "test-results/chat-mobile.png" });
  await page.getByRole("button", { name: "Danh sách hội thoại" }).click();
  await expect(page.getByRole("navigation")).toBeVisible();
  await page.screenshot({ path: "test-results/chat-drawer.png" });
  await page.keyboard.press("Escape");
  await input(page).fill("Dự báo thời tiết hôm nay?");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Ngoài phạm vi hỗ trợ");
  await page.setViewportSize({ width: 820, height: 1180 });
  await page.screenshot({ path: "test-results/chat-tablet.png" });
  const text = '<img src=x onerror="alert(1)"> [mở](javascript:alert(1))';
  await input(page).fill(text);
  await input(page).press("Shift+Enter");
  await expect(input(page)).toHaveValue(text + "\n");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
  await page.reload();
  await expect(thread(page)).toContainText(text);
  await expect(thread(page).locator("img, a, script")).toHaveCount(0);
  for (const [width, height] of [[1440, 900], [1024, 768], [820, 1180], [768, 1024], [390, 844], [320, 640]]) {
    await page.setViewportSize({ width, height });
    await expect(input(page)).toBeInViewport();
    await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeInViewport();
    expect(await thread(page).evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
});


test("Mất SSE chỉ tải lại lịch sử, không gửi lại câu hỏi", async ({ page, email }) => {
  await openChat(page, email);
  const posts: string[] = [];
  page.on("request", request => {
    if (request.method() === "POST" && request.url().endsWith("/messages")) posts.push(request.url());
  });
  await page.route("**/runs/*/events", async route => {
    await route.fetch();
    await route.abort();
  });
  await input(page).fill("Trợ lý làm được gì?");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Mất kết nối");
  await expect(thread(page)).not.toContainText("Đại học Cần Thơ");
  await page.screenshot({ path: "test-results/chat-offline.png" });
  await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  expect(posts).toHaveLength(1);
});

test("Gửi lại sau khi mất phản hồi 202 giữ cùng khóa và chỉ một lượt", async ({ page, email }) => {
  await openChat(page, email);
  const keys: string[] = [];
  await page.route("**/conversations/*/messages", async route => {
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length !== 1) return route.continue();
    expect((await route.fetch()).status()).toBe(202);
    await route.abort();
  });
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await expect(input(page)).toHaveValue("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  expect(keys[0]).toBeTruthy();
  expect(keys).toEqual([keys[0], keys[0]]);
  await page.reload();
  await expect(thread(page).getByRole("article")).toHaveCount(2);
});

test("Đổi tài khoản khi làm mới không gửi câu hỏi cho chủ mới", async ({ page, context, email }) => {
  await openChat(page, email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  const replacement = provision();
  const login = await context.request.post("/api/v1/auth/login", {
    headers: { Origin: "https://localhost:9443", "X-CTU-Client": "web" },
    data: { email: replacement, password },
  });
  expect(login.ok()).toBeTruthy();
  await input(page).fill("Câu hỏi riêng");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Tài khoản đã thay đổi");
  await expect(thread(page)).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Tôi đồng ý" }).click();
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await expect(input(page)).toHaveValue("");
});


test("Tải lại giữ đúng hội thoại đã chọn kể cả khi có lượt mới hơn", async ({ page, email }) => {
  await openChat(page, email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await input(page).fill("Điều 2 quy định gì?");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
  await page.getByRole("navigation").getByText("Xin chào").click();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.reload();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await expect(thread(page)).not.toContainText("Điều 2");
});

test("Lỗi proxy trả HTML hoặc thân rỗng trên SSE không lộ SyntaxError", async ({ page, email }) => {
  await openChat(page, email);
  for (const [index, body] of ["", "<html><body>502 Bad Gateway</body></html>"].entries()) {
    await page.route("**/runs/*/events", async route => {
      await route.fulfill({ status: 502, contentType: "text/html", body });
    }, { times: 1 });
    await input(page).fill("Xin chào");
    await input(page).press("Enter");
    const alert = page.getByRole("alert");
    await expect(alert).toContainText("Không thể kết nối");
    await expect(alert).not.toContainText("SyntaxError");
    await expect(alert).not.toContainText("Unexpected");
    await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
    await expect(thread(page).getByRole("article")).toHaveCount((index + 1) * 2);
  }
});

test("Lượt cũ bị kẹt running không khóa vĩnh viễn ô nhập chat", async ({ page, email }) => {
  await openChat(page, email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.route("**/conversations/*/messages", async route => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    const rows = await response.json();
    rows[0].execution = "running";
    await route.fulfill({ response, json: rows });
  }, { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Lượt hỏi đang xử lý");
  await expect(input(page)).toBeEditable();
  await input(page).fill("Cho tôi hỏi thời tiết hôm nay");
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeEnabled();
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Ngoài phạm vi hỗ trợ");
});

test("Đăng xuất xóa history.state để tài khoản sau tự chọn hội thoại", async ({ page, email }) => {
  const peer = provision();
  await openChat(page, peer);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  await openChat(page, email);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await page.getByRole("button", { name: "Hồ sơ cá nhân" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(signIn(page)).toBeVisible();
  expect(await page.evaluate(() => history.state)).toBeNull();
  await enterAccount(page, peer);
  await expect(thread(page)).toHaveCount(0);
  await page.getByRole("navigation").getByRole("button", { name: "Xin chào" }).click();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
});
