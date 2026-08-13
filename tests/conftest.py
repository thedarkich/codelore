"""Pytest fixtures & markers for codelore tests.

- All Phase 1-3 core tests are pure-mock and run anywhere.
- Tests that hit a live Ollama daemon are marked ``@pytest.mark.integration``
  and skipped automatically if http://localhost:11434 is not reachable.
"""

from __future__ import annotations

import socket
from urllib.parse import urlparse

import pytest


def _ollama_reachable(url: str = "http://localhost:11434", timeout: float = 0.6) -> bool:
    """Best-effort TCP probe; no HTTP traffic."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 11434
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False

def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: requires a live Ollama daemon (skipped if unreachable)",
    )

def pytest_collection_modifyitems(config, items):
    if _ollama_reachable():
        return  # Ollama is up вЂ” run everything

    skip = pytest.mark.skip(reason="Ollama daemon unreachable at localhost:11434")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)
