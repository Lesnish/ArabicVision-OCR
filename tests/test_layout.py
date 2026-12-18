"""Regression checks for server entry points and repository-relative resources."""

from pathlib import Path

import app
import inference_api
from backend import api, inference, paths
from backend.database.statements import statements


def test_entry_points():
    assert app.app is api.app
    assert inference_api.ocr_service is inference.ocr_service
    assert inference_api.translation_service is inference.translation_service


def test_paths_do_not_depend_on_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert paths.SCHEMA.is_file()
    assert paths.ROOT == Path(__file__).resolve().parents[1]
    assert paths.MODELS == paths.ROOT / "models"
    assert paths.EXPORTS["V3"] == paths.ROOT / "artifacts/v3/export"
    assert Path(api.example().path).is_file()
    assert Path(api.bundle().path) == paths.ROOT / "ui.js"
    statements.cache_clear()
    assert {"register", "lookup", "split_words"} <= statements().keys()


def test_export_requires_all_files(tmp_path):
    for suffix in ("json", "pdiparams", "yml"):
        assert not paths.complete_export(tmp_path)
        (tmp_path / f"inference.{suffix}").touch()
    assert paths.complete_export(tmp_path)
    (tmp_path / "inference.json").unlink()
    assert not paths.complete_export(tmp_path)
