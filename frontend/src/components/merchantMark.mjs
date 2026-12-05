// Use only curated local marks; an unfamiliar merchant gets the neutral icon.
export function merchantMark(store) {
  if (typeof store !== "string") return null;
  const name = store.trim().replace(/\s+/gu, " ").toLowerCase();
  return ["aman stores", "أمان ستورز"].includes(name) ? "aman.png" : null;
}
