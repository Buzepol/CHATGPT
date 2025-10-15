"""Utility helpers to load and aggregate polling data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import logging

import pandas as pd
import yaml


LOGGER = logging.getLogger(__name__)


@dataclass
class PollingSource:
    """Definition of a polling source configured in YAML."""

    name: str
    type: str
    path: Path
    field_mapping: dict
    json_structure: Optional[str] = None


STANDARD_FIELDS = [
    "date",
    "race",
    "pollster",
    "sample_size",
    "candidate",
    "party",
    "support",
    "source",
]


def _resolve_path(base_path: Path, relative_path: str) -> Path:
    """Resolve a relative path from the YAML file to an absolute location."""

    full_path = (base_path / relative_path).resolve()
    if not full_path.exists():
        raise FileNotFoundError(f"Kan bronbestand niet vinden: {full_path}")
    return full_path


def _load_csv(source: PollingSource) -> pd.DataFrame:
    """Load a CSV polling source."""

    LOGGER.debug("Loading CSV source %s", source.path)
    df = pd.read_csv(source.path)
    return df


def _load_json(source: PollingSource) -> pd.DataFrame:
    """Load a JSON polling source supporting optional nested result sets."""

    LOGGER.debug("Loading JSON source %s", source.path)
    with source.path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    if source.json_structure == "nested_results":
        rows = []
        for record in data:
            meta = {
                "date": record.get("date"),
                "race": record.get("race"),
                "pollster": record.get("pollster"),
                "sample_size": record.get("sample_size"),
            }
            for result in record.get("results", []):
                rows.append({**meta, **result})
        return pd.DataFrame(rows)

    return pd.DataFrame(data)


def _rename_columns(df: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    """Rename source specific columns to the normalized schema."""

    renamed = df.rename(columns=mapping)
    required_fields = ["date", "race", "pollster", "candidate", "support"]
    missing = [field for field in required_fields if field not in renamed.columns]

    if missing:
        raise ValueError(
            "Bron bevat niet alle verplichte velden na hernoemen: "
            + ", ".join(missing)
        )
    return renamed


def _sanitize_categories(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize race and candidate fields for cleaner display."""

    for column in ("race", "candidate", "party"):
        if column in df.columns:
            df[column] = df[column].astype(str).str.strip()
    return df


def _load_source(source: PollingSource) -> pd.DataFrame:
    if source.type == "csv":
        df = _load_csv(source)
    elif source.type == "json":
        df = _load_json(source)
    else:
        raise ValueError(f"Onbekend brontype: {source.type}")

    df = _rename_columns(df, source.field_mapping)
    df = _sanitize_categories(df)
    df["source"] = source.name
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["support"] = pd.to_numeric(df["support"], errors="coerce")
    if "sample_size" in df.columns:
        df["sample_size"] = pd.to_numeric(df["sample_size"], errors="coerce")
    return df


def load_sources(config_path: Path) -> pd.DataFrame:
    """Load and normalize all polling sources defined in the YAML config."""

    config_path = config_path.resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Configuratiebestand niet gevonden: {config_path}")

    config_dir = config_path.parent
    with config_path.open("r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh) or {}

    frames = []
    for raw_source in config.get("sources", []):
        source = PollingSource(
            name=raw_source["name"],
            type=raw_source["type"],
            path=_resolve_path(config_dir, raw_source["path"]),
            field_mapping=raw_source.get("field_mapping", {}),
            json_structure=raw_source.get("json_structure"),
        )
        frames.append(_load_source(source))

    if not frames:
        return pd.DataFrame(columns=STANDARD_FIELDS)

    combined = pd.concat(frames, ignore_index=True, sort=False)
    for field in STANDARD_FIELDS:
        if field not in combined.columns:
            combined[field] = None

    combined = combined[STANDARD_FIELDS]
    combined = combined.sort_values("date")
    combined = combined.dropna(subset=["date", "support"], how="any")
    return combined


def compute_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute aggregated polling statistics per race and candidate."""

    if df.empty:
        return pd.DataFrame(
            columns=["race", "candidate", "support_mean", "support_median", "last_poll", "polls", "avg_sample_size"]
        )

    summary = (
        df.groupby(["race", "candidate"], dropna=False)
        .agg(
            support_mean=("support", "mean"),
            support_median=("support", "median"),
            last_poll=("date", "max"),
            polls=("support", "count"),
            avg_sample_size=("sample_size", "mean"),
        )
        .reset_index()
    )

    summary["support_mean"] = summary["support_mean"].round(2)
    summary["support_median"] = summary["support_median"].round(2)
    summary["avg_sample_size"] = summary["avg_sample_size"].round(0)
    return summary


def filter_data(
    df: pd.DataFrame,
    race: Optional[str] = None,
    sources: Optional[Iterable[str]] = None,
    start_date: Optional[pd.Timestamp] = None,
    end_date: Optional[pd.Timestamp] = None,
) -> pd.DataFrame:
    """Filter a combined dataframe based on race, sources and time window."""

    if df.empty:
        return df

    mask = pd.Series(True, index=df.index, dtype="bool")
    if race:
        mask &= df["race"].fillna("") == race
    if sources:
        mask &= df["source"].isin(list(sources))
    if start_date:
        mask &= df["date"] >= start_date
    if end_date:
        mask &= df["date"] <= end_date

    return df.loc[mask].copy()


def compute_leaderboard(df: pd.DataFrame) -> pd.DataFrame:
    """Return the leading candidate per race based on the latest poll average."""

    if df.empty:
        return pd.DataFrame(columns=["race", "leader", "lead", "last_poll"])

    summary = compute_summary(df)
    if summary.empty:
        return pd.DataFrame(columns=["race", "leader", "lead", "last_poll"])

    leaders = summary.sort_values(["race", "last_poll", "support_mean"], ascending=[True, False, False])
    leaders = leaders.groupby("race", as_index=False).first()
    leaders = leaders.rename(columns={"candidate": "leader", "support_mean": "lead"})
    leaders["lead"] = leaders["lead"].round(2)
    return leaders[["race", "leader", "lead", "last_poll"]]
