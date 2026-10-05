"""Offline spatial evidence; no survey certification or coordinate transformation."""
from .acquisition import ingest, validate

__all__ = ["ingest", "validate"]

__version__ = "0.1.1"
