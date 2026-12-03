export default function ComparisonTable({ comparison }) {
  return (
    <div className="table-wrap">
      <table className="comparison">
        <thead>
          <tr>
            <th></th>
            {comparison.product_names.map((name) => <th key={name}>{name}</th>)}
          </tr>
        </thead>
        <tbody>
          {comparison.rows.map((row) => (
            <tr key={row.label}>
              <td>{row.label}</td>
              {row.values.map((value, position) => (
                <td key={position} className={row.best_positions.includes(position) ? "winner" : ""}>
                  {typeof value === "number" ? value.toLocaleString("en-US") : value ?? (row.label === 'Price (EGP)' ? 'Unavailable' : 'Unknown')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
