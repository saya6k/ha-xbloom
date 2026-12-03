"""The options flow keeps YAML tombstones, like the recipe store does.

_options_recipes() used to drop every None tombstone, so any add, edit or
delete in the options flow wrote the store back without them and deleted
YAML recipes came back. Deleting or renaming a YAML recipe's local
override also left no tombstone, and a rename could overwrite another
recipe. RecipeStoreMixin (recipes/store.py) already handled all three.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import yaml

from custom_components.xb.config_flow import XBloomOptionsFlow
from custom_components.xb.const import CONF_RECIPES, DOMAIN

_POUR = {"volume_ml": 100, "temperature_c": 92}


def _recipe(name: str) -> dict:
    return {"name": name, "pours": [_POUR], "uid": f"uid-{name}", "source": "manual"}


def _flow(options_recipes: dict, yaml_recipes: dict) -> XBloomOptionsFlow:
    entry = SimpleNamespace(
        options={CONF_RECIPES: options_recipes},
        data={"mac_address": "AA:BB:CC:DD:EE:FF"},
    )
    flow = XBloomOptionsFlow(entry)
    flow.hass = SimpleNamespace(data={DOMAIN: {"yaml_recipes": yaml_recipes}})
    flow.flow_id = "test"
    flow.handler = "xb"
    flow.context = {}
    return flow


def _yaml(recipe: dict) -> str:
    return yaml.safe_dump(recipe, allow_unicode=True, sort_keys=False)


def test_adding_a_recipe_keeps_existing_tombstones():
    flow = _flow({"Gone": None}, {"Gone": _recipe("Gone")})
    result = asyncio.run(flow.async_step_add_recipe({"recipe_yaml": _yaml(_recipe("New"))}))
    recipes = result["data"][CONF_RECIPES]
    assert recipes["Gone"] is None
    assert "New" in recipes


def test_deleting_a_yaml_recipes_override_tombstones_it():
    flow = _flow({"Y": _recipe("Y")}, {"Y": _recipe("Y")})
    result = asyncio.run(flow.async_step_delete_recipe({"recipe_name": "Y"}))
    assert result["data"][CONF_RECIPES] == {"Y": None}


def test_deleting_a_local_recipe_removes_it():
    flow = _flow({"L": _recipe("L")}, {})
    result = asyncio.run(flow.async_step_delete_recipe({"recipe_name": "L"}))
    assert result["data"][CONF_RECIPES] == {}


def test_renaming_a_yaml_recipe_tombstones_the_old_name():
    flow = _flow({}, {"Y": _recipe("Y")})
    flow._editing = "Y"
    result = asyncio.run(
        flow.async_step_edit_recipe_yaml({"recipe_yaml": _yaml(_recipe("Y2"))})
    )
    recipes = result["data"][CONF_RECIPES]
    assert recipes["Y"] is None
    assert recipes["Y2"]["name"] == "Y2"


def test_renaming_onto_another_recipe_is_refused():
    flow = _flow({"A": _recipe("A"), "B": _recipe("B")}, {})
    flow._editing = "A"
    result = asyncio.run(
        flow.async_step_edit_recipe_yaml({"recipe_yaml": _yaml(_recipe("B"))})
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "recipe_exists"}
