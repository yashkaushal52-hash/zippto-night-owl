"""Timezone normalization utilities: legacy_pos (UTC) and app (IST) -> IST."""

from __future__ import annotations

import pandas as pd

from src.config import (
    IST_OFFSET_MINUTES,
    LAUNCH_IST_STR,
    NIGHT_END_HOUR,
    NIGHT_START_HOUR,
)

UTC_SOURCE_SYSTEM = "legacy_pos"
IST_SOURCE_SYSTEM = "app"


def normalize_timestamps_to_ist(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of `df` with standardized naive IST timestamps and metadata.

    Rules verified during profiling:
    - `source_system == 'legacy_pos'` timestamps are ISO-8601 UTC (`...Z`).
      Convert by parsing as UTC and adding +05:30 (IST has no DST).
    - `source_system == 'app'` timestamps are already IST (`YYYY-MM-DD HH:MM:SS`).
      Preserve wall-clock time as naive IST.
    - Any unknown `source_system` or unparseable timestamp raises ValueError.
    """
    required_cols = {"created_at", "source_system"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing required timestamp columns: {sorted(missing)}")

    out = df.copy()
    sources = out["source_system"].astype("string").str.strip()
    is_utc = sources == UTC_SOURCE_SYSTEM
    is_ist = sources == IST_SOURCE_SYSTEM
    unknown_mask = ~(is_utc | is_ist) | sources.isna()
    if unknown_mask.any():
        bad_vals = sorted(sources[unknown_mask].dropna().unique().tolist())
        raise ValueError(f"Unknown source_system values encountered: {bad_vals}")

    # Verify trailing 'Z' consistency on legacy_pos rows
    raw_ts = out["created_at"].astype("string").str.strip()
    utc_missing_z = is_utc & ~raw_ts.str.endswith("Z")
    if utc_missing_z.any():
        sample = raw_ts[utc_missing_z].head(3).tolist()
        raise ValueError(f"legacy_pos rows missing UTC 'Z' suffix: {sample}")
    ist_has_z = is_ist & raw_ts.str.endswith("Z")
    if ist_has_z.any():
        sample = raw_ts[ist_has_z].head(3).tolist()
        raise ValueError(f"app rows unexpectedly carry UTC 'Z' suffix: {sample}")

    created_at_ist = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns]")

    if is_utc.any():
        parsed_utc = pd.to_datetime(raw_ts[is_utc], utc=True, errors="raise")
        # Convert to naive IST wall-clock timestamp (UTC + 05:30; India has no DST)
        created_at_ist.loc[is_utc] = (
            parsed_utc.dt.tz_convert(None) + pd.Timedelta(minutes=IST_OFFSET_MINUTES)
        )

    if is_ist.any():
        parsed_ist = pd.to_datetime(
            raw_ts[is_ist], format="%Y-%m-%d %H:%M:%S", errors="raise"
        )
        created_at_ist.loc[is_ist] = parsed_ist

    if created_at_ist.isna().any():
        raise ValueError(
            f"Failed to parse {int(created_at_ist.isna().sum())} timestamps to IST."
        )

    out["is_utc_raw"] = is_utc.to_numpy(dtype=bool)
    out["created_at_ist"] = created_at_ist
    out["order_date_ist"] = out["created_at_ist"].dt.normalize()
    out["order_hour_ist"] = out["created_at_ist"].dt.hour.astype("int32")
    out["is_night"] = (
        (out["order_hour_ist"] >= NIGHT_START_HOUR)
        & (out["order_hour_ist"] < NIGHT_END_HOUR)
    )
    out["day_night"] = out["is_night"].map({True: "night", False: "day"})

    launch_ts = pd.Timestamp(LAUNCH_IST_STR)
    out["is_post_launch"] = out["created_at_ist"] >= launch_ts
    return out


def timestamp_ist_sql_expr(created_at_col: str = "created_at", source_col: str = "source_system") -> str:
    """Return a DuckDB SQL expression converting raw `created_at` to naive IST TIMESTAMP.

    Uses exact UTC parsing for `legacy_pos` (ISO-8601 `...Z`) + INTERVAL 330 MINUTE
    (India Standard Time is UTC+05:30 with no DST) and direct TIMESTAMP parsing for `app`.
    """
    return (
        f"CASE "
        f"WHEN {source_col} = '{UTC_SOURCE_SYSTEM}' "
        f"THEN (strptime(replace({created_at_col}, 'Z', ''), '%Y-%m-%dT%H:%M:%S') + INTERVAL {IST_OFFSET_MINUTES} MINUTE) "
        f"WHEN {source_col} = '{IST_SOURCE_SYSTEM}' "
        f"THEN strptime({created_at_col}, '%Y-%m-%d %H:%M:%S') "
        f"ELSE NULL END"
    )
