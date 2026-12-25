interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
}

/** Single headline metric card used across the dashboard grid. */
export function KpiCard({ label, value, hint }: KpiCardProps) {
  return (
    <article className="kpi-card">
      <p className="kpi-label">{label}</p>
      <p className="kpi-value">{value}</p>
      {hint ? <p className="kpi-hint">{hint}</p> : null}
    </article>
  );
}
