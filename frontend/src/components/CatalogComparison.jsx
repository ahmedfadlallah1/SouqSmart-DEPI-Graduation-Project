import ComparisonTable from "./ComparisonTable.jsx";
import { usePrefs } from "../preferences.jsx";

const SPECS = {
  phones: [["RAM", "ram_gb"], ["Storage", "storage_gb"], ["Battery", "battery_mah"], ["Camera", "camera_mp"], ["Screen", "screen_inches"]],
  laptops: [["Processor", "processor"], ["RAM", "ram_gb"], ["Storage", "storage_gb"], ["Screen", "screen_inches"]],
  headphones: [["Battery life", "battery_hours"], ["Noise cancelling", "noise_cancelling"]],
};

export default function CatalogComparison({ products, clear }) {
  const { t } = usePrefs();
  const category = products[0]?.category;
  const rows = (SPECS[category] || []).map(([label,key]) => ({
    label: ({ram_gb:"RAM (GB)",storage_gb:"Storage (GB)",battery_mah:"Battery (mAh)",camera_mp:"Camera (MP)",screen_inches:"Screen (inches)",battery_hours:"Battery life (hours)"})[key] || label,
    values: products.map(p => key === "noise_cancelling" && p[key] != null ? (p[key] ? "Yes" : "No") : p[key]),
    best_positions: [],
  })).filter(row => row.values.some(value => value != null));
  if (!products.length) return null;
  return <details className="card catalog-compare-panel" open>
    <summary>{t("Specifications comparison", "مقارنة المواصفات")} ({products.length}/3)</summary>
    <p>{t("Pick up to three products in the same category. Prices aren't needed.", "اختار لحد ٣ منتجات من نفس الفئة. السعر مش شرط للمقارنة.")}</p>
    {products.length === 1 ? <p><bdi>{products[0].name}</bdi></p> :
      <ComparisonTable comparison={{ category, product_names:products.map(p => p.name), rows }} />}
    <button type="button" className="secondary" onClick={clear}>{t("Clear comparison", "امسح المقارنة")}</button>
  </details>;
}
