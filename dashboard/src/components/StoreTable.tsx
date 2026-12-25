import { formatAud, formatPct } from "../lib/api";
import type { StorePerformance } from "../lib/types";

/** Store league table with conversion where traffic data exists. */
export function StoreTable({ stores }: { stores: StorePerformance[] }) {
  if (stores.length === 0) return <p>No store data available.</p>;
  return (
    <table>
      <thead>
        <tr>
          <th>Store</th>
          <th className="num">Revenue</th>
          <th className="num">Orders</th>
          <th className="num">AOV</th>
          <th className="num">Conversion</th>
          <th className="num">Margin</th>
        </tr>
      </thead>
      <tbody>
        {stores.map((store) => (
          <tr key={store.store_id}>
            <td>{store.store}</td>
            <td className="num">{formatAud(store.revenue_aud)}</td>
            <td className="num">{store.orders.toLocaleString("en-AU")}</td>
            <td className="num">{formatAud(store.average_order_value_aud)}</td>
            <td className="num">{formatPct(store.conversion_rate_pct)}</td>
            <td className="num">{formatPct(store.gross_margin_pct)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
