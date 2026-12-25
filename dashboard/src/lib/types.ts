/** Types mirroring the Python API's /api/analysis payload (AUD, GST-inclusive). */

export interface HeadlineKpis {
  revenue_aud: number;
  revenue_ex_gst_aud: number;
  gst_collected_aud: number;
  gross_revenue_aud: number;
  discounts_aud: number;
  discount_rate_pct: number | null;
  refunds_aud: number;
  return_rate_pct: number | null;
  gross_profit_aud: number;
  gross_margin_pct: number | null;
  orders: number;
  units_sold: number;
  customers: number;
  average_order_value_aud: number | null;
  items_per_order: number | null;
  revenue_per_customer_aud: number | null;
  sessions: number | null;
  conversion_rate_pct: number | null;
  date_from: string | null;
  date_to: string | null;
}

export interface GroupPerformance {
  revenue_aud: number;
  revenue_share_pct: number | null;
  orders: number;
  units_sold: number;
  average_order_value_aud: number | null;
  gross_margin_pct: number | null;
}

export interface CategoryPerformance extends GroupPerformance {
  category: string;
}

export interface StorePerformance extends GroupPerformance {
  store: string;
  store_id: string;
  sessions: number | null;
  conversion_rate_pct: number | null;
}

export interface ChannelPerformance extends GroupPerformance {
  channel: string;
  sessions: number | null;
  conversion_rate_pct: number | null;
}

export interface MonthlyTrendPoint {
  month: string;
  revenue_aud: number;
  orders: number;
  average_order_value_aud: number | null;
  month_on_month_pct: number | null;
}

export interface Forecast {
  method: string;
  history_months: number;
  forecast: Array<{ month: string; forecast_revenue_aud: number }>;
  backtest_mape_pct: number | null;
  note: string;
}

export interface RfmSegment {
  segment: string;
  customers: number;
  customer_share_pct: number;
  revenue_aud: number;
  average_recency_days: number;
  average_orders: number;
}

export interface Cohort {
  cohort_month: string;
  customers: number;
  retention_pct_by_period: Array<number | null>;
}

export interface Analysis {
  currency: "AUD";
  gst_note: string;
  kpis: HeadlineKpis;
  categories: CategoryPerformance[];
  stores: StorePerformance[];
  channels: ChannelPerformance[];
  monthly_trend: MonthlyTrendPoint[];
  top_products: Array<{
    product_sku: string;
    product_name: string;
    category: string;
    revenue_aud: number;
    units_sold: number;
    orders: number;
  }>;
  customers: {
    customers: number;
    repeat_customers: number;
    repeat_rate_pct: number | null;
    average_orders_per_customer: number | null;
    average_customer_value_aud: number | null;
  };
  cohorts: Cohort[];
  rfm: { reference_date: string | null; customers: number; segments: RfmSegment[] };
  forecast: Forecast;
  inventory: {
    stock_value_at_cost_aud: number;
    units_on_hand: number;
    inventory_turnover_ratio: number | null;
    low_stock_lines: number;
    note: string;
  };
}
