export function stockStatus(product) {
  const status = product.stock_status || (product.price_status === "out_of_stock" ? "out_of_stock" : "unknown");
  const dated = product.price_checked_on && /^\d{4}-\d{2}-\d{2}$/.test(product.price_checked_on);
  const sourced = product.price_store && product.price_url?.startsWith("https://");
  return dated && sourced && (status === "in_stock" || status === "out_of_stock") ? status : "unknown";
}

export function verifiedPrice(product) {
  return product.price_status === "verified" && product.price_url?.startsWith("https://") &&
    product.price_checked_on && product.price_store && Number.isFinite(product.price_egp) && product.price_egp > 0
      ? product.price_egp : null;
}

export function purchasePrice(product) {
  return stockStatus(product) === "out_of_stock" ? null : verifiedPrice(product);
}
