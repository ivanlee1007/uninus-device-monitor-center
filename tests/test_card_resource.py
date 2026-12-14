"""Card resource registration + static path serving (docs/03 §4).

Marketplace/HACS installs do not register Lovelace resources; the
integration must do it idempotently and never let registration failures
break entry setup.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from native_base import NativeCase

from custom_components.uninus_device_monitor_center import (
    CARD_RESOURCE_PATH,
    _ensure_lovelace_card_resource,
    async_setup,
)
from custom_components.uninus_device_monitor_center.const import DOMAIN


class FakeCollection:
    def __init__(self, items=None, items_error=False, create_error=False):
        self._items = list(items or [])
        self.created: list[dict] = []
        self._items_error = items_error
        self._create_error = create_error

    def async_items(self):
        if self._items_error:
            raise RuntimeError("boom")
        return self._items

    async def async_create_item(self, item):
        if self._create_error:
            raise RuntimeError("boom")
        self.created.append(item)
        self._items.append(item)


class CardResourceTests(NativeCase):
    async def _install(self, collection):
        from homeassistant.components.lovelace.const import LOVELACE_DATA

        self.hass.data[LOVELACE_DATA] = SimpleNamespace(resources=collection)

    async def test_registers_missing_resource(self):
        collection = FakeCollection()
        await self._install(collection)
        await _ensure_lovelace_card_resource(self.hass)
        self.assertEqual(
            [{"url": CARD_RESOURCE_PATH, "res_type": "module"}], collection.created
        )

    async def test_idempotent_ignoring_version_query(self):
        collection = FakeCollection(items=[{"url": CARD_RESOURCE_PATH + "?v=0.1.0"}])
        await self._install(collection)
        await _ensure_lovelace_card_resource(self.hass)
        self.assertEqual([], collection.created)

    async def test_tolerates_collection_failures(self):
        await self._install(FakeCollection(items_error=True))
        await _ensure_lovelace_card_resource(self.hass)  # must not raise
        await self._install(FakeCollection(create_error=True))
        await _ensure_lovelace_card_resource(self.hass)  # must not raise

    async def test_missing_lovelace_is_noop(self):
        await _ensure_lovelace_card_resource(self.hass)  # must not raise

    async def test_async_setup_serves_card_and_registers_feed(self):
        static_mock = AsyncMock()
        self.hass.http = SimpleNamespace(async_register_static_paths=static_mock)
        self.assertTrue(await async_setup(self.hass, {}))
        static_mock.assert_awaited_once()
        configs = static_mock.await_args.args[0]
        self.assertEqual(f"/{DOMAIN}", configs[0].url_path)
        self.assertTrue(configs[0].path.replace("\\", "/").endswith("/www"))


if __name__ == "__main__":
    unittest.main()