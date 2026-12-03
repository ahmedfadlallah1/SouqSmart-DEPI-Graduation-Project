export const NEW_CHAT = "محادثة جديدة";

export function normalizeSessions(saved) {
  const ids = new Set();
  const items = (Array.isArray(saved?.items) ? saved.items : []).flatMap(item => {
    if (typeof item?.id !== "string" || !item.id || ids.has(item.id)) return [];
    ids.add(item.id);
    const label = typeof item.label === "string" ? item.label.trim() : "";
    return [{ id: item.id, label: label === NEW_CHAT ? "" : label }];
  });
  return { active: ids.has(saved?.active) ? saved.active : items[0]?.id ?? null, items };
}

export function rememberTurn(items, id, firstQuestion) {
  const entry = items.find(item => item.id === id);
  if (entry?.label && items[0]?.id === id) return items;
  return [{ id, label: entry?.label || firstQuestion.trim() }, ...items.filter(item => item.id !== id)];
}

export function resolveLegacyTitle(items, id, firstQuestion) {
  if (!items.some(item => item.id === id && !item.label)) return items;
  return firstQuestion?.trim()
    ? items.map(item => item.id === id ? { ...item, label: firstQuestion.trim() } : item)
    : items.filter(item => item.id !== id);
}
