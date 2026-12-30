import { execFileSync } from "node:child_process";
import { expect, type Page } from "@playwright/test";
import { requestFailed, fillPassword, enterAccount, password, provision, signIn, signInAndAccept, test } from "./browser";

const input = (page: Page) => page.getByRole("textbox", {name:"Câu hỏi"});
async function ask(page: Page, text = "Xin chào") {
  await input(page).fill(text);
  await input(page).press("Enter");
}
const origin = "https://localhost:9443";
const headers = {Origin: origin, "X-CTU-Client":"web"};

test("29 · cookie đăng nhập mới cùng chủ không được tiếp tục POST của phiên cũ", async ({page, email})=>{
  await signInAndAccept(page, email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const second = await page.request.post("/api/v1/auth/login", {headers, data:{email, password}}).catch(requestFailed);
  expect(second.status()).toBe(200);
  let accepted = 0;
  page.on("response", r => {if(r.status() === 202) accepted++;});
  await ask(page,"Câu hỏi cũ");
  await expect(signIn(page)).toBeVisible();
  expect(accepted).toBe(0);
  await page.reload();
  await expect(input(page)).toBeEditable();
  await expect(page.getByRole("log")).toHaveCount(0);
});

test("29 · ghi thành công nhưng transaction bị hủy thì không POST tạo", async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  const posts: string[] = [];
  page.on("request", r=> {if(r.method()==="POST" && r.url().includes("/conversations")) posts.push(r.method());});
  await page.evaluate(()=>{
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function(...args) {
      const req = put.apply(this,args);
      req.addEventListener("success",()=>this.transaction.abort());
      return req;
    };
  });
  await ask(page);
  await expect(page.getByRole("alert")).toContainText("Chưa gửi");
  expect(posts).toHaveLength(0);
  await expect(input(page)).toHaveValue("Xin chào");
  await page.getByRole("link",{name:"Lịch sử"}).click();
  await expect(page.getByRole("heading",{name:"Hội thoại của tôi"})).toBeVisible();
});

// browser.ts restricts this suite to its disposable Compose project, with one worker.
function modelCalls() {
  if (process.env.VITE_UI_PREVIEW !== "1") return;
  const lines = execFileSync("docker", ["logs", process.env.COMPOSE_PROJECT_NAME + "-api-1"],
    {encoding:"utf8",stdio:["ignore","pipe","ignore"]});
  return lines.split("\n").filter(line => line.trim() === "test-model:call").length;
}

for (const status of [201,202]) {
  test("29 · mất "+status+" và F5 chỉ GET đúng giao dịch",async ({page,email})=>{
    await page.addInitScript(()=>{
      const post=BroadcastChannel.prototype.postMessage;
      Object.assign(window,{signalsOnly:true});
      BroadcastChannel.prototype.postMessage=function(value) {
        if(!["signed-in","signed-out","password-changed"].includes(value)) {
          Object.assign(window,{signalsOnly:false});
        }
        post.call(this,value);
      };
    });
    await signInAndAccept(page,email);
    await expect(input(page)).toBeEditable();
    const path = status === 201 ? "**/api/v1/conversations" : "**/conversations/*/messages";
    const before = modelCalls();
    let creates=0, sends=0, refreshes=0, checks=0;
    page.on("request",r=>{
      if(r.method()==="POST") {
        if(r.url().endsWith("/conversations")) creates++;
        if(r.url().endsWith("/messages")) sends++;
        if(r.url().endsWith("/auth/refresh")) refreshes++;
      }
      if(r.method()==="GET" && r.url().endsWith("/requests/reconcile")) checks++;
    });
    await page.route(path,async route=>{
      expect((await route.fetch().catch(requestFailed)).status()).toBe(status);
      await route.abort();
    },{times:1});
    await ask(page);
    const alert = page.getByRole("alert");
    await expect(alert).toContainText("Chưa xác nhận");
    const sealed = await page.evaluate(()=>new Promise<boolean>((resolve,reject)=>{
      const open=indexedDB.open("ctu-session");
      open.onsuccess=()=>{
        const tx=open.result.transaction("items");
        const store=tx.objectStore("items");
        const keys=store.getAllKeys();
        const values=store.getAll();
        tx.oncomplete=()=>{
          open.result.close();
          resolve(Reflect.get(window,"signalsOnly") && !localStorage.length && !sessionStorage.length &&
            !JSON.stringify([location.href,history.state,keys.result]).includes("Xin chào") &&
            keys.result.some(key=>String(key).includes("/pending/")) &&
            values.result.every(item=>Object.keys(item).sort().join(",")==="ciphertext,iv" &&
              item.iv instanceof Uint8Array && item.ciphertext instanceof ArrayBuffer));
        };
        tx.onabort=()=>reject();
      };
      open.onerror=()=>reject();
    }));
    expect(sealed).toBe(true);
    await page.reload();
    await expect(alert).toContainText("Chưa xác nhận");
    await page.getByRole("button",{name:"Tải lại hội thoại"}).click();
    await expect.poll(()=>checks).toBe(1);
    await expect(alert).toHaveCount(0);
    await expect(page.getByRole("log")).toContainText(status === 201 ? "Hội thoại đã tạo" : "Xin chào");
    expect(creates).toBe(1);
    expect(sends).toBe(status === 201 ? 0 : 1);
    expect(refreshes).toBe(1);
    if (before !== undefined) await expect.poll(modelCalls).toBe(before + sends);
  });
}

const again = (page: Page) => page.getByRole("button",{name:"Tải lại hội thoại"});
const logout = async (page: Page) => {
  await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
  await page.getByRole("main").getByRole("button",{name:"Đăng xuất"}).click();
  await expect(signIn(page)).toBeVisible();
};

test("29 · hai giao dịch chưa rõ sau F5, GET lỗi, tab mới và refresh", async ({page,context,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  const keys = new Set<string>();
  let sends=0, lookups=0;
  await page.route("**/conversations/*/messages",async route=>{
    if (route.request().method()!=="POST") return route.continue();
    keys.add(route.request().headers()["idempotency-key"]);
    if (++sends===2) expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  for(const question of ["Nghỉ phép","Xin chào"]) {
    await ask(page,question);
    await expect(again(page)).toBeVisible();
    await expect(input(page)).toBeEditable();
  }
  expect(keys.size).toBe(2);
  const peer = await context.newPage();
  await peer.goto("/");
  await expect(peer.getByRole("banner")).toContainText(email);
  const seen = new Set<string>();
  await page.route("**/requests/reconcile",async route=>{
    expect(route.request().method()).toBe("GET");
    expect(keys.has(route.request().headers()["idempotency-key"])).toBeTruthy();
    if (++lookups<=2) return route.abort();
    seen.add(route.request().headers()["idempotency-key"]);
    await route.continue();
  });
  await page.reload();
  await again(page).click();
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  expect(lookups).toBe(2);
  await again(page).click();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  expect(seen.size).toBe(2);
  expect(sends).toBe(2);
  await logout(peer);
  await expect(signIn(page)).toBeVisible();
  await enterAccount(page,email);
  await page.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(again(page)).toHaveCount(0);
  expect(lookups).toBe(4);
});

test("29 · mất 201 trước commit vẫn chỉ đọc khi F5 và GET lỗi",async ({page,email})=>{
  await signInAndAccept(page,email);
  let posts=0;
  await page.route("**/api/v1/conversations", async route=>{
    if(route.request().method()==="GET") return route.continue();
    posts++;
    await route.abort();
  });
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(again(page)).toBeVisible();
  await page.reload();
  await page.route("**/requests/reconcile",r=>r.abort(),{times:1});
  await again(page).click();
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  const checked=page.waitForResponse("**/requests/reconcile");
  await again(page).click();
  expect((await (await checked).json()).status).toBe("unknown");
  await expect(input(page)).not.toBeEditable();
  expect(posts).toBe(1);
});

test("29 · kho lỗi sau 201 giữ đích, gửi lại thủ công không tạo mới",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.evaluate(()=>{
    const put=IDBObjectStore.prototype.put;
    let first=true;
    IDBObjectStore.prototype.put=function(...args) {
      if (String(args[1]).includes("/pending/")) {
        if (!first) {
          IDBObjectStore.prototype.put=put;
          throw new DOMException("QuotaExceededError");
        }
        first=false;
      }
      return put.apply(this,args);
    };
  });
  let creates=0, sends=0;
  page.on("request",r=>{
    if (r.method()!=="POST") return;
    if (r.url().endsWith("/conversations")) creates++;
    if (r.url().endsWith("/messages")) sends++;
  });
  await ask(page);
  await expect(page.getByRole("alert")).toContainText("Chưa gửi");
  await expect(input(page)).toHaveValue("Xin chào");
  expect(sends).toBe(0);
  await input(page).press("Enter");
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  expect(creates).toBe(1);
  expect(sends).toBe(1);
});

test("29 · nhận khóa muộn sau đăng xuất, đổi người khi đang chờ ghi",async ({page,email})=>{
  let release!:()=>void;
  const gate = new Promise<void>(resolve => {release = resolve;});
  let ready!:()=>void;
  const held = new Promise<void>(resolve => {ready = resolve;});
  await page.route("**/me/session-key",async route=>{
    const response=await route.fetch().catch(requestFailed);
    expect(response.ok()).toBeTruthy();
    ready();
    await gate;
    await route.fulfill({response});
  },{times:1});
  await signInAndAccept(page,email);
  await held;
  await expect(input(page)).toBeEditable();
  let posts=0;
  page.on("request", r=> { if(r.method()==="POST" && r.url().includes("/conversations")) posts++; });
  await ask(page,"Bản nháp riêng");
  await logout(page);
  const other=provision("USER");
  await enterAccount(page,other);
  const old=page.waitForResponse("**/me/session-key");
  release();
  await old;
  await page.getByRole("button",{name:"Tôi đồng ý"}).click();
  await expect(input(page)).toBeEditable();
  await expect(input(page)).toHaveValue("");
  expect(posts).toBe(0);
});

test("29 · phiên bị thu hồi khi lấy khóa phải ẩn hồ sơ ngay",async ({page,email})=>{
  await page.route("**/me/session-key",async route=>{
    const response=await page.request.post("/api/v1/auth/logout",{headers}).catch(requestFailed);
    expect(response.status()).toBe(204);
    await route.continue();
  },{times:1});
  await signInAndAccept(page,email);
  await expect(signIn(page)).toBeVisible();
  await expect(page.getByText(email)).toHaveCount(0);
});

for (const reload of [false,true]) test("29 · thẻ đã mở trước khi mất 202 dùng lại khóa khi gửi thủ công · F5 "+reload,async ({page,context,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const peer = await context.newPage();
  await peer.goto("/");
  await peer.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
  await expect(input(peer)).toBeEditable();
  let key = "";
  await page.route("**/conversations/*/messages",async route=>{
    const response=await route.fetch().catch(requestFailed);
    if (response.status()===401) return route.fulfill({response});
    expect(response.status()).toBe(202);
    key=route.request().headers()["idempotency-key"];
    await route.abort();
  });
  await ask(page,"Nghỉ phép");
  await expect(again(page)).toBeVisible();
  expect(Boolean(key)).toBeTruthy();
  const sent=peer.waitForRequest(r=>r.method()==="POST" && r.url().endsWith("/messages"));
  await ask(peer,"Nghỉ phép");
  expect((await sent).headers()["idempotency-key"]===key).toBeTruthy();
  await expect(peer.getByRole("log").getByRole("article").filter({hasText:"Nghỉ phép"})).toHaveCount(1);
  await expect(input(peer)).toBeEditable();
  await page.unroute("**/conversations/*/messages");
  if (reload) await page.reload();
  let checked=false;
  page.on("request", r=>{
    if(r.url().endsWith("/requests/reconcile")) checked=r.headers()["idempotency-key"]===key;
  });
  await again(page).click();
  await expect.poll(()=>checked).toBe(true);
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("log").getByRole("article").filter({hasText:"Nghỉ phép"})).toHaveCount(1);
});

test("29 · một biên nhận hỏng không chặn GET của biên nhận còn nguyên",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.route("**/conversations/*/messages",route=>route.abort(),{times:2});
  for(const q of ["Nghỉ phép","Xin chào"]){
    await ask(page,q);
    await expect(again(page)).toBeVisible();
    await expect(input(page)).toBeEditable();
  }
  await page.evaluate(()=>new Promise<void>((resolve,reject)=>{
    const db=indexedDB.open("ctu-session");
    db.onsuccess=()=>{
      const tx=db.result.transaction("items","readwrite");
      const cursor=tx.objectStore("items").openCursor();
      cursor.onsuccess=()=>{
        const entry=cursor.result;
        if(!entry) return reject();
        if(!String(entry.key).includes("/pending/")) return entry.continue();
        const v=entry.value;
        new Uint8Array(v.ciphertext)[0] ^= 1;
        entry.update(v);
      };
      tx.oncomplete=()=>{ db.result.close(); resolve(); };
      tx.onabort=()=>reject();
    };
  }));
  let reads=0;
  page.on("request",r=>{if(r.url().endsWith("/requests/reconcile")) reads++;});
  await page.reload();
  await again(page).click();
  await expect.poll(()=>reads).toBe(1);
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận");
  await expect(page.getByRole("button",{name:"Dừng"})).toHaveCount(0);
});

for (const change of [{locked:true},{role:"LEGAL_OFFICER"}]) {
  test("29 · thu hồi trên hai thiết bị, thẻ nền và nối mạng lại khi " + ("role" in change ? "đổi quyền" : "khóa"),
    async ({page,context,email,request,browser})=>{
      const account = provision("USER");
      await signInAndAccept(page, account);
      await expect(input(page)).toBeEditable();
      const peer = await context.newPage();
      await peer.goto("/");
      const remote = await browser.newPage({baseURL:origin, ignoreHTTPSErrors:true});
      try {
        await remote.goto("/");
        await enterAccount(remote,account);
        await expect(input(remote)).toBeEditable();
        await expect(input(peer)).toBeEditable();
        await remote.context().setOffline(true);
        const login=await request.post("/api/v1/auth/login",{headers,data:{email,password}}).catch(requestFailed);
        expect(login.status()).toBe(200);
        const auth={...headers,Authorization:"Bearer "+(await login.json()).access_token};
        const accepted=await request.post("/api/v1/me/terms",{headers:auth,data:{accepted:true}}).catch(requestFailed);
        expect(accepted.status()).toBe(200);
        const users=await request.post("/api/v1/admin/users/search",{headers:auth,data:{email:account}}).catch(requestFailed);
        expect(users.status()).toBe(200);
        const [user]=(await users.json()).items;
        const saved=await request.patch("/api/v1/admin/users/"+user.id,{headers:auth,data:{version:user.version,...change}}).catch(requestFailed);
        expect(saved.status()).toBe(200);
        await remote.context().setOffline(false);
        await Promise.all([page,peer].map(p=>p.evaluate(()=>window.dispatchEvent(new Event("pageshow")))));
        for(const tab of [page,peer,remote]){
          await expect(signIn(tab)).toBeVisible();
          await expect(tab.getByText(account)).toHaveCount(0);
        }
      } finally {
        await remote.close();
      }
    });
}

test("29 · mất 202 ngoài 100 mục gần nhất và GET danh sách lỗi vẫn đối soát đúng đích",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  let sent=0;
  await page.route("**/conversations/*/messages",async route=>{
    if(route.request().method()!=="POST") return route.continue();
    sent++;
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await ask(page);
  await expect(again(page)).toBeVisible();
  if(!/^test-admin-[a-f0-9]{8}@example\.org$/.test(email)) throw new Error("Thiếu tài khoản thử.");
  execFileSync("docker",["compose","-f","../deploy/compose.yaml","-p",process.env.COMPOSE_PROJECT_NAME!,
    "exec","-T","postgres","psql","-U","postgres","-d","ctu","-v","ON_ERROR_STOP=1","-c",
    "INSERT INTO app.conversations(user_id,creation_hash) SELECT id, sha256(gen_random_uuid()::text::bytea) "+
    "FROM app.users CROSS JOIN generate_series(1,101) WHERE email='"+email+"'"]);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await page.route("**/api/v1/conversations",r=>r.abort());
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const lookup=page.waitForResponse("**/requests/reconcile");
  await again(page).click();
  expect((await (await lookup).json()).status).toBe("recorded");
  await expect(again(page)).toHaveCount(0);
  expect(sent).toBe(1);
});

test("29 · mở lại thẻ khi GET hồ sơ bị 429 phải ẩn thông tin và cho xác minh lại",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.route("**/api/v1/me",route=>route.fulfill({status:429,headers:{"Retry-After":"2"},json:{}}),{times:1});
  await page.evaluate(()=>window.dispatchEvent(new Event("pageshow")));
  await expect(page.getByRole("alert")).toContainText("2 giây");
  await expect(page.getByText(email)).toHaveCount(0);
  await page.getByRole("button",{name:"Thử tải lại hồ sơ"}).click();
  await expect(input(page)).toBeEditable();
});

test("29 · thiếu khóa tạm thời sau mất 202, GET thành công phải xóa cảnh báo",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.route("**/conversations/*/messages", async route=>{
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  },{times:1});
  await ask(page);
  await expect(again(page)).toBeVisible();
  await page.route("**/me/session-key",route=>route.abort());
  await page.reload();
  await expect(again(page)).toBeVisible();
  await page.unroute("**/me/session-key");
  const lookup=page.waitForResponse("**/requests/reconcile");
  await again(page).click();
  expect((await (await lookup).json()).status).toBe("recorded");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(again(page)).toHaveCount(0);
});

test("29 · rời trang khi chờ khóa, mất 201, F5 trang khác rồi Back", async ({page,email})=>{
  let release!:()=>void;
  const gate=new Promise<void>(resolve=>{release=resolve;});
  await page.route("**/me/session-key",async route=>{
    const response=await route.fetch().catch(requestFailed);
    await gate;
    await route.fulfill({response});
  },{times:1});
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  let posts=0;
  await page.route("**/api/v1/conversations",async route=>{
    if(route.request().method()!=="POST") return route.continue();
    posts++;
    expect((await route.fetch().catch(requestFailed)).status()).toBe(201);
    await route.abort();
  });
  await ask(page);
  await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
  const lost=page.waitForEvent("requestfailed",r=>r.url().endsWith("/conversations"));
  release();
  await lost;
  await page.reload();
  await expect(page.getByRole("main").getByRole("button",{name:"Đăng xuất"})).toBeVisible();
  await page.goBack();
  await expect(again(page)).toBeVisible();
  await again(page).click();
  await expect(page.getByRole("log")).toContainText("Hội thoại đã tạo");
  expect(posts).toBe(1);
});

test("29 · thiếu biên nhận sau F5 không cấp khóa khác khi cùng giao dịch chưa rõ",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  let sends=0;
  await page.route("**/conversations/*/messages",async route=>{
    if(route.request().method()!=="POST") return route.continue();
    sends++;
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await ask(page);
  await expect(again(page)).toBeVisible();
  await page.evaluate(()=>new Promise<void>((resolve,reject)=>{
    const req=indexedDB.deleteDatabase("ctu-session");
    req.onsuccess=()=>resolve();
    req.onerror=()=>reject();
  }));
  await page.reload();
  await expect(again(page)).toBeVisible();
  await ask(page);
  await expect(page.getByRole("alert")).toContainText("Chưa gửi");
  expect(sends).toBe(1);
  await expect(page.getByRole("log")).toContainText("Xin chào");
});

for (const phase of ["202", "đối soát"]) {
  test("29 · không áp phản hồi muộn khi đổi phiên trong lúc chờ " + phase, async ({page,context,email})=>{
    await signInAndAccept(page,email);
    await expect(input(page)).toBeEditable();
    const messages="**/conversations/*/messages";
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{ release=resolve; });
    let ready!:()=>void;
    const received=new Promise<void>(resolve=>{ ready=resolve; });
    let finished!:()=>void;
    const delivered=new Promise<void>(resolve=>{ finished=resolve; });
    let sends=0, streams=0;
    page.on("request",r=>{
      if (r.method()==="POST" && r.url().endsWith("/messages")) sends++;
      if (r.url().endsWith("/events")) streams++;
    });
    if (phase==="đối soát") {
      await page.route(messages, async route=>{
        expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
        await route.abort();
      },{times:1});
    }
    await page.route(phase==="202" ? messages : "**/requests/reconcile",async route=>{
      const response=await route.fetch().catch(requestFailed);
      expect(response.status()).toBe(phase==="202" ? 202 : 200);
      ready();
      await gate;
      await route.fulfill({response}).catch(()=>undefined);
      finished();
    },{times:1});
    await ask(page,"Nghỉ phép");
    if (phase==="đối soát") await again(page).click();
    await received;
    try {
      const peer=await context.newPage();
      await peer.goto("/");
      await expect(input(peer)).toBeEditable();
      if (phase==="202") {
        await logout(peer);
      } else {
        await peer.getByRole("button",{name:"Hồ sơ cá nhân"}).click();
        await peer.getByRole("button",{name:"Đổi mật khẩu",exact:true}).click();
        const replacement=crypto.randomUUID();
        await fillPassword(peer.getByLabel("Mật khẩu mới",{exact:true}), replacement);
        await fillPassword(peer.getByLabel("Xác nhận mật khẩu mới",{exact:true}), replacement);
        await fillPassword(peer.getByLabel("Mật khẩu hiện tại",{exact:true}), password);
        await peer.getByRole("button",{name:"Lưu mật khẩu"}).click();
      }
      await expect(signIn(page)).toBeVisible();
      const next=provision("USER");
      await enterAccount(page,next);
      await page.getByRole("button",{name:"Tôi đồng ý",exact:true}).click();
      await expect(page.getByRole("banner")).toContainText(next);
    } finally { release(); }
    await delivered;
    await expect(input(page)).toBeEditable();
    await expect(page.getByRole("main")).not.toContainText("Nghỉ phép");
    await expect(page.getByRole("log")).toHaveCount(0);
    expect(sends).toBe(1);
    expect(streams).toBe(0);
  });
}

test("29 · đọc kho lỗi tạm thời không tạo biên nhận giả", async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  const log=page.getByRole("log");
  await expect(log).toContainText("Đại học Cần Thơ");
  await expect(input(page)).toBeEditable();
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  await page.evaluate(()=>{
    const open=IDBFactory.prototype.open;
    IDBFactory.prototype.open=()=>{ throw new DOMException("Unavailable"); };
    Object.assign(window,{restoreStore:()=>{IDBFactory.prototype.open=open;}});
  });
  await page.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
  await expect(log).toContainText("Đại học Cần Thơ");
  await page.evaluate(()=>Reflect.get(window,"restoreStore")());
  await ask(page,"Nghỉ phép");
  await expect(log).toContainText("chưa thể kiểm tra căn cứ");
});

test("29 · mất riêng một biên nhận sau F5 không cấp khóa mới", async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  let sends=0;
  await page.route("**/conversations/*/messages",async route=>{
    if(route.request().method()!=="POST") return route.continue();
    sends++;
    if (sends===1) expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  });
  await ask(page);
  await expect(again(page)).toBeVisible();
  await page.evaluate(()=>new Promise<void>((resolve,reject)=>{
    const db=indexedDB.open("ctu-session");
    db.onsuccess=()=>{
      const tx=db.result.transaction("items","readwrite");
      const cursor=tx.objectStore("items").openCursor();
      cursor.onsuccess=()=>{
        const entry=cursor.result;
        if(!entry) return reject();
        if(!String(entry.key).includes("/pending/")) return entry.continue();
        Object.assign(window,{lostPath:entry.key});
      };
      tx.oncomplete=()=>{ db.result.close(); resolve(); };
      tx.onabort=()=>reject();
    };
  }));
  await ask(page,"Nghỉ phép");
  await expect.poll(()=>sends).toBe(2);
  await expect(again(page)).toBeVisible();
  await page.evaluate(()=>new Promise<void>((resolve,reject)=>{
    const db=indexedDB.open("ctu-session");
    db.onsuccess=()=>{
      const tx=db.result.transaction("items","readwrite");
      tx.objectStore("items").delete(Reflect.get(window,"lostPath"));
      tx.oncomplete=()=>{ db.result.close(); resolve(); };
      tx.onabort=()=>reject();
    };
  }));
  await page.reload();
  const read=page.waitForResponse("**/requests/reconcile");
  await again(page).click();
  expect((await (await read).json()).status).toBe("unknown");
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("alert")).toContainText("Chưa gửi");
  expect(sends).toBe(2);
});

for(const evicted of [false,true]) test("29 · rời trang lúc chờ khóa gửi rồi mất 202 và " +
  (evicted ? "mất biên nhận" : "danh sách lỗi"), async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(input(page)).toBeEditable();
  await expect.poll(()=>page.evaluate(()=>!!history.state.chatMatch)).toBe(true);
  await page.evaluate(()=>{
    const request=navigator.locks.request.bind(navigator.locks);
    const wait=new Promise<void>(resolve=>Object.assign(window,{unlockSend:resolve}));
    navigator.locks.request=new Proxy(request,{
      async apply(target,receiver,args) {
        if(args[0].startsWith("ctu-send-")) await wait;
        return Reflect.apply(target,receiver,args);
      },
    });
  });
  await page.route("**/conversations/*/messages",async route=>{
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  },{times:1});
  const lost=page.waitForEvent("requestfailed",r=>r.url().endsWith("/messages"));
  await ask(page,"Nghỉ phép");
  await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
  await page.evaluate(()=>Reflect.get(window,"unlockSend")());
  await lost;
  if (evicted) {
    await page.evaluate(()=>new Promise<void>((resolve,reject)=>{
      const db=indexedDB.open("ctu-session");
      db.onsuccess=()=>{
        const tx=db.result.transaction("items","readwrite");
        const cursor=tx.objectStore("items").openCursor();
        cursor.onsuccess=()=>{
          const entry=cursor.result;
          if(!entry) return;
          if(String(entry.key).includes("/pending/")) entry.delete();
          entry.continue();
        };
        tx.oncomplete=()=>{ db.result.close(); resolve(); };
        tx.onabort=()=>reject();
      };
    }));
  } else await page.route("**/conversations",r=>r.abort());
  await page.reload();
  await expect(page.getByRole("main").getByRole("button",{name:"Đăng xuất"})).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  if (evicted) {
    let sends=0;
    await page.route("**/conversations/*/messages",r=>{
      if (r.request().method()!=="POST") return r.continue();
      sends++;
      return r.abort();
    });
    await ask(page,"Nghỉ phép");
    await expect(page.getByRole("alert")).toContainText("Chưa gửi");
    expect(sends).toBe(0);
    return;
  }
  const lookup=page.waitForResponse("**/requests/reconcile");
  await again(page).click();
  expect((await (await lookup).json()).status).toBe("recorded");
});

test("29 · ghi và xóa biên nhận cùng đích dùng chung Web Lock", async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  await expect(input(page)).toBeEditable();
  await page.evaluate(()=>{
    const names:string[]=[];
    Object.assign(window,{sendLocks:names});
    navigator.locks.request=new Proxy(navigator.locks.request,{
      apply(target,receiver,args) {
        if(args[0].startsWith("ctu-send-")) names.push(args[0]);
        return Reflect.apply(target,receiver,args);
      },
    });
  });
  await ask(page,"Nghỉ phép");
  await expect(page.getByRole("log")).toContainText("chưa thể kiểm tra căn cứ");
  expect(await page.evaluate(()=>{
    const names=Reflect.get(window,"sendLocks") as string[];
    return [names.length,new Set(names).size];
  })).toEqual([2,1]);
});

for (const scenario of ["rời Chat", "chỉ đọc ở thẻ khác"]) {
  test("29 · nhận 202 sau khi "+scenario+" rồi F5 không chặn câu sau", async ({page,context,email})=>{
    await signInAndAccept(page,email);
    await expect(input(page)).toBeEditable();
    await ask(page);
    await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
    await expect(input(page)).toBeEditable();
    const other=scenario==="rời Chat" ? page : await context.newPage();
    if(other!==page) {
      await other.goto("/");
      await expect(input(other)).toBeEditable();
      await page.reload();
      await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
      await expect(input(page)).toBeEditable();
    }
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{release=resolve;});
    await page.route("**/conversations/*/messages",async route=>{
      const response=await route.fetch().catch(requestFailed);
      if(response.status()===401) return route.fulfill({response});
      expect(response.status()).toBe(202);
      await gate;
      await route.fulfill({response});
    });
    const sent=page.waitForRequest(r=>r.method()==="POST" && r.url().endsWith("/messages"));
    await ask(page,"Nghỉ phép");
    await sent;
    if(other===page) {
      await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
    } else {
      await other.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
      await expect(again(other)).toBeVisible();
    }
    await page.evaluate(()=>{
      const retired=new Promise<void>(resolve=>{
        navigator.locks.request=new Proxy(navigator.locks.request,{
          async apply(target,receiver,args) {
            const result=await Reflect.apply(target,receiver,args);
            if(args[0].startsWith("ctu-send-")) resolve();
            return result;
          },
        });
      });
      Object.assign(window,{retired});
    });
    release();
    await page.evaluate(()=>Reflect.get(window,"retired"));
    await page.unroute("**/conversations/*/messages");
    await other.reload();
    if(other===page) {
      await expect(page.getByRole("main").getByRole("button",{name:"Đăng xuất"})).toBeVisible();
      await page.goBack();
    }
    await expect(other.getByRole("log")).toContainText("Nghỉ phép");
    await expect(again(other)).toHaveCount(0);
    await expect(input(other)).toBeEditable();
    await ask(other,"Câu tiếp");
    await expect(other.getByRole("log")).toContainText("Câu tiếp");
  });
}

for (const status of [201, 202]) {
  test("29 · F5 lỗi refresh tạm thời sau mất " + status + " vẫn đối soát chỉ đọc", async ({page,email})=>{
    await signInAndAccept(page,email);
    await expect(input(page)).toBeEditable();
    let posts=0;
    let key="";
    page.on("request",r=>{
      if(r.method()==="POST" && r.url().includes("/conversations")) posts++;
    });
    const path=status===201 ? "**/api/v1/conversations" : "**/conversations/*/messages";
    await page.route(path,async route=>{
      if(route.request().method()!=="POST") return route.continue();
      key=route.request().headers()["idempotency-key"];
      expect((await route.fetch().catch(requestFailed)).status()).toBe(status);
      await route.abort();
    });
    await ask(page);
    await expect(again(page)).toBeVisible();
    await page.route("**/auth/refresh",r=>status===201 ? r.abort() :
      r.fulfill({status:429,headers:{"Retry-After":"2"},json:{}}),{times:1});
    await page.reload();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByText(email)).toHaveCount(0);
    const retry=page.getByRole("button",{name:"Thử tải lại hồ sơ"});
    await expect(retry).toBeVisible();
    await retry.click();
    const lookup=page.waitForResponse("**/requests/reconcile");
    await again(page).click();
    const response=await lookup;
    expect(response.request().method()).toBe("GET");
    expect(!!key && response.request().headers()["idempotency-key"]===key).toBe(true);
    expect((await response.json()).status).toBe("recorded");
    await expect(page.getByRole("alert")).toHaveCount(0);
    expect(posts).toBe(status===201 ? 1 : 2);
  });
}

test("29 · dấu chờ phiên cũ không chặn câu mới của cùng chủ sau đăng nhập lại",async ({page,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.route("**/conversations/*/messages",async route=>{
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  },{times:1});
  await ask(page);
  await expect(again(page)).toBeVisible();
  await expect.poll(()=>page.evaluate(()=>!!history.state.chatMatch)).toBe(true);
  await logout(page);
  await enterAccount(page,email);
  await expect(page.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true})).toBeEnabled();
  let checks=0;
  page.on("request",r=>{ if (r.url().endsWith("/requests/reconcile")) checks++; });
  await page.goBack();
  await expect(page.getByRole("log")).toContainText("Xin chào");
  await expect(again(page)).toHaveCount(0);
  await expect(input(page)).toBeEditable();
  await ask(page,"Nghỉ phép");
  await expect(page.getByRole("log")).toContainText("Nghỉ phép");
  expect(checks).toBe(0);
});

test("29 · GET đối soát thử lại sau 401 không giữ khóa đăng xuất vô hạn", async ({page,context,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await page.route("**/conversations/*/messages", async route=>{
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  }, {times:1});
  await ask(page);
  await expect(again(page)).toBeVisible();
  const peer=await context.newPage();
  await peer.goto("/");
  await expect(input(peer)).toBeEditable();
  let release!:()=>void;
  const gate=new Promise<void>(resolve=>{release=resolve;});
  let ready!:()=>void;
  const held=new Promise<void>(resolve=>{ready=resolve;});
  let tries=0;
  await page.route("**/requests/reconcile",async route=>{
    if (++tries===1) return route.fulfill({status:401,json:{}});
    ready();
    await gate;
    await route.abort();
  });
  try {
    await again(page).click();
    await held;
    await peer.getByRole("link",{name:"Tài khoản",exact:true}).click();
    await peer.getByRole("main").getByRole("button",{name:"Đăng xuất"}).click();
    await expect(signIn(peer)).toBeVisible({timeout:16000});
    await expect(signIn(page)).toBeVisible();
  } finally {
    release();
  }
});

test("29 · mở hội thoại có 202 chưa rõ ở tab khác lúc chờ gửi", async ({page,context,email})=>{
  await signInAndAccept(page,email);
  await expect(input(page)).toBeEditable();
  await ask(page);
  await expect(page.getByRole("log")).toContainText("Đại học Cần Thơ");
  const other=await context.newPage();
  await other.goto("/");
  await other.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
  await expect(input(other)).toBeEditable();
  await other.route("**/conversations/*/messages",async route=>{
    expect((await route.fetch().catch(requestFailed)).status()).toBe(202);
    await route.abort();
  },{times:1});
  await ask(other,"Nghỉ phép");
  await expect(again(other)).toBeVisible();
  await page.getByRole("button",{name:"Hội thoại mới"}).click();
  let release!:()=>void;
  const gate=new Promise<void>(resolve=>{release=resolve;});
  await page.route("**/conversations/*/messages",async route=>{
    await gate;
    await route.abort();
  },{times:1});
  try {
    const sending=page.waitForRequest(r=>r.method()==="POST" && r.url().endsWith("/messages"));
    await ask(page,"Câu khác");
    await sending;
    await page.getByRole("navigation").getByRole("button",{name:"Xin chào",exact:true}).click();
    await expect(page.getByRole("log")).toContainText("Nghỉ phép");
    await expect(again(page)).toBeVisible();
  } finally {
    release();
  }
});
