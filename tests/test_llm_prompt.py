"""The Studio's LLM prompt must describe its current tool surface (SPEC §5).

Mirrors the tool list in llm/catalog.py (build_tools) — update both together
when a tool is added/removed/renamed; test_registered_tools_match_catalog
enforces the mirror.
"""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from custom_components.xb.llm.prompt import build_prompt
from tests.machine_fakes import FakeStudio

STUDIO_PROMPT = build_prompt(FakeStudio())

REGISTERED_TOOLS = (
    "xbloom__get_status",
    "xbloom__list_recipes",
    "xbloom__get_recipe",
    "xbloom__create_recipe",
    "xbloom__edit_recipe",
    "xbloom__delete_recipe",
    "xbloom__pour",
    "xbloom__grind",
    "xbloom__cancel",
    "xbloom__execute_recipe",
    "xbloom__write_easy_slot",
    "xbloom__tare_scale",
    "xbloom__calibrate_grinder",
    "xbloom__import_cloud_recipe",
    "xbloom__search_collective_recipes",
    "xbloom__export_recipe",
)

REMOVED_TOOLS = (
    "search_xbloom_cloud_recipes",
    "create_xbloom_cloud_recipe",
    "edit_xbloom_cloud_recipe",
    "delete_xbloom_cloud_recipe",
)


@pytest.mark.parametrize("tool_name", REGISTERED_TOOLS)
def test_prompt_mentions_every_registered_tool(tool_name):
    assert tool_name in STUDIO_PROMPT


@pytest.mark.parametrize("tool_name", REMOVED_TOOLS)
def test_prompt_does_not_mention_removed_tools(tool_name):
    assert tool_name not in STUDIO_PROMPT


def test_registered_tools_match_catalog():
    """REGISTERED_TOOLS must stay in lockstep with the actual catalog."""
    from custom_components.xb.llm.catalog import build_tools
    from tests.machine_fakes import FakeStudio

    names = {tool.name for tool in build_tools(FakeStudio(), SimpleNamespace())}
    assert names == set(REGISTERED_TOOLS)


def test_prompt_includes_grind_micron_when_configured():
    assert "180" in STUDIO_PROMPT
    assert "11.013" in STUDIO_PROMPT
    assert "burr gap" in STUDIO_PROMPT

    no_micron_limits = replace(FakeStudio.limits, grind_micron=None)
    prompt = build_prompt(FakeStudio(limits=no_micron_limits))
    assert "burr gap" not in prompt
