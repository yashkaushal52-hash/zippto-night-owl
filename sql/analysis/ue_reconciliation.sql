-- Unit Economics Reconciliation: Verify totals against raw cost sheet, spine, and refunds
WITH cs AS (
    SELECT * FROM raw_cost_sheet
),
spine AS (
    SELECT
        COUNT(*) AS spine_rows,
        COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
        SUM(night_store_cost_total) AS spine_night_store_cost
    FROM clean_night_store_spine
),
orders_agg AS (
    SELECT
        COUNT(*) AS total_orders,
        SUM(gmv) AS gross_gmv,
        SUM(discount) AS total_discount,
        SUM(delivery_fee) AS total_delivery_fee,
        SUM(refund_amount_abs) AS total_refund_attached,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(allocated_night_store_cost) AS total_allocated_night_cost,
        SUM(allocated_night_store_cost) FILTER (WHERE NOT is_night) AS day_night_cost_leakage,
        SUM(allocated_night_store_cost) FILTER (WHERE NOT is_post_launch) AS pre_launch_night_cost_leakage,
        SUM(contribution_margin) AS total_cm,
        SUM(contribution_margin_refund_adj) AS total_cm_refund_adj
    FROM clean_delivered_orders
),
refund_agg AS (
    SELECT SUM(refund_amount_abs) AS refund_ledger_total
    FROM clean_refunds_linked
)
SELECT
    o.total_orders,
    ROUND(o.gross_gmv, 2) AS gross_gmv_inr,
    ROUND(o.total_discount, 2) AS discount_inr,
    ROUND(o.total_delivery_fee, 2) AS delivery_fee_inr,
    ROUND(o.total_net_revenue, 2) AS net_revenue_inr,
    ROUND(cs.gross_margin_on_goods * (o.gross_gmv - o.total_discount) + o.total_delivery_fee, 2) AS net_revenue_recomputed_inr,
    ROUND(o.total_rider_cost, 2) AS rider_cost_inr,
    ROUND(o.total_packaging_cost, 2) AS packaging_cost_inr,
    ROUND(o.total_orders * cs.packaging_cost_per_order, 2) AS packaging_recomputed_inr,
    s.spine_rows,
    s.zero_order_store_nights,
    ROUND(s.spine_night_store_cost, 2) AS spine_night_store_cost_inr,
    ROUND(o.total_allocated_night_cost, 2) AS orders_allocated_night_cost_inr,
    ROUND(o.day_night_cost_leakage, 6) AS day_night_cost_leakage,
    ROUND(o.pre_launch_night_cost_leakage, 6) AS pre_launch_night_cost_leakage,
    ROUND(r.refund_ledger_total, 2) AS refund_ledger_total_inr,
    ROUND(o.total_refund_attached, 2) AS refund_attached_total_inr,
    ROUND(o.total_cm, 2) AS total_cm_inr,
    ROUND(o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.spine_night_store_cost, 2) AS total_cm_recomputed_inr,
    ROUND(o.total_cm_refund_adj, 2) AS total_cm_refund_adj_inr
FROM orders_agg o
CROSS JOIN spine s
CROSS JOIN cs
CROSS JOIN refund_agg r;
