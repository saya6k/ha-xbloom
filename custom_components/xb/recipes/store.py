"""The per-machine local recipe store, shared by every recipe-capable model.

``RecipeStoreMixin`` is mixed into a model's coordinator. It owns the
store CRUD over ``entry.options[CONF_RECIPES]``, the merged YAML + store
view (``self.recipes``), the one-time seeding, and cloud import / export /
collective search. Executing a recipe is model-specific and stays in the
model package.

The host coordinator provides ``hass``, ``entry_id``, ``cloud_client``,
``_cloud_email`` / ``_cloud_password``, ``recipes``, ``selected_recipe``
and ``async_update_listeners``.
"""
from __future__ import annotations

import copy
import logging
from typing import Any

import voluptuous as vol
from homeassistant.helpers import service as service_helper

from ..cloud.client import (
    cloud_recipe_to_local,
    local_recipe_to_cloud,
    validate_pour_volume_consistency,
)
from ..const import (
    CONF_ACCOUNT_RECIPES_SEEDED,
    CONF_RECIPES,
    CONF_RECIPES_SEEDED,
    DOMAIN,
)
from ..machine import Capability, machines
from .schema import (
    RECIPE_SCHEMA,
    dedupe_name,
    find_recipe,
    new_recipe_uid,
    strip_protected_recipe_fields,
)

_LOGGER = logging.getLogger(__name__)

# Cloud-only fields the local RECIPE_SCHEMA doesn't model (color swatch,
# app placement, etc.) — an edit must preserve these verbatim from the
# fetched current recipe rather than resetting them to create's defaults.
_CLOUD_EDIT_PRESERVE_KEYS = (
    "theColor", "theSubsetId", "isShortcuts", "appPlace", "adaptedModel", "subSetType",
)

# Cap on how many of XBloom's official public recipes the one-time seed
# (async_seed_recipes) pulls in when no cloud account is configured. Each
# one needs its own fetch_shared_recipe() round-trip (the collective hub's
# list endpoint only returns summaries, no pourList).
_OFFICIAL_RECIPE_SYNC_LIMIT = 20


def is_tea_recipe(recipe: dict) -> bool:
    return str(recipe.get("cup_type", "")).strip().lower() == "tea"


_TEA_UNSUPPORTED = {
    "success": False,
    "error": "tea_unsupported",
    "message": "This machine has no tea brewer — it can't use tea recipes.",
}


class RecipeStoreMixin:
    """Local recipe store CRUD, seeding, and cloud recipe sync."""

    # Whether the machine can brew tea recipes. A model without a tea
    # brewer (the Original) never sees them: they are filtered out of the
    # merged view and the seeds, and creating or importing one is refused.
    brews_tea: bool = True

    def _recipe_allowed(self, recipe: dict) -> bool:
        return self.brews_tea or not is_tea_recipe(recipe)

    # ------------------------------------------------------------------
    # Cloud account (recipe sync) — all optional, never required for BLE use
    # ------------------------------------------------------------------

    @property
    def cloud_login_configured(self) -> bool:
        """Whether an XBloom cloud email/password were set up.

        Only gates AUTHENTICATED cloud calls (search/create/edit/delete —
        added in a later phase). Does NOT gate :meth:`async_import_cloud_recipe`
        — fetching a shared recipe needs no login at all on the wire.
        """
        return bool(self._cloud_email and self._cloud_password)

    async def async_ensure_cloud_login(self) -> bool:
        """Log in if an account is configured and not already logged in.

        Returns False (never raises) when no account is configured or the
        login itself fails — callers should turn that into a structured
        error rather than let an exception propagate.
        """
        if not self.cloud_login_configured:
            return False
        if self.cloud_client.logged_in:
            return True
        return await self.cloud_client.login(self._cloud_email, self._cloud_password)

    async def async_import_cloud_recipe(self, share_url_or_id: str) -> dict:
        """Fetch a recipe from an XBloom cloud share URL/id and save it locally.

        No login required — ``RecipeDetail.html`` is a public,
        unauthenticated endpoint, so this works even with no cloud account
        configured. Returns a structured ``{"success": bool, ...}`` dict
        rather than raising, so the service handler / LLM tool can surface
        a clean error either way.
        """
        local_raw = await self.cloud_client.fetch_shared_recipe(share_url_or_id)
        if local_raw is None:
            return {
                "success": False,
                "error": "fetch_failed",
                "message": (
                    "Could not fetch that recipe — check the share URL/id, "
                    "or the xBloom cloud API may be unreachable."
                ),
            }
        try:
            validated = RECIPE_SCHEMA(local_raw)
        except vol.Invalid as exc:
            return {
                "success": False,
                "error": "invalid_recipe",
                "message": f"Fetched recipe failed validation: {exc}",
            }
        if not self._recipe_allowed(validated):
            return dict(_TEA_UNSUPPORTED)

        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None:
            return {
                "success": False,
                "error": "entry_not_found",
                "message": "Config entry not found.",
            }

        # Name collisions get the " (2)" suffix instead of a rejection —
        # same rule as create_local_recipe, so a re-import never silently
        # overwrites local edits.
        name = dedupe_name(validated["name"], self.recipes or {})
        validated["name"] = name
        validated["uid"] = new_recipe_uid()
        validated["source"] = "import"
        # Remember where it came from so find_recipe can resolve the same
        # share URL/id back to this local copy later.
        if "://" not in share_url_or_id:
            validated.setdefault(
                "share_url",
                f"https://share-h5.xbloom.com/?id={share_url_or_id.strip()}",
            )
        else:
            validated.setdefault("share_url", share_url_or_id.strip())

        options_recipes = dict(entry.options.get(CONF_RECIPES) or {})
        options_recipes[name] = validated
        new_options = dict(entry.options)
        new_options[CONF_RECIPES] = options_recipes
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        self._rebuild_recipes()
        self.async_update_listeners()
        return {
            "success": True,
            "uid": validated["uid"],
            "name": name,
            "recipe": validated,
        }

    def _rebuild_recipes(self) -> None:
        """Recompute ``self.recipes`` from both layers, lowest precedence
        first: YAML (``hass.data[DOMAIN]["yaml_recipes"]``) < the local
        store (``entry.options[CONF_RECIPES]``). A ``None`` value in the
        store is a tombstone — it hides that name from the YAML layer
        rather than being a recipe itself (used when deleting a YAML
        recipe via the UI). Mirrored by ``config_flow._all_visible_recipes``.
        Safe to call at any time; does not touch the network.
        """
        merged: dict[str, dict] = {}
        merged.update(
            (name, recipe)
            for name, recipe in self.hass.data.get(DOMAIN, {}).get("yaml_recipes", {}).items()
            if self._recipe_allowed(recipe)
        )
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        options_recipes = (entry.options.get(CONF_RECIPES) if entry else None) or {}
        if isinstance(options_recipes, dict):
            for name, recipe in options_recipes.items():
                if recipe is None:
                    merged.pop(name, None)
                elif self._recipe_allowed(recipe):
                    merged[name] = recipe
        self.recipes = merged
        # _rebuild_recipes is sync (called from many non-async contexts —
        # see its own callers), but the schema refresh needs to await
        # async_get_all_descriptions, so it can't be called inline here.
        # Fire-and-forget via the event loop instead of awaiting inline.
        self.hass.async_create_task(self._async_refresh_recipe_service_schemas())

    # Services whose `recipe` field is a select selector (services.yaml
    # ships it with empty static options + custom_value: true) that we
    # keep populated with the live recipe list — see
    # _async_refresh_recipe_service_schemas.
    _RECIPE_SELECTOR_SERVICES = (
        "execute_recipe",
        "execute_tea_recipe",
        "edit_recipe",
        "delete_recipe",
        "write_recipe_to_easy_slot",
        "cloud_export_recipe",
    )

    async def _async_refresh_recipe_service_schemas(self) -> None:
        """Populate the `recipe` dropdown on recipe-taking services.

        A plain text field for "which recipe" is exactly what let a typo
        (e.g. calling delete_recipe with a garbled name) fail with no
        autocomplete to catch it. services.yaml selectors can't be
        dynamic, so instead we patch the registered service schema at
        runtime via async_set_service_schema — HA re-reads it on every
        Developer Tools render. custom_value stays on, so a share URL /
        cloud id that isn't in this list yet can still be typed directly.

        Recipes are per-config-entry, but services are per-domain, so
        this merges the recipe list across every configured XBloom
        machine (deduped by uid) rather than just this coordinator's own.
        Called after every recipe-list change (see _rebuild_recipes);
        never touches the network.
        """
        merged: dict[str, Any] = {}
        for other in machines(self.hass, Capability.RECIPES).values():
            for name, recipe in (other.recipes or {}).items():
                uid = recipe.get("uid") or name
                merged.setdefault(uid, (name, recipe))
        options = [
            {"value": uid, "label": name}
            for uid, (name, _recipe) in sorted(merged.items(), key=lambda kv: kv[1][0].lower())
        ]

        descriptions = (await service_helper.async_get_all_descriptions(self.hass)).get(
            DOMAIN, {}
        )
        for svc_name in self._RECIPE_SELECTOR_SERVICES:
            current = descriptions.get(svc_name)
            if not current or "recipe" not in current.get("fields", {}):
                continue
            updated = copy.deepcopy(current)
            recipe_field = updated["fields"]["recipe"]
            selector = recipe_field.get("selector") or {}
            if "select" not in selector:
                continue  # not our dynamic selector (unexpected shape) — leave alone
            selector["select"]["options"] = options
            service_helper.async_set_service_schema(self.hass, DOMAIN, svc_name, updated)

    # ------------------------------------------------------------------
    # Local recipe store CRUD — the source of truth behind the recipe
    # select entity and the list/create/edit/delete services & LLM tools.
    # ------------------------------------------------------------------

    def _write_options_recipes(self, options_recipes: dict[str, Any]) -> None:
        """Persist the store and refresh the merged view + entities."""
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None:
            return
        new_options = dict(entry.options)
        new_options[CONF_RECIPES] = options_recipes
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        self._rebuild_recipes()
        self.async_update_listeners()

    def _options_recipes(self) -> dict[str, Any]:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        raw = (entry.options.get(CONF_RECIPES) if entry else None) or {}
        return dict(raw) if isinstance(raw, dict) else {}

    @staticmethod
    def _looks_like_share_ref(identifier: str) -> bool:
        """Heuristic: could this unresolved identifier be a share URL/id?

        Used by edit/write-slot to decide between auto-importing and a
        plain recipe_not_found error, so a typo'd recipe name doesn't
        trigger a pointless network fetch. Share ids are base64
        (possibly percent-encoded) — recipe names practically never
        contain these characters. A bare all-digit string is also treated
        as a possible ref (a collective.xbloom.com community recipe id —
        see fetch_shared_recipe's docstring); by the time this heuristic
        runs, find_recipe has already tried it as a local cloud table id
        and failed, so this only risks one extra (cleanly-failing) network
        round-trip for the rare purely-numeric recipe name, not a wrong
        match.
        """
        s = identifier.strip()
        return "://" in s or any(c in s for c in "%=+/") or s.isdigit()

    @staticmethod
    def _summarize_local_recipe(name: str, recipe: dict) -> dict:
        summary = {
            "uid": recipe.get("uid"),
            "name": name,
            "source": recipe.get("source"),
            "dose_g": recipe.get("dose_g"),
            "ratio": recipe.get("ratio"),
            "grind_size": recipe.get("grind_size"),
            "rpm": recipe.get("rpm"),
            "cup_type": recipe.get("cup_type"),
            "pour_count": len(recipe.get("pours") or []),
        }
        if recipe.get("cloud_table_id") is not None:
            summary["cloud_table_id"] = recipe["cloud_table_id"]
        if recipe.get("share_url"):
            summary["share_url"] = recipe["share_url"]
        return summary

    def save_pod_recipes(self, recipes: list[dict]) -> list[str]:
        """Save a scanned pod's recipe(s) to the local store, once each.

        Called from the panel's pod library ("save to my recipes") — a
        pod's recipe can't be found through the hub search, so the pod
        library (filled by the lookup on ``pod_detected``) is the only
        source. Each recipe is saved with ``source: "pod"``; one already
        saved — matched by its share link, or by name among earlier pod
        saves when it has none — is skipped. Returns the names added.
        """
        options_recipes = self._options_recipes()
        visible = dict(self.recipes or {})
        added: list[str] = []
        for raw in recipes:
            share_url = raw.get("share_url") or ""
            if share_url and find_recipe(visible, share_url):
                continue
            if not share_url and any(
                isinstance(r, dict) and r.get("source") == "pod" and n == raw.get("name")
                for n, r in visible.items()
            ):
                continue
            candidate = {k: v for k, v in raw.items() if k != "share_url" or v}
            try:
                validated = RECIPE_SCHEMA(candidate)
            except vol.Invalid as exc:
                _LOGGER.warning("Pod recipe %r not saved: %s", raw.get("name"), exc)
                continue
            name = dedupe_name(validated["name"], visible)
            validated["name"] = name
            validated["uid"] = new_recipe_uid()
            validated["source"] = "pod"
            options_recipes[name] = validated
            visible[name] = validated
            added.append(name)
        if added:
            self._write_options_recipes(options_recipes)
            _LOGGER.info("Saved scanned pod recipe(s): %s", ", ".join(added))
        return added

    def list_local_recipes(self, query: str | None = None) -> dict:
        """List every local recipe (merged YAML + store view), optionally
        filtered by a case-insensitive name substring."""
        rows = [
            self._summarize_local_recipe(name, recipe)
            for name, recipe in (self.recipes or {}).items()
        ]
        if query:
            needle = query.strip().lower()
            rows = [r for r in rows if needle in (r["name"] or "").lower()]
        return {"success": True, "recipes": rows}

    def create_local_recipe(self, recipe: dict) -> dict:
        """Validate and save a new local recipe (uid assigned here).

        A name collision gets the `` (2)`` suffix rather than a rejection
        — same rule as import, so callers never silently overwrite.
        User input is never trusted for identity/cloud metadata — a
        create_recipe YAML that includes ``uid``/``cloud_table_id``/
        ``share_url``/``source`` (accidentally or otherwise) has all four
        stripped before validation; every new recipe starts as its own
        local-only identity.
        """
        try:
            validated = RECIPE_SCHEMA(strip_protected_recipe_fields(recipe))
        except vol.Invalid as exc:
            return {
                "success": False,
                "error": "invalid_recipe",
                "message": f"Recipe failed validation: {exc}",
            }
        if not self._recipe_allowed(validated):
            return dict(_TEA_UNSUPPORTED)
        options_recipes = self._options_recipes()
        # Dedupe against the *visible* names — a tombstoned name is free
        # to reuse (writing it just replaces the tombstone).
        name = dedupe_name(validated["name"], self.recipes or {})
        validated["name"] = name
        validated["uid"] = new_recipe_uid()
        validated["source"] = "manual"
        options_recipes[name] = validated
        self._write_options_recipes(options_recipes)
        return {"success": True, "uid": validated["uid"], "name": name}

    async def async_edit_local_recipe(self, identifier: str, changes: dict) -> dict:
        """Patch a local recipe in place (uid and cloud metadata kept).

        If ``identifier`` is a share URL/id not present locally, the
        recipe is auto-imported first (clone + uid) and the edit lands on
        the local copy — cloud recipes are never edited directly.
        """
        resolved = find_recipe(self.recipes or {}, identifier)
        if resolved is None and self._looks_like_share_ref(str(identifier)):
            imported = await self.async_import_cloud_recipe(str(identifier))
            if not imported.get("success"):
                return imported
            resolved = find_recipe(self.recipes or {}, imported["uid"])
        if resolved is None:
            return {
                "success": False,
                "error": "recipe_not_found",
                "message": f"No local recipe matches {identifier!r}.",
            }
        old_name, current = resolved

        # Identity is never patchable — it's what the edit is anchored to.
        # Stripping (rather than "restore if current already has one")
        # also blocks injecting a field current doesn't have yet, e.g.
        # a never-exported recipe's changes claiming a cloud_table_id.
        merged = {**current, **strip_protected_recipe_fields(changes or {})}
        try:
            validated = RECIPE_SCHEMA(merged)
        except vol.Invalid as exc:
            return {
                "success": False,
                "error": "invalid_recipe",
                "message": f"Edited recipe failed validation: {exc}",
            }

        options_recipes = self._options_recipes()
        if not self._recipe_allowed(validated):
            return dict(_TEA_UNSUPPORTED)
        new_name = validated["name"]
        if new_name != old_name and new_name in (self.recipes or {}):
            return {
                "success": False,
                "error": "name_taken",
                "message": f"A recipe named {new_name!r} already exists.",
            }
        yaml_names = set(self.hass.data.get(DOMAIN, {}).get("yaml_recipes") or {})
        if new_name != old_name:
            options_recipes.pop(old_name, None)
            if old_name in yaml_names:
                # Renaming a YAML-layer recipe must not resurface the
                # YAML original under the old name.
                options_recipes[old_name] = None
        options_recipes[new_name] = validated
        if self.selected_recipe == old_name:
            self.selected_recipe = new_name
        self._write_options_recipes(options_recipes)
        return {
            "success": True,
            "uid": validated.get("uid"),
            "name": new_name,
            "recipe": validated,
        }

    def delete_local_recipe(self, identifier: str) -> dict:
        """Delete a local recipe (the cloud copy, if any, is untouched)."""
        resolved = find_recipe(self.recipes or {}, identifier)
        if resolved is None:
            return {
                "success": False,
                "error": "recipe_not_found",
                "message": f"No local recipe matches {identifier!r}.",
            }
        name, recipe = resolved
        options_recipes = self._options_recipes()
        options_recipes.pop(name, None)
        if name in (self.hass.data.get(DOMAIN, {}).get("yaml_recipes") or {}):
            # Tombstone so the YAML layer's copy stays hidden.
            options_recipes[name] = None
        if self.selected_recipe == name:
            self.selected_recipe = None
        self._write_options_recipes(options_recipes)
        return {"success": True, "uid": recipe.get("uid"), "name": name}

    def seed_bundled_recipes(self) -> None:
        """Fresh-install fallback: write the bundled defaults as local recipes.

        Runs synchronously at setup (no network) so the recipe dropdown is
        never empty before the one-time cloud seed (a background task)
        completes. Only acts when ``entry.options[CONF_RECIPES]`` is
        empty/absent — on any later boot the store is non-empty (or the
        user deleted everything on purpose, which we respect via the
        ``CONF_RECIPES_SEEDED`` flag).
        """
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None:
            return
        if entry.options.get(CONF_RECIPES) or entry.options.get(CONF_RECIPES_SEEDED):
            return
        seeded: dict[str, dict] = {}
        defaults = self.hass.data.get(DOMAIN, {}).get("default_recipes") or {}
        for name, recipe in defaults.items():
            if not self._recipe_allowed(recipe):
                continue
            local = dict(recipe)
            local["uid"] = new_recipe_uid()
            local["source"] = "seed_bundled"
            seeded[name] = local
        if not seeded:
            return
        new_options = dict(entry.options)
        new_options[CONF_RECIPES] = seeded
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        _LOGGER.info("Seeded %d bundled recipe(s) into the local store", len(seeded))

    async def async_seed_recipes(self) -> None:
        """One-time seed of the local recipe store from the cloud.

        Replaces the old always-on hourly sync layer: the local store
        (``entry.options[CONF_RECIPES]``) is the source of truth, and the
        cloud is consulted exactly once per install — the account's own
        recipes if a cloud account is configured (tracked by
        ``CONF_ACCOUNT_RECIPES_SEEDED``, so adding an account later
        triggers one more seed on the reload that follows), else XBloom's
        official public recipes (``CONF_RECIPES_SEEDED``). Fetched recipes
        become ordinary local recipes (uid + source metadata); names
        already taken locally — including tombstones (= user deletions)
        and YAML recipes — are skipped. A failed fetch leaves the flag
        unset so the next HA start retries; never raises.
        """
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None:
            return
        account = self.cloud_login_configured
        flag = CONF_ACCOUNT_RECIPES_SEEDED if account else CONF_RECIPES_SEEDED
        if entry.options.get(flag):
            return

        fetched: list | None = None
        source = ""
        if account:
            if await self.async_ensure_cloud_login():
                cloud_list = await self.cloud_client.list_recipes()
                if cloud_list is not None:
                    fetched = []
                    for raw in cloud_list:
                        local = cloud_recipe_to_local(raw)
                        # Keep the cloud identity alongside the local uid so
                        # cloud_export_recipe can update in place later.
                        if raw.get("tableId") is not None:
                            local["cloud_table_id"] = raw["tableId"]
                        if raw.get("shareRecipeLink"):
                            local["share_url"] = raw["shareRecipeLink"]
                        fetched.append(local)
                    source = "seed_cloud"
        else:
            # cup_type="Omni" only -- the collective hub's cup-type facet
            # also has a same-ish-sounding "Omni Tea Brewer" entry (its
            # actual name on the hub is "Omni Brewer"), which is the tea
            # accessory (our CupType.TEA), not a coffee cup type. Coffee
            # brewing never uses that cup type, and tea already has its
            # own curated defaults in default_recipes.py plus the
            # dedicated execute_tea_recipe path -- this seed should only
            # ever contribute coffee recipes.
            official = await self.cloud_client.fetch_official_recipes(
                limit=_OFFICIAL_RECIPE_SYNC_LIMIT, cup_type=["Omni"]
            )
            if official is not None:
                fetched = official
                source = "seed_official"

        if fetched is None:
            _LOGGER.info(
                "One-time recipe seed fetch failed (account=%s); "
                "will retry on next HA start", account,
            )
            return

        options_recipes = dict(entry.options.get(CONF_RECIPES) or {})
        yaml_names = set(self.hass.data.get(DOMAIN, {}).get("yaml_recipes") or {})
        added = 0
        for local in fetched:
            try:
                validated = RECIPE_SCHEMA(local)
            except vol.Invalid as exc:
                _LOGGER.warning(
                    "Skipping seed recipe %r: %s", local.get("name"), exc
                )
                continue
            if not self._recipe_allowed(validated):
                continue
            name = validated["name"]
            # Existing local recipes, tombstones (user deletions), and
            # YAML recipes all win over the seed.
            if name in options_recipes or name in yaml_names:
                continue
            validated["uid"] = new_recipe_uid()
            validated["source"] = source
            options_recipes[name] = validated
            added += 1

        new_options = dict(entry.options)
        new_options[CONF_RECIPES] = options_recipes
        new_options[flag] = True
        if account:
            # An account seed also satisfies the initial seed — don't pull
            # official recipes on top if the account is removed later.
            new_options[CONF_RECIPES_SEEDED] = True
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        self._rebuild_recipes()
        self.async_update_listeners()
        _LOGGER.info("Recipe seed complete: source=%s added=%d", source, added)

    async def async_search_collective_recipes(self, **filters: Any) -> dict:
        """Search the public collective.xbloom.com community recipe hub.

        Unlike the private cloud-account calls (login required), this is a
        completely separate, unauthenticated API — no XBloom account
        needed at all. ``filters``
        are passed straight through to
        :meth:`_cloud_client.XBloomCloudClient.search_collective_recipes`
        (keyword/category/src/machine/cup_type/origin/varietal/process/
        roast/flavor/sort/sort_direction). Returns a structured
        ``{"success": bool, ...}`` dict rather than raising, matching the
        error-shape convention of the rest of this class.
        """
        result = await self.cloud_client.search_collective_recipes(**filters)
        if result is None:
            return {
                "success": False,
                "error": "search_failed",
                "message": "Could not search the xBloom collective recipe hub.",
            }
        return {"success": True, **result}

    async def async_export_recipe(self, identifier: str) -> dict:
        """Export a local recipe to the XBloom cloud account.

        Not logged in: no network call at all — returns just
        ``{"recipe": ...}`` (no id/link, matching the "generated locally
        only" contract). Logged in: creates the recipe on the account if
        the local copy has no ``cloud_table_id`` yet, otherwise updates
        that same cloud recipe in place (keeping id and share link
        stable), then stores the server-assigned ``cloud_table_id`` /
        ``share_url`` back on the local copy and returns
        ``{"id", "link", "recipe"}``. The share link is always the
        server's own value, never derived client-side.

        Recipes with a non-zero ``bypass_volume`` get a ``warning`` field:
        bypass-ON cloud payload requirements are still unverified live
        — the export proceeds anyway.
        """
        resolved = find_recipe(self.recipes or {}, identifier)
        if resolved is None:
            return {
                "success": False,
                "error": "recipe_not_found",
                "message": f"No local recipe matches {identifier!r}.",
            }
        name, raw = resolved
        warning = None
        if float(raw.get("bypass_volume") or 0) > 0:
            warning = (
                "This recipe has bypass enabled; the cloud API's bypass-ON "
                "payload requirements are unverified, so the exported copy "
                "may be rejected or altered by xBloom's servers."
            )

        if not self.cloud_login_configured:
            out: dict[str, Any] = {"success": True, "recipe": raw}
            if warning:
                out["warning"] = warning
            return out

        try:
            validated = RECIPE_SCHEMA(dict(raw))
        except vol.Invalid as exc:
            return {
                "success": False,
                "error": "invalid_recipe",
                "message": f"Recipe does not match the schema: {exc}",
            }
        # Only enforced for bypass-off recipes — that's the formula
        # actually confirmed live. For bypass>0 the
        # `warning` above already covers it; hard-rejecting here would
        # contradict "the export proceeds anyway" and block recipes
        # where bypass water sits on top of the dose*ratio budget
        # instead of inside it (confirmed against a live account recipe
        # 2026-07-04).
        if not warning:
            mismatch = validate_pour_volume_consistency(validated)
            if mismatch:
                return {
                    "success": False,
                    "error": "pour_volume_mismatch",
                    "message": f"Recipe rejected before sending to the cloud: {mismatch}",
                }
        if not await self.async_ensure_cloud_login():
            return {
                "success": False,
                "error": "login_failed",
                "message": (
                    "Could not log in to the xBloom cloud account — check "
                    "the configured email/password."
                ),
            }

        result: dict | None = None
        table_id = raw.get("cloud_table_id")
        if table_id:
            current_raw = await self.cloud_client.get_recipe(int(table_id))
            if current_raw is None:
                # The cloud copy is gone (deleted in the app) — fall
                # through to a fresh create below.
                table_id = None
            else:
                cloud_fields = local_recipe_to_cloud(validated)
                for key in _CLOUD_EDIT_PRESERVE_KEYS:
                    if key in current_raw:
                        cloud_fields[key] = current_raw[key]
                if not await self.cloud_client.update_recipe(
                    int(table_id), cloud_fields
                ):
                    return {
                        "success": False,
                        "error": "export_failed",
                        "message": (
                            "Could not update the recipe on the xBloom "
                            "cloud account."
                        ),
                    }
                result = {
                    "table_id": int(table_id),
                    "share_url": raw.get("share_url")
                    or current_raw.get("shareRecipeLink"),
                }
        if result is None:
            created = await self.cloud_client.create_recipe(validated)
            if created is None:
                return {
                    "success": False,
                    "error": "export_failed",
                    "message": (
                        "Could not create the recipe on the xBloom cloud "
                        "account."
                    ),
                }
            result = created

        # Persist the cloud identity on the local copy so the next export
        # updates in place and find_recipe resolves the cloud id/link.
        options_recipes = self._options_recipes()
        stored = dict(options_recipes.get(name) or raw)
        stored["cloud_table_id"] = result["table_id"]
        if result.get("share_url"):
            stored["share_url"] = result["share_url"]
        options_recipes[name] = stored
        self._write_options_recipes(options_recipes)

        out = {
            "success": True,
            "id": result["table_id"],
            "link": result.get("share_url"),
            "recipe": stored,
        }
        if warning:
            out["warning"] = warning
        return out

    @property
    def recipe_names(self) -> list[str]:
        # The empty-store placeholder is a translation key, not display
        # text: HA translates a select option only when the option value
        # itself matches entity.select.recipe.state.<key>.
        return list(self.recipes.keys()) if self.recipes else ["no_recipes_configured"]
