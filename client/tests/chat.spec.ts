import { expect, type Page } from "@playwright/test";
import { requestFailed, enterAccount, password, provision, signIn, signInAndAccept, test } from "./browser";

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
  expect(/^Bearer /.test(await response.request().headerValue("authorization") ?? "")).toBe(true);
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
    await route.fetch().catch(requestFailed);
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
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await expect(input(page)).toHaveValue("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  expect(keys[0]).toBeTruthy();
  expect(keys.length === 2 && keys[0] === keys[1]).toBe(true);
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
  }).catch(requestFailed);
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
    const response = await route.fetch().catch(requestFailed);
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

for (const phase of ["create", "send"] as const) {
  for (const committed of [false, true]) {
    test(`04 · mất ${phase} ${committed ? "sau" : "trước"} khi ghi, chỉ đọc lại`, async ({page,email}) => {
      await openChat(page,email);
      const posts: string[] = [];
      const keys: string[] = [];
      const lookups: string[] = [];
      page.on("request", req => {
        const path = new URL(req.url()).pathname;
        if (req.method() === "POST" && path.startsWith("/api/v1/conversations")) {
          posts.push(path);
          keys.push(req.headers()["idempotency-key"]);
        }
        if (path.endsWith("/requests/reconcile")) lookups.push(req.headers()["idempotency-key"]);
      });
      let receipt: {conversation_id?:string; run_id?:string} = {};
      await page.route(phase === "create" ? "**/api/v1/conversations" : "**/conversations/*/messages", async route => {
        if (committed) receipt = await (await route.fetch().catch(requestFailed)).json();
        await route.abort();
      }, {times:1});
      await input(page).fill("Xin chào");
      await input(page).press("Enter");
      const retry = page.getByRole("button",{name:"Tải lại hội thoại"});
      await expect(retry).toBeVisible();
      await page.route("**/requests/reconcile", route => route.abort(), {times:1});
      await retry.click();
      await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
      expect(lookups.length === 1 && lookups[0] === keys.at(-1)).toBe(true);
      const read = page.waitForResponse("**/requests/reconcile");
      await retry.click();
      const result = await (await read).json();
      expect(result.status).toBe(committed?"recorded":"unknown");
      if (committed && phase === "create") {
        expect(result.conversation_id).toBe(receipt.conversation_id);
        await expect(thread(page)).toContainText("Hội thoại đã tạo");
      } else if (committed) {
        expect(result.run_id).toBe(receipt.run_id);
        await expect(thread(page)).toContainText("Đại học Cần Thơ");
      } else await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
      expect(posts.filter(p=>p.endsWith("/conversations"))).toHaveLength(1);
      expect(posts.filter(p=>p.endsWith("/messages"))).toHaveLength(phase==="send"?1:0);
      expect(keys.every(Boolean)).toBe(true);
      expect(new Set(keys).size).toBe(keys.length);
      expect(lookups.length === 2 && lookups.every(value => value === keys.at(-1))).toBe(true);
      const exposed = await page.evaluate(()=>JSON.stringify([location.href,history.state,localStorage,sessionStorage]));
      for (const key of keys) expect(exposed.includes(key)).toBe(false);
    });
  }
}

test("04 · Dừng khi suy luận, tải lại thấy đã dừng", async ({page,email})=>{
  await page.setViewportSize({width:390,height:844});
  await openChat(page,email);
  await input(page).fill("Chào trợ lý");
  await input(page).press("Enter");
  await expect(page.getByRole("status")).toContainText("soạn câu trả lời");
  const stopped=page.waitForResponse("**/runs/*/cancel");
  await page.getByRole("button",{name:"Dừng"}).click({timeout:3000});
  expect((await (await stopped).json()).execution).toBe("cancelled");
  await expect(thread(page)).toContainText("Đã dừng");
  await page.reload();
  await expect(thread(page)).toContainText("Đã dừng");
  await expect(thread(page).getByRole("article")).toHaveCount(1);
  await page.screenshot({path:"test-results/04-stopped.png"});
});

test("04 · nối SSE từ ID đã xử lý, không POST lại", async ({page,email})=>{
  await openChat(page,email);
  let posts = 0;
  page.on("request", r=>{if (r.method()==="POST" && r.url().endsWith("/messages")) posts++;});
  const cursors: (string|undefined)[] = [];
  page.on("request",r=>{
    if (r.url().endsWith("/events")) cursors.push(r.headers()["last-event-id"]);
  });
  // Cut only the first real stream, exactly after the second frame.
  await page.evaluate(()=>{
    const fetchReal = window.fetch;
    let cut = true;
    window.fetch = async (...args)=>{
      const response = await fetchReal(...args);
      if (!cut || !response.url.endsWith("/events") || !response.body) return response;
      cut=false;
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let data="";
      while (data.replaceAll("\r\n","\n").split("\n\n").length<3) {
        const part=await reader.read();
        if (part.done) break;
        data+=part.value;
      }
      void reader.cancel();
      return new Response(data.replaceAll("\r\n","\n").split("\n\n").slice(0,2).join("\n\n")+"\n\n",{headers:response.headers});
    };
  });
  await input(page).fill("Chào bạn");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ",{timeout:10000});
  expect(cursors).toEqual([undefined,"2"]);
  expect(posts).toBe(1);
  await expect(thread(page).getByRole("article")).toHaveCount(2);
});

test("04 · F5 theo dõi lại và Dừng từ bản lưu", async ({page,email})=>{
  await openChat(page,email);
  const sends: string[] = [];
  page.on("request", r=>{if (r.method()==="POST" && r.url().endsWith("/messages")) sends.push(r.url());});
  await input(page).fill("Chào trợ lý");
  await input(page).press("Enter");
  await expect(page.getByRole("status")).toContainText("soạn câu trả lời");
  const resumed = page.waitForResponse("**/runs/*/events",{timeout:5000});
  await page.reload();
  expect((await resumed).status()).toBe(200);
  await page.getByRole("button",{name:"Dừng"}).click();
  await expect(thread(page)).toContainText("Đã dừng");
  expect(sends).toHaveLength(1);
});

test("04 · GET A không chờ POST B", async ({page,email})=>{
  await openChat(page,email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  let release!: ()=>void;
  const held=new Promise<void>(resolve=>{release=resolve;});
  await page.route("**/api/v1/conversations",async route=>{
    await held;
    await route.continue();
  },{times:1});
  const create = page.waitForRequest("**/api/v1/conversations");
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await create;
  const read=page.waitForResponse(r=>r.request().method()==="GET" && r.url().endsWith("/messages"),{timeout:3000});
  try {
    await page.goBack();
    expect((await read).status()).toBe(200);
    await expect(thread(page)).toContainText("Xin chào");
  } finally { release(); }
  await expect(input(page)).toBeEditable();
  await expect(thread(page)).not.toContainText("Nghỉ phép");
});

test("04 · thử lại sau Back và Forward vẫn giữ khóa gửi", async ({page,email}) => {
  await openChat(page,email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  const keys: string[] = [];
  await page.route("**/conversations/*/messages",async route=>{
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length > 1) return route.continue();
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await page.goBack();
  await expect(thread(page)).toContainText("Xin chào");
  await page.goForward();
  await expect(thread(page)).toContainText("Nghỉ phép");
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect.poll(()=>keys.length).toBe(2);
  expect(keys[1] === keys[0]).toBe(true);
  await expect(input(page)).toBeEditable();
  await expect(thread(page).getByRole("article")).toHaveCount(2);
});

for (const reopen of [false, true]) {
test("04 · mơ hồ sau F5 không gắn Dừng vào lượt khác, mở lại " + reopen, async ({page,email}) => {
  await openChat(page,email);
  const sent = page.waitForRequest("**/conversations/*/messages");
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  const request = await sent;
  const headers = {Authorization:(await request.headerValue("authorization"))!,
    Origin:"https://localhost:9443","X-CTU-Client":"web","Idempotency-Key":crypto.randomUUID()};
  const other = await page.request.post(request.url(), {headers, data:{question:"Chào trợ lý"}}).catch(requestFailed);
  expect(other.status()).toBe(202);
  const {run_id} = await other.json();
  await page.route("**/conversations/*/messages",route=>route.abort(),{times:1});
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  if (reopen) {
    await page.getByRole("button",{name:"Hội thoại mới"}).click();
    await page.getByRole("button",{name:"Xin chào",exact:true}).click();
    await expect(thread(page)).toContainText("Chào trợ lý");
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  }
  const hits: string[] = [];
  page.on("request",r=>{if(r.url().includes(run_id)) hits.push(r.url());});
  const fresh = page.waitForRequest(r=>r.method()==="GET" && r.url().endsWith("/messages"));
  await page.reload();
  const token = (await (await fresh).headerValue("authorization"))!;
  try {
    await expect(thread(page)).toContainText("Chào trợ lý");
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
    await expect(page.getByRole("button",{name:"Dừng"})).toHaveCount(0);
    expect(hits).toEqual([]);
    await page.getByRole("button",{name:"Hội thoại mới"}).click();
    await page.getByRole("button",{name:"Xin chào",exact:true}).click();
    await expect(thread(page)).toContainText("Chào trợ lý");
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
    await expect(page.getByRole("button",{name:"Dừng"})).toHaveCount(0);
    expect(hits).toEqual([]);
  } finally {
    await page.request.post("/api/v1/runs/"+run_id+"/cancel",{headers:{...headers,Authorization:token}}).catch(requestFailed);
  }
});

}

test("04 · Dừng vẫn đọc kết quả REST khi SSE treo", async ({page,email}) => {
  await openChat(page,email);
  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/runs/*/events", async route => {
    await held;
    await route.continue();
  });
  try {
    const stream = page.waitForRequest("**/runs/*/events");
    await input(page).fill("Chào trợ lý");
    await input(page).press("Enter");
    await stream;
    await page.getByRole("button",{name:"Dừng"}).click({timeout:3000});
    await expect(thread(page)).toContainText("Đã dừng",{timeout:3000});
    await expect(input(page)).toBeEditable();
  } finally { release(); }
});

test("04 · khôi phục chậm giữ đúng lượt Dừng", async ({page,email}) => {
  await openChat(page,email);
  await input(page).fill("Chào trợ lý");
  await input(page).press("Enter");
  await expect(page.getByRole("status")).toContainText("soạn câu trả lời");
  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/runs/*", async route => {
    await held;
    await route.continue();
  });
  const reading = page.waitForRequest("**/runs/*");
  await page.reload();
  const run = await reading;
  try {
    await expect(input(page)).not.toBeEditable({timeout:1000});
  } finally {
    release();
    const stop = page.waitForResponse(run.url()+"/cancel");
    await page.getByRole("button",{name:"Dừng"}).click();
    expect((await stop).status()).toBe(200);
  }
});

test("04 · giữ khóa phiên trong lần thử sau 401", async ({page,email}) => {
  await openChat(page,email);
  const tab = await page.context().newPage();
  await tab.goto("/");
  await expect(input(tab)).toBeEditable();
  const retries: boolean[] = [];
  await page.route("**/api/v1/conversations", async route => {
    const held = await page.evaluate(async () =>
      (await navigator.locks.query()).held?.some(item => item.name === "ctu-session"));
    retries.push(!!held);
    await route.continue();
  });
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  expect(retries).toEqual([false,true]);
});

test("04 · đổi chủ khi đang chờ 201 không gửi tiếp", async ({page,email}) => {
  await openChat(page,email);
  const sends: string[] = [];
  page.on("request", req => {
    if (req.method() === "POST" && req.url().endsWith("/messages")) sends.push(req.url());
  });
  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  let recorded!: () => void;
  const created = new Promise<void>(resolve => { recorded = resolve; });
  await page.route("**/api/v1/conversations", async route => {
    const response = await route.fetch().catch(requestFailed);
    expect(response.status()).toBe(201);
    recorded();
    await held;
    await route.fulfill({response});
  },{times:1});
  await input(page).fill("Bản nháp cũ");
  await input(page).press("Enter");
  await created;
  const next = provision();
  try {
    const peer = await page.context().newPage();
    await peer.goto("/");
    await peer.getByRole("button",{name:"Hồ sơ cá nhân"}).click();
    await peer.getByRole("button",{name:"Đăng xuất"}).click();
    await expect(signIn(page)).toBeVisible();
    await enterAccount(peer,next);
    await expect(page.getByRole("button",{name:"Tôi đồng ý",exact:true})).toBeVisible();
  } finally { release(); }
  await page.getByRole("button",{name:"Tôi đồng ý",exact:true}).click();
  await expect(input(page)).toHaveValue("");
  await expect(page.locator("header")).toContainText(next);
  await expect(thread(page)).toHaveCount(0);
  expect(sends).toEqual([]);
});

test("04 · đối soát unknown giữ lịch sử và bản nháp", async ({page,email}) => {
  await openChat(page,email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.route("**/conversations/*/messages", route => route.abort(), {times:1});
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận giao dịch");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await expect(input(page)).toHaveValue("Nghỉ phép");
});

test("04 · F5 theo dõi lần lượt hai câu cùng hội thoại", async ({page,email}) => {
  await openChat(page,email);
  const send = page.waitForRequest("**/conversations/*/messages");
  await input(page).fill("Chào trợ lý");
  await input(page).press("Enter");
  await expect(page.getByRole("status")).toContainText("soạn câu trả lời");
  const request = await send;
  const first = await (await request.response())!.json();
  const headers = {Authorization:(await request.headerValue("authorization"))!,
    Origin:"https://localhost:9443","X-CTU-Client":"web","Idempotency-Key":crypto.randomUUID()};
  const other = await page.request.post(request.url(), {headers, data:{question:"Chào trợ lý"}}).catch(requestFailed);
  expect(other.status()).toBe(202);
  const second = await other.json();
  const firstStream = page.waitForResponse("**/runs/"+first.run_id+"/events");
  await page.reload();
  await firstStream;
  for (const run of [first,second]) {
    const stop = page.waitForResponse("**/runs/"+run.run_id+"/cancel",{timeout:5000});
    await page.getByRole("button",{name:"Dừng"}).click({timeout:3500});
    expect((await (await stop).json()).execution).toBe("cancelled");
    await expect(thread(page).getByText(/Đã dừng/)).toHaveCount(run === first ? 1 : 2);
  }
  await expect(input(page)).toBeEditable();
});

test("04 · hai khóa chưa xác nhận được đối soát riêng", async ({page,email}) => {
  await openChat(page,email);
  const keys: string[] = [];
  const seen: string[] = [];
  page.on("request", req => {
    if (req.url().endsWith("/requests/reconcile")) seen.push(req.headers()["idempotency-key"]);
  });
  await page.route("**/conversations/*/messages", async route => {
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length === 2) expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  for (const question of ["Nghỉ phép","Xin chào"]) {
    await input(page).fill(question);
    await input(page).press("Enter");
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  }
  await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  expect(keys.length).toBe(2);
  expect(seen.length === keys.length && seen.every((value, i) => value === keys[i])).toBe(true);
});

for (const sendAgain of [false, true]) {
  test("04 · 202 về khi xem A, Forward sang B không báo mất phản hồi, gửi tiếp " + sendAgain, async ({page,email}) => {
    await openChat(page,email);
    await input(page).fill("Xin chào");
    await input(page).press("Enter");
    await expect(thread(page)).toContainText("Đại học Cần Thơ");
    await page.getByRole("button",{name:"Hội thoại mới"}).click();
    let release!: () => void;
    const held = new Promise<void>(resolve => { release = resolve; });
    await page.route("**/conversations/*/messages", async route => {
      const response = await route.fetch().catch(requestFailed);
      await held;
      await route.fulfill({response});
    },{times:1});
    const send = page.waitForRequest("**/conversations/*/messages");
    await input(page).fill("Nghỉ phép");
    await input(page).press("Enter");
    await send;
    try {
      await page.goBack();
      await expect(thread(page)).toContainText("Xin chào");
    } finally { release(); }
    await expect(input(page)).toBeEditable();
    let releaseNext: () => void = () => {};
    if (sendAgain) {
      const gate = new Promise<void>(resolve => { releaseNext = resolve; });
      await page.route("**/conversations/*/messages", async route => {
        await gate;
        await route.continue();
      }, {times:1});
      const next = page.waitForRequest("**/conversations/*/messages");
      await input(page).fill("Xin chào lần nữa");
      await input(page).press("Enter");
      await next;
    }
    try {
      await page.goForward();
      await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
      await expect(page.getByRole("alert")).toHaveCount(0);
      expect(await page.evaluate(() => history.state.pendingSend)).toBeUndefined();
    } finally { releaseNext(); }
    await expect(input(page)).toBeEditable();
    await expect(thread(page)).not.toContainText("Xin chào lần nữa");
  });
}

test("04 · giữ hai run đã đối soát khi tải tin lỗi và một khóa khác chưa rõ", async ({page,email}) => {
  await openChat(page,email);
  const runs: string[] = [];
  let sends = 0;
  await page.route("**/conversations/*/messages", async route => {
    if (route.request().method() !== "POST") return route.continue();
    if (++sends > 1) {
      const response = await route.fetch().catch(requestFailed);
      expect(response.status()).toBe(202);
      runs.push((await response.json()).run_id);
    }
    await route.abort();
  });
  for (const question of ["Nghỉ phép", "Chào trợ lý", "Chào bạn"]) {
    await input(page).fill(question);
    await input(page).press("Enter");
    await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  }
  expect(runs).toHaveLength(2);
  const retry = page.getByRole("button",{name:"Tải lại hội thoại"});
  await page.route("**/conversations/*/messages", route => route.abort(),{times:1});
  await retry.click();
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await page.route("**/runs/*", route => route.abort(), {times:1});
  await retry.click();
  await expect(page.getByRole("alert")).toContainText("Không thể kết nối");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await retry.click();
  for (const [index,run] of runs.entries()) {
    await expect(thread(page)).toContainText("Đang theo dõi lượt này.");
    const [res] = await Promise.all([
      page.waitForResponse("**/runs/"+run+"/cancel",{timeout:4000}),
      page.getByRole("button",{name:"Dừng"}).click({timeout:3000}),
    ]);
    expect((await res.json()).execution).toBe("cancelled");
    await expect(thread(page).getByText(/Đã dừng/)).toHaveCount(index+1);
  }
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  expect(sends).toBe(3);
});

test("04 · thử lại lượt cũ giữ thứ tự bản lưu, không phát lại SSE", async ({page,email}) => {
  await openChat(page,email);
  await page.route("**/conversations/*/messages", async route => {
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  }, {times:1});
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  const streams: string[] = [];
  page.on("request", r => { if (r.url().endsWith("/events")) streams.push(r.url()); });
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(thread(page).getByRole("article")).toHaveCount(4);
  await expect(thread(page).getByRole("article").first()).toContainText("Nghỉ phép");
  expect(streams).toEqual([]);
});

test("04 · GET A không chờ POST B thử lại sau 401", async ({page,email}) => {
  await openChat(page,email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  const tab = await page.context().newPage();
  await tab.goto("/");
  await expect(input(tab)).toBeEditable();
  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  let attempts = 0;
  await page.route("**/api/v1/conversations",async route => {
    if (++attempts === 2) await held;
    await route.continue();
  });
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect.poll(() => attempts).toBe(2);
  try {
    await page.goBack();
    await expect(thread(page)).toContainText("Xin chào", {timeout:3000});
    await tab.reload();
    await expect(input(tab)).toBeEditable({timeout:14000});
  } finally { release(); }
  await expect(input(page)).toBeEditable();
});

test("04 · mất 201 khi tab khác đã gửi câu đầu", async ({page,email}) => {
  await openChat(page,email);
  await page.route("**/api/v1/conversations", async route => {
    const {conversation_id} = await (await route.fetch().catch(requestFailed)).json();
    const response = await page.request.post("/api/v1/conversations/"+conversation_id+"/messages", {
      headers: {Authorization:route.request().headers().authorization, Origin:"https://localhost:9443",
        "X-CTU-Client":"web", "Idempotency-Key":crypto.randomUUID()},
      data:{question:"Xin chào"},
    }).catch(requestFailed);
    expect(response.status()).toBe(202);
    await route.abort();
  }, {times:1});
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await expect(thread(page)).toContainText("chưa gửi câu hỏi");
  await page.getByRole("navigation").getByText("Lịch sử").click();
  await expect(page.getByRole("main")).toContainText("Xin chào");
  await expect(page.getByRole("main")).not.toContainText("Invalid Date");
});

test("04 · chuyển trang khi chờ 202 thử lại không mở SSE cho lượt cũ", async ({page,email}) => {
  await openChat(page,email);
  await input(page).fill("Xin chào");
  await input(page).press("Enter");
  await expect(thread(page)).toContainText("Đại học Cần Thơ");
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  const keys: string[] = [];
  const streams: string[] = [];
  page.on("request", r => { if (r.url().endsWith("/events")) streams.push(r.url()); });
  await page.route("**/conversations/*/messages",async route => {
    if (route.request().method() !== "POST") return route.continue();
    keys.push(route.request().headers()["idempotency-key"]);
    const response = await route.fetch().catch(requestFailed);
    expect(response.status()).toBe(202);
    if (keys.length === 1) return route.abort();
    await gate;
    await route.fulfill({response});
  });
  await input(page).fill("Nghỉ phép");
  await input(page).press("Enter");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await input(page).press("Enter");
  await expect.poll(() => keys.length).toBe(2);
  try {
    await page.goBack();
    await expect(thread(page)).toContainText("Xin chào");
  } finally { release(); }
  await expect(input(page)).toBeEditable();
  await page.goForward();
  await expect(thread(page)).toContainText("chưa thể kiểm tra căn cứ");
  expect(keys[1] === keys[0]).toBe(true);
  expect(streams).toEqual([]);
});
