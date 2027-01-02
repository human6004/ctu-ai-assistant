import { expect, type Page } from "@playwright/test";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { requestFailed, enterAccount, enterAndAccept, provision, signInAndAccept, test } from "./browser";

// Check the selected ID against actual message requests, without requiring
// the product to persist an account's UUID in session history.
async function selectedConversation(page: Page) {
  const state = await page.evaluate(() => history.state);
  expect(state?.conversation).toBeUndefined();
  expect(state?.chatView).toBeTruthy();
  const ids = (await page.requests()).map(request =>
    new URL(request.url()).pathname.match(/^\/api\/v1\/conversations\/([^/]+)\/messages$/)?.[1]);
  const id = ids.find(id => id && createHash("sha256").update(state.chatView + ":" + id).digest("base64") === state.chatMatch);
  if (!id) throw Error("Mục đang mở không khớp hội thoại đã gửi hoặc đọc");
  expect(JSON.stringify(state)).not.toContain(id);
  return id;
}

async function reloadWithoutKey(page: Page) {
  await page.route("**/api/v1/me/session-key", route => route.abort());
  await page.reload();
}

async function openUser(page: Page) {
  const email = provision("USER");
  await page.setViewportSize({ width: 1440, height: 900 });
  await signInAndAccept(page, email);
  await expect(page.getByText("Xin chào Anh/Chị!")).toBeVisible();
  return email;
}

async function ask(page: Page, question: string, response: string) {
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill(question);
  await input.press("Enter");
  await expect(page.getByRole("log").getByRole("article").last()).toContainText(response);
  await expect(input).toBeEditable();
}

test("Tiến trình đúng từng lượt SSE, không thêm bước kiểm chứng khi nguồn chưa sẵn sàng", async ({ page }) => {
  await openUser(page);
  await page.route("**/runs/*/events", async route => {
    await expect(page.getByRole("status")).toContainText("Đang chờ Trợ lý");
    await expect(page.getByRole("button", { name: "Dừng" })).toBeEnabled();
    await route.continue();
  }, { times: 1 });
  await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
  const reply = page.getByRole("log").getByRole("article").last();
  await expect(reply.getByLabel("Xem tiến trình")).toHaveCount(0);
  await ask(page, "Tôi được nghỉ phép bao nhiêu ngày?", "chưa thể kiểm tra căn cứ");
  await expect(reply).not.toContainText(/UNAVAILABLE|Graph Release|Xem tiến trình/);
  await expect(reply).toContainText("Nguồn hoặc mô hình chưa sẵn sàng");
  await expect(page.getByRole("log")).not.toContainText(/Dữ liệu mẫu|Trích dẫn mẫu/);
});

function trackApi(page: Page) {
  const requests: string[] = [];
  page.on("request", request => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith("/api/")) requests.push(`${request.method()} ${path}`);
  });
  return requests;
}

function expectOneConversationAndMessage(requests: string[], id: string) {
  expect(requests.filter(req => req.startsWith("POST /api/v1/conversations"))).toEqual([
    "POST /api/v1/conversations", "POST /api/v1/conversations/" + id + "/messages",
  ]);
}

test("Báo sai chỉ gửi lượt được chọn sau xác nhận và xóa cùng hội thoại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
  await ask(page, "Tôi đi công tác 3 ngày", "chưa thể kiểm tra căn cứ");
  const report = page.getByRole("log").getByRole("button").filter({ hasText: "Báo sai" });
  await expect(report).toHaveCount(2);
  await expect(report).toHaveText(["Báo sai", "Báo sai"]);
  await expect(report.first()).toHaveAccessibleName("Báo sai");
  await expect(report.last()).toHaveAccessibleName("Báo sai");
  const requests = trackApi(page);
  await report.first().press("Enter");
  const dialog = page.getByRole("dialog", { name: "Báo sai câu trả lời" });
  await expect(dialog).toContainText("Trợ lý làm được gì?");
  await expect(dialog).toContainText("Đại học Cần Thơ");
  await expect(dialog).not.toContainText("công tác 3 ngày");
  await expect(dialog).toContainText("Người xử lý chỉ được xem câu hỏi");
  await dialog.getByLabel("Ghi chú").fill("Cần kiểm tra");
  await expect(dialog.getByLabel("Lý do")).toHaveValue("");
  await page.keyboard.press("Escape");
  await expect(report.first()).toBeFocused();
  await report.last().click();
  await expect(dialog.getByLabel("Ghi chú")).toHaveValue("");
  await expect(dialog).not.toContainText("Trợ lý làm được gì?");
  await dialog.getByRole("button", { name: "Hủy" }).click();
  expect(requests).toEqual([]);
  await page.reload();
  await report.last().click();
  await expect(dialog).toContainText("Tôi đi công tác 3 ngày");
  await expect(dialog).toContainText("chưa thể kiểm tra căn cứ");
  await expect(dialog).not.toContainText("Trợ lý làm được gì?");
  await expect(dialog.getByRole("button", { name: "Hủy" })).toBeInViewport({ ratio: 1 });
  await dialog.getByLabel("Lý do").selectOption("citation");
  await dialog.getByLabel("Ghi chú").fill("Kiểm tra căn cứ");
  const sent = page.waitForRequest("**/runs/*/feedback");
  await dialog.getByRole("button", { name: "Gửi phản hồi" }).click();
  expect((await sent).postDataJSON()).toEqual({reason:"citation", note:"Kiểm tra căn cứ"});
  await expect(dialog.getByRole("status")).toHaveText("Đã gửi phản hồi.");
  await dialog.getByRole("button", {name:"Đóng"}).click();
  await expect(page.getByText("Phản hồi gần nhất · Đã gửi")).toBeVisible();
  await go(page,"Lịch sử");
  await page.locator(".history-options summary").click();
  const remove = page.getByRole("button", {name:"Xóa hội thoại"});
  await remove.click();
  await page.keyboard.press("Escape");
  await remove.click();
  await page.getByRole("button", {name:"Xóa vĩnh viễn"}).click();
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
});

test("Báo sai tại B rồi Back về A đóng phản hồi, Forward không trộn lượt", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const a = await selectedConversation(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  const b = await selectedConversation(page);
  expect(b).not.toBe(a);
  const requests = trackApi(page);
  const report = page.getByRole("button", { name: "Báo sai" });
  const dialog = page.getByRole("dialog", { name: "Báo sai câu trả lời" });
  async function checkB() {
    await report.click();
    await expect(dialog.locator("dd").first()).toHaveText("Nghỉ phép");
    await expect(dialog.locator("dd").nth(1)).toContainText("chưa thể kiểm tra căn cứ");
    await expect(dialog).not.toContainText("Xin chào");
    await expect(dialog.getByLabel("Lý do")).toHaveValue("");
  }
  await checkB();
  await dialog.getByLabel("Ghi chú").fill("Ghi chú B");
  expect(requests).toEqual([]);
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(dialog).toHaveCount(0);
  expect(await selectedConversation(page)).toBe(a);
  await report.click();
  await expect(dialog.locator("dd").first()).toHaveText("Xin chào");
  await expect(dialog.locator("dd").nth(1)).toContainText("Đại học Cần Thơ");
  await expect(dialog.getByLabel("Ghi chú")).toHaveValue("");
  await expect(dialog).not.toContainText("Nghỉ phép");
  await page.keyboard.press("Escape");
  await page.goForward();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  await expect(dialog).toHaveCount(0);
  expect(await selectedConversation(page)).toBe(b);
  await checkB();
  await expect(dialog.getByLabel("Ghi chú")).toHaveValue("");
  expect(requests).toEqual([
    "GET /api/v1/conversations/" + a + "/messages",
    "GET /api/v1/conversations/" + b + "/messages",
  ]);
});

async function expectSavedConversation(page: Page, id: string, running = false) {
  await expect(page).toHaveURL(/#\/chat$/);
  const log = page.getByRole("log");
  await expect(log.getByRole("article")).toHaveText(
    running ? [/Nghỉ phép/] : [/Nghỉ phép/, /chưa thể kiểm tra căn cứ/],
  );
  await expect(log).not.toContainText("Xin chào");
  await expect(page.getByRole("navigation").locator('button[aria-current="true"]')).toHaveText("Nghỉ phép");
  expect(await selectedConversation(page)).toBe(id);
}

const go = (page: Page, name: string) =>
  page.getByRole("navigation").getByRole("link", { name, exact: true }).click();

async function loseFirstResponse(page: Page) {
  await page.route("**/conversations/*/messages", async route => {
    expect(route.request().method()).toBe("POST");
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  }, { times: 1 });
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Nghỉ phép");
  await input.press("Enter");
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await expect(input).toHaveValue("Nghỉ phép");
}

test("Mất phản hồi 202 ở lượt đầu vẫn tìm thấy bản lưu trong Lịch sử", async ({ page }) => {
  await openUser(page);
  const requests = trackApi(page);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/v1/conversations", async route => {
    if (route.request().method() === "GET") await gate;
    await route.continue();
  });
  try {
    await loseFirstResponse(page);
    await expect(page.getByRole("navigation").getByText("Chưa có hội thoại nào.")).toHaveCount(0);
    await go(page, "Lịch sử");
    await expect(page.getByRole("heading", { name: "Hội thoại của tôi" })).toBeVisible();
    expect(requests).toContain("GET /api/v1/conversations");
    await expect(page.getByRole("status")).toContainText("Đang tải lịch sử");
    await expect(page.getByText("Chưa có hội thoại nào.")).toHaveCount(0);
  } finally {
    release();
  }
  await expect(page.getByRole("listitem")).toHaveText([/Nghỉ phép/]);
  await expect(page.getByText("Chưa có hội thoại nào.")).toHaveCount(0);
  await page.getByRole("main").getByRole("button", { name: /Nghỉ phép/ }).click();
  await expect(page.getByRole("log").getByRole("article")).toHaveCount(2);
  expect(requests.filter(req => req.startsWith("POST "))).toHaveLength(2);
});

test("Review52 E4 Mất phản hồi 202 và lỗi tải danh sách khi Forward, thử lại đọc đúng B", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const requests = trackApi(page);
  let failed = 0;
  await page.route("**/api/v1/conversations", route => {
    if (route.request().method() === "GET" && failed < 2) {
      failed++;
      return route.abort();
    }
    return route.continue();
  });
  await loseFirstResponse(page);
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).toBeEditable();
  const b = await selectedConversation(page);
  expect(b).toBeTruthy();
  await page.goBack();
  const log = page.getByRole("log");
  await expect(log).toContainText("Xin chào");
  await page.goForward();
  expect(failed).toBeGreaterThan(0);
  expect(await selectedConversation(page)).toBe(b);
  await expect(log).toContainText("Nghỉ phép");
  await expect(log).not.toContainText("Xin chào");
  await expect(page.getByRole("navigation").locator('button[aria-current="true"]')).toHaveText("Nghỉ phép");
  expect(await selectedConversation(page)).toBe(b);
  expectOneConversationAndMessage(requests, b);
});

test("Mất phản hồi 202 rồi Back, Forward và F5 vẫn mở đúng hội thoại, không gửi lại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const selected = () => selectedConversation(page);
  const a = await selected();
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const requests = trackApi(page);
  await loseFirstResponse(page);
  const b = await selected();
  expect(b).toBeTruthy();
  expect(b).not.toBe(a);
  const log = page.getByRole("log");
  const current = page.getByRole("navigation").locator('button[aria-current="true"]');
  async function checkB() {
    await expect(log).toContainText("Nghỉ phép");
    await expect(log).toContainText("chưa thể kiểm tra căn cứ");
    await expect(log).not.toContainText("Xin chào");
    await expect(log.getByRole("article")).toHaveCount(2);
    await expect(current).toHaveText("Nghỉ phép");
    expect(await selected()).toBe(b);
  }
  for (let turn = 0; turn < 2; turn++) {
    await page.goBack();
    await expect(log).toContainText("Xin chào");
    await expect(current).toHaveText("Xin chào");
    expect(await selected()).toBe(a);
    const before = requests.length;
    await page.goForward();
    await checkB();
    expect(requests.slice(before)).toContain("GET /api/v1/conversations/" + b + "/messages");
  }
  await page.reload();
  await checkB();
  expectOneConversationAndMessage(requests, b);
});

async function sendDuringCreation(page: Page, navigate: () => Promise<void>) {
  const path = "**/api/v1/conversations";
  await page.route(path, async route => {
    expect(route.request().method()).toBe("POST");
    const response = await route.fetch().catch(requestFailed);
    expect(response.status()).toBe(201);
    await navigate();
    await route.fulfill({ response });
  }, { times: 1 });
  const creation = page.waitForResponse(path);
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Nghỉ phép");
  await input.press("Enter");
  const response = await creation;
  const created: string = (await response.json()).conversation_id;
  expect(created).toBeTruthy();
  return created;
}

async function chooseAfterKeyLoss(page: Page) {
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await expect(page.getByRole("log")).toHaveCount(0);
  await page.getByRole("navigation").getByRole("button",{name:"Nghỉ phép"}).click();
}

for (const { timing, early, reloadHistory } of [
  { timing: "trước khi tạo xong", early: true, reloadHistory: false },
  { timing: "sau khi tạo xong", early: false, reloadHistory: false },
  { timing: "sau khi tạo xong và F5 ở Lịch sử", early: false, reloadHistory: true },
]) {
  test(`Sang Lịch sử khi POST đang chờ, Back ${timing} và F5 ở Hỏi đáp`, async ({ page }) => {
    await openUser(page);
    await go(page, "Hỏi đáp");
    await expect(page).toHaveURL(/#\/chat$/);
    await ask(page, "Xin chào", "Đại học Cần Thơ");
    await page.getByRole("button", { name: "Hội thoại mới" }).click();
    const requests = trackApi(page);
    const created = await sendDuringCreation(page, async () => {
      await go(page, "Lịch sử");
      await expect(page.getByRole("heading", { name: "Hội thoại của tôi" })).toBeVisible();
      if (early) {
        await page.goBack();
        await expect(page.getByRole("status")).toContainText("Đang tạo hội thoại");
      }
    });
    const input = page.getByRole("textbox", { name: "Câu hỏi" });
    if (!early) {
      const results = page.getByRole("main").getByRole("listitem");
      await expect(results).toHaveText([/Nghỉ phép/, /Xin chào/]);
      await expect(results.first().getByRole("button", { name: /^Nghỉ phép/ })).toBeEnabled();
      if (reloadHistory) {
        await reloadWithoutKey(page);
        await expect(results).toHaveText([/Nghỉ phép/, /Xin chào/]);
      }
      await page.goBack();
    }
    async function checkCreated() {
      await expectSavedConversation(page, created);
      await expect(input).toBeEditable();
    }
    if (reloadHistory) await chooseAfterKeyLoss(page);
    await checkCreated();
    await page.reload();
    await checkCreated();
    expectOneConversationAndMessage(requests, created);
  });
}

for (const early of [true, false]) {
  test(`Về Hỏi đáp bằng menu ${early ? "trước" : "sau"} 201 không mất lượt hay mang khóa qua Lịch sử`, async ({ page }) => {
    await openUser(page);
    const requests = trackApi(page);
    const stream = page.waitForResponse("**/runs/*/events");
    const id = await sendDuringCreation(page, async () => {
      await go(page, "Lịch sử");
      expect(await page.evaluate(() => history.state?.creationKey)).toBeUndefined();
      if (early) await go(page, "Hỏi đáp");
    });
    await (await stream).finished();
    if (!early) await go(page, "Hỏi đáp");
    await expectSavedConversation(page, id);
    await page.goBack();
    await expect(page).toHaveURL(/#\/history$/);
    await page.goBack();
    await expect(page.getByRole("log")).toContainText("Nghỉ phép");
    await page.goForward();
    await page.goForward();
    await expectSavedConversation(page, id);
    await page.reload();
    await expectSavedConversation(page, id);
    expectOneConversationAndMessage(requests, id);
  });
}

test("F5 tại Tài khoản sau POST chờ rồi Back cần chọn lại đúng B", async ({ page }) => {
  await openUser(page);
  await go(page, "Hỏi đáp");
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const requests = trackApi(page);
  const account = page.getByRole("main").getByRole("button", { name: "Đăng xuất" });
  const stream = page.waitForResponse("**/runs/*/events");
  const b = await sendDuringCreation(page, async () => {
    await go(page, "Tài khoản");
    await expect(account).toBeVisible();
  });
  expect(await (await stream).finished()).toBeNull();
  await reloadWithoutKey(page);
  await expect(account).toBeVisible();
  expect(requests.filter(req => req === "GET /api/v1/conversations")).toEqual([]);
  await page.goBack();
  await chooseAfterKeyLoss(page);
  await expectSavedConversation(page, b);
  expect(requests).toContain("GET /api/v1/conversations/" + b + "/messages");
  expectOneConversationAndMessage(requests, b);
});

test("F5 tại A trước Forward yêu cầu chọn lại B khi thiếu khóa", async ({ page }) => {
  await openUser(page);
  await go(page, "Hỏi đáp");
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const selected = () => selectedConversation(page);
  const a = await selected();
  expect(a).toBeTruthy();
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const requests = trackApi(page);
  const accepted = page.waitForResponse(response =>
    response.request().method() === "POST" && response.url().endsWith("/messages"));
  const b = await sendDuringCreation(page, async () => {
    await page.goBack();
    expect(await selected()).toBe(a);
  });
  expect(b).not.toBe(a);
  expect((await accepted).status()).toBe(202);
  const nav = page.getByRole("navigation");
  const current = nav.locator('button[aria-current="true"]');
  const log = page.getByRole("log");
  async function checkA() {
    await expect(nav.getByRole("button", { name: "Nghỉ phép" })).toBeEnabled();
    await expect(log.getByRole("article")).toHaveText([/Xin chào/, /Đại học Cần Thơ/]);
    await expect(current).toHaveText("Xin chào");
    expect(await selected()).toBe(a);
  }
  await checkA();
  await reloadWithoutKey(page);
  await checkA();
  const before = requests.length;
  await page.route("**/api/v1/conversations/" + b + "/messages", async route => {
    expect(route.request().method()).toBe("GET");
    await expect(log).toHaveCount(0);
    await expect(current).toHaveText("Nghỉ phép");
    expect(await selected()).toBe(b);
    await route.continue();
  }, { times: 1 });
  await page.goForward();
  await chooseAfterKeyLoss(page);
  await expectSavedConversation(page, b);
  expect(requests.slice(before)).toContain("GET /api/v1/conversations/" + b + "/messages");
  await page.reload();
  await expectSavedConversation(page, b);
  await page.goBack();
  await checkA();
  await page.goForward();
  await expectSavedConversation(page, b);
  expectOneConversationAndMessage(requests, b);
});

for (const { title, backTwice } of [
  { title: "F5 trước A rồi Forward qua A đến B yêu cầu chọn lại khi mất liên kết", backTwice: false },
  { title: "Back hai lần trước 201, Forward qua A rồi F5 tại A trước Forward đến B", backTwice: true },
]) {
  test(title, async ({ page }) => {
    await openUser(page);
    await go(page, "Hỏi đáp");
    await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
    const selected = () => selectedConversation(page);
    const x = await selected();
    const create = page.getByRole("button", { name: "Hội thoại mới" });
    await create.click();
    await ask(page, "Xin chào", "Đại học Cần Thơ");
    const a = await selected();
    await create.click();
    const requests = trackApi(page);
    const b = await sendDuringCreation(page, async () => {
      await page.goBack();
      expect(await selected()).toBe(a);
      if (backTwice) {
        await page.goBack();
        expect(await selected()).toBe(x);
      }
    });
    const log = page.getByRole("log");
    await expect(page.getByRole("navigation").getByRole("button", { name: "Nghỉ phép" })).toBeEnabled();
    if (!backTwice) {
      await expect(log).toContainText("Xin chào");
      await page.goBack();
    }
    await expect(log).toContainText("Trợ lý làm được gì?");
    if (!backTwice) {
      await reloadWithoutKey(page);
      await expect(log).toContainText("Trợ lý làm được gì?");
    }
    await page.goForward();
    await expect(log).toContainText("Xin chào");
    if (backTwice) {
      await reloadWithoutKey(page);
      await expect(log).toContainText("Xin chào");
    }
    expect(await selected()).toBe(a);
    await page.goForward();
    await chooseAfterKeyLoss(page);
    await expectSavedConversation(page, b);
    expectOneConversationAndMessage(requests, b);
  });
}

test("Back khi POST tạo hội thoại đang chờ không ghi đè lựa chọn vừa khôi phục", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const saved = await selectedConversation(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const requests = trackApi(page);
  const created = await sendDuringCreation(page, async () => {
    await page.goBack();
    expect(await selectedConversation(page)).toBe(saved);
  });
  const recent = page.getByRole("navigation");
  await expect(recent.getByRole("button", { name: "Nghỉ phép" })).toBeEnabled();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(recent.locator('button[aria-current="true"]')).toHaveText("Xin chào");
  expect(await selectedConversation(page)).toBe(saved);
  await page.goForward();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  await expect(recent.locator('button[aria-current="true"]')).toHaveText("Nghỉ phép");
  expect(await selectedConversation(page)).toBe(created);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  expect(await selectedConversation(page)).toBe(created);
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(await selectedConversation(page)).toBe(saved);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(requests.filter(req => req === "POST /api/v1/conversations")).toHaveLength(1);
  expect(requests.filter(req => req.startsWith("POST ") && req.endsWith("/messages"))).toHaveLength(1);
});

test("Thử lại danh sách không xóa cảnh báo mất SSE của hội thoại hiện tại", async ({ page }) => {
  await openUser(page);
  await page.route("**/api/v1/conversations", route => route.abort(), { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Không thể tải hội thoại");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await page.route("**/runs/*/events", async route => {
    await route.fetch().catch(requestFailed);
    await route.abort();
  }, { times: 1 });
  const requests = trackApi(page);
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Xin chào");
  await input.press("Enter");
  await expect(page.getByRole("alert")).toContainText("Mất kết nối");
  await go(page, "Lịch sử");
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await go(page, "Hỏi đáp");
  await expect(page.getByRole("alert")).toContainText("Mất kết nối");
  await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  expect(requests.filter(req => req.startsWith("POST ") && req.endsWith("/messages"))).toHaveLength(1);
});

test("Đổi tài khoản không dùng liên kết tạo muộn của chủ cũ khi Back về A", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const a = await selectedConversation(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const b = await sendDuringCreation(page, async () => {
    await page.goBack();
    expect(await selectedConversation(page)).toBe(a);
  });
  await expect(page.getByRole("navigation").getByRole("button", { name: "Nghỉ phép" })).toBeEnabled();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  const requests = trackApi(page);
  await enterAndAccept(page, provision("USER"));
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).toBeEditable();
  expect(await page.evaluate(() => JSON.stringify(history.state))).not.toContain(b);
  await expect(page.getByRole("log")).toHaveCount(0);
  await page.reload();
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await expect(page.getByRole("log")).toHaveCount(0);
  expect(requests.filter(request => request.includes(a) || request.includes(b))).toEqual([]);
});

test("Chọn lại Hỏi đáp ở đường dẫn gốc rồi F5 giữ hội thoại đã xác minh", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const id = await selectedConversation(page);
  await go(page, "Hỏi đáp");
  await expect(page).toHaveURL(/#\/chat$/);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(await selectedConversation(page)).toBe(id);
});

test("Back khớp hội thoại đã xác minh dù GET danh sách tiếp theo bị lỗi", async ({ page }) => {
  await openUser(page);
  const created = page.waitForResponse(r => r.url().endsWith("/conversations") && r.status() === 201);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const id = (await (await created).json()).conversation_id;
  await page.route("**/api/v1/conversations", route => route.abort(), { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Không thể tải hội thoại");
  await go(page, "Lịch sử");
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByRole("main").getByRole("button", { name: /Xin chào/ })).toBeEnabled();
  const requests = trackApi(page);
  await page.route("**/api/v1/conversations", route => route.abort());
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(requests).toEqual(["GET /api/v1/conversations/" + id + "/messages"]);
});

test("F5 lần hai sau lỗi danh sách vẫn xác minh đúng hội thoại mà không lưu UUID chưa kiểm", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const id = await selectedConversation(page);
  expect(id).toBeTruthy();
  const requests = trackApi(page);
  await page.route("**/api/v1/conversations", route => route.abort(), { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Không thể tải hội thoại");
  expect(await page.evaluate(() => JSON.stringify(history.state))).not.toContain(id);
  expect(requests.some(path => path.includes(id))).toBe(false);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(await selectedConversation(page)).toBe(id);
  expect(requests.filter(path => path.endsWith("/messages"))).toEqual([`GET /api/v1/conversations/${id}/messages`]);
});

test("Back và Forward nhanh khi tải B không làm mất liên kết A đã biết trong tab", async ({ page }) => {
  await openUser(page);
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const a = await selectedConversation(page);
  await go(page, "Lịch sử");
  const path = "**/conversations/*/messages";
  const held = page.waitForRequest(path);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(path, async route => {
    await gate;
    await route.continue().catch(() => {});
  }, { times: 1 });
  await page.getByRole("main").getByRole("button", { name: /Nghỉ phép/ }).click();
  await held;
  try {
    await page.goBack();
    await expect(page.locator("h1")).toHaveText("Lịch sử");
    await page.goBack();
    await expect(page.locator("h1")).toHaveText("Hỏi đáp");
    await page.goForward();
    await expect(page.locator("h1")).toHaveText("Lịch sử");
  } finally { release(); }
  await expect(page.getByRole("main").getByRole("button", { name: /Nghỉ phép/ })).toBeEnabled();
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(await selectedConversation(page)).toBe(a);
});

test("Back và Forward khi đã đăng xuất vô hiệu hóa cả mục Chat lẫn Lịch sử cũ của 51", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const oldId = await selectedConversation(page);
  expect(oldId).toBeTruthy();
  await go(page, "Lịch sử");
  // Entries created before the fix copied this ID onto unrelated routes.
  await page.evaluate(id => history.replaceState({ conversation: id }, ""), oldId);
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  const login = page.getByRole("button", { name: "Đăng nhập", exact: true });
  await expect(login).toBeVisible();
  const requests = trackApi(page);
  const legacy = await nextPopState(page);
  for (const action of ["goBack", "goBack", "goForward", "reload"] as const) {
    await page[action]();
    await expect(login).toBeVisible();
    expect(await page.evaluate(() => history.state)).toBeNull();
    if (action === "goBack") expect(await legacy()).not.toContain(oldId);
  }
  expect(requests).toEqual(["POST /api/v1/auth/refresh"]);
});

async function nextPopState(page: Page) {
  await page.evaluate(() => {
    window.addEventListener("popstate", event => {
      Object.assign(window, { lastPopState: event.state });
    }, { once: true });
  });
  return () => page.evaluate(() => JSON.stringify(Reflect.get(window, "lastPopState")));
}

test("Đăng nhập lại cùng tài khoản chỉ mở bản lưu đã xác minh, không mang nháp hay UUID qua popstate", async ({ page }) => {
  const email = await openUser(page);
  const created = page.waitForResponse(r => r.url().endsWith("/conversations") && r.status() === 201);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const id = (await (await created).json()).conversation_id;
  expect(id).toBeTruthy();
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Nháp của phiên đầu");
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  await enterAccount(page, email);
  await expect(page.getByRole("navigation").getByRole("button", { name: "Xin chào" })).toBeEnabled();
  const requests = trackApi(page);
  const snapshot = await nextPopState(page);
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  expect(await snapshot()).not.toContain(id);
  await expect(input).toHaveValue("");
  expect(requests).toEqual(["GET /api/v1/conversations/" + id + "/messages"]);
  requests.length = 0;
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(input).toHaveValue("");
  expect(requests.filter(r => r.includes("/conversations"))).toEqual([
    "GET /api/v1/conversations", "GET /api/v1/conversations/" + id + "/messages",
  ]);
  await page.goForward();
  await expect(page.getByRole("log")).toHaveCount(0);
  expect(requests.filter(r => r.startsWith("POST"))).toEqual(["POST /api/v1/auth/refresh"]);
});

for (const otherTab of [false, true]) {
  test(`Đổi tài khoản rồi Back và F5 không mở hay đọc tin nhắn của chủ cũ (${otherTab ? "khác tab" : "cùng tab"})`, async ({ page, context }) => {
    await openUser(page);
    await ask(page, "Xin chào", "Đại học Cần Thơ");
    const oldId = await selectedConversation(page);
    expect(oldId).toBeTruthy();
    const checkPrivacy = async (step: string) => {
      const exposed = await page.evaluate(id =>
        JSON.stringify([history.state, location.href, { ...localStorage }, { ...sessionStorage }]).includes(id), oldId);
      expect.soft(exposed, step).toBe(false);
    };
    await go(page, "Lịch sử");
    await checkPrivacy("Lịch sử");
    await go(page, "Tài khoản");
    await checkPrivacy("Tài khoản");
    const login = otherTab ? await context.newPage() : page;
    if (otherTab) await login.goto("/#/account");
    await login.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
    await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
    const requests = trackApi(page);
    const next = provision("USER");
    await enterAndAccept(login, next);
    await expect(login.locator("header")).toContainText(next);
    if (otherTab) await page.reload();
    await expect(page.locator("header")).toContainText(next);
    await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/#\/history$/);
    const main = page.getByRole("main");
    await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
    await checkPrivacy("Back");
    await page.reload();
    await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
    await checkPrivacy("F5");
    const snapshot = await nextPopState(page);
    await page.goBack();
    expect(await snapshot()).not.toContain(oldId);
    await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
    await checkPrivacy("Back tới Chat");
    await expect(page.getByRole("log")).toHaveCount(0);
    await expect(page.getByRole("navigation").getByText("Xin chào", { exact: true })).toHaveCount(0);
    await page.goForward();
    await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
    await checkPrivacy("Forward");
    expect(requests.filter(request => request.includes(oldId))).toEqual([]);
  });
}

test("Thử lại lịch sử vẫn giữ hội thoại vừa gửi, bản nháp và các mục đã hiện", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const failedList = "**/api/v1/conversations";
  await page.route(failedList, route => route.abort(), { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Không thể tải hội thoại");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Bản nháp");
  await go(page, "Lịch sử");
  const retry = page.getByRole("button", { name: "Thử lại" });
  const requests = trackApi(page);
  await page.route(failedList, route => route.abort(), { times: 1 });
  await retry.click();
  await expect(page.getByRole("alert")).toContainText("Không thể tải lịch sử");
  await expect(page.getByRole("listitem")).toHaveText([/Nghỉ phép/]);
  await retry.click();
  await expect(page.getByRole("listitem")).toHaveCount(2);
  await go(page, "Hỏi đáp");
  await expect(input).toHaveValue("Bản nháp");
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  expect(requests).toEqual(["GET /api/v1/conversations", "GET /api/v1/conversations"]);
});

test("Tìm tiêu đề nhiều khoảng trắng và xuống dòng nhất quán trước và sau F5", async ({ page }) => {
  await openUser(page);
  const question = "Nghỉ\n" + " ".repeat(65) + "phép";
  await ask(page, question, "chưa thể kiểm tra căn cứ");
  await expect(page.getByRole("log").getByRole("article").first().locator("p")).toHaveJSProperty("textContent", question);
  await go(page, "Lịch sử");
  const main = page.getByRole("main");
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    const search = main.getByRole("searchbox");
    await expect(search).toBeVisible();
    const requests = trackApi(page);
    for (const query of ["Nghỉ phép", "  NGHỈ   PHÉP  "]) {
      await search.fill(query);
      await expect(main.getByRole("listitem")).toHaveCount(1);
      await expect(main.getByRole("listitem").getByRole("button", {name: /^Nghỉ phép \d/})).toBeVisible();
    }
    expect(requests).toEqual(Array(2).fill("POST /api/v1/conversations/search"));
  }
});

test("Back hai lần và Forward mở đúng hội thoại đã chọn, kể cả khi F5", async ({ page }) => {
  await openUser(page);
  const recent = page.getByRole("navigation");
  const log = page.getByRole("log");
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await recent.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  const atB = page.url();
  const selectedId = () => selectedConversation(page);
  const b = await selectedId();
  await go(page, "Lịch sử");
  await page.getByRole("main").getByRole("button", { name: /Xin chào/ }).click();
  await expect(page).toHaveURL(/#\/chat$/);
  await expect(log).toContainText("Xin chào");
  const a = await selectedId();
  expect(a).not.toEqual(b);
  await page.goBack();
  await expect(page).toHaveURL(/#\/history$/);
  await page.goBack();
  await expect(page).toHaveURL(atB);
  async function checkSelected(id: string, title: string, other: string) {
    await expect(log).toContainText(title);
    await expect(log).not.toContainText(other);
    await expect(recent.locator('button[aria-current="true"]')).toHaveText(title);
    expect(await selectedId()).toEqual(id);
  }
  await checkSelected(b, "Nghỉ phép", "Xin chào");
  await page.reload();
  await checkSelected(b, "Nghỉ phép", "Xin chào");
  await page.goForward();
  await expect(page).toHaveURL(/#\/history$/);
  await page.goForward();
  await checkSelected(a, "Xin chào", "Nghỉ phép");
  await page.reload();
  await checkSelected(a, "Xin chào", "Nghỉ phép");
  await recent.getByRole("button", { name: "Nghỉ phép" }).click();
  await checkSelected(b, "Nghỉ phép", "Xin chào");
  await page.goBack();
  await checkSelected(a, "Xin chào", "Nghỉ phép");
  await page.goForward();
  await checkSelected(b, "Nghỉ phép", "Xin chào");
  await recent.getByRole("button", { name: "Hội thoại mới" }).click();
  await expect(log).toHaveCount(0);
  await recent.getByRole("button", { name: "Xin chào" }).click();
  await checkSelected(a, "Xin chào", "Nghỉ phép");
  await page.goBack();
  await expect(page.getByText("Xin chào Anh/Chị!", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => history.state)).toEqual({ conversation: null });
  await page.goBack();
  await checkSelected(b, "Nghỉ phép", "Xin chào");
});

test("Hội thoại mới không xóa lỗi tải danh sách, thử lại khôi phục cả hai hội thoại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await page.route("**/api/v1/conversations", route => route.abort(), { times: 1 });
  await page.reload();
  const main = page.getByRole("main");
  await expect(main.getByRole("alert")).toContainText("Không thể tải hội thoại");
  const requests = trackApi(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await go(page, "Lịch sử");
  await expect(main.getByText("Chưa có hội thoại nào.")).toHaveCount(0);
  await expect(main.getByRole("alert")).toContainText("Không thể tải lịch sử");
  await main.getByRole("button", { name: "Thử lại" }).click();
  await expect(main.getByRole("listitem")).toHaveCount(2);
  await expect(main.getByRole("button", { name: /Xin chào/ })).toBeVisible();
  await expect(main.getByRole("button", { name: /Nghỉ phép/ })).toBeVisible();
  await expect(main.getByRole("alert")).toHaveCount(0);
  expect(requests).toEqual(["GET /api/v1/conversations"]);
});

async function onePerPage(page: Page, pattern: string) {
  await page.route(pattern, async route => {
    const url = new URL(route.request().url());
    url.searchParams.set("limit", "1");
    const response = await route.fetch({ url: url.href }).catch(requestFailed);
    await route.fulfill({ response });
  });
}

test("22 · Lịch sử nối hai trang cắt giữa câu hỏi và câu trả lời cho phản hồi", async ({ page }) => {
  await openUser(page);
  await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
  const id = await selectedConversation(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await go(page, "Lịch sử");
  await onePerPage(page, `**/conversations/${id}/messages*`);
  await page.getByRole("main").getByRole("button", { name: /Trợ lý làm được gì/ }).click();
  await expect(page.getByRole("log").getByRole("article")).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Báo sai" })).toHaveCount(0);
  await page.getByRole("button", { name: "Tải tin nhắn cũ hơn" }).click();
  await expect(page.getByRole("log").getByRole("article")).toHaveText([/Trợ lý làm được gì/, /Đại học Cần Thơ/]);
  await page.getByRole("button", { name: "Báo sai" }).click();
  const dialog = page.getByRole("dialog", { name: "Báo sai câu trả lời" });
  await expect(dialog).toContainText("Trợ lý làm được gì?");
  await expect(dialog).toContainText("Đại học Cần Thơ");
  await expect(dialog).not.toContainText("Nghỉ phép");
});

test("22 · Mở Lịch sử thấy hội thoại mới của cùng tài khoản ở tab khác", async ({ page, context }) => {
  await openUser(page);
  await go(page, "Tài khoản");
  const peer = await context.newPage();
  await peer.goto("/#/chat");
  await ask(peer, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("link", { name: "Xem lịch sử hội thoại" }).click();
  const row = page.getByRole("main").getByRole("listitem");
  await expect(row).toContainText("Xin chào");
  await go(page, "Hỏi đáp");
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let ready!: () => void;
  const fetched = new Promise<void>(resolve => { ready = resolve; });
  await page.route("**/api/v1/conversations", async route => {
    const response = await route.fetch().catch(requestFailed);
    ready();
    await gate;
    await route.fulfill({ response });
  }, { times: 1 });
  await go(page, "Lịch sử");
  await fetched;
  await go(page, "Tài khoản");
  await go(peer, "Lịch sử");
  await peer.locator(".history-options summary").click();
  await peer.getByRole("button", { name: "Đổi tên hội thoại" }).click();
  await peer.getByLabel("Tên mới").fill("Hồ sơ học tập");
  await peer.getByRole("button", { name: "Lưu tên" }).click();
  await expect(peer.getByRole("listitem")).toContainText("Hồ sơ học tập");
  await go(page, "Lịch sử");
  try {
    await expect(row).toContainText("Hồ sơ học tập");
  } finally {
    release();
  }
});

test("22 · Đọc lại sau khi nhận xong SSE nếu đã mở Lịch sử lúc chờ", async ({ page, context }) => {
  await openUser(page);
  const peer = await context.newPage();
  await peer.goto("/#/chat");
  await ask(peer, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/runs/*/events", async route => {
    const response = await route.fetch().catch(requestFailed);
    await gate;
    await route.fulfill({ response });
  }, { times: 1 });
  const pending = page.waitForRequest("**/runs/*/events");
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Xin chào");
  await input.press("Enter");
  await pending;
  await go(page, "Lịch sử");
  await expect(page.getByRole("heading", { name: "Hội thoại của tôi" })).toBeVisible();
  release();
  await expect(page.getByRole("main").getByRole("listitem")).toHaveText([/Xin chào/, /Nghỉ phép/]);
});

test("22 · Từ Tài khoản mở hội thoại ở trang sau, không lẫn câu trả lời của trang đầu", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await go(page, "Tài khoản");
  await onePerPage(page, "**/api/v1/conversations*");
  const loaded = page.waitForResponse(/\/conversations\?cursor=/, { timeout: 5000 });
  await page.getByRole("link", { name: "Xem lịch sử hội thoại" }).click();
  await expect(page.getByRole("main").getByRole("listitem")).toHaveCount(1);
  await page.getByRole("button", { name: "Tải thêm hội thoại" }).click();
  await loaded;
  const main = page.getByRole("main");
  await expect(main.getByRole("listitem")).toHaveCount(2);
  const refresh = page.waitForResponse("**/api/v1/conversations");
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await refresh;
  await main.getByRole("button", { name: /Xin chào/ }).click();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(page.getByRole("log")).not.toContainText("Nghỉ phép");
});

test("22 · Đổi tên hội thoại đã chọn, giữ tên khi hỏi tiếp và tải lại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await go(page, "Lịch sử");
  const row = page.getByRole("main").getByRole("listitem");
  await row.locator("summary").click();
  await expect(row.getByRole("button", { name: "Đổi tên hội thoại" })).toBeVisible();
  await row.getByRole("button", { name: "Đổi tên hội thoại" }).click();
  const title = row.getByLabel("Tên mới");
  await title.fill("  ");
  await expect(row.getByRole("button", { name: "Lưu tên" })).toBeDisabled();
  await title.fill("Quy chế 2025");
  await page.screenshot({ path: "test-results/history-rename.png" });
  await title.press("Enter");
  await expect(row.getByRole("button", { name: /Quy chế 2025/ })).toBeVisible();
  await go(page, "Hỏi đáp");
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await expect(page.getByRole("button", { name: "Quy chế 2025" })).toBeVisible();
  await go(page, "Lịch sử");
  await page.reload();
  await row.getByRole("button", { name: /Quy chế 2025/ }).click();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
});

test("22 · Đổi tên đang chờ không bị gửi vượt khi rời rồi mở lại Lịch sử", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await go(page, "Lịch sử");
  await page.reload();
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let ready!: () => void;
  const first = new Promise<void>(resolve => { ready = resolve; });
  await page.route("**/api/v1/conversations/*", async route => {
    ready();
    await gate;
    await route.continue();
  }, { times: 1 });
  async function rename(title: string) {
    const menu = page.locator(".history-options");
    if (await menu.getAttribute("open") === null) await menu.locator("summary").click();
    await page.getByRole("button", { name: "Đổi tên hội thoại" }).click();
    await page.getByLabel("Tên mới").fill(title);
    await page.getByRole("button", { name: "Lưu tên" }).click();
  }
  await rename("Tên cũ");
  await first;
  await go(page, "Tài khoản");
  const requests = trackApi(page);
  await go(page, "Hỏi đáp");
  await go(page, "Lịch sử");
  try {
    await page.locator(".history-options summary").click();
    await expect(page.getByRole("button", { name: "Đổi tên hội thoại" })).toBeDisabled();
    await expect(page.getByRole("searchbox")).toBeDisabled();
    expect(requests).not.toContain("GET /api/v1/conversations");
  } finally {
    release();
  }
  await expect(page.getByRole("listitem")).toContainText("Tên cũ");
  await expect(page.getByRole("searchbox")).toBeEnabled();
  await expect.poll(() => requests).toContain("GET /api/v1/conversations");
  await rename("Tên mới nhất");
  await expect(page.getByRole("listitem")).toContainText("Tên mới nhất");
  await page.reload();
  await expect(page.getByRole("listitem")).toContainText("Tên mới nhất");
  await go(page, "Hỏi đáp");
  await expect(page.getByRole("navigation")).toContainText("Tên mới nhất");
});

test("22 · Tải JSON một hội thoại ở Lịch sử và toàn bộ ở Tài khoản", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await go(page, "Lịch sử");
  const row = page.getByRole("listitem").filter({ hasText: "Xin chào" });
  await row.locator("summary").click();
  const single = row.getByRole("button", { name: "Xuất hội thoại" });
  await expect(single).toBeVisible();
  await page.screenshot({ path: "test-results/history-download.png" });
  const first = page.waitForEvent("download");
  await single.click();
  const selected = JSON.parse(readFileSync(await (await first).path(), "utf8"));
  expect(selected).toMatchObject([{ title: "Xin chào", messages: [
    { text: "Xin chào" }, { text: expect.stringContaining("Đại học Cần Thơ") },
  ] }]);
  await go(page, "Tài khoản");
  await page.setViewportSize({ width: 375, height: 760 });
  const second = page.waitForEvent("download");
  await page.getByRole("button", { name: "Xuất toàn bộ lịch sử" }).click();
  const all = JSON.parse(readFileSync(await (await second).path(), "utf8"));
  expect(all).toMatchObject([{ title: "Nghỉ phép" }, selected[0]]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});

test("22 · Đăng xuất khi đang tải không lưu bản xuất của phiên cũ", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await go(page, "Tài khoản");
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let ready!: () => void;
  const fetched = new Promise<void>(resolve => { ready = resolve; });
  const downloads: string[] = [];
  page.on("download", file => downloads.push(file.suggestedFilename()));
  await page.route("**/me/conversations/export", async route => {
    const response = await route.fetch().catch(requestFailed);
    ready();
    await gate;
    await route.fulfill({ response });
  });
  await page.getByRole("button", { name: "Xuất toàn bộ lịch sử" }).click();
  await fetched;
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await enterAndAccept(page, provision("USER"));
  release();
  await go(page, "Lịch sử");
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  expect(downloads).toEqual([]);
});

test("22 · Lịch sử tìm tiêu đề qua API, mở đúng hội thoại của mình cả sau tải lại", async ({ page }) => {
  await openUser(page);
  const main = page.getByRole("main");
  await go(page, "Lịch sử");
  await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await main.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await go(page, "Lịch sử");
  await page.reload();
  const search = main.getByRole("searchbox");
  const first = main.getByRole("listitem").getByRole("button").filter({ hasText: "Trợ lý làm được gì?" });
  await expect(first).toBeVisible();
  const timestamp = first.locator("time");
  await expect(timestamp).toBeVisible();
  await expect(first).toHaveAccessibleName("Trợ lý làm được gì? " + await timestamp.innerText());
  const requests = trackApi(page);
  await search.fill("không khớp");
  await expect(main.getByText("Không tìm thấy hội thoại")).toBeVisible();
  await expect(main.getByRole("status")).toContainText("Không tìm thấy hội thoại");
  await main.getByRole("button", { name: "Bỏ lọc" }).press("Enter");
  await expect(search).toBeFocused();
  await expect(search).toHaveValue("");
  await search.fill("  TRỢ LÝ  ");
  await expect(main.getByText("Nghỉ phép")).toHaveCount(0);
  await expect(first).toBeVisible();
  expect(requests.splice(0)).toEqual(Array(2).fill("POST /api/v1/conversations/search"));
  expect(await page.evaluate(() => JSON.stringify([location.href, history.state]))).not.toContain("TRỢ LÝ");
  await first.click();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(page.getByRole("log")).not.toContainText("Nghỉ phép");
  expect(requests).toEqual([expect.stringMatching(/^GET .*\/messages$/)]);
  await go(page, "Tài khoản");
  await main.getByRole("link", { name: "Xem lịch sử hội thoại" }).click();
  await go(page, "Hỏi đáp");
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const saved = page.waitForResponse(response => response.url().endsWith("/messages") && response.request().method() === "GET");
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const [, answer] = await (await saved).json();
  const dateInfo = page.getByRole("log").getByLabel("Xem ngày xét");
  await expect(dateInfo).toBeVisible();
  await dateInfo.click();
  await expect(page.getByRole("log").locator("details time")).toHaveAttribute("datetime", answer.as_of);
  await expect(page.getByRole("log").locator("details time")).toBeVisible();
  await go(page, "Tài khoản");
  await main.getByRole("button", { name: "Đăng xuất" }).click();
  await enterAndAccept(page, provision("USER"));
  await go(page, "Lịch sử");
  await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await expect(first).toHaveCount(0);
});

test("Lỗi tải lịch sử không thành danh sách rỗng, thử lại chỉ đọc", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await go(page, "Lịch sử");
  await page.route("**/api/v1/conversations", async route => {
    await expect(page.getByRole("status")).toContainText("Đang tải lịch sử");
    await route.abort();
  }, { times: 1 });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Không thể tải lịch sử");
  await expect(page.getByText("Chưa có hội thoại nào.")).toHaveCount(0);
  const requests = trackApi(page);
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByRole("button", { name: "Xin chào" })).toBeVisible();
  expect(requests).toEqual(["GET /api/v1/conversations"]);
});

test("Hồ sơ thật và bộ nhớ cá nhân chỉ đọc khi mở Tài khoản và Lịch sử", async ({ page }) => {
  const email = await openUser(page);
  const requests = trackApi(page);
  await go(page, "Tài khoản");
  const main = page.getByRole("main");
  await expect(main).toContainText(email);
  await expect(main).toContainText("Người dùng");
  await expect(main.getByRole("combobox", { name: "Vai trò" })).toHaveCount(0);
  await expect(main.getByRole("switch")).toHaveCount(0);
  const memory = main.getByRole("region", { name: "Bộ nhớ dài hạn" });
  await expect(memory).toContainText("Chưa có mục ghi nhớ");
  await expect(memory).not.toContainText("Dữ liệu mẫu");
  await expect(memory.getByRole("checkbox")).toHaveCount(0);
  await expect(memory.getByRole("button", { name: "Xóa mục đã chọn" })).toBeDisabled();
  await main.getByRole("link", {name:"Xem lịch sử hội thoại"}).click();
  await expect(main.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await go(page, "Tài khoản");
  await expect(main.getByLabel("Họ và tên")).toBeVisible();
  await expect(memory).toContainText("Chưa có mục ghi nhớ");
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual(["GET /api/v1/me/memories", "GET /api/v1/conversations", "GET /api/v1/me/memories"]);
  await main.getByRole("button", {name:"Đổi mật khẩu"}).click();
  await expect(main.getByLabel("Mật khẩu hiện tại", { exact: true })).toBeVisible();
  await main.getByRole("button", { name: "Hủy", exact: true }).click();
  await main.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(main).not.toContainText(email);
  await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
});

test("Xóa bộ nhớ chỉ sau xác nhận, giữ lịch sử và đồng bộ khi tải lại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Tôi là giảng viên. Trả lời ngắn gọn. Tôi được nghỉ phép bao lâu?", "chưa thể kiểm tra căn cứ");
  const endpoint = "/api/v1/me/memories";
  const requests = trackApi(page);
  const loaded = page.waitForResponse(r => new URL(r.url()).pathname === endpoint);
  await go(page, "Tài khoản");
  const memory = page.getByRole("region", { name: "Bộ nhớ dài hạn" });
  await expect(memory.getByRole("checkbox")).toHaveCount(2);
  const items: { id: string; key: string }[] = await (await loaded).json();
  const role = items.find(item => item.key === "role")!;
  const single = memory.getByRole("button", { name: "Xóa 1 mục" });
  const selectAll = memory.getByRole("button", { name: "Chọn tất cả" });
  await expect(memory.getByRole("button", { name: "Xóa mục đã chọn" })).toBeDisabled();
  await memory.getByRole("checkbox", { name: /Giảng viên/ }).check();
  await expect(memory.getByRole("checkbox", { name: /Ngắn gọn/ })).not.toBeChecked();
  await expect(single).toBeEnabled();
  await selectAll.click();
  await expect(memory.getByRole("checkbox", { checked: true })).toHaveCount(2);
  await memory.getByRole("button", { name: "Xóa 2 mục" }).click();
  await expect(memory.getByRole("button", { name: "Xóa 2 mục" })).toBeDisabled();
  await memory.getByRole("button", { name: "Hủy" }).click();
  await page.screenshot({ path: "test-results/user-settings.png" });
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual(["GET " + endpoint]);
  await go(page, "Lịch sử");
  await expect(page.getByRole("main").getByRole("listitem")).toHaveCount(1);
  await go(page, "Tài khoản");
  await expect(memory.getByRole("checkbox")).toHaveCount(2);
  await expect(memory.getByRole("checkbox", { checked: true })).toHaveCount(0);
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual(["GET " + endpoint, "GET /api/v1/conversations", "GET " + endpoint]);
  requests.length = 0;
  await memory.getByRole("checkbox", { name: /Giảng viên/ }).check();
  await single.click();
  await expect(single).toBeDisabled();
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual([]);
  const confirm = memory.getByRole("button", { name: "Xác nhận xóa" });
  await confirm.click();
  await expect(memory.getByRole("checkbox")).toHaveCount(1);
  await expect(memory).toContainText("Ngắn gọn");
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual(["DELETE " + endpoint + "/" + role.id, "GET " + endpoint]);
  await page.reload();
  await expect(memory.getByRole("checkbox")).toHaveCount(1);
  await expect(memory).not.toContainText("Giảng viên");
  requests.length = 0;
  await selectAll.click();
  await single.click();
  await confirm.click();
  await expect(memory).toContainText("Chưa có mục ghi nhớ");
  expect(requests.filter(r => !["GET /api/v1/me", "GET /api/v1/me/units"].includes(r))).toEqual(["DELETE " + endpoint, "GET " + endpoint]);
  await page.reload();
  await expect(memory).toContainText("Chưa có mục ghi nhớ");
  await go(page, "Lịch sử");
  await expect(page.getByRole("main").getByRole("listitem")).toHaveCount(1);
});

test("Lịch sử cập nhật thời điểm khi gửi thêm một câu trong hội thoại cũ", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  await go(page, "Lịch sử");
  const updated = page.getByRole("listitem").locator("time");
  const previous = await updated.getAttribute("datetime");
  await go(page, "Hỏi đáp");
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  await go(page, "Lịch sử");
  await expect(page.getByRole("listitem")).toHaveCount(1);
  await expect(updated).not.toHaveAttribute("datetime", previous!);
});

test("Review52 E7 thiếu câu hỏi trong cửa sổ GET không cho báo sai", async ({page}) => {
  await openUser(page);
  await ask(page, "Trợ lý làm được gì?", "Đại học Cần Thơ");
  await page.route("**/conversations/*/messages", async route => {
    const response = await route.fetch().catch(requestFailed);
    await route.fulfill({response, json: (await response.json()).slice(-1)});
  });
  await page.reload();
  const log = page.getByRole("log");
  await expect(log.getByRole("article")).toHaveCount(1);
  await expect(log).toContainText("Đại học Cần Thơ");
  await expect(log.getByRole("button", {name:"Báo sai"})).toHaveCount(0);
  await expect(log).toContainText("Thiếu cặp hỏi đáp");
  await page.screenshot({path:"test-results/review52-e7.png"});
});

test("Review52 chuyển về A ngay trong khi 201 chưa về", async ({page}) => {
  await openUser(page);
  await go(page,"Hỏi đáp");
  await ask(page,"Xin chào","Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  const requests = trackApi(page);
  const b = await sendDuringCreation(page, async () => {
    await page.goBack();
    await expect(page.getByRole("log")).toContainText("Xin chào",{timeout:2500});
    await expect(page.getByRole("textbox",{name:"Câu hỏi"})).not.toBeEditable();
  });
  await expect(page.getByRole("textbox",{name:"Câu hỏi"})).toBeEditable();
  await expect(page.getByRole("log")).not.toContainText("Nghỉ phép");
  await page.goForward();
  await expectSavedConversation(page,b);
  expectOneConversationAndMessage(requests,b);
});

for (const reload of [false,true]) {
  test("Review52 E1 E2 201 sau hai tuyến, F5 " + reload, async ({page}) => {
    await openUser(page);
    await go(page,"Hỏi đáp");
    await ask(page,"Xin chào","Đại học Cần Thơ");
    await page.getByRole("button",{name:"Hội thoại mới"}).click();
    const requests = trackApi(page);
    const stream = page.waitForResponse("**/runs/*/events");
    const b = await sendDuringCreation(page,async () => {
      await go(page,"Lịch sử");
      await go(page,"Tài khoản");
    });
    await (await stream).finished();
    await page.goBack();
    await expect(page).toHaveURL(/history$/);
    if (reload) {
      await reloadWithoutKey(page);
      await expect(page.getByRole("heading",{name:"Hội thoại của tôi"})).toBeVisible();
    }
    await page.route("**/api/v1/conversations",route=>route.abort());
    await page.goBack();
    if (reload) {
      await expect(page.getByRole("alert")).toContainText("Chưa thể xác định",{timeout:2000});
      await expect(page.getByRole("log")).toHaveCount(0);
    } else {
      await expectSavedConversation(page,b);
    }
    expectOneConversationAndMessage(requests,b);
  });
}

test("Race52 E4 Back trước 201, mất 202 và danh sách, Forward chỉ đọc B", async ({page}) => {
  await openUser(page);
  await go(page,"Hỏi đáp");
  await ask(page,"Xin chào","Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  const requests = trackApi(page);
  await page.route("**/api/v1/conversations",route => route.abort());
  await page.route("**/conversations/*/messages",async route => {
    if (route.request().method() === "GET") return route.continue();
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  const b = await sendDuringCreation(page, async () => {
    await page.goBack();
    await expect(page.getByRole("log")).toContainText("Xin chào");
  });
  await expect(page.getByRole("textbox",{name:"Câu hỏi"})).toBeEditable();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  // Without a 202 receipt, Forward can only display the snapshot returned by GET.
  const history = page.waitForResponse(`**/conversations/${b}/messages`);
  await page.goForward();
  const saved = await (await history).json();
  await expectSavedConversation(page, b, saved.length === 1 && saved[0].execution === "running");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
  await expectSavedConversation(page,b);
  expectOneConversationAndMessage(requests,b);
  await page.screenshot({path:"test-results/review52-e4.png"});
});

for (const phase of ["201","202","SSE"]) {
  test("Race52 F5 khi chờ " + phase + " không phát lại POST", async ({page}) => {
    await openUser(page);
    await go(page,"Hỏi đáp");
    const requests = trackApi(page);
    const path = phase === "201" ? "**/api/v1/conversations" : phase === "202" ? "**/conversations/*/messages" : "**/runs/*/events";
    let release!: () => void;
    const gate = new Promise<void>(resolve => {release = resolve;});
    let ready!: () => void;
    const held = new Promise<void>(resolve => {ready = resolve;});
    await page.route(path,async route => {
      const response = await route.fetch().catch(requestFailed);
      expect(response.ok()).toBeTruthy();
      ready();
      await gate;
      await route.fulfill({response}).catch(()=>{});
    },{times:1});
    const input = page.getByRole("textbox",{name:"Câu hỏi"});
    await input.fill("Nghỉ phép");
    await input.press("Enter");
    await held;
    try {
      await page.reload();
      if (phase === "201") {
        await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
        await expect(page.getByRole("log")).toHaveCount(0);
      } else {
        await expect(page.getByRole("log")).toContainText("Nghỉ phép");
      }
    } finally { release(); }
    expect(requests.filter(r=>r.startsWith("POST /api/v1/conversations"))).toHaveLength(phase === "201" ? 1 : 2);
  });
}

test("Race52 GET A muộn không thay B khi đổi liên tiếp", async ({page}) => {
  await openUser(page);
  await ask(page,"Xin chào","Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  await ask(page,"Nghỉ phép","chưa thể kiểm tra căn cứ");
  const nav = page.getByRole("navigation");
  const a = nav.getByRole("button",{name:"Xin chào"});
  const b = nav.getByRole("button",{name:"Nghỉ phép"});
  let release!: () => void;
  const gate = new Promise<void>(resolve => {release = resolve;});
  await page.route("**/conversations/*/messages", async route => {
    const response = await route.fetch().catch(requestFailed);
    await gate;
    await route.fulfill({response}).catch(()=>{});
  },{times:1});
  const request = page.waitForRequest("**/conversations/*/messages");
  await a.click();
  await request;
  try { await b.click(); } finally { release(); }
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  await expect(page.getByRole("log")).not.toContainText("Xin chào");
  await expect(b).toHaveAttribute("aria-current","true");
});

test("Guard52 mất 201 không cho gửi trùng", async ({page}) => {
  await openUser(page);
  const requests = trackApi(page);
  await page.route("**/api/v1/conversations", async route => {
    expect((await route.fetch().catch(requestFailed)).status()).toBe(201);
    await route.abort();
  }, {times:1});
  const input = page.getByRole("textbox",{name:"Câu hỏi"});
  await input.fill("Nghỉ phép");
  await input.press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa", {timeout:3000});
  await expect(page.getByRole("button",{name:"Gửi câu hỏi"})).toBeDisabled({timeout:2000});
  await input.press("Enter");
  await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
  await expect(page.getByRole("log")).toContainText("Hội thoại đã tạo");
  expect(requests.filter(r=>r==="GET /api/v1/requests/reconcile")).toHaveLength(1);
  expect(requests.filter(r=>r.startsWith("POST /api/v1/conversations"))).toHaveLength(1);
});

for (const phase of ["201","SSE"]) {
  test("Guard52 E3 E6 thu hồi phiên từ tab khác khi chờ " + phase, async ({page,context}) => {
    await openUser(page);
    const peer = await context.newPage();
    // Use a same-origin tab without another token rotation before the first POST.
    await peer.goto("/ctu.png");
    const requests = trackApi(page);
    const path = phase === "201" ? "**/api/v1/conversations" : "**/runs/*/events";
    let release!: () => void;
    const gate = new Promise<void>(resolve=>{release=resolve;});
    const held = page.waitForRequest(path);
    await page.route(path,async route=>{
      const response = await route.fetch().catch(requestFailed);
      await gate;
      await route.fulfill({response}).catch(()=>{});
    },{times:1});
    const input = page.getByRole("textbox",{name:"Câu hỏi"});
    await input.fill("Nghỉ phép");
    await input.press("Enter");
    await held;
    try {
      await peer.evaluate(()=> {
        const channel = new BroadcastChannel("ctu-session");
        channel.postMessage("signed-out");
        channel.close();
      });
      await expect(page.getByRole("button",{name:"Đăng nhập",exact:true})).toBeVisible();
    } finally { release(); }
    await enterAndAccept(page,provision("USER"));
    await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
    await expect(page.getByRole("main")).not.toContainText("Nghỉ phép");
    expect(requests.filter(r=>r.startsWith("POST /api/v1/conversations"))).toHaveLength(phase === "201"?1:2);
  });
}

for (const fragment of ["question","different-run","ambiguous-run"]) {
  test("Review52 E7 không ghép cặp " + fragment,async ({page})=>{
    await openUser(page);
    await ask(page,"Xin chào","Đại học Cần Thơ");
    await page.route("**/conversations/*/messages",async route=>{
      const response = await route.fetch().catch(requestFailed);
      const [question,answer] = await response.json();
      await route.fulfill({response,json:fragment === "question" ? [question] :
        fragment === "ambiguous-run" ? [question,{...question,message_id:crypto.randomUUID()},answer] :
        [{...question,run_id:crypto.randomUUID()},answer]});
    });
    await page.reload();
    const log = page.getByRole("log");
    await expect(log).toContainText("Xin chào");
    await expect(log.getByRole("button",{name:"Báo sai"})).toHaveCount(0);
    if (fragment !== "question") await expect(log).toContainText("Thiếu cặp hỏi đáp");
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });
}

test("Revisit52 Back A rồi Forward B trước khi 201 về vẫn tiếp tục đúng B", async ({page}) => {
  await openUser(page);
  await go(page,"Hỏi đáp");
  await ask(page,"Xin chào","Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  const requests = trackApi(page);
  const b = await sendDuringCreation(page, async () => {
    await page.goBack();
    await expect(page.getByRole("log")).toContainText("Xin chào");
    await page.goForward();
    await expect(page.getByRole("status")).toContainText("Đang tạo hội thoại",{timeout:2000});
    await expect(page.getByRole("log")).not.toContainText("Xin chào");
  });
  await expectSavedConversation(page,b);
  expectOneConversationAndMessage(requests,b);
});

test("Switch52 E3 Back đến mục chưa xác minh không hiện hội thoại đang xem thay thế", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const oldId = await selectedConversation(page);
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  await enterAndAccept(page, provision("USER"));
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  const requests = trackApi(page);
  await page.goBack();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định", { timeout: 2500 });
  await expect(page.getByRole("log")).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).not.toBeEditable();
  await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await page.goForward();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  await expect(page.getByRole("log")).not.toContainText("Xin chào");
  await page.goBack();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await expect(page.getByRole("log")).toHaveCount(0);
  expect(requests.filter(r => r.includes(oldId) || r.startsWith("POST"))).toEqual([]);
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await page.goForward();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  expect(requests.filter(r => r.startsWith("POST"))).toEqual(["POST /api/v1/auth/refresh"]);
  expect(requests.some(r => r.includes(oldId))).toBe(false);
});

test("Forward qua Lịch sử sau F5 ở mục khác chủ mở lại đúng hội thoại của chủ hiện tại", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const a = await selectedConversation(page);
  await go(page, "Lịch sử");
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  await enterAndAccept(page, provision("USER"));
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  const b = await selectedConversation(page);
  const requests = trackApi(page);
  await page.goBack();
  await expect(page.locator("h1")).toHaveText("Lịch sử");
  await page.goBack();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Chưa thể xác định");
  await page.goForward();
  await expect(page.locator("h1")).toHaveText("Lịch sử");
  await page.goForward();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  await expect(page.getByRole("log")).not.toContainText("Xin chào");
  expect(await selectedConversation(page)).toBe(b);
  expect(requests.some(path => path.includes(a))).toBe(false);
  expect(requests.filter(path => path.endsWith("/messages"))).toEqual(["GET /api/v1/conversations/" + b + "/messages"]);
  expect(requests.filter(path => path.startsWith("POST"))).toEqual(["POST /api/v1/auth/refresh"]);
});

test("Switch52 E6 đăng xuất thật khi luồng SSE còn chờ dữ liệu", async ({ page }) => {
  await page.addInitScript(() => {
    const realFetch = window.fetch;
    window.fetch = async (input, init) => {
      const response = await realFetch(input, init);
      if (!response.url.endsWith("/events") || !response.body) return response;
      const gate = new Promise<void>(resolve => window.addEventListener("release-stream", () => resolve(), { once: true }));
      const stream = response.body.pipeThrough(new TransformStream({
        async transform(chunk, controller) {
          await gate;
          controller.enqueue(chunk);
        },
      }));
      return new Response(stream, { headers: response.headers, status: response.status });
    };
  });
  await openUser(page);
  const stream = page.waitForResponse("**/runs/*/events");
  const input = page.getByRole("textbox", { name: "Câu hỏi" });
  await input.fill("Nghỉ phép");
  await input.press("Enter");
  await stream;
  await expect(page.getByRole("status")).toContainText("Đang chờ Trợ lý");
  await go(page, "Tài khoản");
  await page.getByRole("main").getByRole("button", { name: "Đăng xuất" }).click();
  await enterAndAccept(page, provision("USER"));
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event("release-stream")));
  await expect(page.getByRole("main")).not.toContainText("Nghỉ phép");
  await expect(page.getByRole("log")).toHaveCount(0);
  await expect(input).toBeEditable();
  await page.reload();
  await expect(page.getByText("Chưa có hội thoại nào.")).toBeVisible();
});

test("Scope52 E4 không dùng lại khóa tin B khi chủ động hỏi cùng nội dung ở A", async ({ page }) => {
  await openUser(page);
  await ask(page, "Xin chào", "Đại học Cần Thơ");
  const a = await selectedConversation(page);
  await page.getByRole("button", { name: "Hội thoại mới" }).click();
  const keys: string[] = [];
  await page.route("**/conversations/*/messages", async route => {
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length !== 1) return route.continue();
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await sendDuringCreation(page, async () => {
    await page.goBack();
    await expect(page.getByRole("log")).toContainText("Xin chào");
  });
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).toBeEditable();
  expect(await selectedConversation(page)).toBe(a);
  await ask(page, "Nghỉ phép", "chưa thể kiểm tra căn cứ");
  expect(keys.length).toBe(2);
  expect(keys.every(Boolean)).toBe(true);
  expect(new Set(keys).size).toBe(2);
});

for (const retrySend of [false, true]) {
  test("04 · lịch sử sau khi mất 202 và " + (retrySend ? "mất 202 lần nữa" : "đối soát lỗi"), async ({ page }) => {
    await openUser(page);
    const requests = trackApi(page);
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route("**/api/v1/conversations", async route => {
      if (route.request().method() === "GET") await gate;
      await route.continue();
    });
    try {
      await loseFirstResponse(page);
      if (retrySend) {
        await loseFirstResponse(page);
      } else {
        await page.route("**/requests/reconcile", route => route.abort(), { times: 1 });
        await page.getByRole("button", { name: "Tải lại hội thoại" }).click();
        await expect(page.getByRole("alert")).toContainText("Chưa xác nhận giao dịch");
      }
      await go(page, "Lịch sử");
      await expect(page.getByRole("heading", { name: "Hội thoại của tôi" })).toBeVisible();
    } finally {
      release();
    }
    await expect(page.getByRole("listitem")).toHaveText([/Nghỉ phép/]);
    await page.getByRole("main").getByRole("button", { name: /Nghỉ phép/ }).click();
    await expect(page.getByRole("log").getByRole("article")).toHaveCount(2);
    expect(requests.filter(r => r === "POST /api/v1/conversations")).toHaveLength(1);
    expect(requests.filter(r => r.startsWith("POST ") && r.endsWith("/messages"))).toHaveLength(retrySend ? 2 : 1);
  });
}
