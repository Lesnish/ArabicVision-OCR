"""Locate resources independently of the server working directory."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
SCHEMA = ROOT / "schema.sql"
MODELS = ROOT / "models"
EXPORTS = {"V1": ROOT / "artifacts/paddle/export",
           "V2": ROOT / "artifacts/adapt/export",
           "V3": ROOT / "artifacts/v3/export"}


def complete_export(folder: Path) -> bool:
    return all((folder / f"inference.{ext}").is_file() for ext in ("json", "pdiparams", "yml"))
