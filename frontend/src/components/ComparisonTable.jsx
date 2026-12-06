import { usePrefs } from "../preferences.jsx";
import ProductArtwork, { mediaForProduct } from "./ProductArtwork.jsx";

export default function ComparisonTable({ comparison }) {
  const { t,nf,label,specLabel } = usePrefs();
  return <div className="table-wrap">
    <table className="comparison">
      <thead><tr><th scope="col">{t("Specification","المواصفة")}</th>
        {comparison.product_names.map(name => <th key={name} scope="col">
          {mediaForProduct({name}) && <ProductArtwork product={{name,category:comparison.category}} compact />}
          <bdi>{name}</bdi>
        </th>)}
      </tr></thead>
      <tbody>{comparison.rows.map(row => <tr key={row.label}>
        <th scope="row">{specLabel(row.label)}</th>
        {row.values.map((value,position)=><td key={position} className={row.best_positions.includes(position)?"winner":""}>
          <bdi>{typeof value==="number"?nf(value):value==null?t("Not listed","غير متاح"):label(value)}</bdi>
        </td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}
