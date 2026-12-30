import assert from "node:assert/strict";
import { it } from "node:test";
import { computeViewportMetrics } from "../src/app/viewport.ts";
import { backendOrigin } from "../src/transport/backendOrigin.ts";

it("Mobile viewport distinguishes browser chrome from the virtual keyboard", () => {
  for (const [layout, visible, offsetTop, keyboardOpen] of [
    [844, 844, 0, false], [640, 640, 0, false], [844, 810, 0, false],
    [844, 500, 0, true], [640, 340, 24, true], [390, 220, 0, true],
  ] as const) {
    assert.deepEqual(computeViewportMetrics(layout, visible, offsetTop), {
      height: layout === visible ? null : visible, offsetTop, keyboardOpen,
    });
  }
});

it("30 · chỉ dùng đúng máy chủ HTTPS được chọn, không tự sửa đường dẫn hoặc thông tin đăng nhập", () => {
  assert.equal(backendOrigin(" https://CTU.example:443/ "), "https://ctu.example");
  assert.equal(backendOrigin("https://localhost:9443"), "https://localhost:9443");
  for (const invalid of [
    "", "http://example.org", "https://user:pw@example.org", "https://@example.org",
    "https://example.org/api", "https://example.org/..", "https://example.org?x",
    "https://example.org#", "https://ctu.localhost", "https://host:0", "https://example.org:65536",
    "https://good.example\\@evil.example", "https://bad\nhost", "https://127.1",
  ]) assert.equal(backendOrigin(invalid), undefined);
});
