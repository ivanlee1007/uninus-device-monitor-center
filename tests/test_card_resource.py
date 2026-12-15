"""Card resource auto-registration + removal (Lovelace storage mode).

Marketplace/HACS installs do not register the Lovelace resource, and the old
one-shot registration raced Lovelace's own setup (our entry can be set up
first on a cold start, so the resource never converged and nothing errored).
These tests cover the ported shipped pattern (nutrient-tank / water-control):
bounded-retry convergence, own-host ownership, storage-mode gating, versioned
dedupe, uninstall removal, and the warm-reinstall entry repair.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.components.lovelace.const import (
    LOVELACE_DATA,
    MODE_STORAGE,
    MODE_YAML,
)
from homeassistant.core import CoreState
from native_base import NativeCase

from custom_components.uninus_device_monitor_center import (
    _RESOURCE_REMOVED,
    CARD_RESOURCE_PATH,
    _async_converge_card_resource,
    _async_schedule_resource_registration,
    _ours,
    _storage_resources,
    async_remove_entry,
    async_setup,
    async_setup_entry,
)
from custom_components.uninus_device_monitor_center.const import CARD_VERSION, DOMAIN

DESIRED = f"{CARD_RESOURCE_PATH}?v={CARD_VERSION}"
FOREIGN = f"https://cdn.example.com{CARD_RESOURCE_PATH}"
INTERNAL = "http://192.168.1.223:8123"


class FakeCollection:
    """Stand-in for Lovelace's ResourceStorageCollection (storage mode)."""

    def __init__(
        self,
        items=None,
        *,
        items_error=False,
        create_error=False,
        update_error=False,
        delete_error=False,
        info_error=False,
    ):
        self._items = []
        self._counter = 0
        for row in items or []:
            self._counter += 1
            item = dict(row)
            item.setdefault("id", f"r{self._counter}")
            item.setdefault("type", "module")
            self._items.append(item)
        self.created: list[dict] = []
        self.updated: list[dict] = []
        self.deleted: list[str] = []
        self._items_error = items_error
        self._create_error = create_error
        self._update_error = update_error
        self._delete_error = delete_error
        self._info_error = info_error

    async def async_get_info(self):
        if self._info_error:
            raise RuntimeError("boom")
        return {"resources": len(self._items)}

    def async_items(self):
        if self._items_error:
            raise RuntimeError("boom")
        return [dict(it) for it in self._items]

    async def async_create_item(self, data):
        if self._create_error:
            raise RuntimeError("boom")
        self._counter += 1
        item = {
            "id": f"r{self._counter}",
            "type": data.get("res_type", "module"),
            "url": data.get("url", ""),
        }
        self._items.append(item)
        self.created.append(dict(item))
        return dict(item)

    async def async_update_item(self, item_id, updates):
        if self._update_error:
            raise RuntimeError("boom")
        for it in self._items:
            if it["id"] == item_id:
                if "res_type" in updates:
                    it["type"] = updates["res_type"]
                if "url" in updates:
                    it["url"] = updates["url"]
                self.updated.append(dict(it))
                return dict(it)
        raise KeyError(item_id)

    async def async_delete_item(self, item_id):
        if self._delete_error:
            raise RuntimeError("boom")
        self._items = [it for it in self._items if it["id"] != item_id]
        self.deleted.append(item_id)


def urls(collection) -> list[str]:
    return sorted(it["url"] for it in collection._items)


class CardResourceTests(NativeCase):
    def install_lovelace(self, collection, *, mode=MODE_STORAGE, resource_mode=True):
        attrs = {"resources": collection}
        attrs["resource_mode" if resource_mode else "mode"] = mode
        self.hass.data[LOVELACE_DATA] = SimpleNamespace(**attrs)

    # -- _ours ownership ----------------------------------------------------

    async def test_ours_relative_and_versioned(self):
        self.assertTrue(_ours(self.hass, CARD_RESOURCE_PATH))
        self.assertTrue(_ours(self.hass, DESIRED))

    async def test_ours_rejects_other_path(self):
        self.assertFalse(_ours(self.hass, "/other/card.js"))
        self.assertFalse(_ours(self.hass, "/uninus_device_monitor_center/other.js"))

    async def test_ours_absolute_on_own_addresses(self):
        self.hass.config.internal_url = INTERNAL
        self.hass.config.external_url = "https://farm.example.duckdns.org:8123"
        self.hass.config.server_host = "192.168.1.5:8123"
        self.assertTrue(_ours(self.hass, f"{INTERNAL}{CARD_RESOURCE_PATH}"))
        self.assertTrue(
            _ours(self.hass, f"https://farm.example.duckdns.org:8123{CARD_RESOURCE_PATH}")
        )
        self.assertTrue(
            _ours(self.hass, f"http://192.168.1.5:8123{CARD_RESOURCE_PATH}")
        )

    async def test_ours_foreign_host_is_not_ours(self):
        self.hass.config.internal_url = INTERNAL
        self.assertFalse(_ours(self.hass, FOREIGN))
        # with no own address configured at all, an absolute URL is foreign too
        self.hass.config.internal_url = None
        self.hass.config.external_url = None
        self.hass.config.server_host = None
        self.assertFalse(_ours(self.hass, FOREIGN))

    # -- _storage_resources mode gate --------------------------------------

    async def test_storage_resources_storage_mode(self):
        col = FakeCollection()
        self.install_lovelace(col, mode=MODE_STORAGE)
        self.assertIs(_storage_resources(self.hass), col)

    async def test_storage_resources_mode_attribute_fallback(self):
        col = FakeCollection()
        self.install_lovelace(col, mode=MODE_STORAGE, resource_mode=False)
        self.assertIs(_storage_resources(self.hass), col)

    async def test_storage_resources_yaml_mode_is_none(self):
        self.install_lovelace(FakeCollection(), mode=MODE_YAML)
        self.assertIsNone(_storage_resources(self.hass))

    async def test_storage_resources_absent_is_none(self):
        self.assertIsNone(_storage_resources(self.hass))

    # -- convergence --------------------------------------------------------

    async def test_converge_creates_missing(self):
        col = FakeCollection()
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))
        self.assertEqual([DESIRED], [c["url"] for c in col.created])

    async def test_converge_upgrades_unversioned_in_place(self):
        col = FakeCollection(items=[{"url": CARD_RESOURCE_PATH}])
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))
        self.assertEqual([], col.created)  # adopted, not duplicated
        self.assertEqual(1, len(col.updated))

    async def test_converge_upgrades_stale_version(self):
        col = FakeCollection(items=[{"url": f"{CARD_RESOURCE_PATH}?v=0.0.1"}])
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))
        self.assertEqual(1, len(col.updated))

    async def test_converge_dedupes_duplicates_to_one(self):
        col = FakeCollection(
            items=[{"url": CARD_RESOURCE_PATH}, {"url": f"{CARD_RESOURCE_PATH}?v=0.0.1"}]
        )
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))
        self.assertEqual(1, len(col.deleted))

    async def test_converge_exact_desired_is_noop(self):
        col = FakeCollection(items=[{"url": DESIRED}])
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))
        self.assertEqual([], col.created)
        self.assertEqual([], col.updated)
        self.assertEqual([], col.deleted)

    async def test_converge_leaves_foreign_host_alone(self):
        col = FakeCollection(items=[{"url": FOREIGN}])
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED, FOREIGN], urls(col))
        self.assertEqual([], col.deleted)

    async def test_converge_adopts_internal_absolute_duplicates(self):
        self.hass.config.internal_url = INTERNAL
        col = FakeCollection(
            items=[{"url": f"{INTERNAL}{CARD_RESOURCE_PATH}"},
                   {"url": f"{INTERNAL}{CARD_RESOURCE_PATH}"}]
        )
        self.install_lovelace(col)
        await _async_converge_card_resource(self.hass)
        self.assertEqual([DESIRED], urls(col))

    async def test_converge_yaml_mode_touches_nothing(self):
        col = FakeCollection(items=[{"url": CARD_RESOURCE_PATH}])
        self.install_lovelace(col, mode=MODE_YAML)
        await _async_converge_card_resource(self.hass)  # must not raise
        self.assertEqual([], col.created)
        self.assertEqual([], col.updated)
        self.assertEqual([], col.deleted)

    async def test_converge_tolerates_collection_failures(self):
        self.install_lovelace(FakeCollection(items_error=True))
        await _async_converge_card_resource(self.hass)  # must not raise
        self.install_lovelace(FakeCollection(create_error=True))
        await _async_converge_card_resource(self.hass)  # must not raise
        self.install_lovelace(FakeCollection(info_error=True))
        await _async_converge_card_resource(self.hass)  # must not raise

    # -- bounded startup task (the race fix) --------------------------------

    async def test_task_converges_when_lovelace_present(self):
        col = FakeCollection()
        self.install_lovelace(col)
        _async_schedule_resource_registration(self.hass)
        await self.hass.async_block_till_done()
        self.assertEqual([DESIRED], urls(col))

    async def test_task_breaks_fast_when_running_without_lovelace(self):
        self.hass.state = CoreState.running
        _async_schedule_resource_registration(self.hass)
        await self.hass.async_block_till_done()  # must not raise / hang

    async def test_task_skips_converge_after_removal_flag(self):
        col = FakeCollection()
        self.install_lovelace(col)
        self.hass.data[_RESOURCE_REMOVED] = True
        _async_schedule_resource_registration(self.hass)
        await self.hass.async_block_till_done()
        self.assertEqual([], col.created)

    # -- uninstall removal --------------------------------------------------

    async def test_remove_entry_deletes_ours_keeps_foreign(self):
        col = FakeCollection(items=[{"url": DESIRED}, {"url": FOREIGN}])
        self.install_lovelace(col)
        entry = self.make_entry()
        await async_remove_entry(self.hass, entry)
        self.assertEqual([FOREIGN], urls(col))
        self.assertTrue(self.hass.data.get(_RESOURCE_REMOVED))

    async def test_remove_entry_keeps_resource_while_others_remain(self):
        col = FakeCollection(items=[{"url": DESIRED}])
        self.install_lovelace(col)
        first = self.make_entry("Center A")
        self.make_entry("Center B")
        await async_remove_entry(self.hass, first)
        self.assertEqual([DESIRED], urls(col))  # untouched
        self.assertFalse(self.hass.data.get(_RESOURCE_REMOVED))

    async def test_remove_entry_noop_without_lovelace_or_in_yaml(self):
        entry = self.make_entry()
        await async_remove_entry(self.hass, entry)  # no lovelace: must not raise
        col = FakeCollection(items=[{"url": DESIRED}])
        self.install_lovelace(col, mode=MODE_YAML)
        await async_remove_entry(self.hass, entry)  # yaml: must not raise
        self.assertEqual([DESIRED], urls(col))

    # -- warm-reinstall entry repair + component setup ----------------------

    async def test_entry_setup_repairs_resource(self):
        col = FakeCollection()
        self.install_lovelace(col)
        self.hass.http = SimpleNamespace()  # repair guard requires http present
        entry = self.make_entry()
        with patch.object(
            self.hass.config_entries, "async_forward_entry_setups", AsyncMock()
        ), patch.object(
            self.hass.config_entries, "async_unload_platforms", AsyncMock(return_value=True)
        ):
            self.assertTrue(await async_setup_entry(self.hass, entry))
        self.assertEqual([DESIRED], urls(col))

    async def test_async_setup_serves_card_and_schedules_registration(self):
        self.hass.state = CoreState.running  # task breaks fast (no lovelace)
        static_mock = AsyncMock()
        self.hass.http = SimpleNamespace(async_register_static_paths=static_mock)
        self.assertTrue(await async_setup(self.hass, {}))
        static_mock.assert_awaited_once()
        configs = static_mock.await_args.args[0]
        self.assertEqual(f"/{DOMAIN}", configs[0].url_path)
        self.assertTrue(configs[0].path.replace("\\", "/").endswith("/www"))
        await self.hass.async_block_till_done()


if __name__ == "__main__":
    unittest.main()