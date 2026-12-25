import type { Forecast, MonthlyTrendPoint } from "../lib/types";

/** Monthly revenue line with the dashed forecast continuation. */
export function TrendChart({
  trend,
  forecast,
}: {
  trend: MonthlyTrendPoint[];
  forecast: Forecast;
}) {
  if (trend.length === 0) return <p>No trend data available.</p>;
  const width = 680;
  const height = 260;
  const pad = { left: 64, right: 16, top: 16, bottom: 36 };
  const values = [
    ...trend.map((p) => p.revenue_aud),
    ...forecast.forecast.map((f) => f.forecast_revenue_aud),
  ];
  const max = Math.max(...values) * 1.1 || 1;
  const total = trend.length + forecast.forecast.length;
  const x = (i: number) => pad.left + ((width - pad.left - pad.right) * i) / Math.max(total - 1, 1);
  const y = (v: number) => pad.top + (height - pad.top - pad.bottom) * (1 - v / max);
  const historyPoints = trend.map((p, i) => `${x(i)},${y(p.revenue_aud)}`).join(" ");
  const last = trend[trend.length - 1];
  const forecastPoints = last
    ? [
        `${x(trend.length - 1)},${y(last.revenue_aud)}`,
        ...forecast.forecast.map(
          (f, i) => `${x(trend.length + i)},${y(f.forecast_revenue_aud)}`,
        ),
      ].join(" ")
    : "";
  const labels = [...trend.map((p) => p.month), ...forecast.forecast.map((f) => f.month)];
  return (
    <figure>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Monthly revenue trend" className="chart">
        <polyline points={historyPoints} fill="none" stroke="#0f766e" strokeWidth={2.5} />
        {forecastPoints ? (
          <polyline
            points={forecastPoints}
            fill="none"
            stroke="#f59e0b"
            strokeWidth={2.5}
            strokeDasharray="6 4"
          />
        ) : null}
        {labels.map((label, i) =>
          i % Math.max(1, Math.floor(labels.length / 8)) === 0 ? (
            <text key={label} x={x(i)} y={height - 12} textAnchor="middle" className="chart-label">
              {label}
            </text>
          ) : null,
        )}
      </svg>
      <figcaption>
        Dashed: {forecast.method}. Backtest MAPE{" "}
        {forecast.backtest_mape_pct === null ? "n/a" : `${forecast.backtest_mape_pct}%`}.
      </figcaption>
    </figure>
  );
}
