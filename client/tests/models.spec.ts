import { expect } from "@playwright/test";
import { signInAndAccept, test } from "./browser";

test("Cấu hình AI kiểm tra lại sau khi sửa và xóa ô khóa khi đổi đích", async ({ page, email }) => {
  const first = "http://localhost:11434/v1";
  const second = "http://localhost:8888/v1";
  const item = { scope: "chat", revision: 0, base_url: first, model_id: "demo", has_key: true,
    ready: true, allowed: { [first]: "trusted", [second]: "trusted" } };
  const data = { enabled: true, items: [item], active_embedding: null };
  await page.route("**/api/v1/admin/models/check", route => route.fulfill({ status: 204 }));
  await page.route("**/api/v1/admin/models", async route => {
    if (route.request().method() === "POST") {
      const body = route.request().postDataJSON();
      expect(body.api_key).toBe("");
      item.revision++;
      item.base_url = body.base_url;
      item.model_id = body.model_id;
      item.has_key = false;
    }
    await route.fulfill({ json: data });
  });
  await signInAndAccept(page, email);
  await page.getByRole("link", { name: "Quản lý AI", exact: true }).click();
  await page.getByText("Kiểm tra và chỉnh sửa").click();
  const apply = page.getByRole("button", { name: "Áp dụng", exact: true });
  const check = page.getByRole("button", { name: "Kiểm tra kết nối" });
  await expect(apply).toBeDisabled();
  const advanced = page.getByText("Nâng cao", { exact: true });
  await advanced.click();
  const password = page.getByLabel("API Key");
  await password.fill("synthetic");
  await check.click();
  await expect(apply).toBeEnabled();
  await page.getByLabel("Base URL").selectOption(second);
  await expect(password).toHaveValue("");
  await expect(apply).toBeDisabled();
  await advanced.click();
  await check.click();
  await expect(password).toBeFocused();
  await page.getByLabel("Không dùng khóa").check();
  await page.getByLabel("Model ID").fill("new-model");
  await check.click();
  await apply.click();
  await expect(page.getByText(/Đã áp dụng cho lượt hỏi/)).toBeVisible();
  await page.reload();
  await expect(page.getByText("new-model · " + second + " · Không dùng khóa")).toBeVisible();
});
