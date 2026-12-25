import { formatAud, formatPct } from "../lib/api";
import type { RfmSegment } from "../lib/types";

/** RFM segment summary: who to reward, win back, or leave alone. */
export function RfmPanel({ segments }: { segments: RfmSegment[] }) {
  if (segments.length === 0) return <p>No customer segments available.</p>;
  return (
    <table>
      <thead>
        <tr>
          <th>Segment</th>
          <th className="num">Customers</th>
          <th className="num">Share</th>
          <th className="num">Revenue</th>
          <th className="num">Avg recency (days)</th>
          <th className="num">Avg orders</th>
        </tr>
      </thead>
      <tbody>
        {segments.map((segment) => (
          <tr key={segment.segment}>
            <td>{segment.segment}</td>
            <td className="num">{segment.customers.toLocaleString("en-AU")}</td>
            <td className="num">{formatPct(segment.customer_share_pct)}</td>
            <td className="num">{formatAud(segment.revenue_aud)}</td>
            <td className="num">{segment.average_recency_days}</td>
            <td className="num">{segment.average_orders}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
