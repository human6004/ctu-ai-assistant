import assert from "node:assert/strict";
import { describe, it } from "node:test";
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
});
