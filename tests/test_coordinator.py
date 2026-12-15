"""Tests for the Kubernetes coordinator."""

import asyncio
from datetime import timedelta
import itertools
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import attr
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.kubernetes.const import (
    CONF_DISABLED_RESOURCES,
    CONF_ENABLE_EVENTS,
    CONF_ENABLE_WATCH,
    CONF_EVENT_TYPES,
    DEFAULT_FALLBACK_POLL_INTERVAL,
    DEFAULT_SWITCH_UPDATE_INTERVAL,
    DEFAULT_WATCH_RECONNECT_DELAY,
    DOMAIN,
    EVENT_TYPES_ALL,
    EVENT_TYPES_WARNING,
    WATCH_EARLY_CLOSE_SECONDS,
    WATCH_MAX_FAILURE_STREAK,
    WATCH_MAX_RECONNECT_DELAY,
)
from custom_components.kubernetes.coordinator import (
    KubernetesDataCoordinator,
    _watch_url_namespace,
    discovery_keys,
    get_hpa_for,
    hpa_attributes,
)
from custom_components.kubernetes.device import get_or_create_cluster_device
from custom_components.kubernetes.kubernetes_client import (
    KubernetesApiError,
    ResourceVersionExpired,
)


@pytest.fixture
def mock_config_entry(make_config_entry) -> MockConfigEntry:
    """Create a mock config entry and add it to hass."""
    return make_config_entry(
        entry_id="test-entry-id",
        data={
            "cluster_name": "test-cluster",
            "host": "test-cluster.example.com",
            "port": 6443,
            "api_token": "test-token",
            "namespace": "default",
        },
    )


@pytest.fixture
def mock_client():
    """Mock Kubernetes client."""
    client = MagicMock()
    client.get_deployments = AsyncMock(return_value=[])
    client.get_statefulsets = AsyncMock(return_value=[])
    client.get_daemonsets = AsyncMock(return_value=[])
    client.get_cronjobs = AsyncMock(return_value=[])
    client.get_jobs = AsyncMock(return_value=[])
    client.get_ingresses = AsyncMock(return_value=[])
    client.get_services = AsyncMock(return_value=[])
    client.get_hpas = AsyncMock(return_value=[])
    client.get_httproutes = AsyncMock(return_value=[])
    client.get_certificates = AsyncMock(return_value=[])
    client.get_pvcs = AsyncMock(return_value=[])
    client.get_storage_classes = AsyncMock(return_value=[])
    client.get_pvcs_count = AsyncMock(return_value=0)
    client.get_daemonsets_count = AsyncMock(return_value=0)
    client.get_jobs_count = AsyncMock(return_value=0)
    client.get_ingresses_count = AsyncMock(return_value=0)
    client.get_services_count = AsyncMock(return_value=0)
    client.get_pods_count = AsyncMock(return_value=0)
    client.get_pods = AsyncMock(return_value=[])
    client.get_nodes = AsyncMock(return_value=[])
    client.get_node_metrics = AsyncMock(return_value={})
    client.get_server_version = AsyncMock(return_value="v1.36.2")
    client.enrich_workloads_with_metrics = AsyncMock()
    client.get_pod_metrics = AsyncMock(return_value={})
    return client


@pytest.fixture
def coordinator(hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client):
    """Create a coordinator instance with real hass."""
    with patch("homeassistant.helpers.frame.report_usage"):
        return KubernetesDataCoordinator(hass, mock_config_entry, mock_client)


@pytest.fixture
def coord(hass: HomeAssistant, make_config_entry, mock_client):
    """Watch-enabled coordinator on the requesting class's ``mock_client``."""
    entry = make_config_entry(
        entry_id="test-entry-id",
        data={"cluster_name": "Test Cluster", "host": "test-cluster.example.com"},
        options={CONF_ENABLE_WATCH: True},
    )
    with patch("homeassistant.helpers.frame.report_usage"):
        return KubernetesDataCoordinator(hass, entry, mock_client)


@pytest.fixture
def parsing_watch_client():
    """Watch client with parse mocks (TestPopulateFromList, TestApplyWatchEventExtended)."""
    client = MagicMock()
    client.enrich_workloads_with_metrics = AsyncMock()
    client.get_pod_metrics = AsyncMock(return_value={})
    client.host = "test-cluster.example.com"
    client.port = 6443
    client.monitor_all_namespaces = True
    client.namespaces = ["default"]
    client._parse_pod_item = MagicMock()
    client._parse_node_item = MagicMock()
    client._parse_deployment_item = MagicMock()
    client.list_resource_with_version = AsyncMock(return_value=([], "123"))

    async def _empty_stream(url, rv):
        return
        yield

    client.watch_stream = _empty_stream
    return client


@pytest.fixture
def bare_watch_client():
    """Watch client without parse mocks (TestRelistPruning, TestEventWatchLoop)."""
    client = MagicMock()
    client.enrich_workloads_with_metrics = AsyncMock()
    client.get_pod_metrics = AsyncMock(return_value={})
    client.host = "test-cluster.example.com"
    client.port = 6443
    client.monitor_all_namespaces = True
    client.namespaces = ["default"]
    client.list_resource_with_version = AsyncMock(return_value=([], "100"))

    async def _empty_stream(url, rv):
        return
        yield

    client.watch_stream = _empty_stream
    return client


def _create_entity(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    unique_id: str,
    entity_id: str,
) -> None:
    """Create a real entity in the entity registry for cleanup tests."""
    domain = entity_id.split(".")[0]
    registry = er.async_get(hass)
    registry.async_get_or_create(
        domain,
        DOMAIN,
        unique_id,
        config_entry=config_entry,
        suggested_object_id=entity_id.split(".")[1],
    )


def _age_tombstones(hass: HomeAssistant, hours: float = 2) -> None:
    """Backdate every tombstone past EPHEMERAL_TOMBSTONE_GRACE."""
    registry = er.async_get(hass)
    old = dt_util.utcnow() - timedelta(hours=hours)
    for key, deleted in registry.deleted_entities.items():
        registry.deleted_entities[key] = attr.evolve(deleted, modified_at=old)


def _tombstone_ids(hass: HomeAssistant) -> set[str]:
    return {d.unique_id for d in er.async_get(hass).deleted_entities.values()}


class TestKubernetesDataCoordinator:
    """Test Kubernetes data coordinator."""

    async def test_async_update_data_success(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Test successful data update."""
        mock_deployments = [
            {
                "name": "nginx-deployment",
                "namespace": "default",
                "replicas": 3,
                "available_replicas": 3,
                "ready_replicas": 3,
                "updated_replicas": 3,
            }
        ]
        mock_client.get_deployments.return_value = mock_deployments

        mock_statefulsets = [
            {
                "name": "redis-statefulset",
                "namespace": "default",
                "replicas": 1,
                "ready_replicas": 1,
                "current_replicas": 1,
                "updated_replicas": 1,
            }
        ]
        mock_client.get_statefulsets.return_value = mock_statefulsets

        mock_cronjobs = [
            {
                "name": "backup-job",
                "namespace": "default",
                "schedule": "0 2 * * *",
                "suspend": False,
                "active_jobs_count": 0,
                "last_schedule_time": None,
            }
        ]
        mock_client.get_cronjobs.return_value = mock_cronjobs

        mock_ingresses = [
            {
                "name": "web",
                "namespace": "default",
                "status": "Active",
            }
        ]
        mock_client.get_ingresses.return_value = mock_ingresses

        mock_services = [
            {
                "name": "web",
                "namespace": "default",
                "type": "LoadBalancer",
                "external_ips": ["192.168.1.50"],
            }
        ]
        mock_client.get_services.return_value = mock_services
        mock_client.get_hpas.return_value = [
            {"name": "web-hpa", "namespace": "default", "target_name": "web"}
        ]

        mock_nodes = [
            {
                "name": "worker-node-1",
                "status": "Ready",
                "internal_ip": "10.0.0.1",
                "external_ip": "203.0.113.1",
                "memory_capacity_gb": 16.0,
                "memory_allocatable_gb": 14.5,
                "cpu_cores": 4.0,
                "os_image": "Ubuntu 22.04",
                "kernel_version": "5.15.0-56-generic",
                "container_runtime": "containerd://1.6.6",
                "kubelet_version": "v1.25.4",
                "schedulable": True,
                "creation_timestamp": "2023-01-01T00:00:00Z",
            }
        ]
        mock_client.get_nodes.return_value = mock_nodes

        mock_client.get_daemonsets_count.return_value = 1

        # Mock device registry to avoid side effects from device creation
        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert "deployments" in result
        assert "statefulsets" in result
        assert "cronjobs" in result
        assert "jobs" in result
        assert "ingresses" in result
        assert "services" in result
        assert "nodes" in result
        assert "pods_count" in result
        assert "nodes_count" in result
        assert "last_update" in result

        assert "default_nginx-deployment" in result["deployments"]
        assert (
            result["deployments"]["default_nginx-deployment"]["name"]
            == "nginx-deployment"
        )
        assert (
            result["deployments"]["default_nginx-deployment"]["namespace"] == "default"
        )
        assert result["deployments"]["default_nginx-deployment"]["replicas"] == 3

        assert "default_redis-statefulset" in result["statefulsets"]
        assert (
            result["statefulsets"]["default_redis-statefulset"]["name"]
            == "redis-statefulset"
        )
        assert (
            result["statefulsets"]["default_redis-statefulset"]["namespace"]
            == "default"
        )
        assert result["statefulsets"]["default_redis-statefulset"]["replicas"] == 1

        assert "default_backup-job" in result["cronjobs"]
        assert result["cronjobs"]["default_backup-job"]["name"] == "backup-job"
        assert result["cronjobs"]["default_backup-job"]["namespace"] == "default"
        assert result["cronjobs"]["default_backup-job"]["schedule"] == "0 2 * * *"

        assert "default_web" in result["ingresses"]
        assert result["ingresses"]["default_web"]["name"] == "web"
        assert result["ingresses"]["default_web"]["namespace"] == "default"
        assert result["ingresses"]["default_web"]["status"] == "Active"

        assert "services" in result
        assert "default_web" in result["services"]
        assert result["services"]["default_web"]["type"] == "LoadBalancer"
        assert result["services"]["default_web"]["external_ips"] == ["192.168.1.50"]

        assert result["hpas"]["default_web-hpa"]["target_name"] == "web"

        assert "worker-node-1" in result["nodes"]
        assert result["nodes"]["worker-node-1"]["name"] == "worker-node-1"
        assert result["nodes"]["worker-node-1"]["status"] == "Ready"
        assert result["nodes"]["worker-node-1"]["internal_ip"] == "10.0.0.1"
        assert result["nodes"]["worker-node-1"]["memory_capacity_gb"] == 16.0

        assert result["pods_count"] == 0
        # Derived from the node list, never from a second request.
        assert result["nodes_count"] == 1

    async def test_async_update_data_merges_node_metrics(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Test that node metrics are merged into node data."""
        mock_client.get_nodes.return_value = [
            {"name": "node1", "status": "Ready", "internal_ip": "10.0.0.1"},
            {"name": "node2", "status": "Ready", "internal_ip": "10.0.0.2"},
            # No metrics entry for this node — it must be left unenriched
            {"name": "node3", "status": "Ready", "internal_ip": "10.0.0.3"},
        ]
        mock_client.get_node_metrics.return_value = {
            "node1": {"cpu": 410.0, "memory": 2015.0},
            "node2": {"cpu": 483.0, "memory": 2325.0},
        }

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert result["nodes"]["node1"]["cpu_usage_millicores"] == 410.0
        assert result["nodes"]["node1"]["memory_usage_mib"] == 2015.0
        assert result["nodes"]["node2"]["cpu_usage_millicores"] == 483.0
        assert result["nodes"]["node2"]["memory_usage_mib"] == 2325.0
        assert "cpu_usage_millicores" not in result["nodes"]["node3"]
        assert "memory_usage_mib" not in result["nodes"]["node3"]

    async def test_async_update_data_node_metrics_unavailable(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Test that missing node metrics don't break the update."""
        mock_client.get_nodes.return_value = [
            {"name": "node1", "status": "Ready", "internal_ip": "10.0.0.1"},
        ]
        mock_client.get_node_metrics.return_value = {}

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert "cpu_usage_millicores" not in result["nodes"]["node1"]
        assert "memory_usage_mib" not in result["nodes"]["node1"]

    async def test_async_update_data_server_version(
        self, hass: HomeAssistant, coordinator, mock_config_entry, mock_client
    ):
        """The server version lands in data and on the cluster device."""
        device = await get_or_create_cluster_device(hass, mock_config_entry)
        mock_client.get_server_version.return_value = "v1.36.2-eks-1552ad0"

        result = await coordinator._async_update_data()

        assert result["server_version"] == "v1.36.2-eks-1552ad0"
        assert (
            dr.async_get(hass).async_get(device.id).sw_version == "v1.36.2-eks-1552ad0"
        )

    async def test_async_update_data_server_version_keeps_last_known(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """A failed /version fetch keeps the previous value in data."""
        coordinator.data = await coordinator._async_update_data()
        mock_client.get_server_version.return_value = None

        result = await coordinator._async_update_data()

        assert result["server_version"] == "v1.36.2"

    async def test_async_update_data_with_cleanup(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Test data update with entity cleanup."""
        mock_client.get_deployments.return_value = []
        mock_client.get_statefulsets.return_value = []
        mock_client.get_cronjobs.return_value = []
        mock_client.get_daemonsets_count.return_value = 0

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert result["deployments"] == {}
        assert result["statefulsets"] == {}
        assert result["cronjobs"] == {}
        assert result["jobs"] == {}
        assert result["ingresses"] == {}
        assert result["pods_count"] == 0
        assert result["nodes_count"] == 0

    async def test_async_update_data_client_exception(self, coordinator, mock_client):
        """Test data update when client raises an exception."""
        mock_client.get_deployments.side_effect = Exception("API Error")

        with pytest.raises(
            UpdateFailed, match="Failed to update Kubernetes data: API Error"
        ):
            await coordinator._async_update_data()

    async def test_bare_timeout_names_its_type(self, coordinator, mock_client):
        """A bare TimeoutError (empty str) still leaves a readable message."""
        mock_client.get_deployments.side_effect = TimeoutError()

        with pytest.raises(UpdateFailed, match="TimeoutError"):
            await coordinator._async_update_data()

    async def test_outage_logs_once_and_recovery_logs_once(
        self, coordinator, mock_client, caplog
    ):
        """An unreachable cluster is reported once per outage, then once on recovery.

        Home Assistant's DataUpdateCoordinator logs the UpdateFailed on the
        first failed refresh only; the integration adds no line of its own.
        """
        mock_client.auth_failed = False
        mock_client.get_deployments.side_effect = aiohttp.ClientConnectionError("down")
        caplog.set_level(logging.INFO)

        await coordinator.async_refresh()
        first = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(first) == 1
        assert "Error fetching" in first[0].getMessage()

        caplog.clear()
        await coordinator.async_refresh()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

        mock_client.get_deployments.side_effect = None
        mock_client.get_deployments.return_value = []
        caplog.clear()
        await coordinator.async_refresh()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len([r for r in caplog.records if "recovered" in r.getMessage()]) == 1

    async def test_async_update_data_auth_failure_raises_config_entry_auth_failed(
        self, coordinator, mock_client
    ):
        """Test a confirmed 401 surfaces as ConfigEntryAuthFailed, not UpdateFailed."""
        mock_client.auth_failed = True

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()

    async def test_async_update_data_auth_failure_skips_orphan_cleanup(
        self, coordinator, mock_client
    ):
        """Test the auth failure aborts before empty results prune entities."""
        mock_client.auth_failed = True

        with patch.object(
            coordinator, "_cleanup_orphaned_entities", new_callable=AsyncMock
        ) as mock_cleanup:
            with pytest.raises(ConfigEntryAuthFailed):
                await coordinator._async_update_data()

        mock_cleanup.assert_not_called()

    async def test_async_update_data_recovered_auth_does_not_raise(
        self, coordinator, mock_client
    ):
        """Test a transient 401 the client recovered from is not an auth failure.

        The client clears ``auth_failed`` when its retry (after an in-cluster
        token-cache invalidation) succeeds, so the poll completes normally.
        """
        mock_client.auth_failed = False

        result = await coordinator._async_update_data()

        assert result["pods_count"] == 0
        assert result["nodes_count"] == 0

    async def test_async_update_data_partial_failure(self, coordinator, mock_client):
        """Test data update when some API calls fail."""
        mock_client.get_statefulsets.side_effect = Exception("StatefulSet API Error")

        with pytest.raises(
            UpdateFailed,
            match="Failed to update Kubernetes data: StatefulSet API Error",
        ):
            await coordinator._async_update_data()

    async def test_async_update_data_transport_error_skips_orphan_cleanup(
        self, coordinator, mock_client
    ):
        """A network outage fails the poll without pruning any entities.

        The client raises instead of returning empty results, so the fetch
        aborts as UpdateFailed before the orphan cleanup ever runs.
        """
        mock_client.auth_failed = False
        mock_client.get_pods.side_effect = aiohttp.ClientConnectionError(
            "Connection refused"
        )

        with (
            patch.object(
                coordinator, "_cleanup_orphaned_entities", new_callable=AsyncMock
            ) as mock_cleanup,
            patch(
                "custom_components.kubernetes.coordinator.cleanup_orphaned_namespace_devices",
                new_callable=AsyncMock,
            ) as mock_device_cleanup,
            pytest.raises(UpdateFailed, match="Connection refused"),
        ):
            await coordinator._async_update_data()

        mock_cleanup.assert_not_called()
        mock_device_cleanup.assert_not_called()

    async def test_async_update_data_raising_fetch_with_auth_failed_reauths(
        self, coordinator, mock_client
    ):
        """A fetch that raises after a confirmed 401 becomes ConfigEntryAuthFailed."""
        mock_client.auth_failed = True
        mock_client.get_pods.side_effect = Exception("Cannot connect to Kubernetes API")

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()

    async def test_async_update_data_early_401_probes_and_reauths(
        self, coordinator, mock_client
    ):
        """A 401 before the pods call still reaches reauth (issue #408).

        get_deployments fails first, so the probe inside get_pods never runs;
        the handler probes itself and the probe confirms the 401.
        """
        mock_client.auth_failed = False
        mock_client.get_deployments.side_effect = KubernetesApiError(
            "deployments request failed with status 401", 401
        )

        async def probe() -> bool:
            mock_client.auth_failed = True
            return False

        mock_client.is_cluster_healthy = AsyncMock(side_effect=probe)

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()

        mock_client.is_cluster_healthy.assert_awaited_once()

    async def test_async_update_data_unconfirmed_401_stays_update_failed(
        self, coordinator, mock_client
    ):
        """A 401 the probe does not confirm remains UpdateFailed."""
        mock_client.auth_failed = False
        mock_client.get_deployments.side_effect = KubernetesApiError(
            "deployments request failed with status 401", 401
        )
        mock_client.is_cluster_healthy = AsyncMock(return_value=True)

        with pytest.raises(UpdateFailed, match="status 401"):
            await coordinator._async_update_data()

        mock_client.is_cluster_healthy.assert_awaited_once()

    @pytest.mark.parametrize(
        "error",
        [
            KubernetesApiError("deployments request failed with status 500", 500),
            KubernetesApiError("Cannot connect to Kubernetes API: status 503"),
        ],
        ids=["status-500", "statusless"],
    )
    async def test_non_401_api_error_does_not_probe_again(
        self, coordinator, mock_client, error
    ):
        """Only a 401 can mean a rejected token, so nothing else re-probes."""
        mock_client.auth_failed = False
        mock_client.get_deployments.side_effect = error
        mock_client.is_cluster_healthy = AsyncMock(return_value=True)

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()

        mock_client.is_cluster_healthy.assert_not_awaited()

    async def test_async_update_data_transport_error_does_not_probe(
        self, coordinator, mock_client
    ):
        """Transport errors cannot be a 401, so no extra probe is spent."""
        mock_client.auth_failed = False
        mock_client.get_deployments.side_effect = aiohttp.ClientConnectionError(
            "Connection refused"
        )
        mock_client.is_cluster_healthy = AsyncMock(return_value=False)

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()

        mock_client.is_cluster_healthy.assert_not_awaited()

    async def test_get_cronjob_data(self, coordinator):
        """Test getting CronJob data."""
        coordinator.data = {
            "cronjobs": {
                "default_backup-job": {
                    "name": "backup-job",
                    "namespace": "default",
                    "schedule": "0 2 * * *",
                    "suspend": False,
                }
            }
        }

        result = coordinator.get_cronjob_data("default", "backup-job")
        assert result is not None
        assert result["name"] == "backup-job"
        assert result["schedule"] == "0 2 * * *"

        result = coordinator.get_cronjob_data("default", "non-existent")
        assert result is None

    async def test_get_node_data(self, coordinator):
        """Test getting node data by name."""
        node_data = {
            "worker-node-1": {
                "name": "worker-node-1",
                "status": "Ready",
                "internal_ip": "10.0.0.1",
                "memory_capacity_gb": 16.0,
            }
        }
        coordinator.data = {"nodes": node_data}

        result = coordinator.get_node_data("worker-node-1")
        assert result is not None
        assert result["name"] == "worker-node-1"
        assert result["status"] == "Ready"

        result = coordinator.get_node_data("non-existent")
        assert result is None

        coordinator.data = None
        result = coordinator.get_node_data("worker-node-1")
        assert result is None

    async def test_get_node_data_miss_does_not_warn(self, coordinator, caplog):
        """A node that is gone is a normal state, not a warning."""
        coordinator.data = {"nodes": {"worker-node-1": {"name": "worker-node-1"}}}

        with caplog.at_level(logging.DEBUG):
            assert coordinator.get_node_data("gone") is None

        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

    async def test_get_all_nodes_data(self, coordinator):
        """Test getting all nodes data."""
        nodes_data = {
            "worker-node-1": {"name": "worker-node-1", "status": "Ready"},
            "worker-node-2": {"name": "worker-node-2", "status": "NotReady"},
        }
        coordinator.data = {"nodes": nodes_data}

        result = coordinator.get_all_nodes_data()
        assert len(result) == 2
        assert "worker-node-1" in result
        assert "worker-node-2" in result

        coordinator.data = None
        result = coordinator.get_all_nodes_data()
        assert result == {}

    async def test_cleanup_orphaned_entities_exception(self, coordinator, caplog):
        """Test cleanup when an exception occurs."""
        with patch(
            "custom_components.kubernetes.coordinator.async_get_entity_registry",
            side_effect=Exception("Registry error"),
        ):
            await coordinator._cleanup_orphaned_entities({})
        assert "Failed to cleanup orphaned entities: Registry error" in caplog.text

    async def test_cleanup_orphaned_entities_removes_deployment(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned deployment entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_orphaned-deployment_deployment",
            "switch.orphaned_deployment",
        )

        current_data = {"deployments": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.orphaned_deployment") is None

    async def test_cleanup_orphaned_entities_removes_statefulset(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned StatefulSet entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_orphaned-statefulset_statefulset",
            "switch.orphaned_statefulset",
        )

        current_data = {"statefulsets": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.orphaned_statefulset") is None

    async def test_cleanup_orphaned_entities_removes_cronjob(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned CronJob entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_orphaned-cronjob_cronjob",
            "switch.orphaned_cronjob",
        )

        current_data = {"cronjobs": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.orphaned_cronjob") is None

    async def test_cleanup_keeps_node_schedulable_switch(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Regression: cleanup must not remove schedulable switches of live nodes."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_worker-1_schedulable",
            "switch.worker_1_schedulable",
        )

        current_data = {"nodes": {"worker-1": {"name": "worker-1"}}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.worker_1_schedulable") is not None

    async def test_cleanup_keeps_cluster_event_entity_when_events_enabled(
        self, hass: HomeAssistant, make_config_entry, mock_client
    ):
        """Regression: cleanup must not remove the cluster event entity."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={
                "cluster_name": "test-cluster",
                "host": "test-cluster.example.com",
                "port": 6443,
                "api_token": "test-token",
            },
            options={CONF_ENABLE_EVENTS: True},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            coordinator = KubernetesDataCoordinator(hass, entry, mock_client)
        _create_entity(
            hass,
            entry,
            "test-entry-id_cluster_events",
            "event.test_cluster_events",
        )

        await coordinator._cleanup_orphaned_entities({})

        registry = er.async_get(hass)
        assert registry.async_get("event.test_cluster_events") is not None

    async def test_cleanup_removes_cluster_event_entity_when_events_disabled(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes a leftover event entity once events are off."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_cluster_events",
            "event.test_cluster_events",
        )

        await coordinator._cleanup_orphaned_entities({})

        registry = er.async_get(hass)
        assert registry.async_get("event.test_cluster_events") is None

    async def test_cleanup_removes_schedulable_switch_of_deleted_node(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes the schedulable switch when its node is gone."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_gone-node_schedulable",
            "switch.gone_node_schedulable",
        )

        current_data = {"nodes": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.gone_node_schedulable") is None

    async def test_cleanup_orphaned_entities_keeps_existing_entities(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup keeps existing entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_nginx-deployment_deployment",
            "switch.nginx_deployment",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_backup-job_cronjob",
            "switch.backup_job",
        )

        current_data = {
            "deployments": {
                "default_nginx-deployment": {
                    "name": "nginx-deployment",
                    "namespace": "default",
                }
            },
            "cronjobs": {
                "default_backup-job": {"name": "backup-job", "namespace": "default"}
            },
        }

        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.nginx_deployment") is not None
        assert registry.async_get("switch.backup_job") is not None

    async def test_cleanup_orphaned_entities_invalid_unique_id(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup handles invalid unique IDs."""
        _create_entity(
            hass,
            mock_config_entry,
            "invalid-format",
            "switch.invalid",
        )

        current_data = {"deployments": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.invalid") is not None

    async def test_cleanup_orphaned_entities_no_unique_id(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup handles entities without unique IDs."""
        # Create entity then clear its unique_id via the registry internals
        # to simulate a None unique_id scenario. Since real registries require
        # unique_id, we patch the registry for this specific edge case.
        mock_entity = MagicMock()
        mock_entity.unique_id = None
        mock_entity.entity_id = "switch.no_unique_id"

        mock_registry = MagicMock()
        mock_registry.entities.get_entries_for_config_entry_id.return_value = [
            mock_entity
        ]

        with patch(
            "custom_components.kubernetes.coordinator.async_get_entity_registry",
            return_value=mock_registry,
        ):
            current_data = {"deployments": {}}
            await coordinator._cleanup_orphaned_entities(current_data)
            mock_registry.async_remove.assert_not_called()

    async def test_cleanup_orphaned_entities_wrong_config_entry(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup handles entities from different config entries."""
        # Create an entity whose unique_id has a different entry prefix.
        # The cleanup function checks if unique_id starts with the entry_id.
        _create_entity(
            hass,
            mock_config_entry,
            "other-entry-id_nginx-deployment_deployment",
            "switch.nginx_deployment",
        )

        current_data = {"deployments": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("switch.nginx_deployment") is not None

    async def test_cleanup_purges_pod_and_job_tombstones(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Removed pod/Job entities leave no deleted-entity record behind."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_pod_default_web-7d9f-abcde",
            "sensor.web_7d9f_abcde",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_job_default_backup-29920350",
            "sensor.backup_29920350",
        )

        _create_entity(
            hass, mock_config_entry, "test-entry-id_node_spot-a1b2", "sensor.spot_a1b2"
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_spot-a1b2_memory_pressure",
            "binary_sensor.spot_a1b2_memory_pressure",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_spot-a1b2_schedulable",
            "switch.spot_a1b2_schedulable",
        )
        for metric in ("cpu", "memory", "cpu_percent", "memory_percent"):
            _create_entity(
                hass,
                mock_config_entry,
                f"test-entry-id_node_spot-a1b2_{metric}",
                f"sensor.spot_a1b2_{metric}",
            )
        ephemeral = {
            *(
                f"test-entry-id_node_spot-a1b2_{m}"
                for m in ("cpu", "memory", "cpu_percent", "memory_percent")
            ),
            "test-entry-id_pod_default_web-7d9f-abcde",
            "test-entry-id_job_default_backup-29920350",
            "test-entry-id_node_spot-a1b2",
            "test-entry-id_node_spot-a1b2_memory_pressure",
            "test-entry-id_node_spot-a1b2_schedulable",
        }
        data = {"pods": {}, "jobs": {}, "nodes": {}}

        await coordinator._cleanup_orphaned_entities(data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.web_7d9f_abcde") is None
        # Within the grace period the tombstones stay, so a StatefulSet pod or
        # node returning under the same name keeps its customizations.
        assert ephemeral <= _tombstone_ids(hass)

        _age_tombstones(hass)
        await coordinator._cleanup_orphaned_entities(data)

        assert not ephemeral & _tombstone_ids(hass)

    async def test_cleanup_without_purge_keeps_tombstones(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Watch-triggered cleanup (purge_tombstones=False) leaves tombstones alone."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_pod_default_web-7d9f-abcde",
            "sensor.web_7d9f_abcde",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_job_default_backup-29920350",
            "sensor.backup_29920350",
        )
        data = {"pods": {}, "jobs": {}}

        await coordinator._cleanup_orphaned_entities(data, purge_tombstones=False)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.web_7d9f_abcde") is None
        _age_tombstones(hass)
        await coordinator._cleanup_orphaned_entities(data, purge_tombstones=False)

        # Aged past the grace period, yet not purged because the purge is skipped.
        assert "test-entry-id_pod_default_web-7d9f-abcde" in _tombstone_ids(hass)

    async def test_cleanup_keeps_expected_node_usage_tombstone(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """A tombstone of a still-expected node usage sensor is not purged."""
        unique_id = "test-entry-id_node_n1_cpu_percent"
        _create_entity(hass, mock_config_entry, unique_id, "sensor.n1_cpu_percent")
        er.async_get(hass).async_remove("sensor.n1_cpu_percent")

        _age_tombstones(hass)
        await coordinator._cleanup_orphaned_entities({"nodes": {"n1": {"name": "n1"}}})

        assert unique_id in _tombstone_ids(hass)

    async def test_cleanup_purges_pod_tombstone_backlog(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Tombstones from before the fix are purged on the next cleanup."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_pod_default_old-pod",
            "sensor.old_pod",
        )
        registry = er.async_get(hass)
        registry.async_remove("sensor.old_pod")  # tombstone, as before the fix
        assert any(
            d.unique_id == "test-entry-id_pod_default_old-pod"
            for d in registry.deleted_entities.values()
        )

        _age_tombstones(hass)
        await coordinator._cleanup_orphaned_entities({"pods": {}})

        assert "test-entry-id_pod_default_old-pod" not in _tombstone_ids(hass)

    async def test_cleanup_keeps_workload_tombstones(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Stable-name workloads keep their tombstone (customizations survive)."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_web_deployment",
            "switch.web_deployment",
        )

        # Workloads in namespaces named like the ephemeral prefixes.
        kept = {
            "test-entry-id_default_web_deployment": "switch.web_deployment",
            "test-entry-id_pod_web_deployment": "switch.pod_web_deployment",
            "test-entry-id_job_web_deployment_status": "sensor.job_web_status",
            "test-entry-id_node_web_statefulset_cpu": "sensor.node_web_cpu",
            "test-entry-id_cronjob_default_nightly": "sensor.nightly",
            "test-entry-id_daemonset_default_agent": "sensor.agent",
        }
        for unique_id, entity_id in kept.items():
            if unique_id != "test-entry-id_default_web_deployment":
                _create_entity(hass, mock_config_entry, unique_id, entity_id)

        await coordinator._cleanup_orphaned_entities({"deployments": {}})
        _age_tombstones(hass)
        await coordinator._cleanup_orphaned_entities({"deployments": {}})

        registry = er.async_get(hass)
        assert registry.async_get("switch.web_deployment") is None
        assert set(kept) <= _tombstone_ids(hass)

    async def test_cleanup_keeps_other_entry_pod_tombstones(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Pod tombstones owned by another config entry are left alone."""
        other = MockConfigEntry(domain=DOMAIN, entry_id="other-entry-id")
        other.add_to_hass(hass)
        _create_entity(
            hass, other, "other-entry-id_pod_default_x", "sensor.other_pod_x"
        )
        registry = er.async_get(hass)
        registry.async_remove("sensor.other_pod_x")
        _age_tombstones(hass)

        await coordinator._cleanup_orphaned_entities({"pods": {}})

        assert any(
            d.unique_id == "other-entry-id_pod_default_x"
            for d in registry.deleted_entities.values()
        )

    async def test_cleanup_orphaned_entities_removes_node(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned node entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_old-node",
            "sensor.old_node",
        )

        current_data = {"nodes": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.old_node") is None

    async def test_cleanup_orphaned_entities_keeps_existing_node(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup keeps existing node entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_node_current-node",
            "sensor.current_node",
        )

        current_data = {"nodes": {"current-node": {"name": "current-node"}}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.current_node") is not None

    async def test_get_job_data(self, coordinator):
        """Test getting Job data by namespace and name."""
        coordinator.data = {
            "jobs": {
                "default_backup-job": {
                    "name": "backup-job",
                    "namespace": "default",
                    "succeeded": 1,
                    "completions": 1,
                }
            }
        }
        result = coordinator.get_job_data("default", "backup-job")
        assert result is not None
        assert result["name"] == "backup-job"

        result = coordinator.get_job_data("default", "non-existent")
        assert result is None

        coordinator.data = None
        result = coordinator.get_job_data("default", "backup-job")
        assert result is None

    async def test_get_pod_data(self, coordinator):
        """Test getting pod data by namespace and name."""
        coordinator.data = {
            "pods": {
                "default_nginx-abc": {
                    "name": "nginx-abc",
                    "namespace": "default",
                    "status": "Running",
                }
            }
        }
        result = coordinator.get_pod_data("default", "nginx-abc")
        assert result is not None
        assert result["name"] == "nginx-abc"

        result = coordinator.get_pod_data("default", "non-existent")
        assert result is None

        coordinator.data = None
        result = coordinator.get_pod_data("default", "nginx-abc")
        assert result is None

    async def test_get_all_pods_data(self, coordinator):
        """Test getting all pods data."""
        coordinator.data = {
            "pods": {
                "default_nginx": {"name": "nginx", "namespace": "default"},
                "prod_api": {"name": "api", "namespace": "prod"},
            }
        }
        result = coordinator.get_all_pods_data()
        assert len(result) == 2

        coordinator.data = None
        result = coordinator.get_all_pods_data()
        assert result == {}

    async def test_cleanup_orphaned_entities_removes_daemonset(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned DaemonSet entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_fluentd_daemonset",
            "sensor.fluentd",
        )

        current_data = {"daemonsets": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.fluentd") is None

    async def test_cleanup_orphaned_entities_removes_daemonset_sensor_format(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned DaemonSet sensor (sensor format: daemonset_{ns}_{name})."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_daemonset_default_fluentd",
            "sensor.fluentd_daemonset",
        )

        current_data = {"daemonsets": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.fluentd_daemonset") is None

    async def test_cleanup_orphaned_entities_keeps_existing_daemonset_sensor_format(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup keeps existing DaemonSet sensor (sensor format: daemonset_{ns}_{name})."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_daemonset_default_fluentd",
            "sensor.fluentd_daemonset",
        )

        current_data = {
            "daemonsets": {
                "default_fluentd": {"name": "fluentd", "namespace": "default"}
            }
        }
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.fluentd_daemonset") is not None

    async def test_cleanup_orphaned_entities_removes_daemonset_sensor_underscore_name(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned DaemonSet sensor with underscored name."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_daemonset_default_my_custom_ds",
            "sensor.my_custom_ds_daemonset",
        )

        current_data = {"daemonsets": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.my_custom_ds_daemonset") is None

    async def test_cleanup_orphaned_entities_keeps_daemonset_sensor_underscore_name(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup keeps existing DaemonSet sensor with underscored name."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_daemonset_default_my_custom_ds",
            "sensor.my_custom_ds_daemonset",
        )

        current_data = {
            "daemonsets": {
                "default_my_custom_ds": {
                    "name": "my_custom_ds",
                    "namespace": "default",
                }
            }
        }
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.my_custom_ds_daemonset") is not None

    async def test_cleanup_orphaned_entities_removes_job(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned Job sensor entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_job_default_old-job",
            "sensor.old_job",
        )

        current_data = {"jobs": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.old_job") is None

    async def test_cleanup_orphaned_entities_keeps_existing_job(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup keeps existing Job sensor entities."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_job_default_backup-job",
            "sensor.backup_job",
        )

        current_data = {
            "jobs": {
                "default_backup-job": {"name": "backup-job", "namespace": "default"}
            }
        }
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.backup_job") is not None

    async def test_cleanup_orphaned_entities_skips_count_sensors(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup does not remove count sensors."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_jobs_count",
            "sensor.jobs_count",
        )

        current_data = {"jobs": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.jobs_count") is not None

    async def test_cleanup_orphaned_entities_cpu_memory_status_sensors(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes cpu/memory/status sensors for deleted deployments."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_nginx_deployment_cpu",
            "sensor.nginx_cpu",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_nginx_deployment_memory",
            "sensor.nginx_memory",
        )
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_nginx_deployment_status",
            "sensor.nginx_status",
        )

        current_data = {"deployments": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.nginx_cpu") is None
        assert registry.async_get("sensor.nginx_memory") is None
        assert registry.async_get("sensor.nginx_status") is None

    async def test_cleanup_orphaned_entities_cpu_sensor_statefulset(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes cpu sensor for deleted StatefulSet."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_default_redis_statefulset_cpu",
            "sensor.redis_cpu",
        )

        current_data = {"statefulsets": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.redis_cpu") is None

    async def test_cleanup_orphaned_entities_cronjob_sensor_format(
        self, hass: HomeAssistant, coordinator, mock_config_entry
    ):
        """Test cleanup removes orphaned CronJob sensor (sensor format: cronjob_{ns}_{name})."""
        _create_entity(
            hass,
            mock_config_entry,
            "test-entry-id_cronjob_default_old-backup",
            "sensor.old_backup",
        )

        current_data = {"cronjobs": {}}
        await coordinator._cleanup_orphaned_entities(current_data)

        registry = er.async_get(hass)
        assert registry.async_get("sensor.old_backup") is None


class TestWatchSupport:
    """Tests for the Kubernetes watch API support."""

    @pytest.fixture
    def mock_client(self):
        """Mock Kubernetes client for watch tests."""
        client = MagicMock()
        client.enrich_workloads_with_metrics = AsyncMock()
        client.get_pod_metrics = AsyncMock(return_value={})
        client.host = "test-cluster.example.com"
        client.port = 6443
        client.monitor_all_namespaces = True
        client.namespaces = ["default"]
        client._parse_pod_item = MagicMock(
            return_value={"name": "pod", "namespace": "default"}
        )
        client._parse_node_item = MagicMock(return_value={"name": "node"})
        client._parse_deployment_item = MagicMock(
            return_value={"name": "deploy", "namespace": "default"}
        )
        client._parse_statefulset_item = MagicMock(
            return_value={"name": "sts", "namespace": "default"}
        )
        client._parse_daemonset_item = MagicMock(
            return_value={"name": "ds", "namespace": "default"}
        )
        client._format_cronjob_from_dict = MagicMock(
            return_value={"name": "cj", "namespace": "default"}
        )
        client._format_job_from_dict = MagicMock(
            return_value={"name": "job", "namespace": "default"}
        )
        client.list_resource_with_version = AsyncMock(return_value=([], "123"))

        async def _default_empty_stream(url, rv):
            return
            yield  # make it an async generator

        client.watch_stream = _default_empty_stream
        return client

    @pytest.fixture
    def coordinator_watch_disabled(
        self, hass: HomeAssistant, make_config_entry, mock_client
    ):
        """Coordinator with watch disabled."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={
                "cluster_name": "Test Cluster",
                "host": "test-cluster.example.com",
                "port": 6443,
                "api_token": "test-token",
                "switch_update_interval": DEFAULT_SWITCH_UPDATE_INTERVAL,
            },
            options={CONF_ENABLE_WATCH: False},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            return KubernetesDataCoordinator(hass, entry, mock_client)

    @pytest.fixture
    def coordinator_watch_enabled(
        self, hass: HomeAssistant, make_config_entry, mock_client
    ):
        """Coordinator with watch enabled."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={
                "cluster_name": "Test Cluster",
                "host": "test-cluster.example.com",
                "port": 6443,
                "api_token": "test-token",
            },
            options={CONF_ENABLE_WATCH: True},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            return KubernetesDataCoordinator(hass, entry, mock_client)

    # ------------------------------------------------------------------
    # Poll interval tests
    # ------------------------------------------------------------------

    async def test_coordinator_uses_normal_poll_interval_when_watch_disabled(
        self, coordinator_watch_disabled
    ):
        """Coordinator should use the standard poll interval when watch is disabled."""
        assert (
            coordinator_watch_disabled.update_interval.total_seconds()
            == DEFAULT_SWITCH_UPDATE_INTERVAL
        )

    async def test_coordinator_uses_fallback_poll_interval_when_watch_enabled(
        self, coordinator_watch_enabled
    ):
        """Coordinator should use the long fallback poll interval when watch is enabled."""
        assert (
            coordinator_watch_enabled.update_interval.total_seconds()
            == DEFAULT_FALLBACK_POLL_INTERVAL
        )

    async def test_coordinator_defaults_to_watch_enabled(
        self, hass: HomeAssistant, mock_client
    ):
        """With no options set, watch is on by default (fallback poll interval)."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id="test-entry-default",
            data={
                "cluster_name": "Test Cluster",
                "host": "test-cluster.example.com",
                "port": 6443,
                "api_token": "test-token",
            },
            options={},
        )
        entry.add_to_hass(hass)
        with patch("homeassistant.helpers.frame.report_usage"):
            coordinator = KubernetesDataCoordinator(hass, entry, mock_client)
        assert (
            coordinator.update_interval.total_seconds()
            == DEFAULT_FALLBACK_POLL_INTERVAL
        )

    async def test_poll_interval_restored_while_watch_failing(
        self, coordinator_watch_enabled
    ):
        """Sustained watch failure falls back to the fast poll interval and recovers."""
        coordinator = coordinator_watch_enabled
        coordinator._sync_watch_repair_issue("pods:url", failing=True)
        assert (
            coordinator.update_interval.total_seconds()
            == DEFAULT_SWITCH_UPDATE_INTERVAL
        )
        coordinator._sync_watch_repair_issue("pods:url", failing=False)
        assert (
            coordinator.update_interval.total_seconds()
            == DEFAULT_FALLBACK_POLL_INTERVAL
        )

    async def test_poll_interval_untouched_when_watch_disabled(
        self, coordinator_watch_disabled
    ):
        """With watch disabled, repair-issue sync never changes the poll interval."""
        coordinator = coordinator_watch_disabled
        coordinator._sync_watch_repair_issue("events:url", failing=True)
        assert (
            coordinator.update_interval.total_seconds()
            == DEFAULT_SWITCH_UPDATE_INTERVAL
        )

    # ------------------------------------------------------------------
    # Task start / stop
    # ------------------------------------------------------------------

    async def test_async_start_watch_tasks_creates_tasks(
        self, hass: HomeAssistant, coordinator_watch_enabled
    ):
        """async_start_watch_tasks should create one background task per resource URL."""
        created_coros = []

        def _mock_create(coro, name):
            created_coros.append(coro)
            return MagicMock()

        # Mock async_create_background_task to prevent real background loops
        with patch.object(
            hass, "async_create_background_task", side_effect=_mock_create
        ):
            await coordinator_watch_enabled.async_start_watch_tasks()

        assert len(coordinator_watch_enabled._watch_tasks) > 0

        # Close captured coroutines to avoid ResourceWarning
        for coro in created_coros:
            coro.close()

    async def test_async_stop_watch_tasks_cancels_all(self, coordinator_watch_enabled):
        """async_stop_watch_tasks should cancel all tasks and clear the list."""
        mock_task = MagicMock()
        mock_task.cancel = MagicMock()
        coordinator_watch_enabled._watch_tasks = [mock_task]

        with patch("asyncio.gather", new=AsyncMock()):
            await coordinator_watch_enabled.async_stop_watch_tasks()

        mock_task.cancel.assert_called_once()
        assert coordinator_watch_enabled._watch_tasks == []

    async def test_async_stop_watch_tasks_noop_when_empty(
        self, coordinator_watch_enabled
    ):
        """async_stop_watch_tasks should do nothing if no tasks are running."""
        assert coordinator_watch_enabled._watch_tasks == []
        await coordinator_watch_enabled.async_stop_watch_tasks()
        assert coordinator_watch_enabled._watch_tasks == []

    # ------------------------------------------------------------------
    # _apply_watch_event tests
    # ------------------------------------------------------------------

    async def test_apply_watch_event_noop_when_no_data(
        self, coordinator_watch_enabled, mock_client
    ):
        """_apply_watch_event should be safe when coordinator.data is None."""
        coordinator_watch_enabled.data = None
        coordinator_watch_enabled.async_update_listeners = MagicMock()
        coordinator_watch_enabled._apply_watch_event(
            "pods",
            "ADDED",
            {"metadata": {"name": "x", "namespace": "default"}},
            mock_client._parse_pod_item,
        )
        coordinator_watch_enabled.async_update_listeners.assert_not_called()
        assert coordinator_watch_enabled.data is None

    async def test_apply_watch_event_added(
        self, coordinator_watch_enabled, mock_client
    ):
        """ADDED event should insert the parsed object into coordinator.data."""
        coordinator_watch_enabled.data = {
            "pods": {},
            "pods_count": 0,
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        obj = {
            "metadata": {
                "name": "nginx",
                "namespace": "default",
                "resourceVersion": "1",
            }
        }
        mock_client._parse_pod_item.return_value = {
            "name": "nginx",
            "namespace": "default",
        }

        coordinator_watch_enabled._apply_watch_event(
            "pods", "ADDED", obj, mock_client._parse_pod_item
        )

        assert "default_nginx" in coordinator_watch_enabled.data["pods"]
        assert coordinator_watch_enabled.data["pods_count"] == 1
        coordinator_watch_enabled.async_update_listeners.assert_called_once()

    async def test_apply_watch_event_modified(
        self, coordinator_watch_enabled, mock_client
    ):
        """MODIFIED event should update an existing entry in coordinator.data."""
        coordinator_watch_enabled.data = {
            "pods": {
                "default_nginx": {
                    "name": "nginx",
                    "namespace": "default",
                    "phase": "Pending",
                }
            },
            "pods_count": 1,
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        obj = {
            "metadata": {
                "name": "nginx",
                "namespace": "default",
                "resourceVersion": "2",
            }
        }
        mock_client._parse_pod_item.return_value = {
            "name": "nginx",
            "namespace": "default",
            "phase": "Running",
        }

        coordinator_watch_enabled._apply_watch_event(
            "pods", "MODIFIED", obj, mock_client._parse_pod_item
        )

        assert (
            coordinator_watch_enabled.data["pods"]["default_nginx"]["phase"]
            == "Running"
        )

    async def test_apply_watch_event_deleted(
        self, coordinator_watch_enabled, mock_client
    ):
        """DELETED event should remove the object from coordinator.data."""
        coordinator_watch_enabled.data = {
            "pods": {"default_nginx": {"name": "nginx", "namespace": "default"}},
            "pods_count": 1,
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        obj = {
            "metadata": {
                "name": "nginx",
                "namespace": "default",
                "resourceVersion": "3",
            }
        }

        coordinator_watch_enabled._apply_watch_event(
            "pods", "DELETED", obj, mock_client._parse_pod_item
        )

        assert "default_nginx" not in coordinator_watch_enabled.data["pods"]
        assert coordinator_watch_enabled.data["pods_count"] == 0
        coordinator_watch_enabled.async_update_listeners.assert_called_once()

    async def test_apply_watch_event_deleted_schedules_cleanup_without_purge(
        self, hass: HomeAssistant, coordinator_watch_enabled, mock_client
    ):
        """A DELETED event schedules orphan cleanup that skips tombstone purging."""
        coordinator_watch_enabled.data = {
            "pods": {"default_nginx": {"name": "nginx", "namespace": "default"}},
            "pods_count": 1,
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()
        cleanup = AsyncMock()
        coordinator_watch_enabled._cleanup_orphaned_entities = cleanup

        obj = {
            "metadata": {
                "name": "nginx",
                "namespace": "default",
                "resourceVersion": "3",
            }
        }
        coordinator_watch_enabled._apply_watch_event(
            "pods", "DELETED", obj, mock_client._parse_pod_item
        )
        await hass.async_block_till_done()

        cleanup.assert_called_once_with(
            coordinator_watch_enabled.data, purge_tombstones=False
        )

    async def test_apply_watch_event_nodes_count_synced(
        self, coordinator_watch_enabled, mock_client
    ):
        """nodes_count should be updated when node events arrive."""
        coordinator_watch_enabled.data = {"nodes": {}, "nodes_count": 0}
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        mock_client._parse_node_item.return_value = {"name": "node1"}
        obj = {"metadata": {"name": "node1", "resourceVersion": "1"}}

        coordinator_watch_enabled._apply_watch_event(
            "nodes", "ADDED", obj, mock_client._parse_node_item
        )

        assert coordinator_watch_enabled.data["nodes_count"] == 1

    # ------------------------------------------------------------------
    # _run_watch_loop tests
    # ------------------------------------------------------------------

    async def test_run_watch_loop_handles_cancel(
        self, coordinator_watch_enabled, mock_client
    ):
        """CancelledError should exit the loop cleanly."""

        mock_client.list_resource_with_version = AsyncMock(
            side_effect=asyncio.CancelledError
        )
        mock_client.watch_stream = MagicMock()

        await coordinator_watch_enabled._run_watch_loop(
            "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
        )

        mock_client.list_resource_with_version.assert_awaited_once()
        mock_client.watch_stream.assert_not_called()

    async def test_run_watch_loop_handles_resource_version_expired(
        self, coordinator_watch_enabled, mock_client
    ):
        """ResourceVersionExpired during listing should trigger a relist (rv reset to '0')."""
        call_count = 0

        async def _side_effect(url):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ResourceVersionExpired("gone")
            coordinator_watch_enabled._watch_stop_event.set()
            return [], "456"

        mock_client.list_resource_with_version.side_effect = _side_effect

        async def _empty_stream(url, rv):
            return
            yield  # make it an async generator

        mock_client.watch_stream = _empty_stream

        coordinator_watch_enabled.data = {
            "pods": {},
            "pods_count": 0,
            "nodes": {},
            "nodes_count": 0,
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        await coordinator_watch_enabled._run_watch_loop(
            "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
        )

        assert call_count == 2

    async def test_run_watch_loop_stops_on_stop_event(
        self, coordinator_watch_enabled, mock_client
    ):
        """Setting the stop event after the initial list should exit the loop."""
        coordinator_watch_enabled.data = {
            "pods": {},
            "pods_count": 0,
        }
        coordinator_watch_enabled.async_update_listeners = MagicMock()

        async def _stop_after_list(url):
            coordinator_watch_enabled._watch_stop_event.set()
            return [], "789"

        mock_client.list_resource_with_version = AsyncMock(side_effect=_stop_after_list)

        watch_calls = []

        async def _empty_stream(url, rv):
            watch_calls.append(rv)
            return
            yield  # make it a generator

        mock_client.watch_stream = _empty_stream

        await coordinator_watch_enabled._run_watch_loop(
            "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
        )

        # One list and one watch, then the stop event ends the loop
        mock_client.list_resource_with_version.assert_awaited_once()
        assert watch_calls == ["789"]

    async def test_populate_from_list_merges_across_namespaces(
        self, coordinator_watch_enabled, mock_client
    ):
        """_populate_from_list should merge into existing data, not replace it."""
        coordinator_watch_enabled.data = {
            "pods": {
                "ns1_existing": {"name": "existing", "namespace": "ns1"},
            },
            "pods_count": 1,
        }

        mock_client._parse_pod_item.return_value = {
            "name": "new-pod",
            "namespace": "ns2",
        }

        coordinator_watch_enabled._populate_from_list(
            "pods",
            [{"metadata": {"name": "new-pod", "namespace": "ns2"}}],
            mock_client._parse_pod_item,
            "ns2",
        )

        assert "ns1_existing" in coordinator_watch_enabled.data["pods"]
        assert "ns2_new-pod" in coordinator_watch_enabled.data["pods"]
        assert coordinator_watch_enabled.data["pods_count"] == 2


class TestPopulateFromList:
    """Tests for _populate_from_list method."""

    @pytest.fixture
    def mock_client(self, parsing_watch_client):
        """Watch client with parse mocks."""
        return parsing_watch_client

    async def test_returns_early_when_data_is_none(self, coord, mock_client):
        """_populate_from_list should return early if coordinator.data is None."""
        coord.data = None
        mock_client._parse_pod_item.return_value = {
            "name": "pod1",
            "namespace": "default",
        }

        coord._populate_from_list(
            "pods",
            [{"metadata": {"name": "pod1"}}],
            mock_client._parse_pod_item,
        )

        assert coord.data is None

    async def test_non_node_resources_use_namespace_name_as_key(
        self, coord, mock_client
    ):
        """Non-node resources should use '{namespace}_{name}' as the dict key."""
        coord.data = {"deployments": {}}
        mock_client._parse_deployment_item.return_value = {
            "name": "nginx-deploy",
            "namespace": "default",
        }

        coord._populate_from_list(
            "deployments",
            [{"metadata": {"name": "nginx-deploy", "namespace": "default"}}],
            mock_client._parse_deployment_item,
        )

        assert "default_nginx-deploy" in coord.data["deployments"]
        assert "nginx-deploy" not in coord.data["deployments"]

    async def test_nodes_count_updated(self, coord, mock_client):
        """_populate_from_list should update nodes_count for nodes."""
        coord.data = {"nodes": {}}
        mock_client._parse_node_item.return_value = {"name": "node-1"}

        coord._populate_from_list(
            "nodes",
            [{"metadata": {"name": "node-1"}}],
            mock_client._parse_node_item,
        )

        assert coord.data["nodes_count"] == 1
        assert "node-1" in coord.data["nodes"]

    async def test_parse_exception_skips_item(self, coord, mock_client):
        """Items that fail parsing should be skipped without crashing."""
        coord.data = {"pods": {}, "pods_count": 0}
        mock_client._parse_pod_item.side_effect = [
            ValueError("bad item"),
            {"name": "good-pod", "namespace": "ns1"},
        ]

        coord._populate_from_list(
            "pods",
            [{"metadata": {"name": "bad"}}, {"metadata": {"name": "good"}}],
            mock_client._parse_pod_item,
        )

        assert coord.data["pods_count"] == 1
        assert "ns1_good-pod" in coord.data["pods"]

    async def test_parse_returns_none_skips_item(self, coord, mock_client):
        """Items where parse_fn returns None should be skipped."""
        coord.data = {"deployments": {}}
        mock_client._parse_deployment_item.return_value = None

        coord._populate_from_list(
            "deployments",
            [{"metadata": {"name": "x"}}],
            mock_client._parse_deployment_item,
        )

        assert coord.data["deployments"] == {}

    async def test_setdefault_creates_missing_resource_type(self, coord, mock_client):
        """setdefault should create the resource_type dict if it doesn't exist."""
        coord.data = {}
        mock_client._parse_deployment_item.return_value = {
            "name": "my-deploy",
            "namespace": "default",
        }

        coord._populate_from_list(
            "deployments",
            [{"metadata": {"name": "my-deploy", "namespace": "default"}}],
            mock_client._parse_deployment_item,
        )

        assert "deployments" in coord.data
        assert "default_my-deploy" in coord.data["deployments"]

    async def test_no_count_update_for_non_pod_non_node(self, coord, mock_client):
        """Deployments should not trigger pods_count or nodes_count updates."""
        coord.data = {"deployments": {}}
        mock_client._parse_deployment_item.return_value = {
            "name": "dep1",
            "namespace": "default",
        }

        coord._populate_from_list(
            "deployments",
            [{"metadata": {"name": "dep1"}}],
            mock_client._parse_deployment_item,
        )

        assert "pods_count" not in coord.data
        assert "nodes_count" not in coord.data

    async def test_relist_keeps_poll_time_metrics(self, coord, mock_client):
        """A relist must not drop the metrics merged in by the poll cycle."""
        coord.data = {
            "nodes": {
                "node-1": {
                    "name": "node-1",
                    "status": "NotReady",
                    "cpu_usage_millicores": 250.0,
                    "memory_usage_mib": 512.0,
                }
            }
        }
        mock_client._parse_node_item.side_effect = [
            {"name": "node-1", "status": "Ready"},
            {"name": "node-2", "status": "Ready"},
        ]

        coord._populate_from_list(
            "nodes",
            [{"metadata": {"name": "node-1"}}, {"metadata": {"name": "node-2"}}],
            mock_client._parse_node_item,
        )

        assert coord.data["nodes"]["node-1"] == {
            "name": "node-1",
            "status": "Ready",
            "cpu_usage_millicores": 250.0,
            "memory_usage_mib": 512.0,
        }
        assert coord.data["nodes"]["node-2"] == {"name": "node-2", "status": "Ready"}


class TestApplyWatchEventExtended:
    """Extended tests for _apply_watch_event method."""

    @pytest.fixture
    def mock_client(self, parsing_watch_client):
        """Watch client with parse mocks."""
        return parsing_watch_client

    async def test_unknown_event_type_ignored(self, coord, mock_client):
        """Unknown event types should return early without modifying data."""
        coord.data = {
            "deployments": {"default_dep1": {"name": "dep1", "namespace": "default"}}
        }
        coord.async_update_listeners = MagicMock()

        coord._apply_watch_event(
            "deployments",
            "UNKNOWN_TYPE",
            {"metadata": {"name": "dep1", "namespace": "default"}},
            mock_client._parse_deployment_item,
        )

        # Data unchanged, listeners not called
        assert "default_dep1" in coord.data["deployments"]
        coord.async_update_listeners.assert_not_called()

    async def test_modified_keeps_poll_time_metrics(self, coord, mock_client):
        """A MODIFIED event must not drop the metrics merged in by the poll cycle.

        The Metrics API cannot be watched, so the parsed object never carries
        usage fields; nodes emit MODIFIED every few seconds on lease renewal.
        """
        coord.data = {
            "deployments": {
                "default_dep1": {
                    "name": "dep1",
                    "namespace": "default",
                    "replicas": 1,
                    "cpu_usage": 120.0,
                    "memory_usage": 64.0,
                }
            }
        }
        mock_client._parse_deployment_item.return_value = {
            "name": "dep1",
            "namespace": "default",
            "replicas": 2,
        }

        coord._apply_watch_event(
            "deployments",
            "MODIFIED",
            {"metadata": {"name": "dep1", "namespace": "default"}},
            mock_client._parse_deployment_item,
        )

        assert coord.data["deployments"]["default_dep1"] == {
            "name": "dep1",
            "namespace": "default",
            "replicas": 2,
            "cpu_usage": 120.0,
            "memory_usage": 64.0,
        }

    async def test_daemonset_modified_keeps_poll_time_metrics(self, coord, mock_client):
        """A daemonset MODIFIED event carries over cpu_usage/memory_usage."""
        coord.data = {
            "daemonsets": {
                "default_ds1": {
                    "name": "ds1",
                    "namespace": "default",
                    "number_ready": 1,
                    "cpu_usage": 50.0,
                    "memory_usage": 32.0,
                }
            }
        }
        mock_client._parse_daemonset_item.return_value = {
            "name": "ds1",
            "namespace": "default",
            "number_ready": 2,
        }

        coord._apply_watch_event(
            "daemonsets",
            "MODIFIED",
            {"metadata": {"name": "ds1", "namespace": "default"}},
            mock_client._parse_daemonset_item,
        )

        assert coord.data["daemonsets"]["default_ds1"] == {
            "name": "ds1",
            "namespace": "default",
            "number_ready": 2,
            "cpu_usage": 50.0,
            "memory_usage": 32.0,
        }

    async def test_identical_modified_event_skips_listeners(self, coord, mock_client):
        """A MODIFIED event that parses to the stored object wakes no listener."""
        stored = {
            "name": "dep1",
            "namespace": "default",
            "replicas": 2,
            "cpu_usage": 120.0,
            "memory_usage": 64.0,
        }
        coord.data = {"deployments": {"default_dep1": dict(stored)}, "last_update": 1.0}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_deployment_item.return_value = {
            "name": "dep1",
            "namespace": "default",
            "replicas": 2,
        }

        coord._apply_watch_event(
            "deployments",
            "MODIFIED",
            {"metadata": {"name": "dep1", "namespace": "default"}},
            mock_client._parse_deployment_item,
        )

        coord.async_update_listeners.assert_not_called()
        assert coord.data["last_update"] == 1.0
        assert coord.data["deployments"]["default_dep1"] == stored

    async def test_changed_modified_event_notifies_listeners(self, coord, mock_client):
        """A MODIFIED event with one changed field updates the bucket and notifies once."""
        coord.data = {
            "deployments": {
                "default_dep1": {
                    "name": "dep1",
                    "namespace": "default",
                    "ready_replicas": 1,
                }
            },
            "last_update": 1.0,
        }
        coord.async_update_listeners = MagicMock()
        mock_client._parse_deployment_item.return_value = {
            "name": "dep1",
            "namespace": "default",
            "ready_replicas": 2,
        }

        coord._apply_watch_event(
            "deployments",
            "MODIFIED",
            {"metadata": {"name": "dep1", "namespace": "default"}},
            mock_client._parse_deployment_item,
        )

        coord.async_update_listeners.assert_called_once()
        assert coord.data["deployments"]["default_dep1"]["ready_replicas"] == 2
        assert coord.data["last_update"] != 1.0

    async def test_last_update_timestamp_set(self, coord, mock_client):
        """_apply_watch_event should set last_update in coordinator.data."""
        coord.data = {"nodes": {}, "nodes_count": 0}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_node_item.return_value = {"name": "node-x"}

        coord._apply_watch_event(
            "nodes",
            "ADDED",
            {"metadata": {"name": "node-x", "resourceVersion": "5"}},
            mock_client._parse_node_item,
        )

        assert "last_update" in coord.data
        assert isinstance(coord.data["last_update"], float)

    async def test_non_node_key_uses_namespace_name(self, coord, mock_client):
        """Non-node resources should use '{namespace}_{name}' as key, like pods."""
        coord.data = {"deployments": {}}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_deployment_item.return_value = {
            "name": "my-deploy",
            "namespace": "production",
        }

        coord._apply_watch_event(
            "deployments",
            "ADDED",
            {"metadata": {"name": "my-deploy", "namespace": "production"}},
            mock_client._parse_deployment_item,
        )

        assert "production_my-deploy" in coord.data["deployments"]
        # Should NOT use the bare name as key
        assert "my-deploy" not in coord.data["deployments"]

    async def test_deleted_event_for_nodes_updates_count(self, coord, mock_client):
        """DELETED event for nodes should decrement nodes_count."""
        coord.data = {
            "nodes": {"node-1": {"name": "node-1"}, "node-2": {"name": "node-2"}},
            "nodes_count": 2,
        }
        coord.async_update_listeners = MagicMock()

        coord._apply_watch_event(
            "nodes",
            "DELETED",
            {"metadata": {"name": "node-1"}},
            mock_client._parse_node_item,
        )

        assert coord.data["nodes_count"] == 1
        assert "node-1" not in coord.data["nodes"]

    async def test_deleted_nonexistent_key_is_safe(self, coord, mock_client):
        """Deleting an untracked key must not raise, fan out, or scan the registry."""
        coord.data = {"pods": {}, "pods_count": 0}
        coord.async_update_listeners = MagicMock()

        with patch.object(coord.hass, "async_create_task") as mock_create_task:
            coord._apply_watch_event(
                "pods",
                "DELETED",
                {"metadata": {"name": "ghost", "namespace": "default"}},
                mock_client._parse_pod_item,
            )

        assert coord.data["pods_count"] == 0
        coord.async_update_listeners.assert_not_called()
        mock_create_task.assert_not_called()

    async def test_added_filtered_by_parser_returns_early(self, coord, mock_client):
        """A parser returning None (e.g. excluded Job pod) must not wake listeners."""
        coord.data = {"pods": {}, "pods_count": 0}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_pod_item.return_value = None

        coord._apply_watch_event(
            "pods",
            "ADDED",
            {"metadata": {"name": "backup-29754648-hk8w8", "namespace": "default"}},
            mock_client._parse_pod_item,
        )

        assert coord.data["pods"] == {}
        coord.async_update_listeners.assert_not_called()

    async def test_parse_exception_returns_early(self, coord, mock_client):
        """If parse_fn raises during ADDED, the event should be skipped."""
        coord.data = {"pods": {}, "pods_count": 0}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_pod_item.side_effect = ValueError("parse failed")

        coord._apply_watch_event(
            "pods",
            "ADDED",
            {"metadata": {"name": "bad-pod", "namespace": "default"}},
            mock_client._parse_pod_item,
        )

        assert coord.data["pods"] == {}
        coord.async_update_listeners.assert_not_called()

    async def test_added_creates_resource_type_via_setdefault(self, coord, mock_client):
        """ADDED event for a resource_type not yet in data should create the dict."""
        coord.data = {}
        coord.async_update_listeners = MagicMock()
        mock_client._parse_deployment_item.return_value = {
            "name": "new-dep",
            "namespace": "default",
        }

        coord._apply_watch_event(
            "deployments",
            "ADDED",
            {"metadata": {"name": "new-dep", "namespace": "default"}},
            mock_client._parse_deployment_item,
        )

        assert "deployments" in coord.data
        assert "default_new-dep" in coord.data["deployments"]

    async def test_deleted_triggers_orphan_cleanup(self, hass, coord, mock_client):
        """DELETED event should schedule orphan entity cleanup."""
        coord.data = {
            "pods": {"default_nginx": {"name": "nginx", "namespace": "default"}},
            "pods_count": 1,
        }
        coord.async_update_listeners = MagicMock()

        with patch.object(coord, "_cleanup_orphaned_entities", new=AsyncMock()) as m:
            coord._apply_watch_event(
                "pods",
                "DELETED",
                {"metadata": {"name": "nginx", "namespace": "default"}},
                mock_client._parse_pod_item,
            )
            # Let the scheduled task run
            await hass.async_block_till_done()

            m.assert_called_once()


class TestRelistPruning:
    """A relist is authoritative for its scope and prunes stale objects."""

    @pytest.fixture
    def mock_client(self, bare_watch_client):
        """Watch client without parse mocks."""
        return bare_watch_client

    @pytest.fixture
    def coord(self, hass: HomeAssistant, make_config_entry, mock_client):
        """Create coordinator with an AsyncMock orphan cleanup."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={"cluster_name": "Test Cluster", "host": "test-cluster.example.com"},
            options={CONF_ENABLE_WATCH: True},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            c = KubernetesDataCoordinator(hass, entry, mock_client)
        c._cleanup_orphaned_entities = AsyncMock()
        c.async_update_listeners = MagicMock()
        return c

    @staticmethod
    def _pod(name, namespace="default"):
        return {"name": name, "namespace": namespace}

    @staticmethod
    def _pod_item(name, namespace="default"):
        return {"metadata": {"name": name, "namespace": namespace}}

    @staticmethod
    def _parse_pod(item):
        meta = item["metadata"]
        return {"name": meta["name"], "namespace": meta["namespace"]}

    async def test_cluster_scope_prunes_stale_pod_and_fixes_count(self, hass, coord):
        """A cluster-wide relist drops pods missing from the list."""
        coord.data = {
            "pods": {
                "default_keep": self._pod("keep"),
                "default_ghost": self._pod("ghost"),
                "other_ghost": self._pod("ghost", "other"),
            },
            "pods_count": 3,
        }

        coord._populate_from_list(
            "pods", [self._pod_item("keep")], self._parse_pod, None
        )
        await hass.async_block_till_done()

        assert set(coord.data["pods"]) == {"default_keep"}
        assert coord.data["pods_count"] == 1
        coord._cleanup_orphaned_entities.assert_awaited_once_with(
            coord.data, purge_tombstones=False
        )

    async def test_nodes_relist_prunes_removed_node(self, hass, coord):
        """A relist of nodes drops removed nodes and fixes nodes_count."""
        coord.data = {
            "nodes": {"node-1": {"name": "node-1"}, "node-2": {"name": "node-2"}},
            "nodes_count": 2,
        }

        coord._populate_from_list(
            "nodes",
            [{"metadata": {"name": "node-1"}}],
            lambda item: {"name": item["metadata"]["name"]},
        )
        await hass.async_block_till_done()

        assert set(coord.data["nodes"]) == {"node-1"}
        assert coord.data["nodes_count"] == 1
        coord._cleanup_orphaned_entities.assert_awaited_once()

    async def test_namespace_scope_prunes_only_that_namespace(self, hass, coord):
        """A namespace relist leaves other namespaces alone, incl. prefix matches."""
        coord.data = {
            "pods": {
                "ns_keep": self._pod("keep", "ns"),
                "ns_ghost": self._pod("ghost", "ns"),
                "ns-2_x": self._pod("x", "ns-2"),
                "other_y": self._pod("y", "other"),
            },
            "pods_count": 4,
        }

        coord._populate_from_list(
            "pods", [self._pod_item("keep", "ns")], self._parse_pod, "ns"
        )
        await hass.async_block_till_done()

        assert set(coord.data["pods"]) == {"ns_keep", "ns-2_x", "other_y"}
        assert coord.data["pods_count"] == 3
        coord._cleanup_orphaned_entities.assert_awaited_once()

    async def test_parser_filtered_item_is_absent_with_consistent_count(self, coord):
        """An item the parser drops (returns None) ends up absent from data after a relist."""
        coord.data = {
            "pods": {"default_job": self._pod("job"), "default_a": self._pod("a")},
            "pods_count": 2,
        }

        def parse(item):
            return None if item["metadata"]["name"] == "job" else self._parse_pod(item)

        coord._populate_from_list(
            "pods", [self._pod_item("job"), self._pod_item("a")], parse, None
        )

        assert set(coord.data["pods"]) == {"default_a"}
        assert coord.data["pods_count"] == 1

    async def test_raising_parser_keeps_existing_entry(self, hass, coord):
        """An item whose parser raises is kept; other stale entries are pruned."""
        coord.data = {
            "pods": {
                "default_bad": self._pod("bad"),
                "default_ghost": self._pod("ghost"),
            },
            "pods_count": 2,
        }

        def parse(item):
            if item["metadata"]["name"] == "bad":
                raise ValueError("boom")
            return self._parse_pod(item)

        coord._populate_from_list("pods", [self._pod_item("bad")], parse, None)
        await hass.async_block_till_done()

        assert set(coord.data["pods"]) == {"default_bad"}
        assert coord.data["pods_count"] == 1
        # Cleanup runs once, for the ghost only; the kept entry is in data.
        coord._cleanup_orphaned_entities.assert_awaited_once()
        assert (
            "default_bad" in coord._cleanup_orphaned_entities.await_args.args[0]["pods"]
        )

    async def test_prune_false_only_merges(self, hass, coord):
        """With prune=False stale entries stay and no cleanup is scheduled."""
        coord.data = {
            "pods": {"default_ghost": self._pod("ghost")},
            "pods_count": 1,
        }

        coord._populate_from_list(
            "pods", [self._pod_item("new")], self._parse_pod, None, prune=False
        )
        await hass.async_block_till_done()

        assert set(coord.data["pods"]) == {"default_ghost", "default_new"}
        assert coord.data["pods_count"] == 2
        coord._cleanup_orphaned_entities.assert_not_awaited()

    async def test_no_cleanup_when_nothing_pruned(self, hass, coord):
        """Orphan cleanup is only scheduled when something was pruned."""
        coord.data = {"pods": {"default_a": self._pod("a")}, "pods_count": 1}

        coord._populate_from_list("pods", [self._pod_item("a")], self._parse_pod)
        await hass.async_block_till_done()

        coord._cleanup_orphaned_entities.assert_not_awaited()

    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            ("https://h:6443/api/v1/pods", None),
            ("https://h:6443/api/v1/nodes", None),
            ("https://h:6443/apis/apps/v1/deployments", None),
            ("https://h:6443/api/v1/namespaces/web/pods", "web"),
            ("https://h:6443/apis/apps/v1/namespaces/web/deployments", "web"),
            ("https://h:6443/api/v1/namespaces/namespaces/pods", "namespaces"),
            ("https://h:6443/apis/batch/v1/namespaces/ns-2/jobs", "ns-2"),
        ],
    )
    def test_watch_url_namespace(self, url, expected):
        """The namespace is read from the end of the watch URL path."""
        assert _watch_url_namespace(url) == expected

    async def test_watch_loop_namespace_url_prunes_only_that_namespace(
        self, coord, mock_client
    ):
        """A per-namespace relist prunes its own ghost but keeps other namespaces."""
        coord.data = {
            "pods": {
                "web_ghost": self._pod("ghost", "web"),
                "db_pod": self._pod("pod", "db"),
            },
            "pods_count": 2,
        }
        mock_client.list_resource_with_version.return_value = (
            [self._pod_item("live", "web")],
            "100",
        )

        async def _stop(url, rv):
            coord._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _stop

        await coord._run_watch_loop(
            "pods", "https://h/api/v1/namespaces/web/pods", self._parse_pod
        )

        assert set(coord.data["pods"]) == {"web_live", "db_pod"}
        assert coord.data["pods_count"] == 2

    async def test_watch_loop_skips_prune_when_poll_finished_during_list(
        self, coord, mock_client
    ):
        """A poll finishing between the list request and the merge blocks pruning."""
        coord.data = {"pods": {"default_new": self._pod("new")}, "pods_count": 1}

        async def _list(url):
            coord._poll_generation += 1
            return [self._pod_item("old")], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stop(url, rv):
            coord._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _stop

        await coord._run_watch_loop("pods", "https://h/api/v1/pods", self._parse_pod)

        assert set(coord.data["pods"]) == {"default_new", "default_old"}
        coord._cleanup_orphaned_entities.assert_not_awaited()


async def test_watch_relist_skips_prune_when_real_poll_lands_during_list(
    hass: HomeAssistant, coordinator, mock_client
):
    """A real poll finishing during the relist's list request blocks pruning."""
    mock_client.get_pods.return_value = [{"name": "new", "namespace": "default"}]
    coordinator.data = {"pods": {}, "pods_count": 0}
    coordinator._cleanup_orphaned_entities = AsyncMock()

    async def _list(url):
        coordinator.data = await coordinator._async_update_data()
        return [{"metadata": {"name": "old", "namespace": "default"}}], "100"

    mock_client.list_resource_with_version = AsyncMock(side_effect=_list)

    async def _stop(url, rv):
        coordinator._watch_stop_event.set()
        return
        yield

    mock_client.watch_stream = _stop
    coordinator.async_update_listeners = MagicMock()
    await coordinator._run_watch_loop(
        "pods", "https://h/api/v1/pods", lambda item: dict(item["metadata"])
    )
    assert set(coordinator.data["pods"]) == {"default_new", "default_old"}


async def test_poll_generation_increments_only_on_successful_poll(
    hass: HomeAssistant, coordinator, mock_client
):
    """_poll_generation bumps by one per successful poll, not on UpdateFailed."""
    start = coordinator._poll_generation
    await coordinator._async_update_data()
    assert coordinator._poll_generation == start + 1

    mock_client.get_pods.side_effect = Exception("down")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert coordinator._poll_generation == start + 1


class TestRunWatchLoopExtended:
    """Extended tests for _run_watch_loop method."""

    @pytest.fixture
    def mock_client(self):
        """Mock Kubernetes client."""
        client = MagicMock()
        client.enrich_workloads_with_metrics = AsyncMock()
        client.get_pod_metrics = AsyncMock(return_value={})
        client.host = "test-cluster.example.com"
        client.port = 6443
        client.monitor_all_namespaces = True
        client.namespaces = ["default"]
        client._parse_pod_item = MagicMock(
            return_value={"name": "pod", "namespace": "default"}
        )
        client._parse_node_item = MagicMock(return_value={"name": "node"})
        client._parse_deployment_item = MagicMock(
            return_value={"name": "deploy", "namespace": "default"}
        )
        client.list_resource_with_version = AsyncMock(return_value=([], "100"))

        async def _empty_stream(url, rv):
            return
            yield

        client.watch_stream = _empty_stream
        return client

    @pytest.fixture
    def coord(self, hass: HomeAssistant, make_config_entry, mock_client):
        """Create coordinator for watch loop tests."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={"cluster_name": "Test Cluster", "host": "test-cluster.example.com"},
            options={CONF_ENABLE_WATCH: True},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            c = KubernetesDataCoordinator(hass, entry, mock_client)
        c.data = {
            "pods": {},
            "pods_count": 0,
            "nodes": {},
            "nodes_count": 0,
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
        }
        c.async_update_listeners = MagicMock()
        return c

    async def test_bookmark_events_are_skipped(self, coord, mock_client):
        """BOOKMARK events should be skipped without calling _apply_watch_event."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _bookmark_then_stop(url, rv):
            yield {
                "type": "BOOKMARK",
                "object": {"metadata": {"resourceVersion": "200"}},
            }
            coord._watch_stop_event.set()

        mock_client.watch_stream = _bookmark_then_stop

        with patch.object(coord, "_apply_watch_event") as mock_apply:
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )
            mock_apply.assert_not_called()

    async def test_initial_list_then_watch_stream(self, coord, mock_client):
        """The loop should fetch an initial list, then process watch events."""
        mock_client.list_resource_with_version.return_value = (
            [{"metadata": {"name": "pod1", "namespace": "default"}}],
            "100",
        )

        async def _stream_with_event(url, rv):
            yield {
                "type": "ADDED",
                "object": {
                    "metadata": {
                        "name": "pod2",
                        "namespace": "default",
                        "resourceVersion": "101",
                    }
                },
            }
            coord._watch_stop_event.set()

        mock_client.watch_stream = _stream_with_event

        with patch.object(coord, "_apply_watch_event") as mock_apply:
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )

        # Initial list should have been fetched
        mock_client.list_resource_with_version.assert_called_once()
        # Watch event should have been applied
        mock_apply.assert_called_once()

    async def test_resource_version_expired_during_watch_triggers_relist(
        self, coord, mock_client
    ):
        """ResourceVersionExpired during watch stream should reset rv and relist."""
        call_count = 0

        async def _list_side_effect(url):
            nonlocal call_count
            call_count += 1
            if call_count >= 2:
                coord._watch_stop_event.set()
            return [], str(call_count * 100)

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        first_stream = True

        async def _stream_raises_expired(url, rv):
            nonlocal first_stream
            if first_stream:
                first_stream = False
                raise ResourceVersionExpired("410 Gone")
            return
            yield

        mock_client.watch_stream = _stream_raises_expired

        await coord._run_watch_loop(
            "pods",
            "https://host/api/v1/pods",
            mock_client._parse_pod_item,
        )

        # Should have listed twice: once initially, once after rv expired
        assert call_count == 2

    async def test_generic_exception_triggers_backoff_reconnect(
        self, coord, mock_client
    ):
        """Non-cancelled exceptions should trigger exponential backoff."""
        call_count = 0

        async def _list_side_effect(url):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("network down")
            # Second call: stop after listing
            coord._watch_stop_event.set()
            return [], "200"

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        # Patch wait_for to simulate immediate timeout (no actual sleep)
        with patch("asyncio.wait_for", side_effect=TimeoutError):
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )

        assert call_count == 2

    async def test_stop_event_during_backoff_exits_cleanly(self, coord, mock_client):
        """If stop event fires during backoff wait, the loop should exit."""

        async def _list_raises(url):
            raise ConnectionError("fail")

        mock_client.list_resource_with_version.side_effect = _list_raises

        # Simulate the stop event being set during the wait_for
        async def _mock_wait_for(coro, timeout):
            coord._watch_stop_event.set()
            # Simulate the event being set (wait completes without TimeoutError)
            return None

        with patch("asyncio.wait_for", side_effect=_mock_wait_for):
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )

        # Should have exited after one attempt
        mock_client.list_resource_with_version.assert_called_once()

    async def test_resource_version_updated_from_events(self, coord, mock_client):
        """Resource version should be updated from event metadata for resume."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _stream_with_rv(url, rv):
            assert rv == "100"
            yield {
                "type": "ADDED",
                "object": {
                    "metadata": {
                        "name": "p1",
                        "namespace": "default",
                        "resourceVersion": "150",
                    }
                },
            }
            coord._watch_stop_event.set()

        mock_client.watch_stream = _stream_with_rv

        await coord._run_watch_loop(
            "pods",
            "https://host/api/v1/pods",
            mock_client._parse_pod_item,
        )

    async def test_stream_end_after_full_timeout_reconnects_immediately(
        self, coord, mock_client
    ):
        """An empty stream that stayed open until the server timeout is a clean end.

        Quiet resources legitimately deliver nothing for the whole 300 s; that
        must reconnect at once, without backoff.
        """
        mock_client.list_resource_with_version.return_value = ([], "100")

        stream_count = 0

        async def _empty_stream(url, rv):
            nonlocal stream_count
            stream_count += 1
            if stream_count >= 2:
                coord._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _empty_stream

        with (
            # Every clock read advances by the early-close threshold, so each
            # stream appears to have lasted exactly that long — not "early".
            patch(
                "custom_components.kubernetes.coordinator.monotonic",
                side_effect=itertools.count(0, WATCH_EARLY_CLOSE_SECONDS),
            ),
            patch("asyncio.wait_for", side_effect=AssertionError("backoff ran")),
        ):
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )

        # The second stream set the stop event, proving reconnection happened.
        assert stream_count == 2

    async def test_empty_stream_closing_early_backs_off_and_raises_issue(
        self, coord, mock_client
    ):
        """An empty stream that closes at once counts as a failure, not a clean end.

        Regression for issue #431: an unhandled server-side close used to be
        treated as a clean timeout and reconnected immediately, forever. Now it
        feeds the backoff and, after WATCH_MAX_FAILURE_STREAK in a row, the
        watch_connection_failing repair issue.
        """
        mock_client.list_resource_with_version.return_value = ([], "100")

        stream_count = 0

        async def _empty_stream(url, rv):
            nonlocal stream_count
            stream_count += 1
            if stream_count > WATCH_MAX_FAILURE_STREAK:
                coord._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _empty_stream

        waits, created = [], []

        async def _wait_for(coro, timeout):
            waits.append(timeout)
            raise TimeoutError

        with (
            patch("asyncio.wait_for", side_effect=_wait_for),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue",
                side_effect=lambda *a, **k: created.append(a),
            ),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            await coord._run_watch_loop(
                "pods",
                "https://host/api/v1/pods",
                mock_client._parse_pod_item,
            )

        assert len(waits) == WATCH_MAX_FAILURE_STREAK
        assert waits[0] >= DEFAULT_WATCH_RECONNECT_DELAY
        assert any("watch_connection_failing" in str(a) for a in created)
        # The initial list is not repeated: rv stays valid across early closes.
        mock_client.list_resource_with_version.assert_called_once()

    async def test_backoff_is_jittered_and_grows(self, coord, mock_client):
        """Each consecutive failure waits longer and includes a jitter component."""
        captured = []
        call_count = 0

        async def _list_side_effect(url):
            nonlocal call_count
            call_count += 1
            if call_count >= 4:
                coord._watch_stop_event.set()
                return [], "200"
            raise ConnectionError("network down")

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        async def _capture_wait_for(coro, timeout):
            captured.append(timeout)
            raise TimeoutError

        with (
            patch(
                "custom_components.kubernetes.coordinator.random.uniform",
                return_value=0.5,
            ),
            patch("asyncio.wait_for", side_effect=_capture_wait_for),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert captured == [
            DEFAULT_WATCH_RECONNECT_DELAY * 1 + 0.5,
            DEFAULT_WATCH_RECONNECT_DELAY * 2 + 0.5,
            DEFAULT_WATCH_RECONNECT_DELAY * 4 + 0.5,
        ]

    async def test_failure_streak_raises_and_clears_repair_issue(
        self, coord, mock_client
    ):
        """Sustained failures raise the repair issue; recovery clears it."""
        call_count = 0

        async def _list_side_effect(url):
            nonlocal call_count
            call_count += 1
            if call_count <= WATCH_MAX_FAILURE_STREAK:
                raise ConnectionError("down")
            coord._watch_stop_event.set()
            return [], "200"

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        created, deleted = [], []
        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue",
                side_effect=lambda *a, **k: created.append(a),
            ),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue",
                side_effect=lambda *a, **k: deleted.append(a),
            ),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert created, "expected watch_connection_failing issue to be created"
        assert any("watch_connection_failing" in str(a) for a in created), (
            "the created issue should be watch_connection_failing"
        )
        assert deleted, "expected the issue to clear after recovery"
        assert coord._watch_issue_active is False
        assert coord._failing_watch_loops == set()

    async def test_failing_loop_cleans_set_on_stop(self, coord, mock_client):
        """A loop exiting while in a failing state must not leave a stale set entry."""

        async def _always_fail(url):
            raise ConnectionError("always down")

        mock_client.list_resource_with_version.side_effect = _always_fail

        wait_calls = 0

        async def _wait_for(coro, timeout):
            nonlocal wait_calls
            wait_calls += 1
            # Allow the streak to cross the threshold (resource_type added to the
            # failing set + issue raised), then fire the stop event so wait_for
            # returns and the loop takes the stop-during-backoff return path.
            if wait_calls > WATCH_MAX_FAILURE_STREAK:
                coord._watch_stop_event.set()
                return None
            raise TimeoutError

        with (
            patch("asyncio.wait_for", side_effect=_wait_for),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert coord._failing_watch_loops == set()

    async def test_watch_loop_uses_per_url_repair_key(self, coord, mock_client):
        """The loop keys repair state per (resource_type, url), not by the bare
        resource_type — so per-namespace loops sharing a type stay independent."""
        url = "https://host/api/v1/namespaces/ns1/pods"
        keys = []

        def _record(key, failing):
            keys.append(key)
            coord._watch_stop_event.set()

        with patch.object(coord, "_sync_watch_repair_issue", side_effect=_record):
            await coord._run_watch_loop("pods", url, mock_client._parse_pod_item)

        assert keys, "expected the loop to sync its repair-issue state"
        assert keys[0] == f"pods:{url}"
        assert "pods" not in keys  # never keyed by the bare resource_type

    async def test_per_namespace_loops_track_repair_independently(self, coord):
        """One namespace recovering must not clear the repair issue while another
        namespace's loop for the same resource type is still failing."""
        key_ns1 = "pods:https://host/api/v1/namespaces/ns1/pods"
        key_ns2 = "pods:https://host/api/v1/namespaces/ns2/pods"

        with (
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            coord._sync_watch_repair_issue(key_ns1, failing=True)
            coord._sync_watch_repair_issue(key_ns2, failing=True)
            assert coord._watch_issue_active is True

            # ns2 recovers — issue stays active because ns1 is still failing
            coord._sync_watch_repair_issue(key_ns2, failing=False)
            assert coord._watch_issue_active is True
            assert coord._failing_watch_loops == {key_ns1}

            # ns1 recovers too — only now does the issue clear
            coord._sync_watch_repair_issue(key_ns1, failing=False)
            assert coord._watch_issue_active is False
            assert coord._failing_watch_loops == set()

    @staticmethod
    def _forbidden():
        return aiohttp.ClientResponseError(
            request_info=MagicMock(), history=(), status=403, message="Forbidden"
        )

    @staticmethod
    def _stop_on_wait(coord):
        """wait_for stand-in that requests a stop, so the loop exits after one try."""

        async def _wait_for(coro, timeout):
            coro.close()
            coord._watch_stop_event.set()

        return _wait_for

    async def test_run_watch_loop_403_retries_at_cap_without_failure_streak(
        self, coord, mock_client
    ):
        """A 403 on the initial list waits at the backoff cap and retries,
        without feeding the failure streak or the generic watch issue."""
        mock_client.list_resource_with_version.side_effect = self._forbidden()
        interval_before = coord.update_interval

        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)) as wf,
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue"
            ) as create,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        wf.assert_called_once()
        assert wf.call_args.kwargs["timeout"] >= WATCH_MAX_RECONNECT_DELAY
        assert coord._failing_watch_loops == set()
        assert coord._watch_issue_active is False
        assert coord.update_interval == interval_before
        assert coord._forbidden_resources == {"pods"}
        assert create.call_args.args[2] == (
            f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    async def test_run_watch_loop_403_on_stream_relists_on_retry(
        self, coord, mock_client
    ):
        """A 403 raised mid-stream (after a successful list) also retries, and
        the retry relists; the forbidden state is cleared by the clean watch
        end that follows, not by the list itself."""
        calls = 0

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls == 2:
                coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_raises_403(url, rv):
            if calls == 1:
                raise self._forbidden()
            return
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_raises_403

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert calls == 2
        assert coord._forbidden_resources == set()
        delete.assert_any_call(
            coord.hass, DOMAIN, f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    async def test_run_watch_loop_watch_403_does_not_flap_after_list(
        self, coord, mock_client, caplog
    ):
        """List-but-not-watch RBAC: the list succeeds every retry but the watch
        keeps getting 403. The forbidden state must stay put: one warning, no
        issue deletion, no 'access granted again', no fallback interval."""
        coord._watch_tasks = [MagicMock()]
        issue_id = f"watch_forbidden_{coord.config_entry.entry_id}"
        calls = 0
        seen = []
        intervals = []

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls > 1:
                seen.append(set(coord._forbidden_resources))
                intervals.append(coord.update_interval)
            if calls == 3:
                coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_403(url, rv):
            raise self._forbidden()
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_403

        with (
            caplog.at_level("INFO", logger="custom_components.kubernetes.coordinator"),
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert calls == 3
        assert seen == [{"pods"}, {"pods"}]
        assert all(
            i != timedelta(seconds=DEFAULT_FALLBACK_POLL_INTERVAL) for i in intervals
        )
        assert not [c for c in delete.call_args_list if c.args[2] == issue_id]
        assert sum("HTTP 403 Forbidden" in r.getMessage() for r in caplog.records) == 1
        assert "access granted again" not in caplog.text

    async def test_run_watch_loop_watch_403_does_not_flap_with_sentinel_rv(
        self, coord, mock_client, caplog
    ):
        """Same as above when the list returns the '0' sentinel resourceVersion."""
        calls = 0
        seen = []

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls > 1:
                seen.append(set(coord._forbidden_resources))
            if calls == 3:
                coord._watch_stop_event.set()
            return [], "0"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_403(url, rv):
            raise self._forbidden()
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_403

        with (
            caplog.at_level("INFO", logger="custom_components.kubernetes.coordinator"),
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert seen == [{"pods"}, {"pods"}]
        delete.assert_not_called()
        assert "access granted again" not in caplog.text

    async def test_run_watch_loop_watch_403_survives_interleaved_list_403(
        self, coord, mock_client, caplog
    ):
        """list ok / watch 403, then list 403, then list ok / watch 403: the
        watch is still denied, so the intervening list 403 must not forget it
        and the next good list must not report access granted again."""
        coord._watch_tasks = [MagicMock()]
        issue_id = f"watch_forbidden_{coord.config_entry.entry_id}"
        calls = 0

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls == 4:
                coord._watch_stop_event.set()
            if calls == 2:
                raise self._forbidden()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_403(url, rv):
            raise self._forbidden()
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_403

        with (
            caplog.at_level("INFO", logger="custom_components.kubernetes.coordinator"),
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert calls == 4
        assert not [c for c in delete.call_args_list if c.args[2] == issue_id]
        assert "access granted again" not in caplog.text
        assert coord._forbidden_resources == {"pods"}

    async def test_run_watch_loop_list_403_clears_on_next_list(
        self, coord, mock_client
    ):
        """A list 403 clears on the next successful list, before the watch
        connects: observed at watch_stream entry, where the watch then fails."""
        calls = 0
        at_watch = []

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise self._forbidden()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream(url, rv):
            at_watch.append(dict(coord._forbidden_loops))
            coord._watch_stop_event.set()
            raise aiohttp.ClientError("boom")
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert at_watch == [{}]
        delete.assert_any_call(
            coord.hass, DOMAIN, f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    @pytest.mark.parametrize("ending", ["bookmark", "clean_end", "expired"])
    async def test_run_watch_loop_watch_403_clears_once_watch_connects(
        self, coord, mock_client, ending
    ):
        """After a watch 403 the state clears when the watch is proven
        authorized: first event (even a BOOKMARK), clean end, or a 410."""
        calls = 0

        async def _list(url):
            nonlocal calls
            calls += 1
            if calls == 2:
                coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream(url, rv):
            if calls == 1:
                raise self._forbidden()
            if ending == "bookmark":
                yield {
                    "type": "BOOKMARK",
                    "object": {"metadata": {"resourceVersion": "101"}},
                }
            elif ending == "expired":
                raise ResourceVersionExpired("410 Gone")

        mock_client.watch_stream = _stream

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert coord._forbidden_loops == {}
        assert coord._forbidden_resources == set()
        delete.assert_any_call(
            coord.hass, DOMAIN, f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    async def test_run_watch_loop_403_then_success_clears_issue(
        self, coord, mock_client
    ):
        """A transient 403 (e.g. right after an API server restart) clears the
        forbidden issue on its own once the retry lists successfully."""
        url = "https://host/api/v1/pods"

        async def _list(url):
            if not coord._forbidden_loops:
                raise self._forbidden()
            coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue"
            ) as create,
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_watch_loop("pods", url, mock_client._parse_pod_item)

        issue_id = f"watch_forbidden_{coord.config_entry.entry_id}"
        assert create.call_args.args[2] == issue_id
        delete.assert_any_call(coord.hass, DOMAIN, issue_id)
        assert coord._forbidden_loops == {}

    async def test_clear_forbidden_keeps_issue_for_other_resources(self, coord):
        """One resource recovering updates the issue for those still forbidden."""
        coord._forbidden_loops = {"pods:u1": "pods", "nodes:u2": "nodes"}

        with (
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue"
            ) as create,
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            coord._clear_watch_forbidden("pods:u1")

        delete.assert_not_called()
        assert create.call_args.kwargs["translation_placeholders"]["resources"] == (
            "nodes"
        )

    async def test_clear_forbidden_keeps_type_while_other_namespace_forbidden(
        self, coord
    ):
        """Per-namespace loops: the type stays listed while one loop is denied."""
        coord._forbidden_loops = {"pods:ns1": "pods", "pods:ns2": "pods"}

        with patch(
            "custom_components.kubernetes.coordinator.ir.async_create_issue"
        ) as create:
            coord._clear_watch_forbidden("pods:ns1")

        assert coord._forbidden_resources == {"pods"}
        assert create.call_args.kwargs["translation_placeholders"]["resources"] == (
            "pods"
        )

    async def test_clear_forbidden_noop_for_unknown_loop(self, coord):
        """A successful list on a never-forbidden loop touches no issue."""
        with (
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue"
            ) as create,
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            coord._clear_watch_forbidden("pods:u1")

        create.assert_not_called()
        delete.assert_not_called()

    async def test_all_streams_forbidden_restores_fast_polling(
        self, coord, mock_client
    ):
        """When every watch task is forbidden, poll at the fast interval."""
        coord._watch_tasks = [MagicMock()]
        mock_client.list_resource_with_version.side_effect = self._forbidden()

        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert coord.update_interval == timedelta(seconds=coord._poll_interval)

    async def test_forbidden_stream_recovering_restores_watch_fallback_interval(
        self, coord, mock_client
    ):
        """Once the only forbidden stream lists again, go back to slow polling."""
        coord._watch_tasks = [MagicMock()]
        intervals = []

        async def _list(url):
            if not coord._forbidden_loops:
                raise self._forbidden()
            intervals.append(coord.update_interval)
            coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert intervals == [timedelta(seconds=coord._poll_interval)]
        assert coord.update_interval == timedelta(
            seconds=DEFAULT_FALLBACK_POLL_INTERVAL
        )

    async def test_partially_forbidden_keeps_watch_fallback_interval(
        self, coord, mock_client
    ):
        """When only some watch tasks are forbidden, keep the slow fallback."""
        coord._watch_tasks = [MagicMock(), MagicMock()]
        mock_client.list_resource_with_version.side_effect = self._forbidden()

        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
        ):
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        assert coord.update_interval == timedelta(
            seconds=DEFAULT_FALLBACK_POLL_INTERVAL
        )

    def test_all_forbidden_or_unserved_polls_fast(self, coord):
        """10 forbidden loops + 2 unserved optional loops: no live stream."""
        coord._watch_tasks = [MagicMock() for _ in range(12)]
        for i in range(10):
            coord._forbidden_loops[f"r{i}:u"] = f"r{i}"
        coord._unserved_loops = {"httproutes:u", "certificates:u"}

        coord._sync_poll_interval()

        assert coord.update_interval == timedelta(seconds=coord._poll_interval)

    async def test_unserved_retry_keeps_fast_interval(self, coord, mock_client):
        """A repeated 404 retry of an unserved loop keeps the fast interval."""
        url = "https://host/apis/cert-manager.io/v1/certificates"
        coord._watch_tasks = [MagicMock(), MagicMock()]
        coord._forbidden_loops["pods:u"] = "pods"
        mock_client.list_resource_with_version.side_effect = (
            aiohttp.ClientResponseError(
                request_info=MagicMock(), history=(), status=404, message="Not Found"
            )
        )

        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
        ):
            await coord._run_watch_loop("certificates", url, MagicMock())

        assert coord._unserved_loops == {f"certificates:{url}"}
        assert coord.update_interval == timedelta(seconds=coord._poll_interval)

        # The loop retries after the sleep and gets another 404.
        coord._watch_stop_event.clear()
        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
        ):
            await coord._run_watch_loop("certificates", url, MagicMock())

        assert coord.update_interval == timedelta(seconds=coord._poll_interval)

    def test_forbidden_recovery_restores_slow_interval(self, coord):
        """One forbidden loop recovering ends the all-dark state."""
        coord._watch_tasks = [MagicMock(), MagicMock()]
        coord._forbidden_loops = {"pods:u": "pods"}
        coord._unserved_loops = {"certificates:u"}
        coord._sync_poll_interval()
        assert coord.update_interval == timedelta(seconds=coord._poll_interval)

        coord._clear_watch_forbidden("pods:u")

        assert coord.update_interval == timedelta(
            seconds=DEFAULT_FALLBACK_POLL_INTERVAL
        )

    @pytest.mark.parametrize(
        ("resource_type", "url"),
        [
            (
                "httproutes",
                "https://host/apis/gateway.networking.k8s.io/v1/httproutes",
            ),
            ("certificates", "https://host/apis/cert-manager.io/v1/certificates"),
        ],
    )
    async def test_run_watch_loop_404_retries_at_cap_without_any_issue(
        self, coord, mock_client, resource_type, url
    ):
        """A 404 (optional CRD not installed) retries slowly, raises no
        repair issue and ends a forbidden episode of the same loop."""
        coord._forbidden_loops[f"{resource_type}:{url}"] = resource_type
        mock_client.list_resource_with_version.side_effect = (
            aiohttp.ClientResponseError(
                request_info=MagicMock(), history=(), status=404, message="Not Found"
            )
        )

        with (
            patch("asyncio.wait_for", side_effect=self._stop_on_wait(coord)) as wf,
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue"
            ) as create,
        ):
            await coord._run_watch_loop(resource_type, url, MagicMock())

        wf.assert_called_once()
        assert wf.call_args.kwargs["timeout"] >= WATCH_MAX_RECONNECT_DELAY
        create.assert_not_called()
        assert coord._failing_watch_loops == set()
        assert coord._forbidden_resources == set()

    @pytest.mark.parametrize("status", [500, 404])
    async def test_run_watch_loop_other_http_error_still_backs_off(
        self, coord, mock_client, status
    ):
        """A non-403 HTTP error keeps the existing reconnect/backoff path —
        including a 404 on a resource that is not an optional CRD."""
        mock_client.list_resource_with_version.side_effect = (
            aiohttp.ClientResponseError(
                request_info=MagicMock(), history=(), status=status, message="boom"
            )
        )

        async def _wait_for(coro, timeout):
            coord._watch_stop_event.set()
            return None

        with patch("asyncio.wait_for", side_effect=_wait_for) as wait_for:
            await coord._run_watch_loop(
                "pods", "https://host/api/v1/pods", mock_client._parse_pod_item
            )

        wait_for.assert_called_once()
        assert wait_for.call_args.kwargs["timeout"] < WATCH_MAX_RECONNECT_DELAY
        assert coord._forbidden_resources == set()


class TestBuildWatchConfigs:
    """Tests for _build_watch_configs method."""

    @pytest.fixture
    def mock_client(self):
        """Mock Kubernetes client."""
        client = MagicMock()
        client.enrich_workloads_with_metrics = AsyncMock()
        client.get_pod_metrics = AsyncMock(return_value={})
        client.host = "test-cluster.example.com"
        client.port = 6443
        client._parse_pod_item = MagicMock()
        client._parse_node_item = MagicMock()
        client._parse_deployment_item = MagicMock()
        client._parse_statefulset_item = MagicMock()
        client._parse_daemonset_item = MagicMock()
        client._format_cronjob_from_dict = MagicMock()
        client._format_job_from_dict = MagicMock()
        client._parse_ingress_item = MagicMock()
        client._parse_service_item = MagicMock()
        client._parse_hpa_item = MagicMock()
        return client

    async def test_cluster_scoped_configs_when_monitor_all(self, coord, mock_client):
        """When monitor_all_namespaces=True, should return cluster-wide URLs."""
        mock_client.monitor_all_namespaces = True
        base_url = "https://test-cluster.example.com:6443"

        configs = coord._build_watch_configs(base_url)

        resource_types = [rt for rt, _, _ in configs]
        urls = [url for _, url, _ in configs]

        # Should include nodes (always cluster-scoped) and all namespace-scoped types
        assert "nodes" in resource_types
        assert "pods" in resource_types
        assert "deployments" in resource_types
        assert "statefulsets" in resource_types
        assert "daemonsets" in resource_types
        assert "cronjobs" in resource_types
        assert "jobs" in resource_types
        assert "ingresses" in resource_types
        assert "services" in resource_types
        assert "hpas" in resource_types
        assert "httproutes" in resource_types
        assert "certificates" in resource_types
        assert "pvcs" in resource_types
        assert "storageclasses" in resource_types

        # All URLs should be cluster-wide (no /namespaces/ in them)
        for url in urls:
            assert "/namespaces/" not in url

        # 14 resource types total
        assert len(configs) == 14

    async def test_per_namespace_configs_when_not_monitor_all(self, coord, mock_client):
        """When monitor_all_namespaces=False, should return per-namespace URLs."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["default", "kube-system"]
        base_url = "https://test-cluster.example.com:6443"

        configs = coord._build_watch_configs(base_url)

        # Nodes and StorageClasses are cluster-scoped (2 configs) plus 12
        # resource types * 2 namespaces
        assert len(configs) == 2 + 12 * 2

        # The nodes URL should be cluster-wide
        nodes_configs = [(rt, url) for rt, url, _ in configs if rt == "nodes"]
        assert len(nodes_configs) == 1
        assert "/namespaces/" not in nodes_configs[0][1]

        # Pods should have per-namespace URLs
        pod_configs = [(rt, url) for rt, url, _ in configs if rt == "pods"]
        assert len(pod_configs) == 2
        assert any("/namespaces/default/pods" in url for _, url in pod_configs)
        assert any("/namespaces/kube-system/pods" in url for _, url in pod_configs)

    async def test_single_namespace_config(self, coord, mock_client):
        """With one namespace and not monitoring all, should have 14 configs."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["production"]
        base_url = "https://test-cluster.example.com:6443"

        configs = coord._build_watch_configs(base_url)

        # 2 cluster-wide + 12 per-namespace resources * 1 namespace
        assert len(configs) == 14

        # Verify namespace appears in URLs for namespace-scoped resources
        ns_urls = [
            url for rt, url, _ in configs if rt not in ("nodes", "storageclasses")
        ]
        for url in ns_urls:
            assert "/namespaces/production/" in url

    async def test_parse_functions_are_correct(self, coord, mock_client):
        """Each config should reference the correct parse function."""
        mock_client.monitor_all_namespaces = True
        base_url = "https://test-cluster.example.com:6443"

        configs = coord._build_watch_configs(base_url)

        parse_fn_map = {rt: fn for rt, _, fn in configs}

        assert parse_fn_map["nodes"] is mock_client._parse_node_item
        assert parse_fn_map["pods"] is mock_client._parse_pod_item
        assert parse_fn_map["deployments"] is mock_client._parse_deployment_item
        assert parse_fn_map["statefulsets"] is mock_client._parse_statefulset_item
        assert parse_fn_map["daemonsets"] is mock_client._parse_daemonset_item
        assert parse_fn_map["cronjobs"] is mock_client._format_cronjob_from_dict
        assert parse_fn_map["jobs"] is mock_client._format_job_from_dict
        assert parse_fn_map["ingresses"] is mock_client._parse_ingress_item
        assert parse_fn_map["services"] is mock_client._parse_service_item
        assert parse_fn_map["hpas"] is mock_client._parse_hpa_item
        assert parse_fn_map["httproutes"] is mock_client._parse_httproute_item
        assert parse_fn_map["certificates"] is mock_client._parse_certificate_item
        assert parse_fn_map["pvcs"] is mock_client._parse_pvc_item
        assert parse_fn_map["storageclasses"] is mock_client._parse_storageclass_item

    async def test_watch_configs_include_ingresses_all_namespaces(
        self, coord, mock_client
    ):
        """Ingresses are watched cluster-wide when monitoring all namespaces."""
        mock_client.monitor_all_namespaces = True
        configs = coord._build_watch_configs("https://host:6443")

        ingress_configs = [c for c in configs if c[0] == "ingresses"]
        assert len(ingress_configs) == 1
        assert (
            ingress_configs[0][1]
            == "https://host:6443/apis/networking.k8s.io/v1/ingresses"
        )

    async def test_watch_configs_include_ingresses_per_namespace(
        self, coord, mock_client
    ):
        """Ingresses get one watch per configured namespace."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["default", "kube-system"]
        configs = coord._build_watch_configs("https://host:6443")

        urls = [c[1] for c in configs if c[0] == "ingresses"]
        assert (
            "https://host:6443/apis/networking.k8s.io/v1/namespaces/default/ingresses"
            in urls
        )
        assert (
            "https://host:6443/apis/networking.k8s.io/v1/namespaces/kube-system/ingresses"
            in urls
        )

    async def test_exact_url_set_monitor_all_namespaces(self, coord, mock_client):
        """Locks the exact (resource_type, url) set for monitor_all_namespaces=True.

        Guards the table-driven rewrite of _build_watch_configs: this set must
        match what the original hand-written version produced.
        """
        mock_client.monitor_all_namespaces = True
        base_url = "https://host:6443"

        configs = coord._build_watch_configs(base_url)
        got = {(rt, url) for rt, url, _ in configs}

        expected = {
            ("nodes", "https://host:6443/api/v1/nodes"),
            ("pods", "https://host:6443/api/v1/pods"),
            ("deployments", "https://host:6443/apis/apps/v1/deployments"),
            ("statefulsets", "https://host:6443/apis/apps/v1/statefulsets"),
            ("daemonsets", "https://host:6443/apis/apps/v1/daemonsets"),
            ("cronjobs", "https://host:6443/apis/batch/v1/cronjobs"),
            ("jobs", "https://host:6443/apis/batch/v1/jobs"),
            ("ingresses", "https://host:6443/apis/networking.k8s.io/v1/ingresses"),
            ("services", "https://host:6443/api/v1/services"),
            (
                "hpas",
                "https://host:6443/apis/autoscaling/v2/horizontalpodautoscalers",
            ),
            (
                "httproutes",
                "https://host:6443/apis/gateway.networking.k8s.io/v1/httproutes",
            ),
            (
                "certificates",
                "https://host:6443/apis/cert-manager.io/v1/certificates",
            ),
            ("pvcs", "https://host:6443/api/v1/persistentvolumeclaims"),
            (
                "storageclasses",
                "https://host:6443/apis/storage.k8s.io/v1/storageclasses",
            ),
        }
        assert got == expected
        assert len(configs) == len(expected)

    async def test_exact_url_set_per_namespace(self, coord, mock_client):
        """Locks the exact (resource_type, url) set for namespaces=["a", "b"].

        Guards the table-driven rewrite of _build_watch_configs: this set must
        match what the original hand-written version produced.
        """
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["a", "b"]
        base_url = "https://host:6443"

        configs = coord._build_watch_configs(base_url)
        got = {(rt, url) for rt, url, _ in configs}

        expected = {
            ("nodes", "https://host:6443/api/v1/nodes"),
            (
                "storageclasses",
                "https://host:6443/apis/storage.k8s.io/v1/storageclasses",
            ),
        }
        for ns in ("a", "b"):
            expected |= {
                ("pods", f"https://host:6443/api/v1/namespaces/{ns}/pods"),
                (
                    "deployments",
                    f"https://host:6443/apis/apps/v1/namespaces/{ns}/deployments",
                ),
                (
                    "statefulsets",
                    f"https://host:6443/apis/apps/v1/namespaces/{ns}/statefulsets",
                ),
                (
                    "daemonsets",
                    f"https://host:6443/apis/apps/v1/namespaces/{ns}/daemonsets",
                ),
                (
                    "cronjobs",
                    f"https://host:6443/apis/batch/v1/namespaces/{ns}/cronjobs",
                ),
                ("jobs", f"https://host:6443/apis/batch/v1/namespaces/{ns}/jobs"),
                (
                    "ingresses",
                    f"https://host:6443/apis/networking.k8s.io/v1/namespaces/{ns}/ingresses",
                ),
                (
                    "services",
                    f"https://host:6443/api/v1/namespaces/{ns}/services",
                ),
                (
                    "hpas",
                    f"https://host:6443/apis/autoscaling/v2/namespaces/{ns}/horizontalpodautoscalers",
                ),
                (
                    "httproutes",
                    f"https://host:6443/apis/gateway.networking.k8s.io/v1/namespaces/{ns}/httproutes",
                ),
                (
                    "certificates",
                    f"https://host:6443/apis/cert-manager.io/v1/namespaces/{ns}/certificates",
                ),
                (
                    "pvcs",
                    f"https://host:6443/api/v1/namespaces/{ns}/persistentvolumeclaims",
                ),
            }
        assert got == expected
        assert len(configs) == len(expected)

    async def test_watch_configs_include_services_all_namespaces(
        self, coord, mock_client
    ):
        """Services are watched cluster-wide on the core API group."""
        mock_client.monitor_all_namespaces = True
        configs = coord._build_watch_configs("https://host:6443")

        service_configs = [c for c in configs if c[0] == "services"]
        assert len(service_configs) == 1
        assert service_configs[0][1] == "https://host:6443/api/v1/services"
        assert service_configs[0][2] is mock_client._parse_service_item

    async def test_watch_configs_include_services_per_namespace(
        self, coord, mock_client
    ):
        """Services get one watch per configured namespace."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["default", "kube-system"]
        configs = coord._build_watch_configs("https://host:6443")

        urls = [c[1] for c in configs if c[0] == "services"]
        assert urls == [
            "https://host:6443/api/v1/namespaces/default/services",
            "https://host:6443/api/v1/namespaces/kube-system/services",
        ]


class TestStartStopWatchTasksExtended:
    """Extended tests for async_start_watch_tasks and async_stop_watch_tasks."""

    @pytest.fixture
    def mock_client(self):
        """Mock Kubernetes client."""
        client = MagicMock()
        client.enrich_workloads_with_metrics = AsyncMock()
        client.get_pod_metrics = AsyncMock(return_value={})
        client.host = "test-cluster.example.com"
        client.port = 6443
        client.monitor_all_namespaces = True
        client.namespaces = ["default"]
        client._parse_pod_item = MagicMock()
        client._parse_node_item = MagicMock()
        client._parse_deployment_item = MagicMock()
        client._parse_statefulset_item = MagicMock()
        client._parse_daemonset_item = MagicMock()
        client._format_cronjob_from_dict = MagicMock()
        client._format_job_from_dict = MagicMock()
        client._parse_ingress_item = MagicMock()
        client._parse_service_item = MagicMock()
        client._parse_hpa_item = MagicMock()
        client.list_resource_with_version = AsyncMock(return_value=([], "123"))

        async def _empty_stream(url, rv):
            return
            yield

        client.watch_stream = _empty_stream
        return client

    async def test_start_creates_task_per_watch_config(self, hass, coord, mock_client):
        """async_start_watch_tasks should create one task per config entry."""
        created_coros = []

        def _mock_create(coro, name):
            created_coros.append(coro)
            return MagicMock()

        with patch.object(
            hass, "async_create_background_task", side_effect=_mock_create
        ):
            await coord.async_start_watch_tasks()

        # 14 resource types for monitor_all_namespaces=True
        assert len(coord._watch_tasks) == 14

        for coro in created_coros:
            coro.close()

    async def test_start_clears_stop_event(self, hass, coord, mock_client):
        """async_start_watch_tasks should clear the stop event before starting."""
        coord._watch_stop_event.set()

        def _mock_create(coro, name):
            coro.close()
            return MagicMock()

        with patch.object(
            hass, "async_create_background_task", side_effect=_mock_create
        ):
            await coord.async_start_watch_tasks()

        assert not coord._watch_stop_event.is_set()

    async def test_stop_sets_stop_event(self, coord):
        """async_stop_watch_tasks should set the stop event."""
        mock_task = MagicMock()
        mock_task.cancel = MagicMock()
        coord._watch_tasks = [mock_task]

        with patch("asyncio.gather", new=AsyncMock()):
            await coord.async_stop_watch_tasks()

        # After stop, stop_event should be cleared (it's set then cleared)
        assert not coord._watch_stop_event.is_set()

    async def test_stop_clears_task_list(self, coord):
        """After stopping, the task list should be empty."""
        task1 = MagicMock()
        task2 = MagicMock()
        coord._watch_tasks = [task1, task2]

        with patch("asyncio.gather", new=AsyncMock()):
            await coord.async_stop_watch_tasks()

        assert coord._watch_tasks == []
        task1.cancel.assert_called_once()
        task2.cancel.assert_called_once()


class TestEventWatchLoop:
    """Tests for the event watch loop and dispatcher."""

    @pytest.fixture
    def mock_client(self, bare_watch_client):
        """Watch client without parse mocks."""
        return bare_watch_client

    @pytest.fixture
    def coord_warning(self, hass: HomeAssistant, make_config_entry, mock_client):
        """Coordinator with event_types=warning."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={"cluster_name": "Test Cluster", "host": "test-cluster.example.com"},
            options={CONF_ENABLE_EVENTS: True, CONF_EVENT_TYPES: EVENT_TYPES_WARNING},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            c = KubernetesDataCoordinator(hass, entry, mock_client)
        c.async_update_listeners = MagicMock()
        return c

    @pytest.fixture
    def coord_all(self, hass: HomeAssistant, make_config_entry, mock_client):
        """Coordinator with event_types=all."""
        entry = make_config_entry(
            entry_id="test-entry-id",
            data={"cluster_name": "Test Cluster", "host": "test-cluster.example.com"},
            options={CONF_ENABLE_EVENTS: True, CONF_EVENT_TYPES: EVENT_TYPES_ALL},
        )
        with patch("homeassistant.helpers.frame.report_usage"):
            c = KubernetesDataCoordinator(hass, entry, mock_client)
        c.async_update_listeners = MagicMock()
        return c

    # ------------------------------------------------------------------
    # _dispatch_event filter tests
    # ------------------------------------------------------------------

    async def test_dispatch_event_warning_filter_blocks_normal(self, coord_warning):
        """event_types=warning must NOT dispatch Normal events."""
        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            coord_warning._dispatch_event(
                {
                    "type": "Normal",
                    "reason": "Started",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                        "namespace": "default",
                    },
                    "message": "Started container",
                }
            )
            mock_send.assert_not_called()

    async def test_dispatch_event_warning_filter_allows_warning(self, coord_warning):
        """event_types=warning MUST dispatch Warning events with correct payload."""
        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            coord_warning._dispatch_event(
                {
                    "type": "Warning",
                    "reason": "OOMKilling",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                        "namespace": "default",
                    },
                    "message": "m",
                }
            )
            mock_send.assert_called_once()
            _hass, signal, payload = mock_send.call_args[0]
            assert "test-entry-id" in signal
            assert payload["reason"] == "OOMKilling"
            assert payload["type"] == "Warning"
            assert payload["involved_kind"] == "Pod"
            assert payload["involved_name"] == "p"
            assert payload["namespace"] == "default"
            assert payload["message"] == "m"

    async def test_dispatch_event_all_filter_allows_normal(self, coord_all):
        """event_types=all must dispatch Normal events too."""
        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            coord_all._dispatch_event(
                {
                    "type": "Normal",
                    "reason": "Started",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                        "namespace": "default",
                    },
                    "message": "container started",
                }
            )
            mock_send.assert_called_once()
            _hass, _signal, payload = mock_send.call_args[0]
            assert payload["type"] == "Normal"
            assert payload["reason"] == "Started"

    async def test_dispatch_event_all_filter_allows_warning(self, coord_all):
        """event_types=all must dispatch Warning events too."""
        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            coord_all._dispatch_event(
                {
                    "type": "Warning",
                    "reason": "OOMKilling",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                        "namespace": "default",
                    },
                    "message": "m",
                }
            )
            mock_send.assert_called_once()
            _hass, _signal, payload = mock_send.call_args[0]
            assert payload["type"] == "Warning"
            assert payload["reason"] == "OOMKilling"

    # ------------------------------------------------------------------
    # _run_event_watch_loop behavioural tests
    # ------------------------------------------------------------------

    async def test_event_watch_loop_anchors_with_limit_one(
        self, coord_warning, mock_client
    ):
        """The events anchor list must ask the server for at most one item."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _stop_stream(url, rv):
            coord_warning._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _stop_stream
        url = "https://test-cluster.example.com:6443/api/v1/events"

        await coord_warning._run_event_watch_loop(url)

        mock_client.list_resource_with_version.assert_awaited_with(url, limit=1)

    async def test_event_watch_loop_anchors_without_firing_backlog(
        self, coord_warning, mock_client
    ):
        """The initial list should only anchor the rv; its items must NOT be dispatched."""
        # Simulate a non-empty backlog from the initial list
        mock_client.list_resource_with_version.return_value = (
            [
                {"metadata": {"name": "old-event", "namespace": "default"}},
                {"metadata": {"name": "old-event-2", "namespace": "default"}},
            ],
            "100",
        )

        # Empty stream that sets stop event so the loop exits after the list
        async def _stop_stream(url, rv):
            coord_warning._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _stop_stream

        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )
            mock_send.assert_not_called()

    async def test_event_watch_loop_dispatches_streamed_event(
        self, coord_warning, mock_client
    ):
        """ADDED Warning events from the stream must be dispatched; backlog silenced."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _one_event_stream(url, rv):
            yield {
                "type": "ADDED",
                "object": {
                    "type": "Warning",
                    "reason": "OOMKilling",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "my-pod",
                        "namespace": "default",
                    },
                    "message": "OOM killed",
                    "metadata": {"resourceVersion": "101", "namespace": "default"},
                },
            }
            coord_warning._watch_stop_event.set()

        mock_client.watch_stream = _one_event_stream

        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )
            mock_send.assert_called_once()
            _hass, _signal, payload = mock_send.call_args[0]
            assert payload["reason"] == "OOMKilling"

    async def test_event_watch_loop_skips_deleted_events(self, coord_all, mock_client):
        """DELETED event type should not be dispatched (only ADDED/MODIFIED)."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _deleted_stream(url, rv):
            yield {
                "type": "DELETED",
                "object": {
                    "type": "Warning",
                    "reason": "SomeReason",
                    "involvedObject": {"kind": "Pod", "name": "p", "namespace": "ns"},
                    "message": "gone",
                    "metadata": {"resourceVersion": "102", "namespace": "ns"},
                },
            }
            coord_all._watch_stop_event.set()

        mock_client.watch_stream = _deleted_stream

        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            await coord_all._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )
            mock_send.assert_not_called()

    async def test_event_watch_loop_handles_cancel(self, coord_warning, mock_client):
        """CancelledError during the initial list should exit the loop cleanly."""

        mock_client.list_resource_with_version = AsyncMock(
            side_effect=asyncio.CancelledError
        )
        mock_client.watch_stream = MagicMock()

        # Should return without raising
        await coord_warning._run_event_watch_loop(
            "https://test-cluster.example.com:6443/api/v1/events"
        )

        mock_client.list_resource_with_version.assert_awaited_once()
        mock_client.watch_stream.assert_not_called()

    async def test_event_watch_loop_handles_resource_version_expired(
        self, coord_warning, mock_client
    ):
        """A 410 from the watch stream resets rv to '0' and triggers a relist.

        In production only watch_stream raises ResourceVersionExpired, never the
        initial list — mirror the state-watch mid-stream 410 path here.
        """
        call_count = 0

        async def _list_side_effect(url, **_kwargs):
            nonlocal call_count
            call_count += 1
            if call_count >= 2:
                coord_warning._watch_stop_event.set()
            return [], str(call_count * 100)

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        first_stream = True

        async def _stream_raises_expired(url, rv):
            nonlocal first_stream
            if first_stream:
                first_stream = False
                raise ResourceVersionExpired("410 Gone")
            return
            yield

        mock_client.watch_stream = _stream_raises_expired

        await coord_warning._run_event_watch_loop(
            "https://test-cluster.example.com:6443/api/v1/events"
        )

        # Listed twice: once initially, once after the mid-stream rv expired
        assert call_count == 2

    async def test_event_watch_loop_generic_exception_triggers_backoff(
        self, coord_warning, mock_client
    ):
        """Non-cancelled exceptions should trigger a backoff reconnect."""
        call_count = 0

        async def _list_side_effect(url, **_kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("network down")
            # Second call: stop after listing
            coord_warning._watch_stop_event.set()
            return [], "200"

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        # Patch wait_for to simulate immediate timeout (no actual sleep)
        with patch("asyncio.wait_for", side_effect=TimeoutError):
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert call_count == 2

    async def test_event_watch_loop_403_retries_and_marks_forbidden(
        self, coord_warning, mock_client
    ):
        """A 403 from the events API flags 'events' as forbidden and retries
        at the backoff cap; a later successful list clears it again."""
        attempts = 0
        seen = []

        async def _list(url, **_kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise aiohttp.ClientResponseError(
                    request_info=MagicMock(),
                    history=(),
                    status=403,
                    message="Forbidden",
                )
            seen.append(set(coord_warning._forbidden_resources))
            coord_warning._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError) as wf,
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert attempts == 2
        assert seen == [{"events"}]
        assert coord_warning._failing_watch_loops == set()
        assert wf.call_args.kwargs["timeout"] >= WATCH_MAX_RECONNECT_DELAY
        assert coord_warning._forbidden_resources == set()

    async def test_event_watch_loop_watch_403_does_not_flap_after_list(
        self, coord_warning, mock_client, caplog
    ):
        """Events: list succeeds but the watch keeps getting 403 -> no flapping."""
        coord = coord_warning
        coord._watch_tasks = [MagicMock()]
        issue_id = f"watch_forbidden_{coord.config_entry.entry_id}"
        calls = 0
        seen = []
        intervals = []

        async def _list(url, **_kwargs):
            nonlocal calls
            calls += 1
            if calls > 1:
                seen.append(set(coord._forbidden_resources))
                intervals.append(coord.update_interval)
            if calls == 3:
                coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_403(url, rv):
            raise aiohttp.ClientResponseError(
                request_info=MagicMock(), history=(), status=403, message="Forbidden"
            )
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_403

        with (
            caplog.at_level("INFO", logger="custom_components.kubernetes.coordinator"),
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert calls == 3
        assert seen == [{"events"}, {"events"}]
        assert all(
            i != timedelta(seconds=DEFAULT_FALLBACK_POLL_INTERVAL) for i in intervals
        )
        assert not [c for c in delete.call_args_list if c.args[2] == issue_id]
        assert sum("HTTP 403 Forbidden" in r.getMessage() for r in caplog.records) == 1
        assert "access granted again" not in caplog.text

    async def test_event_watch_loop_watch_403_survives_interleaved_list_403(
        self, coord_warning, mock_client, caplog
    ):
        """Events: list ok / watch 403, then list 403, then list ok / watch 403:
        the watch is still denied, so the intervening list 403 must not forget
        it and the next good list must not report access granted again."""
        coord = coord_warning
        coord._watch_tasks = [MagicMock()]
        issue_id = f"watch_forbidden_{coord.config_entry.entry_id}"
        calls = 0

        def _forbidden():
            return aiohttp.ClientResponseError(
                request_info=MagicMock(), history=(), status=403, message="Forbidden"
            )

        async def _list(url, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 4:
                coord._watch_stop_event.set()
            if calls == 2:
                raise _forbidden()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream_403(url, rv):
            raise _forbidden()
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream_403

        with (
            caplog.at_level("INFO", logger="custom_components.kubernetes.coordinator"),
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert calls == 4
        assert not [c for c in delete.call_args_list if c.args[2] == issue_id]
        assert "access granted again" not in caplog.text
        assert coord._forbidden_resources == {"events"}

    async def test_event_watch_loop_list_403_clears_on_next_list(
        self, coord_warning, mock_client
    ):
        """Events: a list 403 clears on the next successful list, before the
        watch connects: observed at watch_stream entry, where the watch fails."""
        coord = coord_warning
        calls = 0
        at_watch = []

        async def _list(url, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise aiohttp.ClientResponseError(
                    request_info=MagicMock(),
                    history=(),
                    status=403,
                    message="Forbidden",
                )
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream(url, rv):
            at_watch.append(dict(coord._forbidden_loops))
            coord._watch_stop_event.set()
            raise aiohttp.ClientError("boom")
            yield  # pragma: no cover - unreachable, makes this an async generator

        mock_client.watch_stream = _stream

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert at_watch == [{}]
        delete.assert_any_call(
            coord.hass, DOMAIN, f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    @pytest.mark.parametrize("ending", ["bookmark", "clean_end", "expired"])
    async def test_event_watch_loop_watch_403_clears_once_watch_connects(
        self, coord_warning, mock_client, ending
    ):
        """Events: a watch 403 clears on first event, clean end, or a 410."""
        coord = coord_warning
        calls = 0

        async def _list(url, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                coord._watch_stop_event.set()
            return [], "100"

        mock_client.list_resource_with_version.side_effect = _list

        async def _stream(url, rv):
            if calls == 1:
                raise aiohttp.ClientResponseError(
                    request_info=MagicMock(),
                    history=(),
                    status=403,
                    message="Forbidden",
                )
            if ending == "bookmark":
                yield {
                    "type": "BOOKMARK",
                    "object": {"metadata": {"resourceVersion": "101"}},
                }
            elif ending == "expired":
                raise ResourceVersionExpired("410 Gone")

        mock_client.watch_stream = _stream

        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch("custom_components.kubernetes.coordinator.ir.async_create_issue"),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue"
            ) as delete,
        ):
            await coord._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert coord._forbidden_loops == {}
        delete.assert_any_call(
            coord.hass, DOMAIN, f"watch_forbidden_{coord.config_entry.entry_id}"
        )

    async def test_event_watch_loop_dispatches_modified_event(
        self, coord_warning, mock_client
    ):
        """MODIFIED Warning events from the stream must be dispatched."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _modified_event_stream(url, rv):
            yield {
                "type": "MODIFIED",
                "object": {
                    "type": "Warning",
                    "reason": "BackOff",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "my-pod",
                        "namespace": "default",
                    },
                    "message": "Back-off restarting failed container",
                    "metadata": {"resourceVersion": "103", "namespace": "default"},
                },
            }
            coord_warning._watch_stop_event.set()

        mock_client.watch_stream = _modified_event_stream

        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )
            mock_send.assert_called_once()
            _hass, _signal, payload = mock_send.call_args[0]
            assert payload["reason"] == "BackOff"
            assert payload["type"] == "Warning"

    # ------------------------------------------------------------------
    # async_start_event_watch_tasks wiring test
    # ------------------------------------------------------------------

    async def test_start_event_watch_tasks_creates_task_per_url(
        self, hass: HomeAssistant, coord_warning, mock_client
    ):
        """async_start_event_watch_tasks should create one task for monitor_all_namespaces=True."""
        created_coros = []

        def _mock_create(coro, name):
            created_coros.append(coro)
            return MagicMock()

        with patch.object(
            hass, "async_create_background_task", side_effect=_mock_create
        ):
            await coord_warning.async_start_event_watch_tasks()

        assert len(coord_warning._watch_tasks) == 1
        assert any(
            "k8s_events_" in name
            for name in [
                f"k8s_events_https://{mock_client.host}:{mock_client.port}/api/v1/events"
            ]
        )

        for coro in created_coros:
            coro.close()

    async def test_start_event_watch_tasks_per_namespace(
        self, hass: HomeAssistant, coord_warning, mock_client
    ):
        """When not monitoring all namespaces, one task per namespace should be created."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["default", "kube-system"]

        created_coros = []

        def _mock_create(coro, name):
            created_coros.append(coro)
            return MagicMock()

        with patch.object(
            hass, "async_create_background_task", side_effect=_mock_create
        ):
            await coord_warning.async_start_event_watch_tasks()

        assert len(coord_warning._watch_tasks) == 2

        for coro in created_coros:
            coro.close()

    # ------------------------------------------------------------------
    # Additional coverage: repair-issue threshold, stop-during-backoff,
    # in-stream early-return, and namespace fallback from metadata.
    # ------------------------------------------------------------------

    async def test_event_failure_streak_raises_repair_issue(
        self, coord_warning, mock_client
    ):
        """After WATCH_MAX_FAILURE_STREAK consecutive failures the repair issue is raised."""
        call_count = 0

        async def _list_side_effect(url, **_kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= WATCH_MAX_FAILURE_STREAK:
                raise ConnectionError("down")
            coord_warning._watch_stop_event.set()
            return [], "200"

        mock_client.list_resource_with_version.side_effect = _list_side_effect

        created = []
        with (
            patch("asyncio.wait_for", side_effect=TimeoutError),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue",
                side_effect=lambda *a, **k: created.append(a),
            ),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_delete_issue",
            ),
        ):
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert created, "expected watch_connection_failing issue to be created"
        assert any("watch_connection_failing" in str(a) for a in created)

    async def test_event_stop_event_during_backoff_exits_cleanly(
        self, coord_warning, mock_client
    ):
        """If stop event fires during backoff wait, the event loop exits cleanly."""

        async def _list_raises(url, **_kwargs):
            raise ConnectionError("fail")

        mock_client.list_resource_with_version.side_effect = _list_raises

        async def _mock_wait_for(coro, timeout):
            coord_warning._watch_stop_event.set()
            return None

        with patch("asyncio.wait_for", side_effect=_mock_wait_for):
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        mock_client.list_resource_with_version.assert_called_once()

    async def test_event_empty_stream_closing_early_backs_off_and_raises_issue(
        self, coord_warning, mock_client
    ):
        """An events stream that closes at once without events is a failure.

        This is the exact shape of issue #431 on the events watch: the loop
        must back off and surface the repair issue instead of reconnecting
        in a tight loop with the same resourceVersion.
        """
        mock_client.list_resource_with_version.return_value = ([], "100")

        stream_count = 0

        async def _empty_stream(url, rv):
            nonlocal stream_count
            stream_count += 1
            if stream_count > WATCH_MAX_FAILURE_STREAK:
                coord_warning._watch_stop_event.set()
            return
            yield

        mock_client.watch_stream = _empty_stream

        waits, created = [], []

        async def _wait_for(coro, timeout):
            waits.append(timeout)
            raise TimeoutError

        with (
            patch("asyncio.wait_for", side_effect=_wait_for),
            patch(
                "custom_components.kubernetes.coordinator.ir.async_create_issue",
                side_effect=lambda *a, **k: created.append(a),
            ),
            patch("custom_components.kubernetes.coordinator.ir.async_delete_issue"),
        ):
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )

        assert len(waits) == WATCH_MAX_FAILURE_STREAK
        assert waits[0] >= DEFAULT_WATCH_RECONNECT_DELAY
        assert any("watch_connection_failing" in str(a) for a in created)

    async def test_event_stop_check_before_dispatch(self, coord_warning, mock_client):
        """Stop event set before iteration of stream prevents dispatch."""
        mock_client.list_resource_with_version.return_value = ([], "100")

        async def _stream_with_stop(url, rv):
            coord_warning._watch_stop_event.set()
            yield {
                "type": "ADDED",
                "object": {
                    "type": "Warning",
                    "reason": "OOMKilling",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                        "namespace": "default",
                    },
                    "message": "oom",
                    "metadata": {"resourceVersion": "101", "namespace": "default"},
                },
            }

        mock_client.watch_stream = _stream_with_stop

        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            await coord_warning._run_event_watch_loop(
                "https://test-cluster.example.com:6443/api/v1/events"
            )
            mock_send.assert_not_called()

    async def test_dispatch_event_namespace_fallback_from_metadata(self, coord_warning):
        """When involvedObject.namespace is absent, namespace falls back to metadata.namespace."""
        with patch(
            "custom_components.kubernetes.coordinator.async_dispatcher_send"
        ) as mock_send:
            coord_warning._dispatch_event(
                {
                    "type": "Warning",
                    "reason": "Evicted",
                    "involvedObject": {
                        "kind": "Pod",
                        "name": "p",
                    },
                    "metadata": {"namespace": "ns-from-meta"},
                    "message": "evicted",
                }
            )
            mock_send.assert_called_once()
            _hass, _signal, payload = mock_send.call_args[0]
            assert payload["namespace"] == "ns-from-meta"


class TestSameNameDifferentNamespace:
    """Regression tests for #302: same-named workloads across namespaces must not collide."""

    async def test_statefulsets_same_name_different_namespace_both_kept(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Two StatefulSets both named 'bot' in different namespaces must both survive
        the poll cycle instead of one clobbering the other in coordinator.data."""
        mock_client.get_statefulsets.return_value = [
            {
                "name": "bot",
                "namespace": "c3po",
                "replicas": 10,
                "ready_replicas": 10,
                "current_replicas": 10,
                "updated_replicas": 10,
            },
            {
                "name": "bot",
                "namespace": "toothless",
                "replicas": 0,
                "ready_replicas": 0,
                "current_replicas": 0,
                "updated_replicas": 0,
            },
        ]

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert "c3po_bot" in result["statefulsets"]
        assert "toothless_bot" in result["statefulsets"]
        assert result["statefulsets"]["c3po_bot"]["replicas"] == 10
        assert result["statefulsets"]["toothless_bot"]["replicas"] == 0

        coordinator.data = result

        c3po_bot = coordinator.data["statefulsets"].get("c3po_bot")
        toothless_bot = coordinator.data["statefulsets"].get("toothless_bot")

        assert c3po_bot is not None
        assert c3po_bot["namespace"] == "c3po"
        assert c3po_bot["replicas"] == 10

        assert toothless_bot is not None
        assert toothless_bot["namespace"] == "toothless"
        assert toothless_bot["replicas"] == 0

    async def test_ingresses_same_name_different_namespace_both_kept(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Two Ingresses both named 'web' in different namespaces must both survive
        the poll cycle instead of one clobbering the other in coordinator.data."""
        mock_client.get_ingresses.return_value = [
            {"name": "web", "namespace": "default", "status": "Active"},
            {"name": "web", "namespace": "prod", "status": "Pending"},
        ]

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert "default_web" in result["ingresses"]
        assert "prod_web" in result["ingresses"]

        coordinator.data = result

        default_web = coordinator.data["ingresses"].get("default_web")
        prod_web = coordinator.data["ingresses"].get("prod_web")

        assert default_web is not None
        assert default_web["namespace"] == "default"
        assert default_web["status"] == "Active"

        assert prod_web is not None
        assert prod_web["namespace"] == "prod"
        assert prod_web["status"] == "Pending"

    async def test_services_same_name_different_namespace_both_kept(
        self, hass: HomeAssistant, coordinator, mock_client
    ):
        """Two Services both named 'web' in different namespaces must both survive
        the poll cycle instead of one clobbering the other in coordinator.data."""
        mock_client.get_services.return_value = [
            {"name": "web", "namespace": "default", "type": "ClusterIP"},
            {"name": "web", "namespace": "prod", "type": "NodePort"},
        ]

        mock_device_registry = MagicMock()
        mock_device_registry.async_get_device = MagicMock(return_value=None)
        mock_device_registry.async_get_or_create = MagicMock(return_value=MagicMock())

        with (
            patch(
                "custom_components.kubernetes.device.dr.async_get",
                return_value=mock_device_registry,
            ),
            patch(
                "custom_components.kubernetes.device.dr.async_entries_for_config_entry",
                return_value=[],
            ),
        ):
            result = await coordinator._async_update_data()

        assert "default_web" in result["services"]
        assert "prod_web" in result["services"]
        assert result["services"]["default_web"]["type"] == "ClusterIP"
        assert result["services"]["prod_web"]["type"] == "NodePort"

    async def test_apply_watch_event_updates_only_matching_namespace(self, coordinator):
        """A MODIFIED watch event for one namespace's deployment must update only
        that namespace's entry, leaving the same-named deployment in another
        namespace untouched."""
        coordinator.data = {
            "deployments": {
                "c3po_bot": {"name": "bot", "namespace": "c3po", "replicas": 10},
                "toothless_bot": {
                    "name": "bot",
                    "namespace": "toothless",
                    "replicas": 0,
                },
            },
        }
        coordinator.async_update_listeners = MagicMock()

        def parse_fn(obj: dict) -> dict:
            metadata = obj["metadata"]
            return {
                "name": metadata["name"],
                "namespace": metadata["namespace"],
                "replicas": 5,
            }

        obj = {
            "metadata": {
                "name": "bot",
                "namespace": "c3po",
                "resourceVersion": "42",
            }
        }

        coordinator._apply_watch_event("deployments", "MODIFIED", obj, parse_fn)

        assert coordinator.data["deployments"]["c3po_bot"]["replicas"] == 5
        assert coordinator.data["deployments"]["toothless_bot"]["replicas"] == 0


class TestDisabledResources:
    """Tests for the disabled_resources data-collection opt-out."""

    def _make_coordinator(
        self, hass: HomeAssistant, mock_client, disabled: list[str]
    ) -> KubernetesDataCoordinator:
        """Create a coordinator whose entry has the given disabled resources."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id="disabled-resources-entry",
            data={
                "cluster_name": "test-cluster",
                "host": "test-cluster.example.com",
                "port": 6443,
                "api_token": "test-token",
            },
            options={CONF_DISABLED_RESOURCES: disabled},
        )
        entry.add_to_hass(hass)
        with patch("homeassistant.helpers.frame.report_usage"):
            return KubernetesDataCoordinator(hass, entry, mock_client)

    async def test_fully_off_resources_skip_fetch(
        self, hass: HomeAssistant, mock_client
    ):
        """Fully-off resources are not fetched and their buckets stay empty."""
        coordinator = self._make_coordinator(
            hass,
            mock_client,
            [
                "pods",
                "daemonsets",
                "jobs",
                "ingresses",
                "services",
                "hpas",
                "httproutes",
                "certificates",
                "pvcs",
            ],
        )
        mock_client.get_pvcs_count.return_value = 5
        mock_client.get_daemonsets_count.return_value = 4
        mock_client.get_jobs_count.return_value = 2
        mock_client.get_ingresses_count.return_value = 3
        mock_client.get_services_count.return_value = 6

        data = await coordinator._async_update_data()

        mock_client.get_pods.assert_not_called()
        mock_client.get_daemonsets.assert_not_called()
        mock_client.get_jobs.assert_not_called()
        mock_client.get_ingresses.assert_not_called()
        mock_client.get_services.assert_not_called()
        mock_client.get_hpas.assert_not_called()
        mock_client.get_httproutes.assert_not_called()
        mock_client.get_certificates.assert_not_called()
        mock_client.get_pvcs.assert_not_called()
        mock_client.get_storage_classes.assert_not_called()
        assert data["certificates"] == {}
        assert data["pvcs"] == {}
        assert data["storageclasses"] == {}
        assert data["pvcs_count"] == 5
        assert data["pods"] == {}
        assert data["daemonsets"] == {}
        assert data["jobs"] == {}
        assert data["ingresses"] == {}
        assert data["services"] == {}
        assert data["hpas"] == {}
        assert data["httproutes"] == {}
        # Counts stay on by default and fall back to the cheap count endpoints
        mock_client.get_pods_count.assert_called_once()
        assert data["daemonsets_count"] == 4
        assert data["jobs_count"] == 2
        assert data["ingresses_count"] == 3
        assert data["services_count"] == 6

    async def test_sensors_off_resources_keep_fetch(
        self, hass: HomeAssistant, mock_client
    ):
        """Switch-bearing resources are still fetched when opted out."""
        coordinator = self._make_coordinator(
            hass, mock_client, ["nodes", "deployments", "statefulsets", "cronjobs"]
        )

        await coordinator._async_update_data()

        mock_client.get_nodes.assert_called_once()
        mock_client.get_deployments.assert_called_once()
        mock_client.get_statefulsets.assert_called_once()
        mock_client.get_cronjobs.assert_called_once()

    async def test_counts_disabled_skips_count_calls(
        self, hass: HomeAssistant, mock_client
    ):
        """With counts disabled, the count endpoints are never called."""
        coordinator = self._make_coordinator(hass, mock_client, ["counts"])
        mock_client.get_pods.return_value = [
            {"name": "p1", "namespace": "default"},
            {"name": "p2", "namespace": "default"},
        ]
        mock_client.get_nodes.return_value = [{"name": "n1"}]

        data = await coordinator._async_update_data()

        mock_client.get_pods_count.assert_not_called()
        mock_client.get_daemonsets_count.assert_not_called()
        assert data["pods_count"] == 2
        assert data["nodes_count"] == 1

    async def test_pods_and_counts_disabled_probes_explicitly(
        self, hass: HomeAssistant, mock_client
    ):
        """Without any pod call, the reauth probe must run explicitly."""
        coordinator = self._make_coordinator(hass, mock_client, ["pods", "counts"])
        mock_client.is_cluster_healthy = AsyncMock(return_value=True)

        data = await coordinator._async_update_data()

        mock_client.get_pods.assert_not_called()
        mock_client.get_pods_count.assert_not_called()
        mock_client.is_cluster_healthy.assert_called_once()
        assert data["pods_count"] == 0

    async def test_pods_count_follows_parsed_list_when_pods_fetched(
        self, hass: HomeAssistant, mock_client
    ):
        """With pods fetched, pods_count is len(pods), not the raw count endpoint.

        The raw count still includes Job-owned pods that the parser drops, and
        the watch path uses len(data["pods"]) — using the same source here
        keeps the count sensor from oscillating between polls and watch events.
        """
        coordinator = self._make_coordinator(hass, mock_client, [])
        mock_client.get_pods.return_value = [
            {"name": "p1", "namespace": "default"},
            {"name": "p2", "namespace": "default"},
        ]
        mock_client.get_pods_count.return_value = 5

        data = await coordinator._async_update_data()

        mock_client.get_pods_count.assert_not_called()
        assert data["pods_count"] == 2

    async def test_metrics_disabled_skips_metrics_api(
        self, hass: HomeAssistant, mock_client
    ):
        """Metrics opt-out skips the Metrics API, enrichment and the repair issue."""
        coordinator = self._make_coordinator(hass, mock_client, ["metrics"])
        mock_client.get_nodes.return_value = [{"name": "n1"}]
        mock_client.get_deployments.return_value = [{"name": "d", "namespace": "x"}]

        await coordinator._async_update_data()

        mock_client.get_node_metrics.assert_not_called()
        mock_client.enrich_workloads_with_metrics.assert_not_awaited()
        mock_client.get_deployments.assert_called_once_with()
        mock_client.get_statefulsets.assert_called_once_with()
        # Nodes exist and metrics are empty, but the issue must not be raised
        # because metrics were deliberately disabled.
        assert coordinator._metrics_issue_active is False

    async def test_metrics_enabled_enriches_all_workloads_once(
        self, hass: HomeAssistant, mock_client
    ):
        """Default (nothing disabled) enriches deployments, statefulsets and daemonsets once."""
        coordinator = self._make_coordinator(hass, mock_client, [])
        dep = {"name": "d", "namespace": "x"}
        sts = {"name": "s", "namespace": "x"}
        ds = {"name": "ds", "namespace": "x"}
        mock_client.get_deployments.return_value = [dep]
        mock_client.get_statefulsets.return_value = [sts]
        mock_client.get_daemonsets.return_value = [ds]

        await coordinator._async_update_data()

        mock_client.get_deployments.assert_called_once_with()
        mock_client.get_statefulsets.assert_called_once_with()
        mock_client.enrich_workloads_with_metrics.assert_awaited_once()
        workloads = mock_client.enrich_workloads_with_metrics.await_args.args[0]
        assert dep in workloads
        assert sts in workloads
        assert ds in workloads
        mock_client.get_node_metrics.assert_called_once()

    async def test_metrics_enabled_without_workloads_skips_enrichment(
        self, hass: HomeAssistant, mock_client
    ):
        """No workloads means no pods + metrics fetch."""
        coordinator = self._make_coordinator(hass, mock_client, [])

        await coordinator._async_update_data()

        mock_client.enrich_workloads_with_metrics.assert_not_awaited()

    async def test_one_pods_list_and_one_metrics_fetch_per_poll(
        self, hass: HomeAssistant, mock_client
    ):
        """A poll lists pods once, fetches pod metrics once and shares both."""
        coordinator = self._make_coordinator(hass, mock_client, [])
        dep = {"name": "d", "namespace": "x"}
        mock_client.get_deployments.return_value = [dep]
        mock_client.get_pods.return_value = [
            {"name": "p1", "namespace": "x"},
            {"name": "p2", "namespace": "x"},
        ]
        metrics = {"x/p1": {"cpu": 120.0, "memory": 256.0}}
        mock_client.get_pod_metrics.return_value = metrics

        data = await coordinator._async_update_data()

        mock_client.get_pods.assert_awaited_once()
        mock_client.get_pod_metrics.assert_awaited_once()
        mock_client.enrich_workloads_with_metrics.assert_awaited_once()
        call = mock_client.enrich_workloads_with_metrics.await_args
        assert call.kwargs["metrics"] is metrics
        assert call.kwargs["pods"] is mock_client.get_pods.return_value
        assert data["pod_metrics_available"] is True
        assert data["pods"]["x_p1"]["cpu_usage"] == 120.0
        assert data["pods"]["x_p1"]["memory_usage"] == 256.0
        # A pod without a metrics entry carries no usage keys at all.
        assert "cpu_usage" not in data["pods"]["x_p2"]
        assert "memory_usage" not in data["pods"]["x_p2"]

    async def test_no_pod_metrics_marks_unavailable(
        self, hass: HomeAssistant, mock_client
    ):
        """An empty metrics result (no metrics-server) clears the flag."""
        coordinator = self._make_coordinator(hass, mock_client, [])
        mock_client.get_pods.return_value = [{"name": "p1", "namespace": "x"}]

        data = await coordinator._async_update_data()

        assert data["pod_metrics_available"] is False
        assert "cpu_usage" not in data["pods"]["x_p1"]

    async def test_pods_disabled_workloads_list_their_own_pods(
        self, hass: HomeAssistant, mock_client
    ):
        """With pods off the bucket is empty, so the client lists pods itself."""
        coordinator = self._make_coordinator(hass, mock_client, ["pods"])
        mock_client.get_deployments.return_value = [{"name": "d", "namespace": "x"}]
        metrics = {"x/p1": {"cpu": 1.0, "memory": 2.0}}
        mock_client.get_pod_metrics.return_value = metrics

        data = await coordinator._async_update_data()

        mock_client.get_pods.assert_not_called()
        call = mock_client.enrich_workloads_with_metrics.await_args
        assert call.kwargs["pods"] is None
        assert call.kwargs["metrics"] is metrics
        assert data["pods"] == {}
        assert data["pod_metrics_available"] is True

    async def test_metrics_disabled_leaves_pod_usage_unset(
        self, hass: HomeAssistant, mock_client
    ):
        """Metrics opt-out skips the pod-metrics fetch and sets no usage keys."""
        coordinator = self._make_coordinator(hass, mock_client, ["metrics"])
        mock_client.get_pods.return_value = [{"name": "p1", "namespace": "x"}]

        data = await coordinator._async_update_data()

        mock_client.get_pod_metrics.assert_not_called()
        assert data["pod_metrics_available"] is False
        assert "cpu_usage" not in data["pods"]["x_p1"]

    async def test_pod_modified_event_keeps_usage(
        self, hass: HomeAssistant, mock_client
    ):
        """A watch MODIFIED event keeps the poll-time per-pod usage."""
        coordinator = self._make_coordinator(hass, mock_client, [])
        coordinator.async_update_listeners = MagicMock()
        coordinator.data = {
            "pods": {
                "x_p1": {
                    "name": "p1",
                    "namespace": "x",
                    "phase": "Pending",
                    "cpu_usage": 120.0,
                    "memory_usage": 256.0,
                }
            }
        }
        mock_client._parse_pod_item.return_value = {
            "name": "p1",
            "namespace": "x",
            "phase": "Running",
        }

        coordinator._apply_watch_event(
            "pods",
            "MODIFIED",
            {"metadata": {"name": "p1", "namespace": "x"}},
            mock_client._parse_pod_item,
        )

        pod = coordinator.data["pods"]["x_p1"]
        assert pod["phase"] == "Running"
        assert pod["cpu_usage"] == 120.0
        assert pod["memory_usage"] == 256.0

    async def test_watch_configs_skip_fully_off_resources(
        self, hass: HomeAssistant, mock_client
    ):
        """Fully-off resources get no watch stream; sensors-off ones keep it."""
        coordinator = self._make_coordinator(
            hass,
            mock_client,
            [
                "pods",
                "daemonsets",
                "jobs",
                "ingresses",
                "services",
                "hpas",
                "httproutes",
                "certificates",
                "pvcs",
                "deployments",
                "nodes",
            ],
        )
        mock_client.monitor_all_namespaces = True

        configs = coordinator._build_watch_configs("https://host:6443")
        resource_types = [rt for rt, _, _ in configs]

        assert "pods" not in resource_types
        assert "daemonsets" not in resource_types
        assert "jobs" not in resource_types
        assert "ingresses" not in resource_types
        assert "services" not in resource_types
        assert "hpas" not in resource_types
        assert "httproutes" not in resource_types
        assert "certificates" not in resource_types
        assert "pvcs" not in resource_types
        assert "storageclasses" not in resource_types
        # Sensors-off resources keep their watch (switches consume the data)
        assert "deployments" in resource_types
        assert "nodes" in resource_types
        assert "statefulsets" in resource_types
        assert "cronjobs" in resource_types

    @pytest.mark.parametrize(
        ("disabled", "expected_present"),
        [([], True), (["metrics"], False), (["nodes"], False)],
    )
    async def test_node_usage_ids_gated_by_nodes_and_metrics(
        self, hass: HomeAssistant, mock_client, disabled, expected_present
    ):
        """All four node usage ids are expected only when neither gate is off."""
        coordinator = self._make_coordinator(hass, mock_client, disabled)
        expected = coordinator._build_expected_unique_ids(
            {"nodes": {"n1": {"name": "n1"}}}
        )
        eid = coordinator.config_entry.entry_id
        for metric in ("cpu", "memory", "cpu_percent", "memory_percent"):
            assert (f"{eid}_node_n1_{metric}" in expected) is expected_present

    async def test_expected_unique_ids_respect_disabled(
        self, hass: HomeAssistant, mock_client
    ):
        """Sensor unique_ids drop out of the expected set; switches survive."""
        coordinator = self._make_coordinator(
            hass, mock_client, ["nodes", "deployments", "cronjobs", "metrics", "counts"]
        )
        current = {
            "nodes": {"n1": {"name": "n1"}},
            "deployments": {"default_web": {"name": "web", "namespace": "default"}},
            "statefulsets": {"default_db": {"name": "db", "namespace": "default"}},
            "daemonsets": {"default_ds": {"name": "ds", "namespace": "default"}},
            "cronjobs": {"default_cj": {"name": "cj", "namespace": "default"}},
        }

        expected = coordinator._build_expected_unique_ids(current)
        eid = coordinator.config_entry.entry_id

        # Switches survive their category's opt-out
        assert f"{eid}_node_n1_schedulable" in expected
        assert f"{eid}_default_web_deployment" in expected
        assert f"{eid}_default_cj_cronjob" in expected
        # Sensors of disabled categories are no longer expected
        assert f"{eid}_node_n1" not in expected
        assert f"{eid}_node_n1_memory_pressure" not in expected
        assert f"{eid}_node_n1_ready" not in expected
        assert f"{eid}_nodes_under_pressure" not in expected
        # Alert sensors whose inputs are still (partly) enabled stay
        assert f"{eid}_problem_pods" in expected
        assert f"{eid}_degraded_workloads" in expected
        assert f"{eid}_default_web_deployment_status" not in expected
        assert f"{eid}_default_web_deployment_cpu" not in expected
        assert f"{eid}_default_web_deployment_replicas" not in expected
        assert f"{eid}_cronjob_default_cj" not in expected
        assert f"{eid}_pods_count" not in expected
        assert f"{eid}_nodes_count" not in expected
        # Statefulsets stay enabled: status kept, metric sensors dropped
        # because metrics are disabled
        assert f"{eid}_default_db_statefulset_status" in expected
        assert f"{eid}_default_db_statefulset_replicas" in expected
        assert f"{eid}_default_db_statefulset_cpu" not in expected
        assert f"{eid}_default_db_statefulset_memory" not in expected
        # DaemonSet status sensor stays, metric sensors dropped
        assert f"{eid}_daemonset_default_ds" in expected
        assert f"{eid}_default_ds_daemonset_cpu" not in expected
        assert f"{eid}_default_ds_daemonset_memory" not in expected

    async def test_expected_unique_ids_all_enabled_unchanged(
        self, hass: HomeAssistant, mock_client
    ):
        """With nothing disabled, the expected set includes all sensors."""
        coordinator = self._make_coordinator(hass, mock_client, [])
        current = {
            "nodes": {"n1": {"name": "n1"}},
            "deployments": {"default_web": {"name": "web", "namespace": "default"}},
            "daemonsets": {"default_ds": {"name": "ds", "namespace": "default"}},
        }

        expected = coordinator._build_expected_unique_ids(current)
        eid = coordinator.config_entry.entry_id

        assert f"{eid}_daemonset_default_ds" in expected
        assert f"{eid}_default_ds_daemonset_cpu" in expected
        assert f"{eid}_default_ds_daemonset_memory" in expected
        assert f"{eid}_node_n1" in expected
        assert f"{eid}_node_n1_memory_pressure" in expected
        assert f"{eid}_node_n1_ready" in expected
        assert f"{eid}_default_web_deployment_status" in expected
        assert f"{eid}_default_web_deployment_replicas" in expected
        assert f"{eid}_default_web_deployment_cpu" in expected
        assert f"{eid}_pods_count" in expected
        for suffix in (
            "degraded_workloads",
            "problem_pods",
            "restarting_pods",
            "nodes_under_pressure",
            "failed_jobs",
            "certificate_problems",
            "pvc_problems",
            "pvcs_count",
        ):
            assert f"{eid}_{suffix}" in expected

    async def test_expected_unique_ids_alert_sensors_disabled(
        self, hass: HomeAssistant, mock_client
    ):
        """Alert sensors drop out once every input category is disabled."""
        coordinator = self._make_coordinator(
            hass,
            mock_client,
            ["pods", "deployments", "statefulsets", "daemonsets", "jobs"],
        )

        expected = coordinator._build_expected_unique_ids({})
        eid = coordinator.config_entry.entry_id

        assert f"{eid}_degraded_workloads" not in expected
        assert f"{eid}_problem_pods" not in expected
        assert f"{eid}_restarting_pods" not in expected
        assert f"{eid}_failed_jobs" not in expected
        assert f"{eid}_nodes_under_pressure" in expected
        # Gated by its own category only, never by the fetch result
        assert f"{eid}_certificate_problems" in expected

    async def test_expected_unique_ids_certificate_problems_disabled(
        self, hass: HomeAssistant, mock_client
    ):
        """Disabling Certificates drops the Certificate Problems sensor."""
        coordinator = self._make_coordinator(hass, mock_client, ["certificates"])

        expected = coordinator._build_expected_unique_ids({})

        eid = coordinator.config_entry.entry_id
        assert f"{eid}_certificate_problems" not in expected

    async def test_expected_unique_ids_pvcs_disabled(
        self, hass: HomeAssistant, mock_client
    ):
        """Disabling PVCs drops the PVC Problems sensor; the count stays."""
        coordinator = self._make_coordinator(hass, mock_client, ["pvcs"])

        expected = coordinator._build_expected_unique_ids({})

        eid = coordinator.config_entry.entry_id
        assert f"{eid}_pvc_problems" not in expected
        assert f"{eid}_pvcs_count" in expected


class TestFetchHpas:
    """HPA detection must not take the whole poll down on a missing RBAC rule."""

    async def test_forbidden_means_no_hpas(self, coordinator, mock_client, caplog):
        """HTTP 403 yields an empty bucket and warns once, not every poll."""
        mock_client.get_hpas.side_effect = KubernetesApiError("forbidden", 403)

        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data["hpas"] == {}
        assert caplog.text.count("HorizontalPodAutoscalers is forbidden") == 1

    async def test_recovery_rearms_warning(self, coordinator, mock_client, caplog):
        """A successful list clears the flag, so a later 403 warns again."""
        forbidden = KubernetesApiError("forbidden", 403)
        hpa = {"name": "web-hpa", "namespace": "default"}
        mock_client.get_hpas.side_effect = [forbidden, [hpa], forbidden]

        await coordinator._async_update_data()
        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data["hpas"] == {"default_web-hpa": hpa}
        assert caplog.text.count("HorizontalPodAutoscalers is forbidden") == 2

    async def test_other_errors_fail_the_poll(self, coordinator, mock_client):
        """Any other failure still raises, like every other fetch."""
        mock_client.auth_failed = False
        mock_client.is_cluster_healthy = AsyncMock(return_value=True)
        mock_client.get_hpas.side_effect = KubernetesApiError("boom", 500)

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


class TestFetchHttproutes:
    """The HTTPRoute fetch is best-effort and never fails the poll."""

    @pytest.mark.parametrize(
        ("status", "message", "level"),
        [
            (403, "Listing HTTPRoutes is forbidden", "WARNING"),
            (404, "Gateway API is not installed", "INFO"),
        ],
    )
    async def test_forbidden_or_missing_crd_means_no_httproutes(
        self, coordinator, mock_client, caplog, status, message, level
    ):
        """403 (RBAC) or 404 (CRD absent) yields an empty bucket and logs
        once per episode — a missing CRD only at INFO."""
        caplog.set_level("INFO")
        mock_client.get_httproutes.side_effect = KubernetesApiError("boom", status)

        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data["httproutes"] == {}
        records = [r for r in caplog.records if message in r.message]
        assert [r.levelname for r in records] == [level]

    async def test_recovery_rearms_warning(self, coordinator, mock_client, caplog):
        """A successful list ends the episode, so a later 403 warns again."""
        forbidden = KubernetesApiError("forbidden", 403)
        httproute = {"name": "web", "namespace": "default"}
        mock_client.get_httproutes.side_effect = [forbidden, [httproute], forbidden]

        await coordinator._async_update_data()
        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data["httproutes"] == {"default_web": httproute}
        assert caplog.text.count("Listing HTTPRoutes is forbidden") == 2

    @pytest.mark.parametrize(
        "error", [KubernetesApiError("boom", 503), TimeoutError("slow")]
    )
    async def test_other_errors_keep_previous_bucket(
        self, coordinator, mock_client, error
    ):
        """A transient failure neither fails the poll nor drops the routes."""
        httproute = {"name": "web", "namespace": "default"}
        mock_client.get_httproutes.side_effect = [[httproute], error]

        coordinator.data = await coordinator._async_update_data()
        data = await coordinator._async_update_data()

        assert data["httproutes"] == {"default_web": httproute}

    async def test_error_on_first_poll_means_empty_bucket(
        self, coordinator, mock_client
    ):
        """With no previous data a transient failure yields an empty bucket."""
        mock_client.get_httproutes.side_effect = KubernetesApiError("boom", 500)

        data = await coordinator._async_update_data()

        assert data["httproutes"] == {}

    async def test_success_populates_bucket(self, coordinator, mock_client):
        """A successful list is keyed the same as every other namespaced bucket."""
        httproute = {"name": "web", "namespace": "default"}
        mock_client.get_httproutes.return_value = [httproute]

        data = await coordinator._async_update_data()

        assert data["httproutes"] == {"default_web": httproute}


class TestFetchCertificates:
    """cert-manager Certificates share the best-effort optional-CRD fetch."""

    @pytest.mark.parametrize(
        ("status", "message", "level"),
        [
            (403, "Listing Certificates is forbidden", "WARNING"),
            (404, "cert-manager is not installed", "INFO"),
        ],
    )
    async def test_forbidden_or_missing_crd(
        self, coordinator, mock_client, caplog, status, message, level
    ):
        """403/404 yield an empty bucket and log once per episode, while the
        Certificate Problems sensor stays expected."""
        caplog.set_level("INFO")
        mock_client.get_certificates.side_effect = KubernetesApiError("boom", status)

        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data["certificates"] == {}
        expected = coordinator._build_expected_unique_ids(data)
        assert f"{coordinator.config_entry.entry_id}_certificate_problems" in expected
        records = [r for r in caplog.records if message in r.message]
        assert [r.levelname for r in records] == [level]

    async def test_success_populates_bucket(self, coordinator, mock_client):
        """A successful list is keyed like every other namespaced bucket."""
        cert = {"name": "web-tls", "namespace": "default"}
        mock_client.get_certificates.return_value = [cert]

        data = await coordinator._async_update_data()

        assert data["certificates"] == {"default_web-tls": cert}

    async def test_transient_error_keeps_bucket(self, coordinator, mock_client):
        """Any other failure keeps the previous certificates."""
        cert = {"name": "web-tls", "namespace": "default"}
        mock_client.get_certificates.side_effect = [
            [cert],
            KubernetesApiError("boom", 503),
        ]

        coordinator.data = await coordinator._async_update_data()
        data = await coordinator._async_update_data()

        assert data["certificates"] == {"default_web-tls": cert}


class TestFetchPvcs:
    """PVCs and StorageClasses share the best-effort fetch (old RBAC: 403)."""

    @pytest.mark.parametrize(
        ("method", "bucket", "message"),
        [
            (
                "get_pvcs",
                "pvcs",
                "disable PersistentVolumeClaims in the options",
            ),
            (
                "get_storage_classes",
                "storageclasses",
                "disable PersistentVolumeClaims in the options",
            ),
        ],
    )
    async def test_forbidden_yields_empty_bucket(
        self, coordinator, mock_client, caplog, method, bucket, message
    ):
        """A 403 empties the bucket and warns once, naming the PVC opt-out."""
        getattr(mock_client, method).side_effect = KubernetesApiError("no", 403)

        data = await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert data[bucket] == {}
        expected = coordinator._build_expected_unique_ids(data)
        assert f"{coordinator.config_entry.entry_id}_pvc_problems" in expected
        records = [r for r in caplog.records if message in r.message]
        assert [r.levelname for r in records] == ["WARNING"]

    async def test_success_populates_buckets(self, coordinator, mock_client):
        """PVCs are keyed by namespace and name, StorageClasses by name."""
        pvc = {"name": "data", "namespace": "default"}
        sc = {"name": "fast"}
        mock_client.get_pvcs.return_value = [pvc]
        mock_client.get_storage_classes.return_value = [sc]

        data = await coordinator._async_update_data()

        assert data["pvcs"] == {"default_data": pvc}
        assert data["storageclasses"] == {"fast": sc}
        mock_client.get_pvcs_count.assert_not_called()


class TestPvcsCountDisabled:
    """With PVCs disabled the count is best-effort on a 403 only."""

    @pytest.fixture
    def coordinator(self, hass: HomeAssistant, make_config_entry, mock_client):
        entry = make_config_entry(options={CONF_DISABLED_RESOURCES: ["pvcs"]})
        with patch("homeassistant.helpers.frame.report_usage"):
            return KubernetesDataCoordinator(hass, entry, mock_client)

    async def test_forbidden_count_keeps_the_poll(self, coordinator, mock_client):
        """A 403 leaves out pvcs_count, so the sensor counts the empty bucket."""
        mock_client.get_pvcs_count.side_effect = KubernetesApiError("no", 403)

        data = await coordinator._async_update_data()

        assert "pvcs_count" not in data
        assert data["pvcs"] == {}

    async def test_other_count_errors_fail_the_poll(self, coordinator, mock_client):
        """Any other failure fails the poll like every count call."""
        mock_client.get_pvcs_count.side_effect = KubernetesApiError("boom", 500)

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


class TestStorageClassWatch:
    """StorageClasses are cluster-scoped: watch and relist key them by name."""

    async def test_watch_event_keys_by_name(self, coordinator, mock_client):
        coordinator.data = {"storageclasses": {}}
        coordinator.async_update_listeners = MagicMock()
        parse = MagicMock(return_value={"name": "fast"})

        coordinator._apply_watch_event(
            "storageclasses", "ADDED", {"metadata": {"name": "fast"}}, parse
        )

        assert coordinator.data["storageclasses"] == {"fast": {"name": "fast"}}

    async def test_relist_keys_by_name_and_keeps_unparsable(
        self, coordinator, mock_client
    ):
        coordinator.data = {"storageclasses": {"old": {"name": "old"}}}

        def parse(item):
            if item["metadata"]["name"] == "old":
                raise ValueError("bad")
            return {"name": item["metadata"]["name"]}

        coordinator._populate_from_list(
            "storageclasses",
            [{"metadata": {"name": "fast"}}, {"metadata": {"name": "old"}}],
            parse,
        )

        assert set(coordinator.data["storageclasses"]) == {"fast", "old"}


class TestDiscoveryKeys:
    """Tests for the discovery_keys helper."""

    def test_none_and_empty(self):
        """No data yields no keys."""
        assert discovery_keys(None) == frozenset()
        assert discovery_keys({}) == frozenset()

    def test_collects_bucket_keys(self):
        """Keys are paired with their bucket; other buckets are ignored."""
        data = {
            "nodes": {"n1": {}},
            "pods": {"ns_p": {}},
            "jobs": {},
            "hpas": {"ns_h": {}},
            "services": {"ns_s": {}},
            "deployments": None,
        }
        assert discovery_keys(data) == {("nodes", "n1"), ("pods", "ns_p")}


class TestGetHpaFor:
    """Tests for the get_hpa_for reverse lookup."""

    def test_lookup(self):
        """The HPA is found by its scaleTargetRef kind, namespace and name."""
        hpa = {
            "name": "web-hpa",
            "namespace": "default",
            "target_kind": "Deployment",
            "target_name": "web",
        }
        data = {"hpas": {"default_web-hpa": hpa}}

        assert get_hpa_for(data, "Deployment", "default", "web") is hpa
        # Kind, namespace and name must all match
        assert get_hpa_for(data, "StatefulSet", "default", "web") is None
        assert get_hpa_for(data, "Deployment", "prod", "web") is None
        assert get_hpa_for(data, "Deployment", "default", "api") is None

    def test_no_data(self):
        """Missing bucket or data yields None."""
        assert get_hpa_for({}, "Deployment", "default", "web") is None
        assert get_hpa_for(None, "Deployment", "default", "web") is None


class TestHpaAttributes:
    """Tests for the hpa_attributes helper."""

    def test_managed(self):
        """An HPA yields its name and bounds."""
        hpa = {"name": "web-hpa", "min_replicas": 2, "max_replicas": 5}
        assert hpa_attributes(hpa) == {
            "hpa_managed": True,
            "hpa_name": "web-hpa",
            "hpa_min_replicas": 2,
            "hpa_max_replicas": 5,
        }

    def test_unmanaged(self):
        """No HPA yields hpa_managed False and empty fields."""
        assert hpa_attributes(None) == {
            "hpa_managed": False,
            "hpa_name": None,
            "hpa_min_replicas": None,
            "hpa_max_replicas": None,
        }
