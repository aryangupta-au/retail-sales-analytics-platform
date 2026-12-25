import { useEffect, useState } from "react";
import { CategoryChart } from "./components/CategoryChart";
import { KpiCard } from "./components/KpiCard";
import { RfmPanel } from "./components/RfmPanel";
import { StoreTable } from "./components/StoreTable";
import { TrendChart } from "./components/TrendChart";
import { fetchAnalysis, formatAud, formatPct } from "./lib/api";
import type { Analysis } from "./lib/types";

type ChannelFilter = "" | "in-store" | "online" | "click-and-collect";

/**
 * Retail analytics dashboard. Consumes GET /api/analysis from the Python
 * service; all figures are AUD and GST-inclusive unless labelled ex GST.
 * Bundled demo data is synthetic sample data.
 */
export default function App() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [channel, setChannel] = useState<ChannelFilter>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchAnalysis(channel ? { channel } : {})
      .then((data) => {
        if (!cancelled) {
          setAnalysis(data);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load analytics.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [channel]);

  return (
    <main className="dashboard">
      <header>
        <h1>Retail Sales Analytics</h1>
        <p>Synthetic sample data · AUD, GST-inclusive unless stated</p>
        <label>
          Channel{" "}
          <select
            value={channel}
            onChange={(event) => setChannel(event.target.value as ChannelFilter)}
          >
            <option value="">All channels</option>
            <option value="in-store">In-store</option>
            <option value="online">Online</option>
            <option value="click-and-collect">Click &amp; collect</option>
          </select>
        </label>
      </header>

      {loading ? <p role="status">Loading analytics…</p> : null}
      {error ? (
        <p role="alert">
          {error} — is the API running? Start it with{" "}
          <code>python -m retail_analytics serve</code>.
        </p>
      ) : null}

      {analysis ? (
        <>
          <section className="kpi-grid" aria-label="Headline KPIs">
            <KpiCard label="Revenue (inc. GST)" value={formatAud(analysis.kpis.revenue_aud)} />
            <KpiCard label="Revenue (ex GST)" value={formatAud(analysis.kpis.revenue_ex_gst_aud)} />
            <KpiCard label="Orders" value={analysis.kpis.orders.toLocaleString("en-AU")} />
            <KpiCard label="Average order value" value={formatAud(analysis.kpis.average_order_value_aud)} />
            <KpiCard label="Conversion rate" value={formatPct(analysis.kpis.conversion_rate_pct)} />
            <KpiCard label="Gross margin" value={formatPct(analysis.kpis.gross_margin_pct)} />
            <KpiCard
              label="Repeat customer rate"
              value={formatPct(analysis.customers.repeat_rate_pct)}
            />
            <KpiCard
              label="Inventory turnover"
              value={String(analysis.inventory.inventory_turnover_ratio ?? "—")}
              hint={analysis.inventory.note}
            />
          </section>

          <section>
            <h2>Monthly revenue &amp; forecast</h2>
            <TrendChart trend={analysis.monthly_trend} forecast={analysis.forecast} />
          </section>

          <section>
            <h2>Category performance</h2>
            <CategoryChart categories={analysis.categories} />
          </section>

          <section>
            <h2>Store performance</h2>
            <StoreTable stores={analysis.stores} />
          </section>

          <section>
            <h2>RFM customer segments</h2>
            <RfmPanel segments={analysis.rfm.segments} />
          </section>
        </>
      ) : null}
    </main>
  );
}
