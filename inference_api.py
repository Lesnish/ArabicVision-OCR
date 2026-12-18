"""Stable Uvicorn entry points for split.yaml."""

from backend.inference import ocr_service, translation_service

__all__ = ["ocr_service", "translation_service"]
