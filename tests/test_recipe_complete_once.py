"""ENJOY (40512) and ENJOY2 (40513) both map to recipe_complete and arrive
~5s apart at the end of every brew (live 2026-12-04). The official app only
acts on the first (AppJ15AutoManager's hasEnjoy flag), so a completion
automation must fire once per brew, not twice.
"""
from __future__ import annotations

import pytest

pytest.importorskip("homeassistant")

from tests.test_finish_run_and_pause_gate import _Coordinator


def _completions(events: list[str]) -> int:
    coordinator = _Coordinator()
    log: list = []
    coordinator._event_listeners.append(lambda cat, etype, attrs: log.append(etype))
    for etype in events:
        coordinator._dispatch_event("notification", etype, {})
    return log.count("recipe_complete")


def test_enjoy_then_enjoy2_dispatches_once():
    assert _completions(["brewing_started", "recipe_complete", "recipe_complete"]) == 1


def test_next_brew_completes_again():
    events = ["brewing_started", "recipe_complete", "recipe_complete"]
    assert _completions(events * 2) == 2
