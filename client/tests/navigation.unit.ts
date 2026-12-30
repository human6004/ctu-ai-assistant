import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { detectChannel, parsePreviewChannel, previewChannelSearch } from "../src/app/channel.ts";
import {
  groupedNavItems,
  isUserModeActive,
  normalizeHashPath,
  resolveRoute,
  visibleNavItems,
} from "../src/app/navigation.ts";

describe("App Shell navigation and role rules", () => {
  it("filters menu items strictly by role and ADMIN user mode", () => {
    assert.deepEqual(
      visibleNavItems("USER", false).map(item => item.id),
      ["chat", "history", "documents", "account"],
    );
    assert.deepEqual(
      visibleNavItems("LEGAL_OFFICER", false).map(item => item.id),
      ["chat", "history", "documents", "account", "legal"],
    );
    assert.deepEqual(
      visibleNavItems("ADMIN", false).map(item => item.id),
      ["chat", "history", "documents", "account", "legal", "admin"],
    );
    assert.deepEqual(
      visibleNavItems("ADMIN", true).map(item => item.id),
      ["chat", "history", "documents", "account"],
    );
  });

  it("activates USER mode only for ADMIN", () => {
    assert.equal(isUserModeActive("ADMIN", true), true);
    assert.equal(isUserModeActive("ADMIN", false), false);
    assert.equal(isUserModeActive("LEGAL_OFFICER", true), false);
    assert.equal(isUserModeActive("USER", true), false);
  });

  it("groups navigation sections without leaking hidden areas", () => {
    assert.deepEqual(
      groupedNavItems("USER", false).map(g => g.group),
      ["user"],
    );
    assert.deepEqual(
      groupedNavItems("LEGAL_OFFICER", false).map(g => g.group),
      ["user", "legal"],
    );
    assert.deepEqual(
      groupedNavItems("ADMIN", false).map(g => g.group),
      ["user", "legal", "admin"],
    );
    assert.deepEqual(
      groupedNavItems("ADMIN", true).map(g => g.group),
      ["user"],
    );
  });

  it("normalizes hash paths and defaults empty hash to /chat", () => {
    assert.equal(normalizeHashPath(""), "/chat");
    assert.equal(normalizeHashPath("#"), "/chat");
    assert.equal(normalizeHashPath("#/"), "/chat");
    assert.equal(normalizeHashPath("#/Legal/Documents?tab=1"), "/legal/documents");
    assert.equal(normalizeHashPath("#/admin///"), "/admin");
  });

  it("blocks direct navigation to routes outside role or hidden by ADMIN user mode", () => {
    assert.deepEqual(resolveRoute("#/legal", "USER", false), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false).find(i => i.id === "legal")!,
      reason: "role",
    });
    assert.deepEqual(resolveRoute("#/admin/users", "LEGAL_OFFICER", false), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false).find(i => i.id === "admin")!,
      reason: "role",
    });
    assert.deepEqual(resolveRoute("#/admin", "ADMIN", true), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false).find(i => i.id === "admin")!,
      reason: "user-mode",
    });
    assert.deepEqual(resolveRoute("#/legal/releases", "ADMIN", true), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false).find(i => i.id === "legal")!,
      reason: "user-mode",
    });
    assert.equal(resolveRoute("#/legal/documents", "LEGAL_OFFICER", false).kind, "allowed");
    assert.equal(resolveRoute("#/admin/models", "ADMIN", false).kind, "allowed");
    assert.deepEqual(resolveRoute("#/khong-ton-tai", "ADMIN", false), {
      kind: "not-found",
      rawPath: "/khong-ton-tai",
    });
  });

  it("detects Web vs Mobile channel without relying on screen width or production query override", () => {
    assert.equal(detectChannel({}), "web");
    assert.equal(parsePreviewChannel("?channel=mobile", false), undefined);
    assert.equal(parsePreviewChannel("?channel=mobile", true), "mobile");
    assert.equal(parsePreviewChannel("?channel=admin", true), undefined);
    assert.equal(
      detectChannel({ previewChannel: parsePreviewChannel("?channel=mobile", false) }),
      "web",
    );
    assert.equal(
      detectChannel({ previewChannel: parsePreviewChannel("?channel=mobile", true) }),
      "mobile",
    );
    assert.equal(detectChannel({ buildChannel: "mobile" }), "mobile");
    assert.equal(
      detectChannel({ nativeBridge: { isNativePlatform: () => true } }),
      "mobile",
    );
    assert.equal(
      detectChannel({
        nativeBridge: { isNativePlatform: () => true },
        previewChannel: parsePreviewChannel("?channel=web", true),
      }),
      "mobile",
    );
    assert.equal(
      detectChannel({ nativeBridge: { getPlatform: () => "android" } }),
      "mobile",
    );
    assert.equal(
      detectChannel({ nativeBridge: { getPlatform: () => "web" } }),
      "web",
    );
    assert.equal(previewChannelSearch("?channel=mobile&other=1", true), "?channel=mobile");
    assert.equal(previewChannelSearch("?channel=mobile", false), "");
    assert.equal(previewChannelSearch("?other=1", true), "");
  });

  it("restricts Mobile channel to personal routes for all three roles and disables ADMIN user-mode bar", () => {
    for (const role of ["USER", "LEGAL_OFFICER", "ADMIN"] as const) {
      assert.deepEqual(
        visibleNavItems(role, false, "mobile").map(item => item.id),
        ["chat", "history", "documents", "account"],
      );
      assert.deepEqual(
        groupedNavItems(role, false, "mobile").map(g => g.group),
        ["user"],
      );
      assert.equal(isUserModeActive(role, true, "mobile"), false);
      assert.equal(resolveRoute("#/chat", role, false, "mobile").kind, "allowed");
      assert.equal(resolveRoute("#/history", role, false, "mobile").kind, "allowed");
      assert.equal(resolveRoute("#/documents/phong-hop", role, false, "mobile").kind, "allowed");
      assert.equal(resolveRoute("#/account", role, false, "mobile").kind, "allowed");
    }

    assert.deepEqual(resolveRoute("#/legal/releases", "LEGAL_OFFICER", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "legal")!,
      reason: "channel",
    });
    assert.deepEqual(resolveRoute("#/legal", "ADMIN", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "legal")!,
      reason: "channel",
    });
    assert.deepEqual(resolveRoute("#/admin/models", "ADMIN", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "admin")!,
      reason: "channel",
    });
    assert.deepEqual(resolveRoute("#/admin/audit", "ADMIN", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "admin")!,
      reason: "channel",
    });
    assert.deepEqual(resolveRoute("#/legal", "USER", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "legal")!,
      reason: "role",
    });
    assert.deepEqual(resolveRoute("#/admin", "LEGAL_OFFICER", false, "mobile"), {
      kind: "denied",
      item: visibleNavItems("ADMIN", false, "web").find(i => i.id === "admin")!,
      reason: "role",
    });
  });
});
