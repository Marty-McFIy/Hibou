import { test } from "node:test";
import assert from "node:assert/strict";
import { addition } from "../index.js";

test("addition", () => {
  assert.equal(addition(2, 3), 5);
});
