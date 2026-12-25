"""City standardization, canonical deduplication, and test-order filtering."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from src.config import CITY_CANONICAL_MAP
from src.timezone import normalize_timestamps_to_ist

# Fields that define a canonical order record independent of ingestion quirks
# (raw city spelling, source_system representation, raw UTC vs IST string).
CANONICAL_DEDUP_KEY: tuple[str, ...] = (
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city_clean",
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code_norm",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
)


@dataclass
class CleaningAudit:
    """Structured audit statistics captured during cleaning (never hardcoded)."""

    raw_row_count: int = 0
    raw_utc_row_count: int = 0
    raw_utc_by_status: dict[str, int] = field(default_factory=dict)
    raw_utc_test_count: int = 0
    raw_city_counts: dict[str, int] = field(default_factory=dict)
    city_rows_standardized: int = 0
    exact_full_row_duplicates: int = 0
    semantic_duplicate_rows_removed: int = 0
    duplicate_order_id_rows_removed: int = 0
    duplicate_rows_by_status: dict[str, int] = field(default_factory=dict)
    duplicate_rows_by_is_test: dict[str, int] = field(default_factory=dict)
    duplicate_canonical_conflicts: int = 0
    unique_orders_after_dedup: int = 0
    test_rows_excluded: int = 0
    test_rows_by_status: dict[str, int] = field(default_factory=dict)
    non_test_unique_rows: int = 0
    cancelled_rows_excluded_from_delivered: int = 0
    refund_rows_separated: int = 0
    delivered_rows_clean: int = 0

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def standardize_city_series(city_series: pd.Series) -> pd.Series:
    """Normalize raw city spellings to canonical dimension names.

    Raises ValueError if any unrecognized city value is encountered.
    """
    stripped_lower = city_series.astype("string").str.strip().str.lower()
    mapped = stripped_lower.map(CITY_CANONICAL_MAP)
    unknown_mask = mapped.isna()
    if unknown_mask.any():
        bad = sorted(city_series[unknown_mask].dropna().astype(str).unique().tolist())
        raise ValueError(f"Unrecognized city values found during cleaning: {bad}")
    return mapped.astype("string")


def deduplicate_orders(
    orders_ist: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Perform canonical deduplication on `order_id` AFTER city & IST normalization.

    Preference rule when choosing which copy of a canonical duplicate pair to retain:
    1. Prefer `source_system == 'app'` (native IST timestamp, canonical spelling)
    2. Prefer exact canonical city spelling (`city == city_clean`)
    3. Deterministic tie-break on original row order (`_raw_row_num`)

    Raises ValueError if any duplicated `order_id` has conflicting canonical business
    values after normalizing `city` and `created_at` to IST.
    """
    df = orders_ist.copy()
    if "_raw_row_num" not in df.columns:
        df["_raw_row_num"] = range(len(df))

    # Measure raw exact full-row duplicates for audit transparency (not used for cleaning).
    # Use `city_raw` if `city` has already been standardized.
    raw_city_col = "city_raw" if "city_raw" in df.columns else "city"
    raw_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        raw_city_col,
        "created_at",
        "source_system",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ]
    exact_dup_mask = df.duplicated(subset=raw_cols, keep="first")
    exact_dup_count = int(exact_dup_mask.sum())

    # Normalize promo_code for conflict comparison (treat NA and "" equivalently)
    df["promo_code_norm"] = df["promo_code"].fillna("").astype("string").str.strip()

    # Verify that duplicate order_ids agree on all canonical business fields
    dup_id_mask_all = df.duplicated(subset=["order_id"], keep=False)
    dup_subset = df.loc[dup_id_mask_all]
    conflicts = 0
    if not dup_subset.empty:
        # Compare distinct canonical rows per order_id using nunique(dropna=False)
        non_id_cols = [c for c in CANONICAL_DEDUP_KEY if c != "order_id"]
        # Use groupby over duplicated rows only (fast: ~7.4k rows)
        nunq = dup_subset.groupby("order_id", sort=False)[non_id_cols].nunique(dropna=False)
        conflict_ids = nunq.index[(nunq > 1).any(axis=1)]
        conflicts = int(len(conflict_ids))
        if conflicts > 0:
            sample = conflict_ids[:5].tolist()
            raise ValueError(
                f"Detected {conflicts} order_id(s) with conflicting canonical values "
                f"after city & IST normalization. Sample: {sample}"
            )

    # Deterministic preference ordering: app > legacy_pos, exact city > variant, row order
    df["_pref_app"] = (df["source_system"] != "app").astype("int8")
    df["_pref_city"] = (df[raw_city_col] != df["city_clean"]).astype("int8")
    df = df.sort_values(
        by=["order_id", "_pref_app", "_pref_city", "_raw_row_num"],
        kind="mergesort",
    )

    is_dup_removed = df.duplicated(subset=["order_id"], keep="first")
    removed_df = df.loc[is_dup_removed].drop(
        columns=["_pref_app", "_pref_city", "promo_code_norm"]
    )
    kept_df = df.loc[~is_dup_removed].drop(
        columns=["_pref_app", "_pref_city", "promo_code_norm"]
    )
    kept_df = kept_df.sort_values("_raw_row_num", kind="mergesort").reset_index(drop=True)
    removed_df = removed_df.sort_values("_raw_row_num", kind="mergesort").reset_index(drop=True)

    dup_stats = {
        "exact_full_row_duplicates": exact_dup_count,
        "duplicate_order_id_rows_removed": int(len(removed_df)),
        "semantic_duplicate_rows_removed": int(len(removed_df)) - exact_dup_count,
        "duplicate_canonical_conflicts": conflicts,
        "duplicate_rows_by_status": {
            str(k): int(v) for k, v in removed_df["status"].value_counts().sort_index().items()
        },
        "duplicate_rows_by_is_test": {
            str(k): int(v) for k, v in removed_df["is_test"].value_counts().sort_index().items()
        },
    }
    return kept_df, removed_df, dup_stats


def clean_orders_pipeline(
    raw_orders: pd.DataFrame,
    valid_cities: set[str] | None = None,
) -> tuple[dict[str, pd.DataFrame], CleaningAudit]:
    """Run the full orders cleaning pipeline without modifying `raw_orders`.

    Returns a dictionary of datasets:
    - `deduped_all`: unique orders across all statuses, including test orders (audit view)
    - `deduped_non_test`: unique non-test orders across all statuses
    - `removed_duplicates`: duplicate rows dropped during canonical deduplication
    - `test_orders`: excluded test orders (unique)
    - `cancelled_orders`: excluded cancelled non-test orders (unique)
    - `refund_transactions_raw_clean`: unique refund rows (for `src.refunds` linkage)
    - `delivered_orders`: clean delivered non-test orders (analytical fact table base)
    """
    audit = CleaningAudit()
    audit.raw_row_count = int(len(raw_orders))

    # Preserve raw snapshot metadata
    staged = raw_orders.copy()
    staged["_raw_row_num"] = range(len(staged))
    staged["city_raw"] = staged["city"]
    staged["city_clean"] = standardize_city_series(staged["city"])

    if valid_cities is not None:
        unexpected = sorted(set(staged["city_clean"].dropna().unique()) - valid_cities)
        if unexpected:
            raise ValueError(
                f"Cleaned city values not present in dimension tables: {unexpected}"
            )

    audit.raw_city_counts = {
        str(k): int(v) for k, v in staged["city_raw"].value_counts().items()
    }
    audit.city_rows_standardized = int((staged["city_raw"] != staged["city_clean"]).sum())

    # Convert UTC (legacy_pos) -> IST; retain app as IST
    staged = normalize_timestamps_to_ist(staged)
    audit.raw_utc_row_count = int(staged["is_utc_raw"].sum())
    audit.raw_utc_by_status = {
        str(k): int(v)
        for k, v in staged.loc[staged["is_utc_raw"], "status"].value_counts().sort_index().items()
    }
    audit.raw_utc_test_count = int((staged["is_utc_raw"] & staged["is_test"]).sum())

    # Replace `city` with standardized city while retaining `city_raw`
    staged["city"] = staged["city_clean"]

    # Canonical deduplication on normalized records
    deduped_all, removed_duplicates, dup_stats = deduplicate_orders(staged)
    audit.exact_full_row_duplicates = dup_stats["exact_full_row_duplicates"]
    audit.duplicate_order_id_rows_removed = dup_stats["duplicate_order_id_rows_removed"]
    audit.semantic_duplicate_rows_removed = dup_stats["semantic_duplicate_rows_removed"]
    audit.duplicate_canonical_conflicts = dup_stats["duplicate_canonical_conflicts"]
    audit.duplicate_rows_by_status = dup_stats["duplicate_rows_by_status"]
    audit.duplicate_rows_by_is_test = dup_stats["duplicate_rows_by_is_test"]
    audit.unique_orders_after_dedup = int(len(deduped_all))

    # Exclude test orders from analytical tables
    test_mask = deduped_all["is_test"].fillna(False).astype(bool)
    test_orders = deduped_all.loc[test_mask].copy().reset_index(drop=True)
    deduped_non_test = deduped_all.loc[~test_mask].copy().reset_index(drop=True)

    audit.test_rows_excluded = int(len(test_orders))
    audit.test_rows_by_status = {
        str(k): int(v) for k, v in test_orders["status"].value_counts().sort_index().items()
    }
    audit.non_test_unique_rows = int(len(deduped_non_test))

    # Separate statuses cleanly (retaining refunds & cancellations for audit/finance)
    delivered_orders = (
        deduped_non_test.loc[deduped_non_test["status"] == "DELIVERED"]
        .copy()
        .reset_index(drop=True)
    )
    refund_rows = (
        deduped_non_test.loc[deduped_non_test["status"] == "REFUNDED"]
        .copy()
        .reset_index(drop=True)
    )
    cancelled_orders = (
        deduped_non_test.loc[deduped_non_test["status"] == "CANCELLED"]
        .copy()
        .reset_index(drop=True)
    )

    # Derived SLA flag for delivered orders (delivered_minutes <= promised_minutes)
    delivered_orders["is_on_time"] = (
        delivered_orders["delivered_minutes"] <= delivered_orders["promised_minutes"]
    )

    # Drop internal helper columns from analytical tables
    def _drop_helpers(frame: pd.DataFrame) -> pd.DataFrame:
        drop_cols = [c for c in ("_raw_row_num", "city_clean") if c in frame.columns]
        return frame.drop(columns=drop_cols) if drop_cols else frame

    deduped_all = _drop_helpers(deduped_all)
    deduped_non_test = _drop_helpers(deduped_non_test)
    removed_duplicates = _drop_helpers(removed_duplicates)
    test_orders = _drop_helpers(test_orders)
    cancelled_orders = _drop_helpers(cancelled_orders)
    refund_rows = _drop_helpers(refund_rows)
    delivered_orders = _drop_helpers(delivered_orders)

    audit.refund_rows_separated = int(len(refund_rows))
    audit.cancelled_rows_excluded_from_delivered = int(len(cancelled_orders))
    audit.delivered_rows_clean = int(len(delivered_orders))

    datasets = {
        "deduped_all": deduped_all,
        "deduped_non_test": deduped_non_test,
        "removed_duplicates": removed_duplicates,
        "test_orders": test_orders,
        "cancelled_orders": cancelled_orders,
        "refund_transactions_raw_clean": refund_rows,
        "delivered_orders": delivered_orders,
    }
    return datasets, audit
