"""Panel fixes from the 2026-12-04 review.

- Image URLs pass SAFE_IMAGE, which allows "&", so an entity like &#39;
  inside one decoded to a quote and broke out of url('...') — escape them.
- The cloud result count came from the API unescaped.
- The advanced-settings sliders were fed raw device values (750, 1000-1500)
  as levels (0-4, 0-5); the browser clamped them to the maximum, so Apply
  wrote the strongest setting.
- set_store_region writes the config entry's options, which only admins may
  change.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import Unauthorized

from custom_components.xb import panel

JS = (
    Path(__file__).resolve().parent.parent
    / "custom_components" / "xb" / "panel" / "frontend" / "xbloom-panel.js"
).read_text()


def test_image_urls_are_escaped():
    assert "url('${image}')" not in JS
    assert 'src="${pod.image}"' not in JS
    assert JS.count("url('${esc(image)}')") == 2
    assert 'src="${esc(pod.image)}"' in JS


def test_cloud_result_count_is_coerced():
    assert "{ n: c.total }" not in JS
    assert "{ n: num(c.total) }" in JS


def test_advanced_sliders_get_levels_not_raw_values():
    assert '"sensor.pour_radius", 0, 4' not in JS
    assert '"sensor.vibration_amplitude", 0, 5' not in JS
    assert '(Number(this._val("sensor.vibration_amplitude")) - 1000) / 100' in JS


def test_store_region_needs_an_admin():
    connection = SimpleNamespace(user=SimpleNamespace(is_admin=False))
    msg = {"id": 1, "type": "xbloom/set_store_region", "entry_id": "e", "region": "kr"}
    with pytest.raises(Unauthorized):
        panel.ws_set_store_region(None, connection, msg)
