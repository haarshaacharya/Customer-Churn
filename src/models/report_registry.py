"""Backward-compatible adapter for report registration moved to backend.app.reports."""

from backend.app.reports.report_registry import BASE_DIR, register_generated_report  # noqa: F401

__all__ = ["BASE_DIR", "register_generated_report"]
