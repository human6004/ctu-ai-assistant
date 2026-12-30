import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { computeViewportMetrics } from "../src/app/viewport.ts";

describe("Mobile visual viewport and keyboard metrics", () => {
  it("keeps default layout height when visual viewport matches layout viewport", () => {
    assert.deepEqual(computeViewportMetrics(844, 844, 0), {
      height: null,
      offsetTop: 0,
      keyboardOpen: false,
    });
    assert.deepEqual(computeViewportMetrics(640, 640, 0), {
      height: null,
      offsetTop: 0,
      keyboardOpen: false,
    });
    assert.deepEqual(computeViewportMetrics(844, 810, 0), {
      height: 810,
      offsetTop: 0,
      keyboardOpen: false,
    });
  });

  it("detects virtual keyboard opening and reports visible height and top offset", () => {
    assert.deepEqual(computeViewportMetrics(844, 500, 0), {
      height: 500,
      offsetTop: 0,
      keyboardOpen: true,
    });
    assert.deepEqual(computeViewportMetrics(640, 340, 24), {
      height: 340,
      offsetTop: 24,
      keyboardOpen: true,
    });
    assert.deepEqual(computeViewportMetrics(390, 220, 0), {
      height: 220,
      offsetTop: 0,
      keyboardOpen: true,
    });
  });
});
