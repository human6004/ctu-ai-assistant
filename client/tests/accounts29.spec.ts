import { expect, type Page } from "@playwright/test";
import { requestFailed, fillPassword, enterAccount, signInAndAccept, test } from "./browser";

async function capture(page: Page, name: string) {
  expect(await page.locator(".shell-page").evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  if (process.env.CTU_ACCOUNT_SCREENSHOTS === "1") {
    await page.screenshot({ path: "../.scratch/ctu-ai-assistant-mvp/evidence/29/" + name + ".png", animations: "disabled" });
  }
}

test.describe("Tài khoản và hồ sơ", () => {
  test("29 · bỏ PATCH hồ sơ muộn khi kiểm tra phiên trả 429", async ({page,email})=>{
    const errors: Error[]=[];
    page.on("pageerror",error=>errors.push(error));
    await signInAndAccept(page,email);
    await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
    await page.getByLabel("Chức danh").fill("Giảng viên");
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{ release=resolve; });
    let committed!:()=>void;
    const saved=new Promise<void>(resolve=>{ committed=resolve; });
    await page.route("**/me/preferences",async route=>{
      const response=await route.fetch().catch(requestFailed);
      expect(response.status()).toBe(200);
      committed();
      await gate;
      await route.fulfill({response});
    });
    await page.getByRole("button",{name:"Lưu thay đổi"}).click();
    await saved;
    await expect(page.locator("form[aria-busy=true]")).toHaveAttribute("inert","");
    await page.route("**/api/v1/me",route=>route.fulfill({status:429,headers:{"Retry-After":"2"},json:{}}),{times:1});
    await page.evaluate(()=>window.dispatchEvent(new Event("pageshow")));
    const retry=page.getByRole("button",{name:"Thử tải lại hồ sơ"});
    await expect(retry).toBeVisible();
    const done=page.waitForEvent("requestfinished",r=>r.url().endsWith("/me/preferences"));
    release();
    await done;
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    expect(errors).toHaveLength(0);
    await retry.click();
    await expect(page.getByLabel("Chức danh")).toHaveValue("Giảng viên");
  });

  test("ADMIN · thử lại, tìm và lọc tài khoản, chế độ USER qua F5", async ({ page, email }) => {
    await signInAndAccept(page, email);
    await page.route("**/admin/users/search", route => route.abort(), { times: 1 });
    await page.getByRole("link", { name: "Quản lý tài khoản" }).click();
    const retry = page.getByRole("button", { name: "Thử lại", exact: true });
    await expect(retry).toBeVisible();
    await retry.click();
    const search = page.getByLabel("Tìm theo email");
    await search.fill(email);
    await search.press("Enter");
    const row = page.getByRole("listitem").filter({ hasText: email });
    await expect(row).toContainText("Quản trị viên");
    await expect(row.getByRole("button")).toHaveCount(0);
    await page.getByRole("combobox", { name: "Vai trò", exact: true }).selectOption("USER");
    await expect(page.getByText("Không có tài khoản phù hợp")).toBeVisible();
    await page.getByRole("button", { name: "Ẩn mục quản trị" }).click();
    const back = page.getByRole("button", { name: "Hiện mục quản trị" });
    await expect(back).toBeVisible();
    const verified = page.waitForResponse("**/api/v1/me");
    await page.reload();
    expect((await (await verified).json()).role).toBe("ADMIN");
    await expect(back).toBeVisible();
    await expect(page.getByRole("link", { name: /Quản lý tri thức|Quản lý tài khoản/ })).toHaveCount(0);
    await expect(page.locator("header")).toContainText("Quản trị viên");
    await back.click();
    await expect(page.getByRole("link", { name: /Quản lý tri thức|Quản lý tài khoản/ })).toHaveCount(2);
    await expect(search).toBeVisible();
  });

  for (const [channel, role] of [["web", "USER"], ["web", "LEGAL_OFFICER"], ["mobile", "USER"]] as const) {
    test("Cấp " + role + " · đăng nhập, sửa hồ sơ và F5 trên " + channel, async ({ page, email, browser }) => {
      const initial = crypto.randomUUID();
      const suffix = crypto.randomUUID().slice(0, 8);
      const target = "ctu-" + suffix + "@example.org";
      const unit = "Đơn vị thử " + suffix;
      const name = "Nguyễn An " + suffix;
      await page.setViewportSize({ width: 1440, height: 960 });
      await signInAndAccept(page, email);
      await page.getByRole("link", { name: "Quản lý tài khoản" }).click();
      const create = page.getByRole("button", { name: "Cấp tài khoản", exact: true });
      await expect(create).toBeVisible();
      await create.press("Enter");
      const dialog = page.getByRole("dialog");
      await expect(dialog.getByLabel("Email")).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(create).toBeFocused();
      async function submit(email: string) {
        await create.click();
        await dialog.getByLabel("Email").fill(email);
        await dialog.getByLabel("Họ và tên").fill(name);
        await dialog.getByLabel("Vai trò cấp").selectOption(role);
        const office = dialog.getByRole("combobox", { name: "Đơn vị", exact: true });
        if (email === target) {
          await office.selectOption("new");
          await dialog.getByLabel("Tên đơn vị mới").fill(unit);
        } else await office.selectOption({ label: unit });
        await dialog.getByLabel("Chức danh").fill("Giảng viên");
        await fillPassword(dialog.getByLabel("Mật khẩu ban đầu"), initial);
        await dialog.getByRole("button", { name: "Xác nhận cấp" }).click();
      }
      await submit(target);
      const row = page.getByRole("listitem").filter({ hasText: target });
      await expect(row).toContainText(role === "USER" ? "Người dùng" : "Người duyệt tài liệu");
      await expect(row).toContainText(unit);
      const search = page.getByLabel("Tìm theo email hoặc họ tên");
      await search.fill(name.toUpperCase());
      const filtered = page.waitForResponse("**/admin/users/search");
      await search.press("Enter");
      expect((await filtered).status()).toBe(200);
      await expect(row).toContainText(name);
      await search.fill(target);
      await search.press("Enter");
      await capture(page, "accounts-web");
      if (channel === "web") {
        await submit(target.toUpperCase());
        await expect(dialog.getByRole("alert")).toContainText("Email đã được cấp");
        await dialog.getByRole("button", { name: "Hủy" }).click();
      }

      const owner = await browser.newPage({ ignoreHTTPSErrors: true, viewport: channel === "mobile"
        ? { width: 390, height: 844 } : { width: 1280, height: 900 } });
      try {
        if (channel === "mobile") await owner.addInitScript(() =>
          Object.defineProperty(navigator, "userAgentData", { value: { mobile: true } }));
        await owner.goto(new URL("/", page.url()).href);
        await enterAccount(owner, target, initial);
        await owner.getByRole("button",{name:"Tôi đồng ý", exact:true}).click();
        await expect(owner.locator(".shell")).toHaveAttribute("data-channel", channel);
        await owner.evaluate(() => { location.hash = "/admin"; });
        await expect(owner.getByRole("main")).toContainText("Không có quyền");
        await owner.evaluate(() => { location.hash = "/account"; });
        const position = owner.getByLabel("Chức danh");
        const fullName = owner.getByLabel("Họ và tên");
        await expect(fullName).toHaveValue(name);
        const address = owner.getByLabel("Cách xưng hô");
        const office = owner.getByLabel("Đơn vị công tác");
        await expect(position).toHaveValue("Giảng viên");
        await expect(office.locator("option:checked")).toHaveText(unit);
        await expect(owner.getByRole("main")).not.toContainText(/Giới tính|Đổi vai trò/);
        if (channel === "web") {
          // First consent changed the target version. Load it before editing.
          const refreshed = page.waitForResponse(response => response.url().endsWith("/admin/users/search"));
          await page.getByRole("button", { name: "Tìm", exact: true }).click();
          await refreshed;
          await row.getByRole("button", { name: "Sửa hồ sơ" }).click();
          await dialog.getByLabel("Họ và tên").fill("Hồ sơ " + suffix);
          await dialog.getByLabel("Chức danh").fill("Trưởng phòng");
          await dialog.getByRole("combobox", { name: "Đơn vị", exact: true }).selectOption("new");
          await dialog.getByLabel("Tên đơn vị mới").fill(unit + " B");
          await dialog.getByRole("button", { name: "Lưu hồ sơ" }).click();
          await expect(row).toContainText("Trưởng phòng");
          await position.fill("Cũ");
          await owner.getByRole("button", { name: "Lưu thay đổi" }).click();
          await expect(owner.getByRole("alert")).toContainText("Hồ sơ đã thay đổi");
          await owner.getByRole("button", { name: "Tải lại hồ sơ" }).click();
          await expect(position).toHaveValue("Trưởng phòng");
          await expect(fullName).toHaveValue("Hồ sơ " + suffix);
          await office.selectOption({ label: unit });
        }
        await fullName.fill("Lê An " + suffix);
        await position.fill("Chuyên viên");
        await address.selectOption("Thầy/Cô");
        await expect(owner.getByRole("alert")).toHaveCount(0);
        await expect(owner.getByRole("button", { name: "Lưu thay đổi" })).toBeEnabled();
        await owner.getByRole("button", { name: "Lưu thay đổi" }).click();
        await expect(owner.getByText("Đã lưu hồ sơ.")).toBeVisible();
        await owner.reload();
        await expect(fullName).toHaveValue("Lê An " + suffix);
        await expect(owner.locator(".shell-account-meta > span")).toHaveText("Lê An " + suffix);
        await expect(position).toHaveValue("Chuyên viên");
        await expect(address).toHaveValue("Thầy/Cô");
        await expect(office.locator("option:checked")).toHaveText(unit);
        await address.scrollIntoViewIfNeeded();
        await capture(owner, "profile-" + channel);
        await owner.evaluate(() => { location.hash = "/chat"; });
        await expect(owner.getByRole("heading", { name: "Xin chào Thầy/Cô!" })).toBeVisible();
        if (role === "USER") {
          await row.getByRole("button", { name: "Đổi vai trò" }).click();
          await expect(dialog).toContainText("Người duyệt tài liệu");
          await dialog.getByRole("button", { name: "Xác nhận" }).click();
          await expect(dialog.getByRole("alert")).toContainText("Hồ sơ đã thay đổi");
          await dialog.getByRole("button", { name: "Tải lại danh sách" }).click();
          await expect(row).toContainText("Chuyên viên");
          await page.setViewportSize({ width: 1024, height: 760 });
          for (const [action, result] of [["Đổi vai trò", "Người duyệt tài liệu"], ["Khóa", "Đã khóa"], ["Mở khóa", "Đang hoạt động"]]) {
            await row.getByRole("button", { name: action, exact: true }).click();
            await expect(dialog).toContainText(result);
            await dialog.getByRole("button", { name: "Xác nhận" }).click();
            await expect(row).toContainText(result);
            if (action === "Đổi vai trò") {
              await owner.reload();
              await expect(owner.getByRole("button", { name: "Đăng nhập" })).toBeVisible();
              if (channel === "mobile") {
                await enterAccount(owner, target, initial);
                await expect(owner.getByRole("alert")).toContainText("chỉ đăng nhập được trên máy tính");
                await owner.reload();
                await expect(owner.getByRole("button", { name: "Đăng nhập" })).toBeVisible();
              }
            }
            if (action === "Khóa") {
              await page.getByLabel("Trạng thái").selectOption("Đang hoạt động");
              await expect(page.getByText("Không có tài khoản phù hợp")).toBeVisible();
              await page.getByLabel("Trạng thái").selectOption("Đã khóa");
              await expect(row).toBeVisible();
              await row.scrollIntoViewIfNeeded();
              await capture(page, "accounts-narrow");
              await page.getByLabel("Trạng thái").selectOption("");
              await expect(row).toBeVisible();
            }
          }
        }
      } finally {
        await owner.close();
      }
    });
  }
  for (const status of [401, 429]) test("29 · rời hồ sơ trước khi refresh trả "+status, async ({page,email})=>{
    await signInAndAccept(page,email);
    await expect(page.getByRole("textbox",{name:"Câu hỏi"})).toBeEditable();
    await page.route("**/api/v1/me",r=>r.fulfill({status:401,json:{}}),{times:1});
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{release=resolve;});
    await page.route("**/auth/refresh",async r=>{
      await gate;
      await r.fulfill({status,headers:{"Retry-After":"2"},json:{}});
    },{times:1});
    const held=page.waitForRequest("**/auth/refresh");
    await page.getByRole("link",{name:"Tài khoản",exact:true}).click();
    await held;
    await page.getByRole("navigation").getByRole("link",{name:"Lịch sử"}).click();
    release();
    await expect(page.getByRole("button",{name:status===401 ? "Đăng nhập" : "Thử tải lại hồ sơ",exact:true})).toBeVisible();
    await expect(page.getByText(email)).toHaveCount(0);
  });
});
