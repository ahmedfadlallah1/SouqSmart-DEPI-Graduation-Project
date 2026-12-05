const pattern = /^#\/products\/(\d{1,10})$/;

export function idFromProductRoute(hash) {
  const match = pattern.exec(hash);
  if (!match || !Number.isSafeInteger(Number(match[1])) || Number(match[1]) < 1 || Number(match[1]) > 2147483647) return null;
  return Number(match[1]);
}

export function hrefForProduct(id) {
  const href = "#/products/" + id;
  return idFromProductRoute(href) == null ? null : href;
}

let catalogReturn = null;
// Preserve the scrolled catalog and selection when a shopper opens a detail from a card.
export function rememberCatalogReturn(id) {
  if (idFromProductRoute(location.hash) !== null || !["", "#", "#/"].includes(location.hash)) return;
  catalogReturn = { id, top: window.scrollY };
}
export function takeCatalogReturn() {
  const saved = catalogReturn;
  catalogReturn = null;
  return saved;
}
