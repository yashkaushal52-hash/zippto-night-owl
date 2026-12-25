# Zippto Night Owl — Data Quality & Cleaning Report (Phase 2)

Generated automatically from `data/processed/pipeline_audit.json` (zero hardcoded metrics).

- **Generated at (UTC):** `2026-12-24T12:49:41.041518+00:00`
- **Raw dataset directory:** `1797833337810-zippto_night_owl_v1.1` (configured via `ZIPPTO_RAW_DATA_DIR`)
- **Raw files unchanged (SHA-256 verified):** `YES`
- **Validation summary:** **16 / 16 checks passed**

---

## 1. Raw Source Table Counts

| Table | Raw Row Count |
|---|---:|
| `raw_orders` | 340,249 |
| `raw_customers` | 42,000 |
| `raw_stores` | 28 |
| `raw_riders` | 240 |
| `raw_experiment_assignment` | 42,000 |
| `raw_cost_rider_by_hour` | 24 |

Cost sheet loaded dynamically from `cost_sheet.json`:
- `gross_margin_on_goods`: `0.22`
- `packaging_cost_per_order`: `₹7.00`
- `night_store_cost_per_store_per_night_inr`: `₹2,300.00`

---

## 2. Orders Cleaning Funnel

| Stage | Row Count | Delta / Notes |
|---|---:|---|
| Raw `orders.csv` rows | 340,249 | Unmodified source snapshot |
| Canonical duplicate rows removed | 3,702 | Exact full-row: 1,133; semantic (city/UTC-IST): 2,569 |
| Unique orders after deduplication | 336,547 | Canonical conflicts: 0 |
| Test orders excluded (`is_test = True`) | 900 | Retained in `clean_test_orders` audit table |
| Unique non-test orders | 335,647 | — |
| Cancelled orders separated | 8,661 | Retained in `clean_cancelled_orders` |
| Refund rows separated (`-R` suffix) | 10,005 | Linked 1:1 / many:1 in `clean_refunds_linked` & `clean_refunds_by_order` |
| **Clean delivered orders (analytical table)** | **316,981** | Stored in `clean_delivered_orders` |

---

## 3. Cleaning Operations & Affected Rows

### A. City Name Standardization
Total raw rows modified from variant spellings to canonical names: **102,359**.

| Raw `city` Value | Raw Row Count |
|---|---:|
| `Bengaluru` | 80,300 |
| `Mumbai` | 72,839 |
| `Gurugram` | 42,640 |
| `Hyderabad` | 42,111 |
| `Bombay` | 15,687 |
| `mumbai` | 15,577 |
| `bengaluru ` | 11,624 |
| `Bangalore` | 11,578 |
| `BLR` | 11,501 |
| `Gurgaon` | 9,228 |
| `gurugram` | 9,088 |
| `hyderabad ` | 9,041 |
| `Hyd` | 9,035 |

### B. Timezone Normalization (`legacy_pos` UTC → IST, `app` IST)
Total raw UTC rows converted (`+05:30` to IST): **102,224** (`254` of these are test rows).

| Status | Raw UTC Rows |
|---|---:|
| `CANCELLED` | 2,644 |
| `DELIVERED` | 96,584 |
| `REFUNDED` | 2,996 |

### C. Canonical Deduplication (`order_id`)
Naive exact full-row deduplication detects only **1,133** rows. After normalizing `city` and converting `created_at` to IST (ignoring `source_system`), **3,702** duplicate rows are identified with **0** canonical business-field conflicts.

| Status | Duplicate Rows Removed |
|---|---:|
| `CANCELLED` | 102 |
| `DELIVERED` | 3,477 |
| `REFUNDED` | 123 |

Preference rule when selecting the retained row:
1. Prefer `source_system = 'app'` (native IST timestamp).
2. Prefer exact canonical city spelling (`city_raw == city`).
3. Deterministic tie-break on original row order.

### D. Test Order Exclusion
All **900** unique test orders (`is_test = True`, `customer_id = 'C_TEST_QA'`, `order_id LIKE 'T%'`) are excluded from analytical tables and preserved in `clean_test_orders`.

| Status | Excluded Test Rows |
|---|---:|
| `CANCELLED` | 30 |
| `DELIVERED` | 870 |

---

## 4. Refund Separation & Reconciliation

Refund transactions are never discarded. They are separated, linked to their parent delivered order by removing the `-R` suffix, and attributed to the **parent order's** IST timestamp (`day_night`, `is_post_launch`).

| Metric | Value |
|---|---:|
| Unique refund rows linked | 10,005 |
| Unique parent orders refunded | 10,005 |
| Orphan refunds (no delivered parent) | 0 |
| Refunds exceeding parent GMV | 0 |
| Full-GMV refunds | 66 |
| Partial-GMV refunds | 9,939 |
| Total refunded GMV (abs INR) | ₹3,374,553.45 |
| Refund lag vs parent order (hours) | min `6.0` / max `6.0` |
| Crossing day/night boundary | 4,303 |
| Crossing launch boundary | 33 |
| Refund timestamp after 16-week order window | 36 |

---

## 5. Date Coverage & Night Store Spine

- **Delivered orders span (IST):** `2026-08-03 06:00:31` to `2026-11-22 23:59:33`
- **Post-launch night spine window:** `2026-09-28` to `2026-11-22`
- **Spine rows (`store_id × night_date`):** `896`
- **Zero-order store-nights on spine:** `0`

---

## 6. Automated Validation Checks

| Check | Status | Details |
|---|---|---|
| `raw_row_conservation` | PASS | deduped_all (336547) + removed_duplicates (3702) == raw_orders (340249) |
| `unique_order_ids_after_dedup` | PASS | Duplicate order_ids remaining in deduped_all: 0 |
| `canonical_city_values` | PASS | Unexpected cities in delivered_orders: []; valid=['Bengaluru', 'Gurugram', 'Hyderabad', 'Mumbai'] |
| `city_matches_store_dim` | PASS | Order city vs store city mismatches: 0 |
| `no_test_orders_in_delivered` | PASS | is_test=True: 0, customer C_TEST_QA: 0 |
| `referential_integrity_delivered` | PASS | Orphans — customers: 0, stores: 0, riders: 0, exp: 0 |
| `no_orphan_refunds` | PASS | Refund rows without a matching delivered parent order: 0 |
| `no_refund_exceeds_parent_gmv` | PASS | Refund rows exceeding parent GMV: 0 |
| `refund_totals_reconcile` | PASS | ledger=3,374,553.45, by_order=3,374,553.45, attached=3,374,553.45 (max_diff=0.000000) |
| `delivered_minutes_non_null` | PASS | Null delivered_minutes in clean delivered orders: 0 |
| `discount_not_exceeding_gmv` | PASS | Clean delivered orders with discount > gmv: 0 |
| `no_night_orders_at_day_only_stores` | PASS | Night orders (00:00-03:59 IST) at night_enabled=False stores: 0 |
| `no_orders_in_closed_window` | PASS | Delivered orders in 04:00-05:59 IST closure window: 0 |
| `no_pre_launch_night_orders` | PASS | Night orders before 2026-09-28 00:00:00 IST: 0 |
| `night_store_cost_spine_reconciles` | PASS | spine_rows=896 (expected=896), total_spine_cost=2,060,800.00, active_spine_cost=2,060,800.00, allocated_to_orders=2,060,800.00, zero_order_store_nights=0 |
| `contribution_margin_identity` | PASS | Max absolute diff vs official formula: 0.00e+00 |

---

## 7. Raw File Integrity (SHA-256 Prefix)

| File | SHA-256 (prefix) |
|---|---|
| `cost_rider_by_hour.csv` | `4f8ba6517b8b0ee5...` |
| `cost_sheet.json` | `fc6edd8559a59e51...` |
| `customers.csv` | `27f8a912c8571584...` |
| `experiment_assignment.csv` | `93f293de82d980d7...` |
| `orders.csv` | `edc4f4fe34450a06...` |
| `riders.csv` | `08f1467ad0ae74eb...` |
| `stores.csv` | `1cb786716e2d85a6...` |
