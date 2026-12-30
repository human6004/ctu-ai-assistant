import assert from "node:assert/strict";
import { test } from "node:test";
import { backendOrigin } from "../src/transport/backendOrigin.ts";

test("30 · chỉ dùng đúng máy chủ HTTPS được chọn, không tự sửa đường dẫn hoặc thông tin đăng nhập", () => {
  assert.equal(backendOrigin(" https://CTU.example:443/ "), "https://ctu.example");
  assert.equal(backendOrigin("https://localhost:9443"), "https://localhost:9443");
  for (const invalid of [
    "", "http://example.org", "https://user:pw@example.org", "https://@example.org",
    "https://example.org/api", "https://example.org/..", "https://example.org?x",
    "https://example.org#", "https://ctu.localhost", "https://host:0", "https://example.org:65536",
    "https://good.example\\@evil.example", "https://bad\nhost", "https://127.1",
  ]) assert.equal(backendOrigin(invalid), undefined);
});
