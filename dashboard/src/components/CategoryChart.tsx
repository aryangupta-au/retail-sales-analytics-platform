import { formatAud } from "../lib/api";
import type { CategoryPerformance } from "../lib/types";

const PALETTE = ["#0f766e", "#2563eb", "#f59e0b", "#db2777", "#7c3aed", "#0891b2"];

/** Horizontal SVG bar chart of revenue by category (no chart library). */
export function CategoryChart({ categories }: { categories: CategoryPerformance[] }) {
  if (categories.length === 0) return <p>No category data available.</p>;
  const max = Math.max(...categories.map((c) => Math.abs(c.revenue_aud)), 1);
  const rowHeight = 34;
  const width = 640;
  const labelWidth = 150;
  const valueWidth = 110;
  return (
    <svg
      viewBox={`0 0 ${width} ${rowHeight * categories.length}`}
      role="img"
      aria-label="Revenue by category"
      className="chart"
    >
      {categories.map((category, index) => {
        const barWidth = Math.max(
          2,
          (Math.abs(category.revenue_aud) / max) * (width - labelWidth - valueWidth),
        );
        const y = index * rowHeight;
        return (
          <g key={category.category}>
            <text x={labelWidth - 8} y={y + 20} textAnchor="end" className="chart-label">
              {category.category}
            </text>
            <rect
              x={labelWidth}
              y={y + 5}
              width={barWidth}
              height={rowHeight - 12}
              rx={4}
              fill={PALETTE[index % PALETTE.length]}
            />
            <text x={labelWidth + barWidth + 8} y={y + 20} className="chart-value">
              {formatAud(category.revenue_aud)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
