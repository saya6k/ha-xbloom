"""Every service whose recipe field is a dropdown gets the live recipe list.

execute_tea_recipe ships a select selector with empty options, but was
missing from _RECIPE_SELECTOR_SERVICES, so its dropdown stayed empty.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from custom_components.xb.recipes.store import RecipeStoreMixin

_SERVICES_YAML = Path(__file__).parent.parent / "custom_components" / "xb" / "services.yaml"


def test_every_recipe_dropdown_is_populated():
    services = yaml.safe_load(_SERVICES_YAML.read_text())
    with_dropdown = {
        name
        for name, spec in services.items()
        if "select" in ((spec.get("fields") or {}).get("recipe", {}).get("selector") or {})
    }
    assert with_dropdown == set(RecipeStoreMixin._RECIPE_SELECTOR_SERVICES)
