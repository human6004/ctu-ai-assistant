import assert from "node:assert/strict";
import { it } from "node:test";
import { detectChannel } from "../src/app/channel.ts";
import { groupedNavItems, normalizeHashPath, resolveRoute, visibleNavItems, NAV_ITEMS } from "../src/app/navigation.ts";

it("menu và đường dẫn trực tiếp cùng tuân thủ quyền theo nền tảng", () => {
  const common = ["chat", "history", "account"];
  const pages = {
    USER: common,
    LEGAL_OFFICER: [...common, "legal", "feedback"],
    ADMIN: [...common, "overview", "legal", "models", "feedback", "admin", "audit"],
  };
  for (const role of ["USER", "LEGAL_OFFICER", "ADMIN"] as const) {
    for (const channel of ["web", "mobile"] as const) {
      for (const hidden of [true, false]) {
        const expected = channel === "mobile" && role !== "USER" ? [] :
          hidden && role === "ADMIN" ? common : pages[role];
        assert.deepEqual(visibleNavItems(role, hidden, channel).map(item => item.id), expected);
        assert.deepEqual(groupedNavItems(role, hidden, channel).flatMap(g => g.items.map(i => i.id)), expected);
        for (const item of NAV_ITEMS) {
          assert.equal(resolveRoute("#" + item.path, role, hidden, channel).kind,
            expected.includes(item.id) ? "allowed" : "denied");
        }
      }
    }
  }
  assert.equal(normalizeHashPath("#/Legal/Documents/?tab=1"), "/legal/documents");
  assert.equal(normalizeHashPath(""), "/chat");
  assert.equal(resolveRoute("#/legal/documents/x", "USER", false).kind, "denied");
  assert.equal(resolveRoute("#/admin/models", "LEGAL_OFFICER", false).kind, "denied");
  assert.equal(resolveRoute("#/documents", "USER", false).kind, "not-found");
  assert.equal(resolveRoute("#/unknown", "ADMIN", false).kind, "not-found");
});

it("nhận diện kênh native, điện thoại và iPad kể cả khi trình duyệt báo máy tính", () => {
  const desktop = { userAgent: "Desktop", platform: "Win32", maxTouchPoints: 5 };
  assert.equal(detectChannel({ browser: desktop }), "web");
  assert.equal(detectChannel({ browser: desktop, touchOnly: true }), "web");
  const tablet = { ...desktop, platform: "Linux x86_64" };
  assert.equal(detectChannel({ browser: tablet }), "web");
  assert.equal(detectChannel({ browser: tablet, touchOnly: true }), "mobile");
  assert.equal(detectChannel({ buildChannel: "mobile" }), "mobile");
  assert.equal(detectChannel({ nativeBridge: {isNativePlatform: () => true} }), "mobile");
  assert.equal(detectChannel({ nativeBridge: {getPlatform: () => "android"} }), "mobile");
  for (const browser of [{...desktop, platform:"MacIntel"}, {...desktop, userAgent:"Android"},
    {...desktop, userAgentData:{mobile:true}}, {...desktop, userAgentData:{platform:"iOS"}}]) {
    assert.equal(detectChannel({browser}), "mobile");
  }
});
