"""Shared fixtures for the fabric-aiops test suite."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_governance_home(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Keep governed test writes and their audit/undo rows out of the user's home."""
    from fabric_aiops.governance.audit import reset_engine
    from fabric_aiops.governance.undo import reset_undo_store

    monkeypatch.setenv("FABRIC_AIOPS_HOME", str(tmp_path))
    reset_engine()
    reset_undo_store()
    yield
    reset_engine()
    reset_undo_store()


@pytest.fixture(autouse=True)
def _default_approver(monkeypatch):
    """Record a synthetic approver on every audit row so the trail looks
    realistic. The approver is an optional annotation now — it gates nothing —
    but the governance-persistence tests clear it to prove a high-risk write
    still runs without one."""
    monkeypatch.setenv("FABRIC_AUDIT_APPROVED_BY", "pytest")
