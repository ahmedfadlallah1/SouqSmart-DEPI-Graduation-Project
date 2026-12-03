import assert from "node:assert/strict";
import { test } from "node:test";
import { normalizeSessions, rememberTurn, resolveLegacyTitle } from "../src/components/conversationHistory.mjs";

test("migrates old session IDs, selected thread and ordering without losing conversations", () => {
  const old = { active: "a", items: [{ id: "b", label: "Second question" }, { id: "a", label: "First question" }] };
  assert.deepEqual(normalizeSessions(old), old);
  assert.deepEqual(normalizeSessions({ ...old, active: "unknown" }), { ...old, active: "b" });
  assert.deepEqual(normalizeSessions(null), { active: null, items: [] });
});

test("recovers the first question from legacy chat and removes verified empty entries only", () => {
  const items = normalizeSessions({ active: "a", items: [{ id: "a", label: "محادثة جديدة" }, { id: "b" }] }).items;
  const renamed = resolveLegacyTitle(items, "a", "  قارن الأسعار  ");
  assert.deepEqual(resolveLegacyTitle(renamed, "b", undefined), [{ id: "a", label: "قارن الأسعار" }]);
});

test("a successful turn adds the first title and updates newest-first order without duplicating ids", () => {
  const first = rememberTurn([], "a", "First");
  const second = rememberTurn(first, "b", "Second");
  assert.deepEqual(rememberTurn(second, "a", "Follow-up"), [
    { id: "a", label: "First" }, { id: "b", label: "Second" },
  ]);
});
