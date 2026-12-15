"""End-to-end: every entity is provided again after a config entry reload.

Runs the real integration (coordinator + all platforms) against a mocked
client. Guards against a platform deduplicating against the entity registry,
which outlives a reload/restart and leaves registered entities "no longer
provided" (1.14.1 replica numbers).
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant import config_entries, loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.kubernetes.config_flow import KubernetesConfigFlow
from custom_components.kubernetes.const import DOMAIN

_COMPONENT_DIR = Path(__file__).parents[1] / "custom_components" / "kubernetes"


def _client() -> MagicMock:
    client = MagicMock()
    client.auth_failed = False
    client.enrich_workloads_with_metrics = AsyncMock()
    client.get_pod_metrics = AsyncMock(return_value={})
    client.get_deployments = AsyncMock(
        return_value=[{"name": "web", "namespace": "default", "replicas": 2}]
    )
    client.get_statefulsets = AsyncMock(
        return_value=[{"name": "pg", "namespace": "db", "replicas": 1}]
    )
    for method in (
        "get_cronjobs",
        "get_daemonsets",
        "get_jobs",
        "get_ingresses",
        "get_services",
        "get_hpas",
        "get_httproutes",
        "get_pods",
    ):
        setattr(client, method, AsyncMock(return_value=[]))
    # A problem certificate, so the Certificate Problems sensor has a list
    client.get_certificates = AsyncMock(
        return_value=[{"name": "web-tls", "namespace": "default", "ready": False}]
    )
    # A lost PVC, so the PVC Problems sensor has a list
    client.get_pvcs = AsyncMock(
        return_value=[{"name": "data", "namespace": "default", "phase": "Lost"}]
    )
    client.get_storage_classes = AsyncMock(return_value=[])
    client.get_nodes = AsyncMock(return_value=[{"name": "node-1", "status": "Ready"}])
    client.get_node_metrics = AsyncMock(
        return_value={"node-1": {"cpu": 100, "memory": 512}}
    )
    client.get_server_version = AsyncMock(return_value="v1.36.0")
    client.is_cluster_healthy = AsyncMock(return_value=True)
    return client


def _register_integration(hass: HomeAssistant, monkeypatch) -> None:
    """Hand HA's loader the integration and its config flow directly.

    HA's own custom_components scan trips over the editable install's path
    hook in CI (see load_translations in conftest.py), so seed its cache.
    The flow handler registers on first import only, which an earlier test
    has already done (see register_config_flow in test_config_flow.py).
    """
    monkeypatch.setitem(config_entries.HANDLERS, DOMAIN, KubernetesConfigFlow)
    manifest = json.loads((_COMPONENT_DIR / "manifest.json").read_text())
    integration = loader.Integration(
        hass,
        f"custom_components.{DOMAIN}",
        _COMPONENT_DIR,
        manifest,
        {p.name for p in _COMPONENT_DIR.iterdir()},
    )
    hass.data[loader.DATA_CUSTOM_COMPONENTS] = {DOMAIN: integration}


async def test_all_entities_provided_after_reload(
    hass: HomeAssistant, make_config_entry, monkeypatch
):
    """A reload must provide every registered entity of the entry again."""
    _register_integration(hass, monkeypatch)
    # Satisfy the manifest dependencies without loading the real frontend.
    hass.config.components.update({"http", "frontend"})
    entry = make_config_entry(options={"enable_watch": False})

    with (
        patch("custom_components.kubernetes.KubernetesClient", return_value=_client()),
        patch("custom_components.kubernetes._async_sync_panel", new=AsyncMock()),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        before = {
            e.entity_id
            for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        }
        # Non-vacuous: every workload/node platform produced something
        for domain in ("sensor", "switch", "number", "binary_sensor"):
            assert any(eid.startswith(f"{domain}.") for eid in before), domain

        # The mocked node has metrics, so its four usage sensors exist
        assert {
            e.unique_id
            for e in er.async_entries_for_config_entry(registry, entry.entry_id)
            if e.unique_id.startswith(f"{entry.entry_id}_node_node-1_")
            and e.unique_id.rsplit("node-1_", 1)[1]
            in ("cpu", "memory", "cpu_percent", "memory_percent")
        } == {
            f"{entry.entry_id}_node_node-1_{m}"
            for m in ("cpu", "memory", "cpu_percent", "memory_percent")
        }

        assert registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_certificate_problems"
        )
        assert registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_pvc_problems"
        )

        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    after = {
        e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert after == before
    not_provided = [
        eid
        for eid in after
        if (state := hass.states.get(eid)) is None or state.attributes.get("restored")
    ]
    assert not_provided == []

    # Stop the coordinator and the polled health sensor (lingering timers)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
