"""Tests for the Kubernetes WebSocket API module."""

import logging
from typing import ClassVar
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.kubernetes.alerts import build_alerts
from custom_components.kubernetes.const import DOMAIN, SIGNAL_COORDINATOR_UPDATED
from custom_components.kubernetes.coordinator import KubernetesEntryData
from custom_components.kubernetes.kubernetes_client import KubernetesApiError
from custom_components.kubernetes.websocket_api import (
    _build_cluster_overview,
    _build_namespace_breakdown,
    _get_cluster_overview_data,
    _get_config_list_data,
    _get_coordinator,
    _get_workloads_list_data,
    _list_data,
    async_register_websocket_commands,
)


@pytest.fixture
def sample_coordinator_data():
    """Sample coordinator data for testing."""
    return {
        "deployments": {
            "default_nginx": {
                "name": "nginx",
                "namespace": "default",
                "replicas": 3,
                "available_replicas": 3,
                "ready_replicas": 3,
            },
            "production_api": {
                "name": "api",
                "namespace": "production",
                "replicas": 2,
                "available_replicas": 1,
                "ready_replicas": 1,
            },
        },
        "statefulsets": {
            "default_postgres": {
                "name": "postgres",
                "namespace": "default",
                "replicas": 1,
                "available_replicas": 1,
                "ready_replicas": 1,
            },
        },
        "daemonsets": {
            "kube-system_fluentd": {
                "name": "fluentd",
                "namespace": "kube-system",
                "desired_number_scheduled": 3,
                "current_number_scheduled": 3,
                "number_ready": 3,
                "number_available": 3,
            },
        },
        "cronjobs": {
            "default_backup": {
                "name": "backup",
                "namespace": "default",
            },
        },
        "jobs": {
            "production_migration": {
                "name": "migration",
                "namespace": "production",
            },
        },
        "nodes": {
            "node-1": {
                "name": "node-1",
                "status": "Ready",
                "memory_pressure": False,
                "disk_pressure": False,
                "pid_pressure": False,
                "network_unavailable": False,
            },
            "node-2": {
                "name": "node-2",
                "status": "Ready",
                "memory_pressure": True,
                "disk_pressure": False,
                "pid_pressure": False,
                "network_unavailable": False,
            },
        },
        "pods": {
            "default_nginx-abc123": {
                "name": "nginx-abc123",
                "namespace": "default",
                "phase": "Running",
            },
            "default_nginx-def456": {
                "name": "nginx-def456",
                "namespace": "default",
                "phase": "Running",
            },
            "production_api-xyz789": {
                "name": "api-xyz789",
                "namespace": "production",
                "phase": "Failed",
            },
        },
        "ingresses": {
            "default_my-ingress": {
                "name": "my-ingress",
                "namespace": "default",
                "ingress_class": "nginx",
                "rules": [],
                "tls_hosts": [],
                "urls": [],
                "creation_timestamp": "2024-01-01T00:00:00Z",
            },
        },
        "services": {
            "default_my-service": {
                "name": "my-service",
                "namespace": "default",
                "type": "ClusterIP",
                "cluster_ip": "10.0.0.1",
                "external_ips": [],
                "ports": [],
                "urls": [],
                "creation_timestamp": "2024-01-01T00:00:00Z",
            },
            "production_api-svc": {
                "name": "api-svc",
                "namespace": "production",
                "type": "LoadBalancer",
                "cluster_ip": "10.0.0.2",
                "external_ips": ["1.2.3.4"],
                "ports": [],
                "urls": [],
                "creation_timestamp": "2024-01-01T00:00:00Z",
            },
        },
        "pods_count": 3,
        "nodes_count": 2,
        "server_version": "v1.36.2+k3s1",
        "last_update": 1700000000.0,
    }


@pytest.fixture
def mock_hass():
    """Bare hass double: the unit tests below only stub ``config_entries``."""
    hass = MagicMock(spec=HomeAssistant)
    hass.config_entries = MagicMock()
    return hass


def _make_coordinator(data, last_update_success=True):
    """Create a mock coordinator with the given data."""
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.last_update_success = last_update_success
    return coordinator


def _make_entry(entry_id, coordinator, config=None, options=None):
    """Create a mock config entry carrying KubernetesEntryData."""
    entry = MagicMock()
    entry.entry_id = entry_id
    entry.options = options if options is not None else {}
    entry.runtime_data = KubernetesEntryData(
        config=config if config is not None else {},
        client=MagicMock(),
        coordinator=coordinator,
    )
    return entry


def _load_entries(mock_hass, *entries):
    """Install the given entries as the loaded Kubernetes config entries."""
    mock_hass.config_entries.async_loaded_entries.return_value = list(entries)


@pytest.fixture
def add_loaded_client_entry(add_loaded_entry):
    """Factory: add a real LOADED config entry whose coordinator wraps a client.

    Used by end-to-end WebSocket tests: ``websocket_delete_pod``,
    ``websocket_delete_job`` and ``websocket_suspend_cronjob`` are decorated
    with ``require_admin``/``websocket_command``/``async_response``, which
    turns them into scheduling wrappers that can't be awaited directly with a
    mock hass — they must be driven through a real WebSocket connection.
    """

    def _add(
        client: MagicMock,
        entry_id: str = "entry_1",
        options: dict | None = None,
    ) -> MagicMock:
        coordinator = MagicMock()
        coordinator.client = client
        coordinator.async_request_refresh = AsyncMock()
        add_loaded_entry(
            entry_id,
            config={"host": "test", "cluster_name": "test"},
            options=options,
            client=client,
            coordinator=coordinator,
        )
        return coordinator

    return _add


class TestGetCoordinator:
    """Tests for the _get_coordinator helper."""

    def test_skips_non_matching_entries(self, mock_hass):
        """Test the target entry is found behind a non-matching one."""
        other = _make_entry("entry-other", _make_coordinator({}))
        target_coordinator = _make_coordinator({})
        target = _make_entry("entry-target", target_coordinator)
        _load_entries(mock_hass, other, target)

        assert _get_coordinator(mock_hass, "entry-target") is target_coordinator


class TestAsyncRegisterWebsocketCommands:
    """Tests for WS command registration."""

    def test_registers_commands(self, mock_hass):
        """Test that WS commands are registered."""
        with patch(
            "custom_components.kubernetes.websocket_api.websocket_api"
        ) as mock_ws_api:
            async_register_websocket_commands(mock_hass)
            assert mock_ws_api.async_register_command.call_count == 18


class TestWebsocketClusterOverview:
    """Tests for the kubernetes/cluster/overview command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty clusters list when no entries are loaded."""
        _load_entries(mock_hass)

        result = _get_cluster_overview_data(mock_hass)

        assert result == {"clusters": []}

    def test_returns_single_cluster_data(self, mock_hass, sample_coordinator_data):
        """Test returns data for a single cluster."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _get_cluster_overview_data(mock_hass)

        assert len(result["clusters"]) == 1

        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry_1"
        assert cluster["cluster_name"] == "test-cluster"
        assert cluster["healthy"] is True
        assert cluster["server_version"] == "v1.36.2+k3s1"
        assert cluster["counts"]["pods"] == 3
        assert cluster["counts"]["nodes"] == 2
        assert cluster["counts"]["deployments"] == 2
        assert cluster["counts"]["statefulsets"] == 1
        assert cluster["counts"]["daemonsets"] == 1
        assert cluster["counts"]["cronjobs"] == 1
        assert cluster["counts"]["jobs"] == 1
        assert cluster["counts"]["ingresses"] == 1
        assert cluster["counts"]["services"] == 2

    def test_multi_cluster_aggregation(self, mock_hass, sample_coordinator_data):
        """Test aggregates data from multiple config entries."""
        coordinator_1 = _make_coordinator(sample_coordinator_data)
        coordinator_2 = _make_coordinator(
            {
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "nodes": {},
                "pods": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 1700000001.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator_1, {"cluster_name": "cluster-a"}),
            _make_entry("entry_2", coordinator_2, {"cluster_name": "cluster-b"}),
        )

        result = _get_cluster_overview_data(mock_hass)

        assert len(result["clusters"]) == 2
        names = {c["cluster_name"] for c in result["clusters"]}
        assert names == {"cluster-a", "cluster-b"}

    def test_handles_none_coordinator_data(self, mock_hass):
        """Test handles coordinator with None data gracefully."""
        coordinator = _make_coordinator(None)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _get_cluster_overview_data(mock_hass)

        cluster = result["clusters"][0]
        assert cluster["healthy"] is None
        assert cluster["server_version"] is None
        assert cluster["counts"]["pods"] == 0
        assert cluster["counts"]["nodes"] == 0
        assert cluster["namespaces"] == {}


class TestBuildClusterOverview:
    """Tests for the _build_cluster_overview helper."""

    def test_with_none_data(self):
        """Test building overview when coordinator data is None."""
        coordinator = _make_coordinator(None)
        result = _build_cluster_overview(
            "entry_1", {"cluster_name": "test"}, coordinator
        )

        assert result["entry_id"] == "entry_1"
        assert result["cluster_name"] == "test"
        assert result["healthy"] is None
        assert result["counts"]["pods"] == 0

    def test_uses_default_cluster_name(self):
        """Test uses default cluster name when not in config."""
        coordinator = _make_coordinator(None)
        result = _build_cluster_overview("entry_1", {}, coordinator)

        assert result["cluster_name"] == "default"

    def test_healthy_from_last_update_success(self, sample_coordinator_data):
        """Test healthy field comes from coordinator.last_update_success."""
        coordinator = _make_coordinator(
            sample_coordinator_data, last_update_success=False
        )
        result = _build_cluster_overview(
            "entry_1", {"cluster_name": "test"}, coordinator
        )
        assert result["healthy"] is False

    def test_prefers_count_keys_over_empty_buckets(self):
        """A fully-disabled type leaves its bucket empty but stores
        ``{type}_count`` from the cheap count endpoint; the overview must
        show that number like the count sensors do, not 0."""
        coordinator = _make_coordinator(
            {
                "pods": {},
                "pods_count": 123,
                "daemonsets": {},
                "daemonsets_count": 7,
                "nodes": {"n1": {"name": "n1"}},
                "nodes_count": 5,
            }
        )
        result = _build_cluster_overview(
            "entry_1", {"cluster_name": "test"}, coordinator
        )
        assert result["counts"]["pods"] == 123
        assert result["counts"]["daemonsets"] == 7
        assert result["counts"]["nodes"] == 5
        assert result["counts"]["deployments"] == 0


class TestBuildNamespaceBreakdown:
    """Tests for _build_namespace_breakdown."""

    def test_empty_data(self):
        """Test with empty data dict."""
        result = _build_namespace_breakdown({})
        assert result == {}

    def test_groups_by_namespace(self, sample_coordinator_data):
        """Test resources are grouped correctly by namespace."""
        result = _build_namespace_breakdown(sample_coordinator_data)

        assert "default" in result
        assert "production" in result
        assert "kube-system" in result

        assert result["default"]["pods"] == 2
        assert result["default"]["deployments"] == 1
        assert result["default"]["statefulsets"] == 1
        assert result["default"]["cronjobs"] == 1
        assert result["default"]["ingresses"] == 1
        assert result["default"]["services"] == 1

        assert result["production"]["pods"] == 1
        assert result["production"]["deployments"] == 1
        assert result["production"]["jobs"] == 1
        assert result["production"]["services"] == 1

        assert result["kube-system"]["daemonsets"] == 1


class TestBuildAlerts:
    """Tests for build_alerts."""

    def test_empty_data(self):
        """Test with empty data."""
        result = build_alerts({})
        assert result["nodes_with_pressure"] == []
        assert result["degraded_workloads"] == []
        assert result["failed_pods"] == []

    def test_detects_node_pressure(self, sample_coordinator_data):
        """Test detects nodes with pressure conditions."""
        result = build_alerts(sample_coordinator_data)
        assert len(result["nodes_with_pressure"]) == 1
        assert result["nodes_with_pressure"][0]["name"] == "node-2"
        assert "memory_pressure" in result["nodes_with_pressure"][0]["conditions"]

    def test_detects_degraded_deployment(self, sample_coordinator_data):
        """Test detects deployments where available < desired."""
        result = build_alerts(sample_coordinator_data)
        degraded = result["degraded_workloads"]
        assert len(degraded) == 1
        assert degraded[0]["name"] == "api"
        assert degraded[0]["type"] == "Deployment"
        assert degraded[0]["ready"] == 1
        assert degraded[0]["desired"] == 2

    def test_detects_degraded_statefulset(self):
        """Test detects degraded statefulsets."""
        data = {
            "deployments": {},
            "statefulsets": {
                "db": {
                    "name": "db",
                    "namespace": "default",
                    "replicas": 3,
                    "ready_replicas": 1,
                },
            },
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["type"] == "StatefulSet"

    def test_detects_degraded_daemonset(self):
        """Test detects degraded daemonsets."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {
                "agent": {
                    "name": "agent",
                    "namespace": "kube-system",
                    "desired_number_scheduled": 3,
                    "number_available": 2,
                },
            },
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["type"] == "DaemonSet"

    def test_detects_failed_pods(self, sample_coordinator_data):
        """Test detects pods in Failed or Unknown phase."""
        result = build_alerts(sample_coordinator_data)
        assert len(result["failed_pods"]) == 1
        assert result["failed_pods"][0]["name"] == "api-xyz789"
        assert result["failed_pods"][0]["phase"] == "Failed"

    def test_detects_unknown_phase_pods(self):
        """Test detects pods in Unknown phase."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "default_stuck-pod": {
                    "name": "stuck-pod",
                    "namespace": "default",
                    "phase": "Unknown",
                },
            },
        }
        result = build_alerts(data)
        assert len(result["failed_pods"]) == 1
        assert result["failed_pods"][0]["phase"] == "Unknown"

    def test_no_alerts_for_healthy_cluster(self):
        """Test no alerts when everything is healthy."""
        data = {
            "deployments": {
                "app": {
                    "name": "app",
                    "namespace": "default",
                    "replicas": 2,
                    "available_replicas": 2,
                },
            },
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "node-1": {
                    "name": "node-1",
                    "memory_pressure": False,
                    "disk_pressure": False,
                    "pid_pressure": False,
                    "network_unavailable": False,
                },
            },
            "pods": {
                "default_app-1": {
                    "name": "app-1",
                    "namespace": "default",
                    "phase": "Running",
                },
            },
        }
        result = build_alerts(data)
        assert result["nodes_with_pressure"] == []
        assert result["degraded_workloads"] == []
        assert result["failed_pods"] == []

    def test_skips_scaled_down_deployments(self):
        """Test does not alert on intentionally scaled-down deployments."""
        data = {
            "deployments": {
                "app": {
                    "name": "app",
                    "namespace": "default",
                    "replicas": 0,
                    "available_replicas": 0,
                },
            },
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert result["degraded_workloads"] == []

    def test_multiple_node_conditions(self):
        """Test node with multiple pressure conditions."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "bad-node": {
                    "name": "bad-node",
                    "memory_pressure": True,
                    "disk_pressure": True,
                    "pid_pressure": False,
                    "network_unavailable": False,
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["nodes_with_pressure"]) == 1
        conditions = result["nodes_with_pressure"][0]["conditions"]
        assert "memory_pressure" in conditions
        assert "disk_pressure" in conditions
        assert len(conditions) == 2


class TestWebsocketNodesList:
    """Tests for the kubernetes/nodes/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty clusters list when no entries are loaded."""
        _load_entries(mock_hass)
        result = _list_data(mock_hass, "nodes")
        assert result == {"clusters": []}

    def test_returns_nodes_for_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns all nodes for a cluster."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _list_data(mock_hass, "nodes")

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry_1"
        assert cluster["cluster_name"] == "test-cluster"
        assert len(cluster["nodes"]) == 2

        node_names = {n["name"] for n in cluster["nodes"]}
        assert node_names == {"node-1", "node-2"}

    def test_handles_none_coordinator_data(self, mock_hass):
        """Test handles coordinator with None data gracefully."""
        coordinator = _make_coordinator(None)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _list_data(mock_hass, "nodes")

        cluster = result["clusters"][0]
        assert cluster["nodes"] == []

    def test_multi_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns nodes from multiple clusters."""
        coordinator_1 = _make_coordinator(sample_coordinator_data)
        coordinator_2 = _make_coordinator(
            {
                "nodes": {
                    "worker-1": {"name": "worker-1", "status": "Ready"},
                },
                "pods": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 1,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator_1, {"cluster_name": "cluster-a"}),
            _make_entry("entry_2", coordinator_2, {"cluster_name": "cluster-b"}),
        )

        result = _list_data(mock_hass, "nodes")

        assert len(result["clusters"]) == 2
        total_nodes = sum(len(c["nodes"]) for c in result["clusters"])
        assert total_nodes == 3


class TestWebsocketPodsList:
    """Tests for the kubernetes/pods/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty clusters list when no entries are loaded."""
        _load_entries(mock_hass)
        result = _list_data(mock_hass, "pods")
        assert result == {"clusters": []}

    def test_returns_pods_for_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns all pods for a cluster."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _list_data(mock_hass, "pods")

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry_1"
        assert cluster["cluster_name"] == "test-cluster"
        assert len(cluster["pods"]) == 3

        pod_names = {p["name"] for p in cluster["pods"]}
        assert pod_names == {"nginx-abc123", "nginx-def456", "api-xyz789"}

    def test_handles_none_coordinator_data(self, mock_hass):
        """Test handles coordinator with None data gracefully."""
        coordinator = _make_coordinator(None)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _list_data(mock_hass, "pods")

        cluster = result["clusters"][0]
        assert cluster["pods"] == []

    def test_multi_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns pods from multiple clusters."""
        coordinator_1 = _make_coordinator(sample_coordinator_data)
        coordinator_2 = _make_coordinator(
            {
                "nodes": {},
                "pods": {
                    "staging_app-1": {
                        "name": "app-1",
                        "namespace": "staging",
                        "phase": "Running",
                    },
                },
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 1,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator_1, {"cluster_name": "cluster-a"}),
            _make_entry("entry_2", coordinator_2, {"cluster_name": "cluster-b"}),
        )

        result = _list_data(mock_hass, "pods")

        assert len(result["clusters"]) == 2
        total_pods = sum(len(c["pods"]) for c in result["clusters"])
        assert total_pods == 4

    def test_pods_include_all_fields(self, mock_hass):
        """Test that pod data includes expected fields."""
        pod_data = {
            "name": "web-abc",
            "namespace": "prod",
            "phase": "Running",
            "ready_containers": 1,
            "total_containers": 1,
            "restart_count": 3,
            "node_name": "worker-1",
            "pod_ip": "10.0.0.5",
            "creation_timestamp": "2024-01-01T00:00:00Z",
            "owner_kind": "ReplicaSet",
            "owner_name": "web-abc123",
            "uid": "test-uid",
            "labels": {},
        }
        coordinator = _make_coordinator(
            {
                "pods": {"prod_web-abc": pod_data},
                "nodes": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 1,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _list_data(mock_hass, "pods")
        pod = result["clusters"][0]["pods"][0]
        assert pod["name"] == "web-abc"
        assert pod["namespace"] == "prod"
        assert pod["phase"] == "Running"
        assert pod["ready_containers"] == 1
        assert pod["restart_count"] == 3
        assert pod["node_name"] == "worker-1"
        assert pod["pod_ip"] == "10.0.0.5"
        assert pod["owner_kind"] == "ReplicaSet"


class TestWebsocketWorkloadsList:
    """Tests for the kubernetes/workloads/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty clusters list when no entries are loaded."""
        _load_entries(mock_hass)
        result = _get_workloads_list_data(mock_hass)
        assert result == {"clusters": []}

    def test_returns_workloads_for_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns all workload types for a cluster."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _get_workloads_list_data(mock_hass)

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry_1"
        assert cluster["cluster_name"] == "test-cluster"
        assert len(cluster["deployments"]) == 2
        assert len(cluster["statefulsets"]) == 1
        assert len(cluster["daemonsets"]) == 1
        assert len(cluster["cronjobs"]) == 1
        assert len(cluster["jobs"]) == 1

    def test_jobs_carry_derived_state_without_mutating_coordinator(self, mock_hass):
        """Each job gets a derived state; coordinator data stays untouched."""
        data = {
            "jobs": {
                "ns_done": {
                    "name": "done",
                    "namespace": "ns",
                    "conditions": [{"type": "Complete", "status": "True"}],
                },
                "ns_retry": {
                    "name": "retry",
                    "namespace": "ns",
                    "active": 0,
                    "failed": 2,
                    "succeeded": 0,
                    "completions": 1,
                },
            },
        }
        coordinator = _make_coordinator(data)
        _load_entries(mock_hass, _make_entry("entry_1", coordinator, {}))

        result = _get_workloads_list_data(mock_hass)

        states = {j["name"]: j["state"] for j in result["clusters"][0]["jobs"]}
        assert states == {"done": "Complete", "retry": "Retrying"}
        assert all("state" not in job for job in coordinator.data["jobs"].values())

    def test_handles_none_coordinator_data(self, mock_hass):
        """Test handles coordinator with None data gracefully."""
        coordinator = _make_coordinator(None)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _get_workloads_list_data(mock_hass)

        cluster = result["clusters"][0]
        assert cluster["deployments"] == []
        assert cluster["statefulsets"] == []
        assert cluster["daemonsets"] == []
        assert cluster["cronjobs"] == []
        assert cluster["jobs"] == []

    def test_multi_cluster(self, mock_hass, sample_coordinator_data):
        """Test returns workloads from multiple clusters."""
        coordinator_1 = _make_coordinator(sample_coordinator_data)
        coordinator_2 = _make_coordinator(
            {
                "nodes": {},
                "pods": {},
                "deployments": {
                    "staging_web": {
                        "name": "web",
                        "namespace": "staging",
                        "replicas": 1,
                        "available_replicas": 1,
                        "ready_replicas": 1,
                    },
                },
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator_1, {"cluster_name": "cluster-a"}),
            _make_entry("entry_2", coordinator_2, {"cluster_name": "cluster-b"}),
        )

        result = _get_workloads_list_data(mock_hass)

        assert len(result["clusters"]) == 2
        total_deploys = sum(len(c["deployments"]) for c in result["clusters"])
        assert total_deploys == 3

    def test_deployment_fields(self, mock_hass, sample_coordinator_data):
        """Test that deployment data includes expected fields."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _get_workloads_list_data(mock_hass)
        deploys = result["clusters"][0]["deployments"]
        nginx = next(d for d in deploys if d["name"] == "nginx")
        assert nginx["namespace"] == "default"
        assert nginx["replicas"] == 3
        assert nginx["available_replicas"] == 3
        assert nginx["hpa_managed"] is False
        assert nginx["hpa_name"] is None

    def test_hpa_fields(self, mock_hass):
        """HPA-managed Deployments/StatefulSets carry the HPA name and bounds."""
        coordinator = _make_coordinator(
            {
                "deployments": {
                    "default_web": {"name": "web", "namespace": "default"},
                    "default_api": {"name": "api", "namespace": "default"},
                },
                "statefulsets": {"default_db": {"name": "db", "namespace": "default"}},
                "hpas": {
                    "default_web-hpa": {
                        "name": "web-hpa",
                        "namespace": "default",
                        "target_kind": "Deployment",
                        "target_name": "web",
                        "min_replicas": 2,
                        "max_replicas": 6,
                    },
                    "default_db-hpa": {
                        "name": "db-hpa",
                        "namespace": "default",
                        "target_kind": "StatefulSet",
                        "target_name": "db",
                        "min_replicas": 1,
                        "max_replicas": 3,
                    },
                },
            }
        )
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        cluster = _get_workloads_list_data(mock_hass)["clusters"][0]
        by_name = {d["name"]: d for d in cluster["deployments"]}
        assert by_name["web"]["hpa_managed"] is True
        assert by_name["web"]["hpa_name"] == "web-hpa"
        assert by_name["web"]["hpa_min_replicas"] == 2
        assert by_name["web"]["hpa_max_replicas"] == 6
        assert by_name["api"]["hpa_managed"] is False
        assert cluster["statefulsets"][0]["hpa_name"] == "db-hpa"
        # The coordinator's cached dicts are not mutated
        assert "hpa_managed" not in coordinator.data["deployments"]["default_web"]

    def test_cronjob_fields(self, mock_hass):
        """Test that cronjob data includes expected fields."""
        cronjob_data = {
            "name": "nightly-backup",
            "namespace": "prod",
            "schedule": "0 2 * * *",
            "suspend": False,
            "last_schedule_time": "2024-01-01T02:00:00Z",
            "active_jobs_count": 0,
            "uid": "cj-uid",
            "creation_timestamp": "2023-01-01T00:00:00Z",
        }
        coordinator = _make_coordinator(
            {
                "pods": {},
                "nodes": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {"prod_nightly-backup": cronjob_data},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )

        result = _get_workloads_list_data(mock_hass)
        cj = result["clusters"][0]["cronjobs"][0]
        assert cj["name"] == "nightly-backup"
        assert cj["schedule"] == "0 2 * * *"
        assert cj["suspend"] is False
        assert cj["active_jobs_count"] == 0


class TestWebsocketIngressesList:
    """Tests for the kubernetes/ingresses/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty clusters list when no entries are loaded."""
        _load_entries(mock_hass)
        result = _list_data(mock_hass, "ingresses")
        assert result == {"clusters": []}

    def test_returns_ingresses_per_cluster(self, mock_hass):
        """Ingresses from coordinator data are returned per cluster."""
        coordinator = _make_coordinator(
            {
                "ingresses": {
                    "default_web": {
                        "name": "web",
                        "namespace": "default",
                        "ingress_class": "nginx",
                        "urls": ["https://example.com/"],
                    }
                },
                "nodes": {},
                "pods": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _list_data(mock_hass, "ingresses")

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry1"
        assert cluster["cluster_name"] == "test-cluster"
        assert len(cluster["ingresses"]) == 1
        assert cluster["ingresses"][0]["urls"] == ["https://example.com/"]

    def test_none_coordinator_data(self, mock_hass):
        """A coordinator with no data yields an empty ingress list."""
        coordinator = _make_coordinator(None)
        _load_entries(mock_hass, _make_entry("entry1", coordinator))

        result = _list_data(mock_hass, "ingresses")

        assert result["clusters"][0]["ingresses"] == []

    def test_multi_cluster(self, mock_hass):
        """Test returns ingresses from multiple clusters."""
        coordinator_1 = _make_coordinator(
            {
                "ingresses": {
                    "default_web": {
                        "name": "web",
                        "namespace": "default",
                        "urls": ["https://example.com/"],
                    }
                },
                "nodes": {},
                "pods": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        coordinator_2 = _make_coordinator(
            {
                "ingresses": {
                    "prod_api": {
                        "name": "api",
                        "namespace": "prod",
                        "urls": ["https://api.example.com/"],
                    },
                    "prod_web": {
                        "name": "web",
                        "namespace": "prod",
                        "urls": ["https://example.com/"],
                    },
                },
                "nodes": {},
                "pods": {},
                "deployments": {},
                "statefulsets": {},
                "daemonsets": {},
                "cronjobs": {},
                "jobs": {},
                "pods_count": 0,
                "nodes_count": 0,
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry_1", coordinator_1, {"cluster_name": "cluster-a"}),
            _make_entry("entry_2", coordinator_2, {"cluster_name": "cluster-b"}),
        )

        result = _list_data(mock_hass, "ingresses")

        assert len(result["clusters"]) == 2
        total_ingresses = sum(len(c["ingresses"]) for c in result["clusters"])
        assert total_ingresses == 3


class TestWebsocketServicesList:
    """Tests for the kubernetes/services/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """No loaded entries -> empty clusters list."""
        _load_entries(mock_hass)
        assert _list_data(mock_hass, "services") == {"clusters": []}

    def test_returns_services_per_cluster(self, mock_hass):
        """Services from coordinator data are returned per cluster."""
        coordinator = _make_coordinator(
            {
                "services": {
                    "default_web": {
                        "name": "web",
                        "namespace": "default",
                        "type": "LoadBalancer",
                        "urls": ["http://192.168.1.50"],
                    }
                },
                "ingresses": {},
                "nodes": {},
                "pods": {},
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _list_data(mock_hass, "services")

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry1"
        assert cluster["cluster_name"] == "test-cluster"
        assert cluster["services"] == [
            {
                "name": "web",
                "namespace": "default",
                "type": "LoadBalancer",
                "urls": ["http://192.168.1.50"],
            }
        ]

    def test_none_coordinator_data(self, mock_hass):
        """A coordinator with no data yields an empty service list."""
        coordinator = _make_coordinator(None)
        _load_entries(mock_hass, _make_entry("entry1", coordinator))

        assert _list_data(mock_hass, "services")["clusters"][0]["services"] == []

    def test_multi_cluster(self, mock_hass):
        """Each loaded entry contributes its own cluster block."""
        c1 = _make_coordinator({"services": {"a_x": {"name": "x", "namespace": "a"}}})
        c2 = _make_coordinator({"services": {}})
        _load_entries(
            mock_hass,
            _make_entry("e1", c1, {"cluster_name": "one"}),
            _make_entry("e2", c2, {"cluster_name": "two"}),
        )

        result = _list_data(mock_hass, "services")

        assert [c["cluster_name"] for c in result["clusters"]] == ["one", "two"]
        assert len(result["clusters"][0]["services"]) == 1
        assert result["clusters"][1]["services"] == []

    async def test_end_to_end_over_websocket(self, hass: HomeAssistant, hass_ws_client):
        """The registered command answers a real WebSocket request.

        The unit tests above call the payload builder directly, which leaves
        the decorated wrapper uncovered; this drives it for real.
        """
        coordinator = MagicMock()
        coordinator.data = {
            "services": {"default_web": {"name": "web", "namespace": "default"}}
        }
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id="entry_1",
            data={"host": "test", "cluster_name": "test"},
            state=ConfigEntryState.LOADED,
        )
        entry.add_to_hass(hass)
        entry.runtime_data = KubernetesEntryData(
            config=entry.data, client=MagicMock(), coordinator=coordinator
        )
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 3, "type": "kubernetes/services/list"})
        msg = await ws.receive_json()

        assert msg["id"] == 3
        assert msg["success"] is True
        assert msg["result"]["clusters"][0]["services"] == [
            {"name": "web", "namespace": "default"}
        ]


class TestWebsocketHttproutesList:
    """Tests for the kubernetes/httproutes/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """No loaded entries -> empty clusters list."""
        _load_entries(mock_hass)
        assert _list_data(mock_hass, "httproutes") == {"clusters": []}

    def test_returns_httproutes_per_cluster(self, mock_hass):
        """HTTPRoutes from coordinator data are returned per cluster."""
        coordinator = _make_coordinator(
            {
                "httproutes": {
                    "default_web": {
                        "name": "web",
                        "namespace": "default",
                        "hostnames": ["web.example.com"],
                        "urls": ["https://web.example.com"],
                    }
                },
                "ingresses": {},
                "services": {},
                "nodes": {},
                "pods": {},
                "last_update": 0.0,
            }
        )
        _load_entries(
            mock_hass,
            _make_entry("entry1", coordinator, {"cluster_name": "test-cluster"}),
        )

        result = _list_data(mock_hass, "httproutes")

        assert len(result["clusters"]) == 1
        cluster = result["clusters"][0]
        assert cluster["entry_id"] == "entry1"
        assert cluster["cluster_name"] == "test-cluster"
        assert cluster["httproutes"] == [
            {
                "name": "web",
                "namespace": "default",
                "hostnames": ["web.example.com"],
                "urls": ["https://web.example.com"],
            }
        ]

    def test_none_coordinator_data(self, mock_hass):
        """A coordinator with no data yields an empty HTTPRoute list."""
        coordinator = _make_coordinator(None)
        _load_entries(mock_hass, _make_entry("entry1", coordinator))

        assert _list_data(mock_hass, "httproutes")["clusters"][0]["httproutes"] == []

    def test_multi_cluster(self, mock_hass):
        """Each loaded entry contributes its own cluster block."""
        c1 = _make_coordinator({"httproutes": {"a_x": {"name": "x", "namespace": "a"}}})
        c2 = _make_coordinator({"httproutes": {}})
        _load_entries(
            mock_hass,
            _make_entry("e1", c1, {"cluster_name": "one"}),
            _make_entry("e2", c2, {"cluster_name": "two"}),
        )

        result = _list_data(mock_hass, "httproutes")

        assert [c["cluster_name"] for c in result["clusters"]] == ["one", "two"]
        assert len(result["clusters"][0]["httproutes"]) == 1
        assert result["clusters"][1]["httproutes"] == []

    async def test_end_to_end_over_websocket(self, hass: HomeAssistant, hass_ws_client):
        """The registered command answers a real WebSocket request.

        The unit tests above call the payload builder directly, which leaves
        the decorated wrapper uncovered; this drives it for real.
        """
        coordinator = MagicMock()
        coordinator.data = {
            "httproutes": {"default_web": {"name": "web", "namespace": "default"}}
        }
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id="entry_1",
            data={"host": "test", "cluster_name": "test"},
            state=ConfigEntryState.LOADED,
        )
        entry.add_to_hass(hass)
        entry.runtime_data = KubernetesEntryData(
            config=entry.data, client=MagicMock(), coordinator=coordinator
        )
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 3, "type": "kubernetes/httproutes/list"})
        msg = await ws.receive_json()

        assert msg["id"] == 3
        assert msg["success"] is True
        assert msg["result"]["clusters"][0]["httproutes"] == [
            {"name": "web", "namespace": "default"}
        ]


class TestWebsocketCertificatesList:
    """Tests for the kubernetes/certificates/list command."""

    async def test_end_to_end_over_websocket(self, hass: HomeAssistant, hass_ws_client):
        """The registered command returns each cluster's certificates."""
        coordinator = MagicMock()
        coordinator.data = {
            "certificates": {
                "default_web-tls": {
                    "name": "web-tls",
                    "namespace": "default",
                    "ready": True,
                    "not_after": "2027-01-01T00:00:00Z",
                }
            }
        }
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id="entry_1",
            data={"host": "test", "cluster_name": "test"},
            state=ConfigEntryState.LOADED,
        )
        entry.add_to_hass(hass)
        entry.runtime_data = KubernetesEntryData(
            config=entry.data, client=MagicMock(), coordinator=coordinator
        )
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 3, "type": "kubernetes/certificates/list"})
        msg = await ws.receive_json()

        assert msg["success"] is True
        cluster = msg["result"]["clusters"][0]
        assert cluster["cluster_name"] == "test"
        assert cluster["certificates"] == [
            {
                "name": "web-tls",
                "namespace": "default",
                "ready": True,
                "not_after": "2027-01-01T00:00:00Z",
            }
        ]


class TestWebsocketStorageList:
    """Tests for the kubernetes/storage/list command."""

    async def test_end_to_end_over_websocket(self, hass: HomeAssistant, hass_ws_client):
        """PVCs come with their problem reason, StorageClasses as stored."""
        lost = {"name": "data", "namespace": "default", "phase": "Lost"}
        bound = {"name": "ok", "namespace": "default", "phase": "Bound"}
        fast = {"name": "fast", "volume_binding_mode": "Immediate"}
        coordinator = MagicMock()
        coordinator.data = {
            "pvcs": {"default_data": lost, "default_ok": bound},
            "storageclasses": {"fast": fast},
        }
        empty = MagicMock()
        empty.data = None
        for entry_id, coord in (("entry_1", coordinator), ("entry_2", empty)):
            entry = MockConfigEntry(
                domain=DOMAIN,
                entry_id=entry_id,
                data={"host": "test", "cluster_name": entry_id},
                state=ConfigEntryState.LOADED,
            )
            entry.add_to_hass(hass)
            entry.runtime_data = KubernetesEntryData(
                config=entry.data, client=MagicMock(), coordinator=coord
            )
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 3, "type": "kubernetes/storage/list"})
        msg = await ws.receive_json()

        assert msg["success"] is True
        first, second = msg["result"]["clusters"]
        assert first["pvcs"] == [
            {**lost, "problem": "Lost"},
            {**bound, "problem": None},
        ]
        assert first["storageclasses"] == [fast]
        # The coordinator data is not mutated
        assert "problem" not in lost
        assert second["pvcs"] == []
        assert second["storageclasses"] == []


class TestReadCommandsEndToEnd:
    """Each read-only list/overview command answers a real WebSocket request.

    The dedicated test classes above call the payload builders directly,
    which leaves the decorated `websocket_command`/`async_response` wrappers
    uncovered; this drives each one through `hass_ws_client` instead.
    """

    @pytest.mark.parametrize(
        ("command_type", "result_key"),
        [
            ("kubernetes/cluster/overview", "clusters"),
            ("kubernetes/nodes/list", "clusters"),
            ("kubernetes/pods/list", "clusters"),
            ("kubernetes/workloads/list", "clusters"),
            ("kubernetes/ingresses/list", "clusters"),
            ("kubernetes/services/list", "clusters"),
            ("kubernetes/httproutes/list", "clusters"),
            ("kubernetes/certificates/list", "clusters"),
            ("kubernetes/storage/list", "clusters"),
            ("kubernetes/config/list", "entries"),
        ],
    )
    async def test_read_command_over_websocket(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        command_type,
        result_key,
    ):
        """The command succeeds and returns its documented top-level key."""
        client = MagicMock()
        coordinator = add_loaded_client_entry(client)
        # `_build_cluster_overview`/`_get_config_list_data` embed this in the
        # result; a bare MagicMock is not JSON-serialisable and the command
        # would come back `success: False`.
        coordinator.last_update_success = True
        coordinator.data = {
            "nodes": {},
            "pods": {},
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
            "ingresses": {},
            "services": {},
            "httproutes": {},
            "certificates": {},
            "pvcs": {},
            "storageclasses": {},
            "last_update": 0.0,
        }
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 1, "type": command_type})
        msg = await ws.receive_json()

        assert msg["success"] is True
        assert result_key in msg["result"]


_PANEL_READ_COMMANDS = [
    "kubernetes/cluster/overview",
    "kubernetes/nodes/list",
    "kubernetes/pods/list",
    "kubernetes/workloads/list",
    "kubernetes/ingresses/list",
    "kubernetes/services/list",
    "kubernetes/httproutes/list",
    "kubernetes/certificates/list",
    "kubernetes/storage/list",
    "kubernetes/events/list",
    "kubernetes/config/list",
    "kubernetes/subscribe_updates",
]


class TestPanelAccess:
    """The panel's read commands follow the entries' panel_admin_only option."""

    def _setup(
        self,
        hass: HomeAssistant,
        add_loaded_client_entry,
        require_admin,
        enable_panel=True,
    ):
        coordinator = add_loaded_client_entry(
            MagicMock(),
            options={"panel_admin_only": require_admin, "enable_panel": enable_panel},
        )
        coordinator.last_update_success = True
        coordinator.data = {}
        coordinator.async_add_listener = MagicMock(return_value=MagicMock())
        async_register_websocket_commands(hass)

    @pytest.mark.parametrize("command_type", _PANEL_READ_COMMANDS)
    async def test_non_admin_rejected_when_panel_admin_only(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
        command_type,
    ):
        """A non-admin user is refused while the panel is admin-only."""
        self._setup(hass, add_loaded_client_entry, require_admin=True)
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json({"id": 1, "type": command_type})
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"

    @pytest.mark.parametrize("command_type", _PANEL_READ_COMMANDS)
    async def test_non_admin_allowed_when_panel_open(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
        command_type,
    ):
        """A non-admin user is served while the panel is open to everyone."""
        self._setup(hass, add_loaded_client_entry, require_admin=False)
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json({"id": 1, "type": command_type})
        msg = await ws.receive_json()

        assert msg["success"] is True

    async def test_non_admin_rejected_without_registered_panel(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """The restriction holds while no entry shows the panel.

        The commands stay callable over the WebSocket without the sidebar
        entry, so the panel's registration must not decide who may read.
        """
        self._setup(
            hass, add_loaded_client_entry, require_admin=True, enable_panel=False
        )
        assert not hass.data.get(DOMAIN, {}).get("panel_registered")
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json({"id": 1, "type": "kubernetes/pods/list"})
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"

    async def test_admin_allowed_when_panel_admin_only(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """An admin is served while the panel is admin-only."""
        self._setup(hass, add_loaded_client_entry, require_admin=True)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 1, "type": "kubernetes/config/list"})
        msg = await ws.receive_json()

        assert msg["success"] is True


class TestWebsocketConfigList:
    """Tests for the kubernetes/config/list command logic."""

    def test_returns_empty_when_no_entries(self, mock_hass):
        """Test returns empty entries list when no entries are loaded."""
        _load_entries(mock_hass)
        result = _get_config_list_data(mock_hass)
        assert result == {"entries": []}

    def test_returns_config_for_entry(self, mock_hass, sample_coordinator_data):
        """Test returns sanitized config for a cluster entry."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {
                    "cluster_name": "test-cluster",
                    "host": "192.168.1.100",
                    "port": 6443,
                    "api_token": "secret-token-should-not-appear",
                    "verify_ssl": True,
                    "monitor_all_namespaces": False,
                    "namespace": ["default", "production"],
                    "device_grouping_mode": "namespace",
                    "switch_update_interval": 60,
                    "scale_cooldown": 10,
                },
            ),
        )

        result = _get_config_list_data(mock_hass)

        assert len(result["entries"]) == 1
        entry = result["entries"][0]
        assert entry["entry_id"] == "entry_1"
        assert entry["cluster_name"] == "test-cluster"
        assert entry["host"] == "192.168.1.100"
        assert entry["port"] == 6443
        assert entry["verify_ssl"] is True
        assert entry["monitor_all_namespaces"] is False
        assert entry["namespaces"] == ["default", "production"]
        assert entry["device_grouping_mode"] == "namespace"
        assert entry["switch_update_interval"] == 60
        assert entry["scale_cooldown"] == 10
        assert entry["watch_enabled"] is True
        assert entry["pod_logs_enabled"] is False
        assert entry["healthy"] is True
        # Ensure secret is NOT exposed
        assert "api_token" not in entry

    def test_watch_enabled_from_options(self, mock_hass, sample_coordinator_data):
        """Test watch_enabled reflects config entry options."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {"cluster_name": "test"},
                options={"enable_watch": True},
            ),
        )

        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["watch_enabled"] is True

    def test_namespace_string_converted_to_list(
        self, mock_hass, sample_coordinator_data
    ):
        """Test namespace string is converted to a list."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {
                    "cluster_name": "test",
                    "namespace": "default",
                },
            ),
        )

        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["namespaces"] == ["default"]

    def test_defaults_applied_for_missing_config(
        self, mock_hass, sample_coordinator_data
    ):
        """Test default values are used when config keys are missing."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))

        result = _get_config_list_data(mock_hass)
        entry = result["entries"][0]
        assert entry["cluster_name"] == "default"
        assert entry["host"] == ""
        assert entry["port"] == 6443
        assert entry["verify_ssl"] is True
        assert entry["monitor_all_namespaces"] is True
        assert entry["namespaces"] == []
        assert entry["device_grouping_mode"] == "namespace"
        assert entry["switch_update_interval"] == 60
        assert entry["scale_cooldown"] == 10


class TestBuildNamespaceBreakdownEdgeCases:
    """Additional edge-case tests for _build_namespace_breakdown."""

    def test_missing_namespace_field_defaults_to_unknown(self):
        """Test resources without a namespace field are grouped under 'unknown'."""
        data = {
            "pods": {
                "p1": {"name": "p1"},  # no namespace key
            },
            "deployments": {
                "d1": {"name": "d1"},  # no namespace key
            },
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
        }
        result = _build_namespace_breakdown(data)
        assert "unknown" in result
        assert result["unknown"]["pods"] == 1
        assert result["unknown"]["deployments"] == 1

    def test_all_resource_types_missing_namespace(self):
        """Test all six resource types default to 'unknown' when namespace is absent."""
        data = {
            "pods": {"p1": {"name": "p1"}},
            "deployments": {"d1": {"name": "d1"}},
            "statefulsets": {"s1": {"name": "s1"}},
            "daemonsets": {"ds1": {"name": "ds1"}},
            "cronjobs": {"cj1": {"name": "cj1"}},
            "jobs": {"j1": {"name": "j1"}},
        }
        result = _build_namespace_breakdown(data)
        assert len(result) == 1
        assert result["unknown"]["pods"] == 1
        assert result["unknown"]["deployments"] == 1
        assert result["unknown"]["statefulsets"] == 1
        assert result["unknown"]["daemonsets"] == 1
        assert result["unknown"]["cronjobs"] == 1
        assert result["unknown"]["jobs"] == 1

    def test_duplicate_namespaces_across_resource_types(self):
        """Test same namespace across multiple resource types accumulates correctly."""
        data = {
            "pods": {
                "p1": {"name": "p1", "namespace": "shared"},
                "p2": {"name": "p2", "namespace": "shared"},
            },
            "deployments": {
                "d1": {"name": "d1", "namespace": "shared"},
            },
            "statefulsets": {
                "s1": {"name": "s1", "namespace": "shared"},
            },
            "daemonsets": {
                "ds1": {"name": "ds1", "namespace": "shared"},
            },
            "cronjobs": {
                "cj1": {"name": "cj1", "namespace": "shared"},
                "cj2": {"name": "cj2", "namespace": "shared"},
            },
            "jobs": {
                "j1": {"name": "j1", "namespace": "shared"},
            },
        }
        result = _build_namespace_breakdown(data)
        assert len(result) == 1
        assert result["shared"]["pods"] == 2
        assert result["shared"]["deployments"] == 1
        assert result["shared"]["statefulsets"] == 1
        assert result["shared"]["daemonsets"] == 1
        assert result["shared"]["cronjobs"] == 2
        assert result["shared"]["jobs"] == 1

    def test_only_some_resource_types_present(self):
        """Test data dict with only pods and jobs keys."""
        data = {
            "pods": {
                "p1": {"name": "p1", "namespace": "ns-a"},
            },
            "jobs": {
                "j1": {"name": "j1", "namespace": "ns-b"},
            },
        }
        result = _build_namespace_breakdown(data)
        assert result["ns-a"]["pods"] == 1
        # ns-a should have zero for other types since setdefault initializes them
        assert result["ns-a"]["deployments"] == 0
        assert result["ns-b"]["jobs"] == 1
        assert result["ns-b"]["pods"] == 0

    def test_mixed_known_and_unknown_namespaces(self):
        """Test mix of resources with and without namespace field."""
        data = {
            "pods": {
                "p1": {"name": "p1", "namespace": "real-ns"},
                "p2": {"name": "p2"},  # missing namespace
            },
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
        }
        result = _build_namespace_breakdown(data)
        assert result["real-ns"]["pods"] == 1
        assert result["unknown"]["pods"] == 1

    def test_empty_resource_dicts(self):
        """Test all resource type dicts are present but empty."""
        data = {
            "pods": {},
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
        }
        result = _build_namespace_breakdown(data)
        assert result == {}


class TestBuildAlertsEdgeCases:
    """Additional edge-case tests for build_alerts."""

    def test_node_with_all_pressure_conditions_true(self):
        """Test node with all four pressure conditions set to True."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "critical-node": {
                    "name": "critical-node",
                    "memory_pressure": True,
                    "disk_pressure": True,
                    "pid_pressure": True,
                    "network_unavailable": True,
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["nodes_with_pressure"]) == 1
        conditions = result["nodes_with_pressure"][0]["conditions"]
        assert len(conditions) == 4
        assert "memory_pressure" in conditions
        assert "disk_pressure" in conditions
        assert "pid_pressure" in conditions
        assert "network_unavailable" in conditions

    def test_node_missing_pressure_keys_entirely(self):
        """Test node dict without any pressure keys does not appear in alerts."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "bare-node": {
                    "name": "bare-node",
                    "status": "Ready",
                    # no pressure keys at all
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert result["nodes_with_pressure"] == []

    def test_node_pressure_keys_with_none_values(self):
        """Test node pressure keys set to None are treated as falsy."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "none-node": {
                    "name": "none-node",
                    "memory_pressure": None,
                    "disk_pressure": None,
                    "pid_pressure": None,
                    "network_unavailable": None,
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert result["nodes_with_pressure"] == []

    def test_node_pressure_keys_with_false_values(self):
        """Test node with all pressure conditions explicitly False."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "ok-node": {
                    "name": "ok-node",
                    "memory_pressure": False,
                    "disk_pressure": False,
                    "pid_pressure": False,
                    "network_unavailable": False,
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert result["nodes_with_pressure"] == []

    def test_multiple_nodes_with_different_pressure_conditions(self):
        """Test multiple nodes each with different pressure conditions."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {
                "node-a": {
                    "name": "node-a",
                    "memory_pressure": True,
                    "disk_pressure": False,
                    "pid_pressure": False,
                    "network_unavailable": False,
                },
                "node-b": {
                    "name": "node-b",
                    "memory_pressure": False,
                    "disk_pressure": True,
                    "pid_pressure": True,
                    "network_unavailable": False,
                },
                "node-c": {
                    "name": "node-c",
                    "memory_pressure": False,
                    "disk_pressure": False,
                    "pid_pressure": False,
                    "network_unavailable": False,
                },
            },
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["nodes_with_pressure"]) == 2
        names = {n["name"] for n in result["nodes_with_pressure"]}
        assert names == {"node-a", "node-b"}

    def test_deployment_with_none_available_replicas(self):
        """Test deployment where available_replicas is None (not yet scheduled)."""
        data = {
            "deployments": {
                "new-deploy": {
                    "name": "new-deploy",
                    "namespace": "default",
                    "replicas": 3,
                    "available_replicas": None,
                },
            },
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["name"] == "new-deploy"
        assert result["degraded_workloads"][0]["ready"] == 0
        assert result["degraded_workloads"][0]["desired"] == 3

    def test_statefulset_with_none_ready_replicas(self):
        """Test statefulset where ready_replicas is None."""
        data = {
            "deployments": {},
            "statefulsets": {
                "new-sts": {
                    "name": "new-sts",
                    "namespace": "default",
                    "replicas": 2,
                    "ready_replicas": None,
                },
            },
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["type"] == "StatefulSet"
        assert result["degraded_workloads"][0]["ready"] == 0
        assert result["degraded_workloads"][0]["desired"] == 2

    def test_daemonset_with_none_number_available(self):
        """Test daemonset where number_available is None."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {
                "new-ds": {
                    "name": "new-ds",
                    "namespace": "kube-system",
                    "desired_number_scheduled": 5,
                    "number_available": None,
                },
            },
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["type"] == "DaemonSet"
        assert result["degraded_workloads"][0]["ready"] == 0
        assert result["degraded_workloads"][0]["desired"] == 5

    def test_deployment_missing_replicas_key(self):
        """Test deployment with missing replicas key defaults to 0 (not degraded)."""
        data = {
            "deployments": {
                "bare-deploy": {
                    "name": "bare-deploy",
                    "namespace": "default",
                    # no replicas key
                },
            },
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        # replicas defaults to 0, so desired=0, condition desired>0 is False
        assert result["degraded_workloads"] == []

    def test_statefulset_scaled_to_zero_not_degraded(self):
        """Test statefulset with replicas=0 is not reported as degraded."""
        data = {
            "deployments": {},
            "statefulsets": {
                "off-sts": {
                    "name": "off-sts",
                    "namespace": "default",
                    "replicas": 0,
                    "ready_replicas": 0,
                },
            },
            "daemonsets": {},
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert result["degraded_workloads"] == []

    def test_daemonset_scaled_to_zero_not_degraded(self):
        """Test daemonset with desired_number_scheduled=0 is not degraded."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {
                "off-ds": {
                    "name": "off-ds",
                    "namespace": "kube-system",
                    "desired_number_scheduled": 0,
                    "number_available": 0,
                },
            },
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert result["degraded_workloads"] == []

    def test_pod_with_missing_phase_not_failed(self):
        """Test pod missing the phase key is not treated as failed."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "p1": {
                    "name": "no-phase-pod",
                    "namespace": "default",
                    # no phase key
                },
            },
        }
        result = build_alerts(data)
        assert result["failed_pods"] == []

    def test_pod_with_empty_string_phase_not_failed(self):
        """Test pod with empty string phase is not treated as failed."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "p1": {
                    "name": "empty-phase-pod",
                    "namespace": "default",
                    "phase": "",
                },
            },
        }
        result = build_alerts(data)
        assert result["failed_pods"] == []

    def test_pod_pending_and_succeeded_not_failed(self):
        """Test pods in Pending and Succeeded phase are not reported as failed."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "p1": {
                    "name": "pending-pod",
                    "namespace": "default",
                    "phase": "Pending",
                },
                "p2": {
                    "name": "done-pod",
                    "namespace": "default",
                    "phase": "Succeeded",
                },
            },
        }
        result = build_alerts(data)
        assert result["failed_pods"] == []

    def test_multiple_failed_and_unknown_pods(self):
        """Test multiple pods in Failed and Unknown phases all appear."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "p1": {
                    "name": "fail-1",
                    "namespace": "default",
                    "phase": "Failed",
                },
                "p2": {
                    "name": "fail-2",
                    "namespace": "prod",
                    "phase": "Failed",
                },
                "p3": {
                    "name": "unknown-1",
                    "namespace": "default",
                    "phase": "Unknown",
                },
            },
        }
        result = build_alerts(data)
        assert len(result["failed_pods"]) == 3
        names = {p["name"] for p in result["failed_pods"]}
        assert names == {"fail-1", "fail-2", "unknown-1"}

    def test_pod_missing_name_field(self):
        """Test failed pod with missing name field defaults to empty string."""
        data = {
            "deployments": {},
            "statefulsets": {},
            "daemonsets": {},
            "nodes": {},
            "pods": {
                "p1": {
                    "namespace": "default",
                    "phase": "Failed",
                    # no name key
                },
            },
        }
        result = build_alerts(data)
        assert len(result["failed_pods"]) == 1
        assert result["failed_pods"][0]["name"] == ""

    def test_degraded_workload_missing_namespace_defaults_to_unknown(self):
        """Test degraded workloads without namespace default to 'unknown'."""
        data = {
            "deployments": {
                "no-ns-deploy": {
                    "name": "no-ns-deploy",
                    "replicas": 2,
                    "available_replicas": 1,
                    # no namespace key
                },
            },
            "statefulsets": {
                "no-ns-sts": {
                    "name": "no-ns-sts",
                    "replicas": 3,
                    "ready_replicas": 0,
                    # no namespace key
                },
            },
            "daemonsets": {
                "no-ns-ds": {
                    "name": "no-ns-ds",
                    "desired_number_scheduled": 2,
                    "number_available": 1,
                    # no namespace key
                },
            },
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 3
        for workload in result["degraded_workloads"]:
            assert workload["namespace"] == "unknown"

    def test_mixed_healthy_and_degraded_workloads(self):
        """Test only degraded workloads appear, healthy ones are excluded."""
        data = {
            "deployments": {
                "healthy-deploy": {
                    "name": "healthy-deploy",
                    "namespace": "default",
                    "replicas": 2,
                    "available_replicas": 2,
                },
                "sick-deploy": {
                    "name": "sick-deploy",
                    "namespace": "default",
                    "replicas": 3,
                    "available_replicas": 1,
                },
            },
            "statefulsets": {
                "healthy-sts": {
                    "name": "healthy-sts",
                    "namespace": "default",
                    "replicas": 1,
                    "ready_replicas": 1,
                },
            },
            "daemonsets": {
                "healthy-ds": {
                    "name": "healthy-ds",
                    "namespace": "kube-system",
                    "desired_number_scheduled": 3,
                    "number_available": 3,
                },
            },
            "nodes": {},
            "pods": {},
        }
        result = build_alerts(data)
        assert len(result["degraded_workloads"]) == 1
        assert result["degraded_workloads"][0]["name"] == "sick-deploy"


class TestHandlersEdgeCases:
    """Edge-case tests for WebSocket command handler data functions."""

    def test_overview_coordinator_with_empty_dict_data(self, mock_hass):
        """Test overview handles coordinator.data being an empty dict."""
        coordinator = _make_coordinator({})
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "empty"})
        )
        result = _get_cluster_overview_data(mock_hass)
        # Empty dict is truthy, so it goes through the normal path
        cluster = result["clusters"][0]
        assert cluster["counts"]["pods"] == 0
        assert cluster["counts"]["nodes"] == 0
        assert cluster["counts"]["deployments"] == 0
        assert cluster["namespaces"] == {}
        assert cluster["alerts"]["nodes_with_pressure"] == []
        assert cluster["alerts"]["degraded_workloads"] == []
        assert cluster["alerts"]["failed_pods"] == []
        assert cluster["alerts"]["restarting_pods"] == []
        assert cluster["alerts"]["failed_jobs"] == []
        assert cluster["alerts"]["certificate_problems"] == []
        assert cluster["alerts"]["pvc_problems"] == []

    def test_nodes_list_empty_nodes_dict(self, mock_hass):
        """Test nodes list returns empty list when nodes dict is empty."""
        coordinator = _make_coordinator({"nodes": {}})
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "empty"})
        )
        result = _list_data(mock_hass, "nodes")
        assert result["clusters"][0]["nodes"] == []

    def test_pods_list_empty_pods_dict(self, mock_hass):
        """Test pods list returns empty list when pods dict is empty."""
        coordinator = _make_coordinator({"pods": {}})
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "empty"})
        )
        result = _list_data(mock_hass, "pods")
        assert result["clusters"][0]["pods"] == []

    def test_workloads_list_empty_data(self, mock_hass):
        """Test workloads list with empty coordinator data dict."""
        coordinator = _make_coordinator({})
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "empty"})
        )
        result = _get_workloads_list_data(mock_hass)
        cluster = result["clusters"][0]
        assert cluster["deployments"] == []
        assert cluster["statefulsets"] == []
        assert cluster["daemonsets"] == []
        assert cluster["cronjobs"] == []
        assert cluster["jobs"] == []

    def test_overview_missing_config_key(self, mock_hass):
        """Test overview when entry_data has no 'config' key."""
        coordinator = _make_coordinator(None)
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))
        result = _get_cluster_overview_data(mock_hass)
        cluster = result["clusters"][0]
        # config.get() on empty dict returns defaults
        assert cluster["cluster_name"] == "default"

    def test_nodes_list_missing_config_key(self, mock_hass):
        """Test nodes list uses default cluster name when config is missing."""
        coordinator = _make_coordinator({"nodes": {"n1": {"name": "n1"}}})
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))
        result = _list_data(mock_hass, "nodes")
        assert result["clusters"][0]["cluster_name"] == "default"

    def test_pods_list_missing_config_key(self, mock_hass):
        """Test pods list uses default cluster name when config is missing."""
        coordinator = _make_coordinator({"pods": {}})
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))
        result = _list_data(mock_hass, "pods")
        assert result["clusters"][0]["cluster_name"] == "default"

    def test_workloads_list_missing_config_key(self, mock_hass):
        """Test workloads list uses default cluster name when config is missing."""
        coordinator = _make_coordinator({"deployments": {}})
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))
        result = _get_workloads_list_data(mock_hass)
        assert result["clusters"][0]["cluster_name"] == "default"


class TestConfigListEdgeCases:
    """Additional edge-case tests for _get_config_list_data."""

    def test_panel_enabled_from_options(self, mock_hass, sample_coordinator_data):
        """Test panel_enabled reflects config entry options."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {"cluster_name": "test"},
                options={"enable_panel": False},
            ),
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["panel_enabled"] is False

    def test_panel_enabled_defaults_to_true(self, mock_hass, sample_coordinator_data):
        """Test panel_enabled defaults to True when not in options."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["panel_enabled"] is True

    def test_panel_admin_only_from_options(self, mock_hass, sample_coordinator_data):
        """Test panel_admin_only reflects config entry options."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {"cluster_name": "test"},
                options={"panel_admin_only": True},
            ),
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["panel_admin_only"] is True

    def test_panel_admin_only_defaults_to_false(
        self, mock_hass, sample_coordinator_data
    ):
        """Test panel_admin_only defaults to False when not in options."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["panel_admin_only"] is False

    def test_healthy_false_when_coordinator_failed(
        self, mock_hass, sample_coordinator_data
    ):
        """Test healthy is False when last_update_success is False."""
        coordinator = _make_coordinator(
            sample_coordinator_data, last_update_success=False
        )
        _load_entries(
            mock_hass, _make_entry("entry_1", coordinator, {"cluster_name": "test"})
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["healthy"] is False

    def test_namespace_empty_list_when_not_in_config(
        self, mock_hass, sample_coordinator_data
    ):
        """Test namespaces is empty list when namespace key is missing from config."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {
                    "cluster_name": "test",
                },
            ),
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["namespaces"] == []

    def test_namespace_list_stays_as_list(self, mock_hass, sample_coordinator_data):
        """Test namespace list value is passed through unchanged."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coordinator,
                {
                    "cluster_name": "test",
                    "namespace": ["ns-a", "ns-b", "ns-c"],
                },
            ),
        )
        result = _get_config_list_data(mock_hass)
        assert result["entries"][0]["namespaces"] == ["ns-a", "ns-b", "ns-c"]

    def test_multiple_entries_returned(self, mock_hass, sample_coordinator_data):
        """Test multiple config entries are all returned."""
        coord_1 = _make_coordinator(sample_coordinator_data)
        coord_2 = _make_coordinator(sample_coordinator_data)
        _load_entries(
            mock_hass,
            _make_entry(
                "entry_1",
                coord_1,
                {"cluster_name": "cluster-a", "host": "10.0.0.1"},
                options={"enable_watch": False},
            ),
            _make_entry(
                "entry_2",
                coord_2,
                {"cluster_name": "cluster-b", "host": "10.0.0.2"},
                options={"enable_watch": True},
            ),
        )
        result = _get_config_list_data(mock_hass)
        assert len(result["entries"]) == 2
        names = {e["cluster_name"] for e in result["entries"]}
        assert names == {"cluster-a", "cluster-b"}
        # Verify watch_enabled differs between entries
        entry_map = {e["cluster_name"]: e for e in result["entries"]}
        assert entry_map["cluster-a"]["watch_enabled"] is False
        assert entry_map["cluster-b"]["watch_enabled"] is True

    def test_config_list_missing_config_key(self, mock_hass, sample_coordinator_data):
        """Test config list uses defaults when config dict is missing."""
        coordinator = _make_coordinator(sample_coordinator_data)
        _load_entries(mock_hass, _make_entry("entry_1", coordinator))
        result = _get_config_list_data(mock_hass)
        entry = result["entries"][0]
        assert entry["cluster_name"] == "default"
        assert entry["host"] == ""
        assert entry["namespaces"] == []


class TestSameNameDifferentNamespace:
    """Regression tests for issue #302: same-named workloads in different
    namespaces must not collide in coordinator data."""

    @pytest.fixture
    def colliding_data(self):
        """Coordinator data with two statefulsets both named 'bot'."""
        return {
            "deployments": {},
            "statefulsets": {
                "c3po_bot": {
                    "name": "bot",
                    "namespace": "c3po",
                    "replicas": 10,
                    "available_replicas": 10,
                    "ready_replicas": 10,
                },
                "toothless_bot": {
                    "name": "bot",
                    "namespace": "toothless",
                    "replicas": 0,
                    "available_replicas": 0,
                    "ready_replicas": 0,
                },
            },
            "daemonsets": {},
            "cronjobs": {},
            "jobs": {},
            "nodes": {},
            "pods": {},
            "pods_count": 0,
            "nodes_count": 0,
            "last_update": 1700000000.0,
        }

    def _hass_with(self, mock_hass, data):
        _load_entries(
            mock_hass,
            _make_entry("entry_1", _make_coordinator(data), {"cluster_name": "test"}),
        )
        return mock_hass

    def test_overview_counts_both_statefulsets(self, mock_hass, colliding_data):
        """Both same-named statefulsets are counted (was 1 before the fix)."""
        hass = self._hass_with(mock_hass, colliding_data)
        result = _get_cluster_overview_data(hass)
        assert result["clusters"][0]["counts"]["statefulsets"] == 2

    def test_namespace_breakdown_one_per_namespace(self, colliding_data):
        """Each namespace reports its own statefulset."""
        result = _build_namespace_breakdown(colliding_data)
        assert result["c3po"]["statefulsets"] == 1
        assert result["toothless"]["statefulsets"] == 1

    def test_workloads_list_returns_both(self, mock_hass, colliding_data):
        """Workloads list returns both entries with their own data."""
        hass = self._hass_with(mock_hass, colliding_data)
        result = _get_workloads_list_data(hass)
        statefulsets = result["clusters"][0]["statefulsets"]
        assert len(statefulsets) == 2
        by_ns = {s["namespace"]: s for s in statefulsets}
        assert by_ns["c3po"]["name"] == "bot"
        assert by_ns["c3po"]["replicas"] == 10
        assert by_ns["toothless"]["name"] == "bot"
        assert by_ns["toothless"]["replicas"] == 0


class TestWebsocketDeletePod:
    """Drive kubernetes/pods/delete through HA's real WebSocket stack.

    ``websocket_delete_pod`` is decorated with ``require_admin`` +
    ``websocket_command`` + ``async_response``, which turns it into a
    scheduling wrapper — it can't be awaited directly with a mock hass, so
    these tests register the command for real and talk to it over a
    WebSocket connection (see ``add_loaded_client_entry``).
    """

    @staticmethod
    def _msg(msg_id: int, entry_id: str = "entry_1") -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/pods/delete",
            "entry_id": entry_id,
            "pod_name": "nginx-abc123",
            "namespace": "default",
        }

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("pod_name", ".."),
            ("pod_name", "."),
            ("pod_name", "pod\n"),
            ("namespace", "a/b"),
            ("namespace", "default\n"),
            ("namespace", "a.b"),
            ("namespace", "Default"),
            ("pod_name", "X"),
        ],
    )
    async def test_invalid_names_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
    ):
        """Names that are not valid Kubernetes names never reach the client."""
        client = MagicMock()
        client.delete_pod = AsyncMock()
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({**self._msg(1), field: value})
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.delete_pod.assert_not_called()

    async def test_delete_pod_success(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Test successful pod deletion."""
        client = MagicMock()
        client.delete_pod = AsyncMock(return_value=True)
        coordinator = add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(1))
        msg = await ws.receive_json()

        assert msg["success"] is True
        assert msg["result"] == {"success": True}
        client.delete_pod.assert_awaited_once_with("nginx-abc123", "default")
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_delete_pod_failure(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Test pod deletion failure returns error."""
        client = MagicMock()
        client.delete_pod = AsyncMock(return_value=False)
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(2))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "delete_failed"
        assert (
            msg["error"]["message"]
            == "Failed to delete pod nginx-abc123 in namespace default"
        )

    async def test_delete_pod_entry_not_found(
        self, hass: HomeAssistant, hass_ws_client
    ):
        """Test pod deletion with invalid entry_id."""
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(3, entry_id="nonexistent"))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "not_found"

    async def test_non_admin_is_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """A read-only user is refused before the handler runs."""
        client = MagicMock()
        client.delete_pod = AsyncMock(return_value=True)
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json(self._msg(4))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"
        client.delete_pod.assert_not_called()


_POD_LOGS_ENABLED = {"enable_pod_logs": True}


class TestWebsocketPodLogs:
    """Drive kubernetes/pods/logs through HA's real WebSocket stack.

    Decorated like ``websocket_delete_pod`` — see ``TestWebsocketDeletePod``.
    """

    @staticmethod
    def _msg(msg_id: int, entry_id: str = "entry_1", **extra) -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/pods/logs",
            "entry_id": entry_id,
            "pod_name": "nginx-abc123",
            "namespace": "default",
            **extra,
        }

    async def _send(self, hass, hass_ws_client, msg, token=None) -> dict:
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, token) if token else await hass_ws_client(hass)
        await ws.send_json(msg)
        return await ws.receive_json()

    async def test_returns_logs_with_defaults(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Logs and the truncated flag are returned; defaults are applied."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock(return_value=("hello\n", True))
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is True
        assert msg["result"] == {"logs": "hello\n", "truncated": True}
        client.get_pod_logs.assert_awaited_once_with(
            "nginx-abc123",
            "default",
            container=None,
            tail_lines=200,
            previous=False,
        )

    async def test_passes_options(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """container, tail_lines and previous reach the client."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock(return_value=("", False))
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(
            hass,
            hass_ws_client,
            self._msg(1, container="sidecar", tail_lines=2000, previous=True),
        )

        assert msg["success"] is True
        client.get_pod_logs.assert_awaited_once_with(
            "nginx-abc123",
            "default",
            container="sidecar",
            tail_lines=2000,
            previous=True,
        )

    async def test_disabled_by_default(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Without the opt-in option the command refuses and fetches nothing."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock()
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"]["code"] == "disabled"
        client.get_pod_logs.assert_not_called()

    @pytest.mark.parametrize(
        ("status", "code"),
        [(403, "forbidden"), (404, "logs_failed"), (None, "logs_failed")],
    )
    async def test_api_error_maps_to_code(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        status,
        code,
    ):
        """A 403 is reported as forbidden, any other API error as logs_failed."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock(
            side_effect=KubernetesApiError("pod logs request failed", status)
        )
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"]["code"] == code
        assert "pod logs request failed" in msg["error"]["message"]

    async def test_transport_error(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """A transport error becomes logs_failed instead of an unhandled error."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock(
            side_effect=TimeoutError("https://10.0.0.1:6443 timed out")
        )
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"]["code"] == "logs_failed"
        # Transport details stay in the log, not in the browser.
        assert msg["error"]["message"] == "Failed to fetch logs"

    @pytest.mark.parametrize("tail_lines", [9, 2001])
    async def test_tail_lines_out_of_range(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry, tail_lines
    ):
        """tail_lines outside the allowed range is rejected by the schema."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock()
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(
            hass, hass_ws_client, self._msg(1, tail_lines=tail_lines)
        )

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.get_pod_logs.assert_not_called()

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("pod_name", ".."),
            ("pod_name", "."),
            ("pod_name", "pod\n"),
            ("namespace", "a/b"),
            ("namespace", "default\n"),
            ("namespace", "a.b"),
            ("namespace", "Default"),
            ("pod_name", "X"),
        ],
    )
    async def test_invalid_names_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
    ):
        """Names that are not valid Kubernetes names never reach the client."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock()
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(hass, hass_ws_client, {**self._msg(1), field: value})

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.get_pod_logs.assert_not_called()

    async def test_entry_not_found(self, hass: HomeAssistant, hass_ws_client):
        """An unknown entry_id is reported as not_found."""
        msg = await self._send(
            hass, hass_ws_client, self._msg(1, entry_id="nonexistent")
        )

        assert msg["success"] is False
        assert msg["error"]["code"] == "not_found"

    async def test_non_admin_is_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """A read-only user is refused before the handler runs."""
        client = MagicMock()
        client.get_pod_logs = AsyncMock()
        add_loaded_client_entry(client, options=_POD_LOGS_ENABLED)

        msg = await self._send(
            hass, hass_ws_client, self._msg(1), hass_read_only_access_token
        )

        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"
        client.get_pod_logs.assert_not_called()

    @pytest.mark.parametrize(
        ("options", "expected"), [(None, False), (_POD_LOGS_ENABLED, True)]
    )
    async def test_pods_list_carries_flag(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        options,
        expected,
    ):
        """pods/list tells the panel per cluster whether to offer the button."""
        coordinator = add_loaded_client_entry(MagicMock(), options=options)
        coordinator.data = {"pods": {}}

        msg = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )

        assert msg["success"] is True
        assert msg["result"]["clusters"][0]["pod_logs_enabled"] is expected

    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            ({"pods": {}, "pod_metrics_available": True}, True),
            ({"pods": {}, "pod_metrics_available": False}, False),
            ({"pods": {}}, False),
        ],
    )
    async def test_pods_and_workloads_list_carry_metrics_available(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        data,
        expected,
    ):
        """Both lists tell the panel per cluster whether pod metrics exist."""
        coordinator = add_loaded_client_entry(MagicMock())
        coordinator.data = data

        pods = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )
        workloads = await self._send(
            hass, hass_ws_client, {"id": 2, "type": "kubernetes/workloads/list"}
        )

        assert pods["result"]["clusters"][0]["metrics_available"] is expected
        assert workloads["result"]["clusters"][0]["metrics_available"] is expected

    async def test_metrics_available_false_without_data(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """No coordinator data yet means metrics are not available."""
        coordinator = add_loaded_client_entry(MagicMock())
        coordinator.data = None

        workloads = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/workloads/list"}
        )

        assert workloads["result"]["clusters"][0]["metrics_available"] is False

    async def test_pods_list_fetches_live_when_pods_disabled(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """With pod collection off, pods/list lists pods live from the API."""
        pod = {"name": "web-1", "namespace": "default", "containers": ["web"]}
        client = MagicMock()
        client.get_pods = AsyncMock(return_value=[pod])
        coordinator = add_loaded_client_entry(
            client, options={**_POD_LOGS_ENABLED, "disabled_resources": ["pods"]}
        )
        coordinator.data = {"pods": {}}

        msg = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )

        assert msg["success"] is True
        assert msg["result"]["clusters"][0]["pods"] == [pod]
        client.get_pods.assert_awaited_once()

    async def test_pods_list_live_fetch_failure_returns_empty(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry, caplog
    ):
        """A failing live fetch leaves that cluster empty instead of failing."""
        client = MagicMock()
        client.get_pods = AsyncMock(side_effect=KubernetesApiError("boom"))
        coordinator = add_loaded_client_entry(
            client, options={"disabled_resources": ["pods"]}
        )
        coordinator.data = {"pods": {}}

        msg = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )

        assert msg["success"] is True
        assert msg["result"]["clusters"][0]["pods"] == []
        assert any(
            r.levelno == logging.WARNING and "Live pod list failed" in r.getMessage()
            for r in caplog.records
        )

    async def test_pods_list_uses_coordinator_when_pods_enabled(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """With pod collection on, no live API call is made."""
        client = MagicMock()
        client.get_pods = AsyncMock()
        coordinator = add_loaded_client_entry(client)
        coordinator.data = {"pods": {"default_a": {"name": "a"}}}

        msg = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )

        assert msg["result"]["clusters"][0]["pods"] == [{"name": "a"}]
        client.get_pods.assert_not_called()

    async def test_pods_list_mixed_entries(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Each cluster gets its own source: live for disabled, cached otherwise."""
        cached_client = MagicMock()
        cached_client.get_pods = AsyncMock()
        cached = add_loaded_client_entry(cached_client, entry_id="entry_1")
        cached.data = {"pods": {"default_a": {"name": "a"}}}
        live_client = MagicMock()
        live_client.get_pods = AsyncMock(return_value=[{"name": "b"}])
        live = add_loaded_client_entry(
            live_client, entry_id="entry_2", options={"disabled_resources": ["pods"]}
        )
        live.data = {"pods": {}}

        msg = await self._send(
            hass, hass_ws_client, {"id": 1, "type": "kubernetes/pods/list"}
        )

        pods = {c["entry_id"]: c["pods"] for c in msg["result"]["clusters"]}
        assert pods == {"entry_1": [{"name": "a"}], "entry_2": [{"name": "b"}]}
        cached_client.get_pods.assert_not_called()


class TestWebsocketPodsDescribe:
    """Drive kubernetes/pods/describe through HA's real WebSocket stack."""

    _POD: ClassVar[dict] = {"name": "nginx-abc123", "containers": []}
    _EVENTS: ClassVar[list] = [{"type": "Warning", "reason": "BackOff", "count": 3}]

    @staticmethod
    def _msg(msg_id: int, entry_id: str = "entry_1", **extra) -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/pods/describe",
            "entry_id": entry_id,
            "pod_name": "nginx-abc123",
            "namespace": "default",
            **extra,
        }

    async def _send(self, hass, hass_ws_client, msg, token=None) -> dict:
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, token) if token else await hass_ws_client(hass)
        await ws.send_json(msg)
        return await ws.receive_json()

    def _client(self, *, pod_exc=None, events_exc=None) -> MagicMock:
        client = MagicMock()
        client.get_pod_detail = AsyncMock(return_value=self._POD, side_effect=pod_exc)
        client.get_events = AsyncMock(return_value=self._EVENTS, side_effect=events_exc)
        return client

    async def test_returns_pod_and_events(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Both calls run and are returned together."""
        client = self._client()
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is True
        assert msg["result"] == {
            "pod": self._POD,
            "events": self._EVENTS,
            "events_error": None,
        }
        client.get_pod_detail.assert_awaited_once_with("nginx-abc123", "default")
        client.get_events.assert_awaited_once_with("Pod", "nginx-abc123", "default")

    @pytest.mark.parametrize(
        ("events_exc", "code"),
        [
            (KubernetesApiError("events denied", 403), "forbidden"),
            (KubernetesApiError("events broke", 500), "events_failed"),
            (KubernetesApiError("events broke"), "events_failed"),
            (TimeoutError("https://10.0.0.1:6443 timed out"), "events_failed"),
        ],
    )
    async def test_events_failure_degrades_to_detail_only(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        events_exc,
        code,
    ):
        """An events failure keeps the container detail and sets events_error."""
        add_loaded_client_entry(self._client(events_exc=events_exc))

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is True
        assert msg["result"] == {"pod": self._POD, "events": [], "events_error": code}

    @pytest.mark.parametrize(
        ("status", "code"),
        [(403, "forbidden"), (404, "describe_failed"), (None, "describe_failed")],
    )
    async def test_detail_api_error_maps_to_code(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        status,
        code,
    ):
        """A detail API error is an error; Status text is forwarded except on 403."""
        add_loaded_client_entry(
            self._client(
                pod_exc=KubernetesApiError("pod detail request failed", status)
            )
        )

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"]["code"] == code
        if status == 403:
            assert msg["error"]["message"] == "Access to this pod is forbidden"
        else:
            assert "pod detail request failed" in msg["error"]["message"]

    async def test_detail_transport_error(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """A transport error gets a fixed message, not the host/URL."""
        add_loaded_client_entry(
            self._client(pod_exc=TimeoutError("https://10.0.0.1:6443 timed out"))
        )

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"]["code"] == "describe_failed"
        assert msg["error"]["message"] == "Failed to fetch pod"

    @pytest.mark.parametrize(
        ("field", "value"),
        [("pod_name", ".."), ("pod_name", "pod\n"), ("namespace", "a/b")],
    )
    async def test_invalid_names_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
    ):
        """Invalid names never reach the client."""
        client = self._client()
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client, {**self._msg(1), field: value})

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.get_pod_detail.assert_not_called()
        client.get_events.assert_not_called()

    async def test_entry_not_found(self, hass: HomeAssistant, hass_ws_client):
        """An entry that is not loaded is reported as not_found."""
        msg = await self._send(
            hass, hass_ws_client, self._msg(1, entry_id="nonexistent")
        )

        assert msg["success"] is False
        assert msg["error"]["code"] == "not_found"

    @pytest.mark.parametrize(("admin_only", "success"), [(False, True), (True, False)])
    async def test_non_admin_follows_panel_access(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
        admin_only,
        success,
    ):
        """A read command: non-admins are served unless the panel is admin-only."""
        add_loaded_client_entry(
            self._client(), options={"panel_admin_only": admin_only}
        )

        msg = await self._send(
            hass, hass_ws_client, self._msg(1), hass_read_only_access_token
        )

        assert msg["success"] is success
        if not success:
            assert msg["error"]["code"] == "unauthorized"


class TestWebsocketEventsList:
    """Drive kubernetes/events/list through HA's real WebSocket stack."""

    _EVENTS: ClassVar[list] = [
        {"namespace": "apps", "kind": "Pod", "name": "web-1", "reason": "BackOff"}
    ]

    async def _send(self, hass, hass_ws_client) -> dict:
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "kubernetes/events/list"})
        return await ws.receive_json()

    async def test_returns_events_per_cluster(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Each loaded entry is asked live and reported under its own cluster."""
        client = MagicMock()
        client.get_warning_events = AsyncMock(return_value=self._EVENTS)
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client)

        assert msg["success"] is True
        assert msg["result"] == {
            "clusters": [
                {
                    "entry_id": "entry_1",
                    "cluster_name": "test",
                    "events": self._EVENTS,
                    "events_error": None,
                }
            ]
        }
        client.get_warning_events.assert_awaited_once_with()

    @pytest.mark.parametrize(
        ("exc", "code"),
        [
            (KubernetesApiError("events denied", 403), "forbidden"),
            (KubernetesApiError("events broke", 500), "events_failed"),
            (TimeoutError("https://10.0.0.1:6443 timed out"), "events_failed"),
        ],
    )
    async def test_failing_cluster_reports_error_others_unaffected(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry, exc, code
    ):
        """One failing cluster gets events_error; the command still succeeds."""
        broken = MagicMock()
        broken.get_warning_events = AsyncMock(side_effect=exc)
        add_loaded_client_entry(broken)
        healthy = MagicMock()
        healthy.get_warning_events = AsyncMock(return_value=self._EVENTS)
        add_loaded_client_entry(healthy, entry_id="entry_2")

        msg = await self._send(hass, hass_ws_client)

        assert msg["success"] is True
        by_entry = {c["entry_id"]: c for c in msg["result"]["clusters"]}
        assert by_entry["entry_1"]["events"] == []
        assert by_entry["entry_1"]["events_error"] == code
        assert by_entry["entry_2"]["events"] == self._EVENTS
        assert by_entry["entry_2"]["events_error"] is None


class TestWebsocketWorkloadsDescribe:
    """Drive kubernetes/workloads/describe through HA's real WebSocket stack.

    The error mapping is shared with pods/describe (``_send_describe``), which
    ``TestWebsocketPodsDescribe`` covers case by case.
    """

    _DETAIL: ClassVar[dict] = {"kind": "Deployment", "name": "web", "pods": []}
    _EVENTS: ClassVar[list] = [{"type": "Normal", "reason": "ScalingReplicaSet"}]

    @staticmethod
    def _msg(msg_id: int, entry_id: str = "entry_1", **extra) -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/workloads/describe",
            "entry_id": entry_id,
            "kind": "Deployment",
            "name": "web",
            "namespace": "default",
            **extra,
        }

    async def _send(self, hass, hass_ws_client, msg, token=None) -> dict:
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, token) if token else await hass_ws_client(hass)
        await ws.send_json(msg)
        return await ws.receive_json()

    def _client(self, *, detail_exc=None, events_exc=None) -> MagicMock:
        client = MagicMock()
        client.get_workload_detail = AsyncMock(
            return_value=self._DETAIL, side_effect=detail_exc
        )
        client.get_events = AsyncMock(return_value=self._EVENTS, side_effect=events_exc)
        return client

    @pytest.mark.parametrize("kind", ["Deployment", "StatefulSet", "DaemonSet"])
    async def test_returns_workload_and_events(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry, kind
    ):
        """Detail and events of the given kind are returned together."""
        client = self._client()
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client, self._msg(1, kind=kind))

        assert msg["success"] is True
        assert msg["result"] == {
            "workload": self._DETAIL,
            "events": self._EVENTS,
            "events_error": None,
        }
        client.get_workload_detail.assert_awaited_once_with(kind, "web", "default")
        client.get_events.assert_awaited_once_with(kind, "web", "default")

    async def test_events_forbidden_degrades(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """The minimal RBAC set has no events rule: detail only."""
        add_loaded_client_entry(
            self._client(events_exc=KubernetesApiError("denied", 403))
        )

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["result"] == {
            "workload": self._DETAIL,
            "events": [],
            "events_error": "forbidden",
        }

    @pytest.mark.parametrize(
        ("exc", "code", "message"),
        [
            (
                KubernetesApiError("x", 403),
                "forbidden",
                "Access to this workload is forbidden",
            ),
            (
                KubernetesApiError("Deployment default/web not found", 404),
                "describe_failed",
                "Deployment default/web not found",
            ),
            (
                TimeoutError("https://10.0.0.1:6443"),
                "describe_failed",
                "Failed to fetch workload",
            ),
        ],
    )
    async def test_detail_failure(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        exc,
        code,
        message,
    ):
        """A detail failure is an error with the shared mapping."""
        add_loaded_client_entry(self._client(detail_exc=exc))

        msg = await self._send(hass, hass_ws_client, self._msg(1))

        assert msg["success"] is False
        assert msg["error"] == {"code": code, "message": message}

    @pytest.mark.parametrize(
        ("field", "value"),
        [("kind", "CronJob"), ("name", ".."), ("namespace", "a/b")],
    )
    async def test_invalid_input_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
    ):
        """Unsupported kinds and invalid names never reach the client."""
        client = self._client()
        add_loaded_client_entry(client)

        msg = await self._send(hass, hass_ws_client, {**self._msg(1), field: value})

        assert msg["error"]["code"] == "invalid_format"
        client.get_workload_detail.assert_not_called()

    async def test_entry_not_found(self, hass: HomeAssistant, hass_ws_client):
        """An entry that is not loaded is reported as not_found."""
        msg = await self._send(
            hass, hass_ws_client, self._msg(1, entry_id="nonexistent")
        )

        assert msg["error"]["code"] == "not_found"

    async def test_admin_only_panel_refuses_non_admin(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """A read command behind _require_panel_access."""
        add_loaded_client_entry(self._client(), options={"panel_admin_only": True})

        msg = await self._send(
            hass, hass_ws_client, self._msg(1), hass_read_only_access_token
        )

        assert msg["error"]["code"] == "unauthorized"


class TestWebsocketDeleteJob:
    """Drive kubernetes/jobs/delete through HA's real WebSocket stack.

    ``websocket_delete_job`` is decorated the same way as
    ``websocket_delete_pod`` — see ``TestWebsocketDeletePod``.
    """

    @staticmethod
    def _msg(msg_id: int, entry_id: str = "entry_1") -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/jobs/delete",
            "entry_id": entry_id,
            "job_name": "my-job-abc123",
            "namespace": "default",
        }

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("job_name", ".."),
            ("job_name", "."),
            ("job_name", "job\n"),
            ("namespace", "a/b"),
            ("namespace", "default\n"),
            ("namespace", "a.b"),
            ("namespace", "Default"),
            ("job_name", "X"),
        ],
    )
    async def test_invalid_names_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
    ):
        """Names that are not valid Kubernetes names never reach the client."""
        client = MagicMock()
        client.delete_job = AsyncMock()
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({**self._msg(1), field: value})
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.delete_job.assert_not_called()

    async def test_delete_job_success(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Test successful job deletion."""
        client = MagicMock()
        client.delete_job = AsyncMock(return_value=True)
        coordinator = add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(1))
        msg = await ws.receive_json()

        assert msg["success"] is True
        assert msg["result"] == {"success": True}
        client.delete_job.assert_awaited_once_with("my-job-abc123", "default")
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_delete_job_failure(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """Test job deletion failure returns error."""
        client = MagicMock()
        client.delete_job = AsyncMock(return_value=False)
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(2))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "delete_failed"
        assert (
            msg["error"]["message"]
            == "Failed to delete job my-job-abc123 in namespace default"
        )

    async def test_delete_job_entry_not_found(
        self, hass: HomeAssistant, hass_ws_client
    ):
        """Test job deletion with invalid entry_id."""
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._msg(3, entry_id="nonexistent"))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "not_found"

    async def test_non_admin_is_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """A read-only user is refused before the handler runs."""
        client = MagicMock()
        client.delete_job = AsyncMock(return_value=True)
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json(self._msg(4))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"
        client.delete_job.assert_not_called()


class TestWebsocketSubscribeUpdates:
    """End-to-end tests for kubernetes/subscribe_updates.

    The command is decorated with ``require_admin``-style wrappers, so it is
    driven through a real WebSocket connection.
    """

    async def test_signal_pushes_event_and_unsubscribe_stops_it(
        self, hass: HomeAssistant, hass_ws_client
    ):
        """A signal (as any, e.g. a reloaded, coordinator sends) pushes an event."""
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({"id": 1, "type": "kubernetes/subscribe_updates"})
        assert (await ws.receive_json())["success"] is True

        async_dispatcher_send(hass, SIGNAL_COORDINATOR_UPDATED)
        event = await ws.receive_json()
        assert event["id"] == 1
        assert event["event"] == {"event": "updated"}

        await ws.send_json({"id": 2, "type": "unsubscribe_events", "subscription": 1})
        assert (await ws.receive_json())["success"] is True

        async_dispatcher_send(hass, SIGNAL_COORDINATOR_UPDATED)
        await hass.async_block_till_done()
        # Any further message would be a leaked push: ping must be answered next.
        await ws.send_json({"id": 3, "type": "ping"})
        assert (await ws.receive_json())["type"] == "pong"


class TestWebsocketSuspendCronJobEndToEnd:
    """Drive kubernetes/cronjobs/suspend through HA's real WebSocket stack.

    ``websocket_suspend_cronjob`` is decorated with ``require_admin`` +
    ``websocket_command`` + ``async_response``, which turns it into a
    scheduling wrapper — it can't be awaited directly with a mock hass, so
    these tests register the command for real and talk to it over a
    WebSocket connection.
    """

    @staticmethod
    def _suspend_msg(msg_id: int, suspend: bool, entry_id: str = "entry_1") -> dict:
        return {
            "id": msg_id,
            "type": "kubernetes/cronjobs/suspend",
            "entry_id": entry_id,
            "cronjob_name": "backup",
            "namespace": "default",
            "suspend": suspend,
        }

    @pytest.mark.parametrize("suspend", [True, False])
    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("cronjob_name", ".."),
            ("cronjob_name", "."),
            ("cronjob_name", "backup\n"),
            ("namespace", "a/b"),
            ("namespace", "default\n"),
            ("namespace", "a.b"),
            ("namespace", "Default"),
            ("cronjob_name", "X"),
        ],
    )
    async def test_invalid_names_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        add_loaded_client_entry,
        field,
        value,
        suspend,
    ):
        """Names that are not valid Kubernetes names never reach the client."""
        client = MagicMock()
        client.suspend_cronjob = AsyncMock()
        client.resume_cronjob = AsyncMock()
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json({**self._suspend_msg(1, suspend), field: value})
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "invalid_format"
        client.suspend_cronjob.assert_not_called()
        client.resume_cronjob.assert_not_called()

    async def test_admin_can_suspend(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """An admin connection suspends the CronJob and gets success back."""
        client = MagicMock()
        client.suspend_cronjob = AsyncMock(return_value={"success": True})
        coordinator = add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._suspend_msg(5, True))
        msg = await ws.receive_json()

        assert msg["id"] == 5
        assert msg["success"] is True
        assert msg["result"] == {"success": True}
        client.suspend_cronjob.assert_awaited_once_with("backup", "default")
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_resume_success(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """suspend=False calls resume_cronjob, refreshes, and reports success."""
        client = MagicMock()
        client.resume_cronjob = AsyncMock(return_value={"success": True})
        coordinator = add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._suspend_msg(7, False))
        msg = await ws.receive_json()

        assert msg["success"] is True
        assert msg["result"] == {"success": True}
        client.resume_cronjob.assert_awaited_once_with("backup", "default")
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_failure_forwards_client_error(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """A failed client call surfaces the client's error text, no refresh."""
        client = MagicMock()
        client.suspend_cronjob = AsyncMock(
            return_value={"success": False, "error": "403 Forbidden"}
        )
        coordinator = add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._suspend_msg(8, True))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "suspend_failed"
        assert msg["error"]["message"] == "403 Forbidden"
        coordinator.async_request_refresh.assert_not_called()

    async def test_failure_without_error_text(
        self, hass: HomeAssistant, hass_ws_client, add_loaded_client_entry
    ):
        """A failed call with no error text gets a generic message naming the target."""
        client = MagicMock()
        client.resume_cronjob = AsyncMock(return_value={"success": False})
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._suspend_msg(9, False))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "resume_failed"
        assert (
            msg["error"]["message"]
            == "Failed to resume CronJob backup in namespace default"
        )

    async def test_entry_not_found(self, hass: HomeAssistant, hass_ws_client):
        """An unknown entry_id returns not_found."""
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass)

        await ws.send_json(self._suspend_msg(10, True, entry_id="missing"))
        msg = await ws.receive_json()

        assert msg["success"] is False
        assert msg["error"]["code"] == "not_found"

    async def test_non_admin_is_rejected(
        self,
        hass: HomeAssistant,
        hass_ws_client,
        hass_read_only_access_token,
        add_loaded_client_entry,
    ):
        """A read-only user is refused before the handler runs."""
        client = MagicMock()
        client.resume_cronjob = AsyncMock(return_value={"success": True})
        add_loaded_client_entry(client)
        async_register_websocket_commands(hass)
        ws = await hass_ws_client(hass, hass_read_only_access_token)

        await ws.send_json(self._suspend_msg(6, False))
        msg = await ws.receive_json()

        assert msg["id"] == 6
        assert msg["success"] is False
        assert msg["error"]["code"] == "unauthorized"
        client.resume_cronjob.assert_not_called()
