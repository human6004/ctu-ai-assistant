import { expect } from "@playwright/test";
import { enterAndAccept, provision, test } from "./browser";

for (const channel of ["web", "mobile"]) {
  test("Production · giữ kênh và không tải bản mẫu trên " + channel, async ({ page }) => {
    const email = provision(channel === "web" ? "ADMIN" : "USER");
    await page.setViewportSize({ width: 1440, height: 900 });
    const scripts: string[] = [];
    page.on("request", request => {
      if (request.resourceType() === "script") scripts.push(request.url());
    });
    if (channel === "mobile") {
      await page.addInitScript(() => {
        Object.assign(window, { Capacitor: { getPlatform: () => "android", isNativePlatform: () => true } });
      });
    }
    await page.goto("/?VITE_UI_PREVIEW=1&channel=" + (channel === "mobile" ? "web" : "mobile"));
    await enterAndAccept(page, email);
    await expect(page.locator(".shell")).toHaveAttribute("data-channel", channel);
    const main = page.getByRole("main");
    for (const [route, text] of [
      ["documents", "Không tìm thấy khu vực"], ["account", email],
      ["legal", channel === "mobile" ? "Không có quyền truy cập" : "Chưa mở được kho tài liệu"],
      ["admin", channel === "mobile" ? "Không có quyền truy cập" : "Quản lý tài khoản"],
    ]) {
      await page.evaluate(path => { location.hash = "/" + path; }, route);
      await expect(main).toContainText(text);
      await expect(main).not.toContainText(/Dữ liệu mẫu|CC-04|PH-101|GR-06|Xem trước/);
      await expect(page.locator(".shell")).toHaveAttribute("data-channel", channel);
    }
    expect(scripts).toHaveLength(1);
  });
}
