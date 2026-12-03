function productSpecs(product) {
  if (product.specs?.length) {
    return product.specs.map((spec) => (
      typeof spec === "string" ? { label: "", value: spec } : spec
    ));
  }

  const specs = [
    { label: "Brand", value: product.brand },
    { label: "Processor", value: product.processor },
  ];

  if (product.ram_gb != null || product.storage_gb != null) {
    const memory = [
      product.ram_gb != null && `${product.ram_gb} GB RAM`,
      product.storage_gb != null && `${product.storage_gb} GB storage`,
    ].filter(Boolean).join(" / ");
    specs.push({ label: "Memory", value: memory });
  }

  if (product.screen_inches != null) {
    specs.push({ label: "Screen", value: `${product.screen_inches} in` });
  }
  if (product.camera_mp != null) {
    specs.push({ label: "Camera", value: `${product.camera_mp} MP` });
  }
  if (product.battery_mah != null) {
    specs.push({ label: "Battery", value: `${product.battery_mah} mAh` });
  } else if (product.battery_hours != null) {
    specs.push({ label: "Battery life", value: `${product.battery_hours} hours` });
  }
  if (product.noise_cancelling != null) {
    specs.push({ label: "Noise cancelling", value: product.noise_cancelling ? "Yes" : "No" });
  }

  return specs.filter((spec) => spec.value != null);
}

export default function ProductCard({ product, rank, onAdd }) {
  const specs = productSpecs(product);
  const isCatalogCard = rank == null;

  return (
    <div className={rank === 1 ? "card best" : "card"}>
      <div className="card-top">
        <span className={isCatalogCard ? "catalog-category" : "rank"}>
          {isCatalogCard
            ? product.category
            : rank === 1 ? "Best value" : `#${rank}`}
        </span>
        {product.value_score != null
          ? <span className="score">Value score {product.value_score}</span>
          : isCatalogCard && <span className="score">{product.brand}</span>}
      </div>
      <h3>{product.name}</h3>
      <p className="price">{product.price_egp == null ? 'Price unavailable' : 'EGP ' + product.price_egp.toLocaleString('en-US')}</p>

      {product.reasons?.length > 0 && (
        <div className="chips">
          {product.reasons.map((reason) => (
            <span className="chip" key={reason}>{reason}</span>
          ))}
        </div>
      )}

      {specs.length > 0 && (
        <ul className="specs">
          {specs.map((spec, index) => (
            <li key={`${spec.label}-${index}`}>
              {spec.label
                ? <><span>{spec.label}</span><span>{spec.value}</span></>
                : spec.value}
            </li>
          ))}
        </ul>
      )}

      {product.review_url && product.review_excerpt && <p className="review">"{product.review_excerpt}"</p>}
      <p className="small">{product.price_url && product.verified_on ? 'Sourced price snapshot' : 'Price not verified (demo data)'}</p>
      <div className="source-links">
        {[[product.spec_url, 'Specs source'], [product.price_url, 'Price source'], [product.review_url, 'Review source']]
          .filter(([url]) => url?.startsWith('https://')).map(([url, label]) =>
            <a key={label} href={url} target="_blank" rel="noreferrer">{label}</a>)}
        {product.verified_on && <span>Checked {product.verified_on}</span>}
      </div>
      {onAdd && <button type="button" className="secondary" disabled={product.price_egp == null} onClick={onAdd}>Add or replace in list</button>}
      {product.last_updated && <p className="small">Catalog updated {product.last_updated}</p>}
    </div>
  );
}
