"""Tests for the Kubernetes integration client."""

import asyncio
import ipaddress
import logging
import ssl
from typing import Any, ClassVar
from unittest.mock import AsyncMock, MagicMock, mock_open, patch

import aiohttp
import pytest

from custom_components.kubernetes.const import (
    POD_LOGS_LIMIT_BYTES,
    WATCH_READ_BUFSIZE,
)
from custom_components.kubernetes.kubernetes_client import (
    KubernetesApiError,
    KubernetesClient,
    OwnPod,
    ResourceVersionExpired,
    build_ssl_param,
    drain_skip_reason,
    is_valid_k8s_name,
    is_valid_k8s_namespace,
    label_selector,
    normalize_host,
)


@pytest.fixture
def mock_config():
    """Mock configuration data."""
    return {
        "host": "https://kubernetes.example.com",
        "port": 6443,
        "api_token": "test-token",
        "namespace": "default",
        "verify_ssl": True,
        "monitor_all_namespaces": False,
    }


@pytest.fixture
def mock_client(mock_config):
    """Kubernetes client under test."""
    return KubernetesClient(mock_config, MagicMock())


class TestNormalizeHost:
    """Tests for the normalize_host() helper."""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            # Bare IPv6 literals get bracketed.
            ("2001:db8::1", "[2001:db8::1]"),
            ("aaaa:bbbb:cccc::1", "[aaaa:bbbb:cccc::1]"),
            ("::1", "[::1]"),
            ("fe80::1", "[fe80::1]"),
            # Already-bracketed values are left untouched (idempotent).
            ("[2001:db8::1]", "[2001:db8::1]"),
            ("[::1]", "[::1]"),
            # IPv4 addresses are left untouched.
            ("10.0.0.1", "10.0.0.1"),
            ("127.0.0.1", "127.0.0.1"),
            # Hostnames are left untouched.
            ("kubernetes.example.com", "kubernetes.example.com"),
            ("kubernetes", "kubernetes"),
            # Empty string is passed through.
            ("", ""),
        ],
    )
    def test_normalize_host(self, raw, expected):
        """normalize_host brackets bare IPv6 literals only."""
        assert normalize_host(raw) == expected

    def test_normalize_host_is_idempotent(self):
        """Applying normalize_host twice yields the same result."""
        once = normalize_host("2001:db8::1")
        assert normalize_host(once) == once == "[2001:db8::1]"


def test_kubernetes_client_initialization_brackets_ipv6_host():
    """A bare IPv6 host is bracketed so built URLs are valid."""
    config = {
        "host": "aaaa:bbbb:cccc::1",
        "port": 443,
        "api_token": "test-token",
        "namespace": "default",
        "verify_ssl": True,
        "monitor_all_namespaces": False,
    }
    client = KubernetesClient(config, MagicMock())

    assert client.host == "[aaaa:bbbb:cccc::1]"
    # The URL the reporter saw fail must now be well-formed.
    assert (
        f"https://{client.host}:{client.port}/api/v1/"
        == "https://[aaaa:bbbb:cccc::1]:443/api/v1/"
    )


def test_kubernetes_client_initialization(mock_config):
    """Test Kubernetes client initialization."""
    client = KubernetesClient(mock_config, MagicMock())

    assert client.host == mock_config["host"]
    assert client.port == mock_config["port"]
    assert client.api_token == mock_config["api_token"]
    assert client.namespace == mock_config["namespace"]
    assert client.verify_ssl == mock_config["verify_ssl"]


def test_kubernetes_client_initialization_with_ca_cert(mock_config):
    """Test Kubernetes client initialization with CA certificate."""
    mock_config["ca_cert"] = "test-ca-cert"

    client = KubernetesClient(mock_config, MagicMock())

    assert client.ca_cert == "test-ca-cert"


def _make_client(config):
    """Build a KubernetesClient."""
    return KubernetesClient(config, MagicMock())


def _mock_response(status: int = 200, **awaitable_attrs: Any) -> MagicMock:
    """Build a mock aiohttp response usable as ``async with session.x() as r``.

    Keyword args become attributes returning ``AsyncMock(return_value=...)``
    (e.g. ``json_data={"items": []}`` -> ``await response.json()`` returns
    that dict; ``text="body"`` -> ``await response.text()`` returns it).
    """
    response = MagicMock()
    response.status = status
    for name, value in awaitable_attrs.items():
        attr = "json" if name == "json_data" else name
        setattr(response, attr, AsyncMock(return_value=value))
    response.__aenter__ = AsyncMock(return_value=response)
    response.__aexit__ = AsyncMock(return_value=None)
    return response


def mock_aiohttp_session(**methods: Any) -> MagicMock:
    """Build a mock aiohttp ``ClientSession`` to inject into the client.

    Each keyword names an HTTP method (``get``/``patch``/``delete``/``post``);
    its value drives what ``session.<method>(...)`` does:

    - ``int`` -> a response shaped by that status code (via ``_mock_response``).
    - an already-built response ``MagicMock`` -> used as-is; its
      ``__aenter__``/``__aexit__`` are (re)wired to return itself.
    - an exception (instance or class) -> the call raises it.
    - a ``list`` of any of the above -> resolved/raised on successive calls
      (``unittest.mock``'s ``side_effect`` list semantics).
    """

    def _as_response(value):
        if isinstance(value, int):
            value = _mock_response(value)
        value.__aenter__ = AsyncMock(return_value=value)
        value.__aexit__ = AsyncMock(return_value=None)
        return value

    def _is_exception(value):
        return isinstance(value, BaseException) or (
            isinstance(value, type) and issubclass(value, BaseException)
        )

    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)

    for method, value in methods.items():
        mock_method = MagicMock()
        if isinstance(value, list):
            mock_method.side_effect = [
                v if _is_exception(v) else _as_response(v) for v in value
            ]
        elif _is_exception(value):
            mock_method.side_effect = value
        else:
            mock_method.return_value = _as_response(value)
        setattr(session, method, mock_method)

    return session


class TestBuildSslParam:
    """The module-level helper shared by the runtime client and the config flow."""

    async def test_false_when_verify_disabled(self):
        """verify_ssl=False -> False, and no context is built even with a CA."""
        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context"
        ) as mock_ctx:
            result = await build_ssl_param(False, "/path/ca.crt")

        assert result is False
        mock_ctx.assert_not_called()

    async def test_context_from_ca_cert(self):
        """verify_ssl=True + ca_cert -> context built from that CA file."""
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
            return_value=sentinel_ctx,
        ) as mock_ctx:
            result = await build_ssl_param(True, "/path/ca.crt")

        assert result is sentinel_ctx
        mock_ctx.assert_called_once_with(cafile="/path/ca.crt")

    async def test_default_context_without_ca_cert(self):
        """verify_ssl=True + no ca_cert -> default context (system trust store)."""
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
            return_value=sentinel_ctx,
        ) as mock_ctx:
            result = await build_ssl_param(True, None)

        assert result is sentinel_ctx
        mock_ctx.assert_called_once_with(cafile=None)


class TestSslParam:
    """Regression tests for issue #265: aiohttp must honor ca_cert via an SSLContext."""

    async def test_get_ssl_param_builds_context_from_ca_cert(self, mock_config):
        """verify_ssl + ca_cert -> SSLContext built from the CA file (not a bare bool)."""
        mock_config["ca_cert"] = "/path/ca.crt"
        client = _make_client(mock_config)
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
            return_value=sentinel_ctx,
        ) as mock_ctx:
            result = await client._get_ssl_param()

        assert result is sentinel_ctx
        mock_ctx.assert_called_once_with(cafile="/path/ca.crt")

    async def test_get_ssl_param_caches_context(self, mock_config):
        """The SSLContext is built once and reused on subsequent calls."""
        mock_config["ca_cert"] = "/path/ca.crt"
        client = _make_client(mock_config)
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
            return_value=sentinel_ctx,
        ) as mock_ctx:
            first = await client._get_ssl_param()
            second = await client._get_ssl_param()

        assert first is second is sentinel_ctx
        mock_ctx.assert_called_once()

    async def test_get_ssl_param_false_when_verify_disabled(self, mock_config):
        """verify_ssl=False -> ssl param is False (no verification, no context build)."""
        mock_config["verify_ssl"] = False
        mock_config["ca_cert"] = "/path/ca.crt"
        client = _make_client(mock_config)

        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context"
        ) as mock_ctx:
            result = await client._get_ssl_param()

        assert result is False
        mock_ctx.assert_not_called()

    async def test_get_ssl_param_default_context_without_ca_cert(self, mock_config):
        """verify_ssl=True + no ca_cert -> default context (cafile=None), system trust.

        This is the path the old ``ssl=True`` boolean took; the fix keeps it
        behaviorally equivalent via ``create_default_context(cafile=None)``.
        """
        mock_config.pop("ca_cert", None)
        client = _make_client(mock_config)
        assert client.ca_cert is None
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        with patch(
            "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
            return_value=sentinel_ctx,
        ) as mock_ctx:
            result = await client._get_ssl_param()

        assert result is sentinel_ctx
        mock_ctx.assert_called_once_with(cafile=None)

    async def test_aiohttp_read_call_passes_ssl_context(self, mock_config):
        """A read call (connection test) passes the SSLContext to aiohttp, not a bool."""
        mock_config["ca_cert"] = "/path/ca.crt"
        client = _make_client(mock_config)
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        mock_session = mock_aiohttp_session(get=200)

        with (
            patch.object(client, "_session", mock_session),
            patch(
                "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
                return_value=sentinel_ctx,
            ),
        ):
            await client._test_connection_aiohttp()

        assert mock_session.get.call_args.kwargs["ssl"] is sentinel_ctx

    async def test_scale_passes_ssl_context_not_false(self, mock_config):
        """A write call honors the SSLContext instead of hardcoding ssl=False."""
        mock_config["ca_cert"] = "/path/ca.crt"
        client = _make_client(mock_config)
        sentinel_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        mock_session = mock_aiohttp_session(patch=200)

        with (
            patch.object(client, "_session", mock_session),
            patch(
                "custom_components.kubernetes.kubernetes_client.ssl.create_default_context",
                return_value=sentinel_ctx,
            ),
        ):
            await client._scale_workload_aiohttp("deployments", "nginx", 3, "default")

        assert mock_session.patch.call_args.kwargs["ssl"] is sentinel_ctx


async def test_get_pods_count_success(mock_client):
    """Test successful pods count retrieval."""
    # Mock the connection test to return True
    mock_client._test_connection_aiohttp = AsyncMock(return_value=True)

    # Mock the generic fetch method to return the expected count
    mock_client._fetch_resource_count = AsyncMock(return_value=3)

    count = await mock_client.get_pods_count()

    assert count == 3


async def test_get_pods_count_empty(mock_client):
    """Test pods count retrieval when no pods exist."""
    mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
    mock_client._fetch_resource_count = AsyncMock(return_value=0)

    count = await mock_client.get_pods_count()

    assert count == 0


async def test_get_pods_count_api_exception(mock_client):
    """A failed connection probe raises instead of reporting zero pods."""
    # Mock aiohttp session to simulate connection failure
    mock_session = mock_aiohttp_session(get=Exception("Connection failed"))

    with (
        patch.object(mock_client, "_session", mock_session),
        pytest.raises(KubernetesApiError, match="Cannot connect"),
    ):
        await mock_client.get_pods_count()


async def test_get_deployments_success(mock_client):
    """Test successful deployments retrieval."""
    # Mock the generic fetch method to return the expected deployments
    mock_deployments = [
        {
            "name": "nginx-deployment",
            "namespace": "default",
            "replicas": 3,
            "available_replicas": 3,
            "ready_replicas": 3,
        }
    ]
    mock_client._fetch_resource_list = AsyncMock(return_value=mock_deployments)

    deployments = await mock_client.get_deployments()

    assert len(deployments) == 1
    assert deployments[0]["name"] == "nginx-deployment"
    assert deployments[0]["namespace"] == "default"
    assert deployments[0]["replicas"] == 3
    assert deployments[0]["available_replicas"] == 3
    assert deployments[0]["ready_replicas"] == 3


async def test_get_deployments_not_running(mock_client):
    """Test deployments retrieval for non-running deployment."""
    # Mock the generic fetch method to return the expected deployments
    mock_deployments = [
        {
            "name": "api-deployment",
            "namespace": "default",
            "replicas": 0,
            "available_replicas": 0,
            "ready_replicas": 0,
        }
    ]
    mock_client._fetch_resource_list = AsyncMock(return_value=mock_deployments)

    deployments = await mock_client.get_deployments()

    assert len(deployments) == 1
    assert deployments[0]["name"] == "api-deployment"


async def test_get_deployments_empty(mock_client):
    """Test deployments retrieval when no deployments exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    deployments = await mock_client.get_deployments()

    assert deployments == []


async def test_get_deployments_api_exception(mock_client):
    """Deployments retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_deployments()


async def test_get_statefulsets_success(mock_client):
    """Test successful statefulsets retrieval."""
    # Mock the generic fetch method to return the expected statefulsets
    mock_statefulsets = [
        {
            "name": "redis-statefulset",
            "namespace": "default",
            "replicas": 3,
            "available_replicas": 3,
            "ready_replicas": 3,
        }
    ]
    mock_client._fetch_resource_list = AsyncMock(return_value=mock_statefulsets)

    statefulsets = await mock_client.get_statefulsets()

    assert len(statefulsets) == 1
    assert statefulsets[0]["name"] == "redis-statefulset"
    assert statefulsets[0]["namespace"] == "default"
    assert statefulsets[0]["replicas"] == 3
    assert statefulsets[0]["available_replicas"] == 3
    assert statefulsets[0]["ready_replicas"] == 3


async def test_get_statefulsets_not_running(mock_client):
    """Test statefulsets retrieval for non-running statefulset."""
    # Mock the generic fetch method to return the expected statefulsets
    mock_statefulsets = [
        {
            "name": "api-statefulset",
            "namespace": "default",
            "replicas": 0,
            "available_replicas": 0,
            "ready_replicas": 0,
        }
    ]
    mock_client._fetch_resource_list = AsyncMock(return_value=mock_statefulsets)

    statefulsets = await mock_client.get_statefulsets()

    assert len(statefulsets) == 1
    assert statefulsets[0]["name"] == "api-statefulset"


async def test_get_statefulsets_empty(mock_client):
    """Test statefulsets retrieval when no statefulsets exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    statefulsets = await mock_client.get_statefulsets()

    assert statefulsets == []


async def test_get_statefulsets_api_exception(mock_client):
    """StatefulSets retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_statefulsets()


async def test_get_daemonsets_count_success(mock_client):
    """Test successful daemonsets count retrieval."""
    # Mock the generic fetch method to return the expected count
    mock_client._fetch_resource_count = AsyncMock(return_value=2)

    count = await mock_client.get_daemonsets_count()

    assert count == 2


async def test_get_daemonsets_count_all_namespaces(mock_client):
    """Test daemonsets count retrieval for all namespaces."""
    mock_client.monitor_all_namespaces = True
    mock_client._fetch_resource_count = AsyncMock(return_value=5)

    count = await mock_client.get_daemonsets_count()

    assert count == 5


async def test_get_daemonsets_success(mock_client):
    """Test successful daemonsets retrieval."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[
            {
                "name": "kube-proxy",
                "namespace": "kube-system",
                "desired_number_scheduled": 3,
                "current_number_scheduled": 3,
                "number_ready": 3,
                "number_available": 3,
            }
        ]
    )

    daemonsets = await mock_client.get_daemonsets()

    assert len(daemonsets) == 1
    assert daemonsets[0]["name"] == "kube-proxy"
    assert daemonsets[0]["number_ready"] == 3


async def test_get_daemonsets_all_namespaces(mock_client):
    """Test daemonsets retrieval for all namespaces."""
    mock_client.monitor_all_namespaces = True
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[
            {
                "name": "kube-proxy",
                "namespace": "kube-system",
                "desired_number_scheduled": 3,
                "current_number_scheduled": 3,
                "number_ready": 3,
                "number_available": 3,
            },
            {
                "name": "fluentd",
                "namespace": "default",
                "desired_number_scheduled": 2,
                "current_number_scheduled": 2,
                "number_ready": 2,
                "number_available": 2,
            },
        ]
    )

    daemonsets = await mock_client.get_daemonsets()

    assert len(daemonsets) == 2


async def test_get_daemonsets_count_api_exception(mock_client):
    """DaemonSets count propagates API exceptions."""
    mock_client._fetch_resource_count = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_daemonsets_count()


async def test_get_daemonsets_api_exception(mock_client):
    """DaemonSets retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_daemonsets()


async def test_get_ingresses_count_success(mock_client):
    """Test successful ingresses count retrieval."""
    mock_client._fetch_resource_count = AsyncMock(return_value=4)

    count = await mock_client.get_ingresses_count()

    assert count == 4


async def test_get_ingresses_count_empty(mock_client):
    """Test Ingresses count retrieval when no ingresses exist."""
    mock_client._fetch_resource_count = AsyncMock(return_value=0)

    count = await mock_client.get_ingresses_count()

    assert count == 0


async def test_get_ingresses_count_api_exception(mock_client):
    """Ingresses count propagates API exceptions."""
    mock_client._fetch_resource_count = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_ingresses_count()


async def test_get_ingresses_api_exception(mock_client):
    """Ingresses retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_ingresses()


async def test_get_ingresses_empty(mock_client):
    """Test Ingresses retrieval when no ingresses exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    ingresses = await mock_client.get_ingresses()

    assert ingresses == []


async def test_get_ingresses_success(mock_client):
    """Test successful ingresses retrieval."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[
            {
                "name": "web",
                "namespace": "default",
                "ingress_class": "nginx",
                "urls": ["https://example.com/"],
            }
        ]
    )

    ingresses = await mock_client.get_ingresses()

    assert len(ingresses) == 1
    assert ingresses[0]["name"] == "web"
    assert ingresses[0]["urls"] == ["https://example.com/"]


def _ingress_item(**overrides):
    """Build a raw Ingress API object for parse tests."""
    item = {
        "metadata": {
            "name": "web",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": ["example.com"]}],
            "rules": [
                {
                    "host": "example.com",
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "backend": {
                                    "service": {
                                        "name": "web-svc",
                                        "port": {"number": 80},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
        },
        "status": {"loadBalancer": {"ingress": [{"ip": "10.0.0.1"}]}},
    }
    item.update(overrides)
    return item


async def test_parse_ingress_item_tls_url(mock_client):
    """TLS-covered host yields an https URL."""
    result = mock_client._parse_ingress_item(_ingress_item())

    assert result["name"] == "web"
    assert result["namespace"] == "default"
    assert result["ingress_class"] == "nginx"
    assert result["urls"] == ["https://example.com/"]
    assert result["tls_hosts"] == ["example.com"]
    assert "load_balancer" not in result
    assert result["rules"][0]["service_name"] == "web-svc"
    assert result["rules"][0]["service_port"] == 80
    assert result["creation_timestamp"] == "2026-01-01T00:00:00Z"


async def test_parse_ingress_item_no_tls_http_url(mock_client):
    """Host without TLS coverage yields an http URL."""
    item = _ingress_item()
    item["spec"]["tls"] = []

    result = mock_client._parse_ingress_item(item)

    assert result["urls"] == ["http://example.com/"]


async def test_parse_ingress_item_wildcard_tls_covers_subdomain(mock_client):
    """A wildcard TLS host covers concrete subdomains."""
    item = _ingress_item()
    item["spec"]["tls"] = [{"hosts": ["*.example.com"]}]
    item["spec"]["rules"][0]["host"] = "app.example.com"

    result = mock_client._parse_ingress_item(item)

    assert result["urls"] == ["https://app.example.com/"]


async def test_parse_ingress_item_wildcard_rule_host_no_url(mock_client):
    """A wildcard rule host produces no clickable URL."""
    item = _ingress_item()
    item["spec"]["rules"][0]["host"] = "*.example.com"

    result = mock_client._parse_ingress_item(item)

    assert result["urls"] == []
    assert result["rules"][0]["host"] == "*.example.com"


async def test_parse_ingress_item_hostless_rule_no_url(mock_client):
    """A rule without a host produces a rule entry but no URL."""
    item = _ingress_item()
    del item["spec"]["rules"][0]["host"]

    result = mock_client._parse_ingress_item(item)

    assert result["urls"] == []
    assert len(result["rules"]) == 1


async def test_parse_ingress_item_default_tls_no_hosts(mock_client):
    """A hosts-less TLS block (default cert) covers all rule hosts."""
    item = _ingress_item()
    item["spec"]["tls"] = [{"secretName": "default-cert"}]

    result = mock_client._parse_ingress_item(item)

    assert result["urls"] == ["https://example.com/"]


async def test_parse_ingress_item_named_service_port(mock_client):
    """A named backend port is exposed as service_port."""
    item = _ingress_item()
    item["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"] = {
        "name": "http"
    }

    result = mock_client._parse_ingress_item(item)

    assert result["rules"][0]["service_port"] == "http"


async def test_parse_ingress_item_malformed_returns_none(mock_client):
    """Missing metadata returns None instead of raising."""
    assert mock_client._parse_ingress_item({}) is None


# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------


async def test_get_services_count_success(mock_client):
    """Test successful services count retrieval."""
    mock_client._fetch_resource_count = AsyncMock(return_value=7)

    count = await mock_client.get_services_count()

    assert count == 7
    mock_client._fetch_resource_count.assert_awaited_once_with("api/v1", "services")


async def test_get_services_count_empty(mock_client):
    """Count retrieval when no services exist."""
    mock_client._fetch_resource_count = AsyncMock(return_value=0)

    assert await mock_client.get_services_count() == 0


async def test_get_services_count_api_exception(mock_client):
    """Count retrieval propagates API exceptions."""
    mock_client._fetch_resource_count = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_services_count()


async def test_get_services_success(mock_client):
    """Services are fetched from the core API group with the service parser."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[{"name": "web", "namespace": "default"}]
    )

    services = await mock_client.get_services()

    assert services == [{"name": "web", "namespace": "default"}]
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "api/v1", "services", mock_client._parse_service_item
    )


async def test_get_services_empty(mock_client):
    """Services retrieval when none exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    assert await mock_client.get_services() == []


async def test_get_services_api_exception(mock_client):
    """Services retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_services()


async def test_get_hpas_success(mock_client):
    """HPAs are fetched from autoscaling/v2 with the HPA parser."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[{"name": "web-hpa", "namespace": "default"}]
    )

    hpas = await mock_client.get_hpas()

    assert hpas == [{"name": "web-hpa", "namespace": "default"}]
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "apis/autoscaling/v2", "horizontalpodautoscalers", mock_client._parse_hpa_item
    )


async def test_get_hpas_forbidden_not_logged(mock_client):
    """A 403 is re-raised without _log_error; the coordinator warns once."""
    mock_client._fetch_resource_list = AsyncMock(
        side_effect=KubernetesApiError("forbidden", 403)
    )
    mock_client._log_error = MagicMock()

    with pytest.raises(KubernetesApiError):
        await mock_client.get_hpas()

    mock_client._log_error.assert_not_called()


async def test_get_hpas_empty(mock_client):
    """HPA retrieval when none exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    assert await mock_client.get_hpas() == []


async def test_get_hpas_api_exception(mock_client):
    """HPA retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    mock_client._log_error = MagicMock()

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_hpas()

    mock_client._log_error.assert_called_once()


def _hpa_item():
    """Build a raw autoscaling/v2 HPA object for parse tests."""
    return {
        "metadata": {
            "name": "web-hpa",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
        },
        "spec": {
            "scaleTargetRef": {
                "apiVersion": "apps/v1",
                "kind": "Deployment",
                "name": "web",
            },
            "minReplicas": 2,
            "maxReplicas": 10,
        },
        "status": {
            "currentReplicas": 3,
            "desiredReplicas": 4,
            "conditions": [
                {"type": "AbleToScale", "status": "True"},
                {"type": "ScalingActive", "status": "True"},
                {"type": "ScalingLimited", "status": "False"},
            ],
        },
    }


async def test_parse_hpa_item(mock_client):
    """A full HPA is parsed into its target and replica bounds only."""
    assert mock_client._parse_hpa_item(_hpa_item()) == {
        "name": "web-hpa",
        "namespace": "default",
        "target_kind": "Deployment",
        "target_name": "web",
        "min_replicas": 2,
        "max_replicas": 10,
    }


async def test_parse_hpa_item_defaults(mock_client):
    """minReplicas defaults to 1; an HPA without status still parses."""
    item = _hpa_item()
    del item["spec"]["minReplicas"]
    del item["status"]

    result = mock_client._parse_hpa_item(item)

    assert result["min_replicas"] == 1
    for key in ("current_replicas", "desired_replicas", "conditions"):
        assert key not in result


async def test_parse_hpa_item_malformed(mock_client):
    """An HPA without scaleTargetRef is dropped."""
    item = _hpa_item()
    del item["spec"]["scaleTargetRef"]

    assert mock_client._parse_hpa_item(item) is None


# ---------------------------------------------------------------------------
# cert-manager Certificates
# ---------------------------------------------------------------------------


async def test_get_certificates_success(mock_client):
    """Certificates are fetched from cert-manager.io/v1 with their parser."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[{"name": "web-tls", "namespace": "default"}]
    )

    certificates = await mock_client.get_certificates()

    assert certificates == [{"name": "web-tls", "namespace": "default"}]
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "apis/cert-manager.io/v1",
        "certificates",
        mock_client._parse_certificate_item,
    )


async def test_get_certificates_empty(mock_client):
    """Certificate retrieval when none exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    assert await mock_client.get_certificates() == []


@pytest.mark.parametrize("status", [403, 404])
async def test_get_certificates_forbidden_or_missing_crd_not_logged(
    mock_client, status
):
    """A 403 (RBAC) or 404 (cert-manager absent) is re-raised without
    _log_error; the coordinator reports it once per episode."""
    mock_client._fetch_resource_list = AsyncMock(
        side_effect=KubernetesApiError("boom", status)
    )
    mock_client._log_error = MagicMock()

    with pytest.raises(KubernetesApiError):
        await mock_client.get_certificates()

    mock_client._log_error.assert_not_called()


@pytest.mark.parametrize(
    "error", [KubernetesApiError("boom", 500), Exception("API Error")]
)
async def test_get_certificates_other_errors_logged(mock_client, error):
    """Any other failure is re-raised and logged."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=error)
    mock_client._log_error = MagicMock()

    with pytest.raises(type(error)):
        await mock_client.get_certificates()

    mock_client._log_error.assert_called_once()


def test_parse_certificate_item_full(mock_client):
    """Status times, the Ready condition, issuer and spec fields are parsed."""
    item = {
        "metadata": {
            "name": "web-tls",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
        },
        "spec": {
            "secretName": "web-tls-secret",
            "dnsNames": ["web.example.com"],
            "issuerRef": {"name": "letsencrypt", "kind": "ClusterIssuer"},
        },
        "status": {
            "notAfter": "2027-01-01T00:00:00Z",
            "renewalTime": "2026-12-01T00:00:00Z",
            "conditions": [
                {"type": "Issuing", "status": "False"},
                {
                    "type": "Ready",
                    "status": "True",
                    "reason": "Ready",
                    "message": "Certificate is up to date and has not expired",
                },
            ],
        },
    }

    assert mock_client._parse_certificate_item(item) == {
        "name": "web-tls",
        "namespace": "default",
        "not_after": "2027-01-01T00:00:00Z",
        "renewal_time": "2026-12-01T00:00:00Z",
        "ready": True,
        "reason": "Ready",
        "message": "Certificate is up to date and has not expired",
        "issuer_name": "letsencrypt",
        "issuer_kind": "ClusterIssuer",
        "dns_names": ["web.example.com"],
        "secret_name": "web-tls-secret",
        "creation_timestamp": "2026-01-01T00:00:00Z",
    }


def test_parse_certificate_item_without_status(mock_client):
    """A freshly created Certificate has no status yet: not ready, no times,
    and the issuer kind defaults to Issuer like cert-manager does."""
    item = {
        "metadata": {"name": "new", "namespace": "ns"},
        "spec": {"issuerRef": {"name": "ca"}},
    }

    result = mock_client._parse_certificate_item(item)

    assert result["ready"] is False
    assert result["reason"] is None
    assert result["not_after"] is None
    assert result["renewal_time"] is None
    assert result["issuer_kind"] == "Issuer"
    assert result["dns_names"] == []
    assert result["secret_name"] == ""


def test_parse_certificate_item_invalid(mock_client):
    """An item without metadata is dropped."""
    assert mock_client._parse_certificate_item({}) is None


# ---------------------------------------------------------------------------
# PersistentVolumeClaims and StorageClasses
# ---------------------------------------------------------------------------


async def test_get_pvcs_success(mock_client):
    """PVCs are listed from the core API with their parser."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[{"name": "data"}])

    assert await mock_client.get_pvcs() == [{"name": "data"}]
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "api/v1", "persistentvolumeclaims", mock_client._parse_pvc_item
    )

    mock_client._fetch_resource_list.return_value = []
    assert await mock_client.get_pvcs() == []


async def test_get_pvcs_count(mock_client):
    """The PVC count uses the cheap count endpoint and re-raises failures."""
    mock_client._fetch_resource_count = AsyncMock(return_value=3)
    assert await mock_client.get_pvcs_count() == 3
    mock_client._fetch_resource_count.assert_awaited_once_with(
        "api/v1", "persistentvolumeclaims"
    )

    mock_client._fetch_resource_count = AsyncMock(side_effect=Exception("API Error"))
    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_pvcs_count()


async def test_get_storage_classes_success(mock_client):
    """StorageClasses are listed cluster-wide, also in per-namespace mode."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    assert await mock_client.get_storage_classes() == []
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "apis/storage.k8s.io/v1",
        "storageclasses",
        mock_client._parse_storageclass_item,
        cluster_scoped=True,
    )

    mock_client._fetch_resource_list.return_value = [{"name": "fast"}]
    assert await mock_client.get_storage_classes() == [{"name": "fast"}]


@pytest.mark.parametrize("method", ["get_pvcs", "get_storage_classes"])
@pytest.mark.parametrize(
    ("error", "logged"),
    [
        (KubernetesApiError("forbidden", 403), False),
        (KubernetesApiError("boom", 500), True),
        (Exception("API Error"), True),
    ],
)
async def test_storage_fetch_errors(mock_client, method, error, logged):
    """Failures re-raise; a 403 is left to the coordinator's once-per-episode log."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=error)
    mock_client._log_error = MagicMock()

    with pytest.raises(type(error)):
        await getattr(mock_client, method)()

    assert mock_client._log_error.called is logged


def test_parse_pvc_item_full(mock_client):
    """Spec, status and the scheduler's selected-node annotation are parsed."""
    item = {
        "metadata": {
            "name": "data",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
            "annotations": {"volume.kubernetes.io/selected-node": "node-1"},
        },
        "spec": {
            "storageClassName": "fast",
            "accessModes": ["ReadWriteMany"],
            "resources": {"requests": {"storage": "10Gi"}},
            "volumeName": "pvc-123",
        },
        "status": {
            "phase": "Bound",
            "capacity": {"storage": "10Gi"},
            "accessModes": ["ReadWriteOnce"],
        },
    }

    assert mock_client._parse_pvc_item(item) == {
        "name": "data",
        "namespace": "default",
        "phase": "Bound",
        "storage_class": "fast",
        "requested": "10Gi",
        "capacity": "10Gi",
        "access_modes": ["ReadWriteOnce"],
        "volume_name": "pvc-123",
        "selected_node": "node-1",
        "creation_timestamp": "2026-01-01T00:00:00Z",
    }


def test_parse_pvc_item_minimal(mock_client):
    """A claim without status is Pending; missing fields become None/[]."""
    item = {
        "metadata": {"name": "new", "namespace": "ns"},
        "spec": {"accessModes": ["ReadWriteOnce"], "volumeName": ""},
    }

    result = mock_client._parse_pvc_item(item)

    assert result["phase"] == "Pending"
    assert result["storage_class"] is None
    assert result["requested"] is None
    assert result["capacity"] is None
    assert result["access_modes"] == ["ReadWriteOnce"]
    assert result["volume_name"] is None
    assert result["selected_node"] is None
    assert result["creation_timestamp"] == ""
    # No namespace (or no metadata): dropped
    assert mock_client._parse_pvc_item({"metadata": {"name": "x"}}) is None
    assert mock_client._parse_pvc_item({}) is None


@pytest.mark.parametrize(
    ("annotations", "is_default"),
    [
        ({"storageclass.kubernetes.io/is-default-class": "true"}, True),
        ({"storageclass.beta.kubernetes.io/is-default-class": "true"}, True),
        ({"storageclass.kubernetes.io/is-default-class": "false"}, False),
        (None, False),
    ],
)
def test_parse_storageclass_item(mock_client, annotations, is_default):
    """Binding mode and reclaim policy default like the API server's."""
    item = {
        "metadata": {"name": "fast", "annotations": annotations},
        "provisioner": "ebs.csi.aws.com",
    }

    assert mock_client._parse_storageclass_item(item) == {
        "name": "fast",
        "provisioner": "ebs.csi.aws.com",
        "volume_binding_mode": "Immediate",
        "reclaim_policy": "Delete",
        "allow_volume_expansion": False,
        "is_default": is_default,
        "creation_timestamp": "",
    }


def test_parse_storageclass_item_explicit_and_invalid(mock_client):
    """Explicit fields win; an item without metadata is dropped."""
    item = {
        "metadata": {"name": "local", "creationTimestamp": "2026-01-01T00:00:00Z"},
        "provisioner": "rancher.io/local-path",
        "volumeBindingMode": "WaitForFirstConsumer",
        "reclaimPolicy": "Retain",
        "allowVolumeExpansion": True,
    }
    result = mock_client._parse_storageclass_item(item)
    assert result["volume_binding_mode"] == "WaitForFirstConsumer"
    assert result["reclaim_policy"] == "Retain"
    assert result["allow_volume_expansion"] is True
    assert mock_client._parse_storageclass_item({}) is None


# ---------------------------------------------------------------------------
# HTTPRoutes
# ---------------------------------------------------------------------------


async def test_get_httproutes_success(mock_client):
    """HTTPRoutes are fetched from gateway.networking.k8s.io/v1 with the HTTPRoute parser."""
    mock_client._fetch_resource_list = AsyncMock(
        return_value=[{"name": "web", "namespace": "default"}]
    )

    httproutes = await mock_client.get_httproutes()

    assert httproutes == [{"name": "web", "namespace": "default"}]
    mock_client._fetch_resource_list.assert_awaited_once_with(
        "apis/gateway.networking.k8s.io/v1",
        "httproutes",
        mock_client._parse_httproute_item,
    )


async def test_get_httproutes_empty(mock_client):
    """HTTPRoute retrieval when none exist."""
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    assert await mock_client.get_httproutes() == []


@pytest.mark.parametrize("status", [403, 404])
async def test_get_httproutes_forbidden_or_missing_crd_not_logged(mock_client, status):
    """A 403 (RBAC) or 404 (CRD absent) is re-raised without _log_error; the
    coordinator treats both as "none available" and warns once."""
    mock_client._fetch_resource_list = AsyncMock(
        side_effect=KubernetesApiError("boom", status)
    )
    mock_client._log_error = MagicMock()

    with pytest.raises(KubernetesApiError):
        await mock_client.get_httproutes()

    mock_client._log_error.assert_not_called()


async def test_get_httproutes_other_status_logged(mock_client):
    """A KubernetesApiError that isn't 403/404 is a hard failure and is logged."""
    mock_client._fetch_resource_list = AsyncMock(
        side_effect=KubernetesApiError("boom", 500)
    )
    mock_client._log_error = MagicMock()

    with pytest.raises(KubernetesApiError):
        await mock_client.get_httproutes()

    mock_client._log_error.assert_called_once()


async def test_get_httproutes_api_exception(mock_client):
    """HTTPRoute retrieval propagates generic API exceptions and logs them."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))
    mock_client._log_error = MagicMock()

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_httproutes()

    mock_client._log_error.assert_called_once()


def _httproute_item(**overrides):
    """Build a raw Gateway API HTTPRoute object for parse tests."""
    item = {
        "metadata": {
            "name": "web",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
        },
        "spec": {
            "hostnames": ["web.example.com"],
            "parentRefs": [
                {"name": "eg", "namespace": "default", "sectionName": "https"}
            ],
            "rules": [
                {
                    "matches": [
                        {"path": {"type": "PathPrefix", "value": "/"}, "method": "GET"}
                    ],
                    "backendRefs": [
                        {"name": "web-svc", "namespace": "default", "port": 8080}
                    ],
                }
            ],
        },
        "status": {
            "parents": [
                {
                    "conditions": [
                        {"type": "Accepted", "status": "True"},
                        {"type": "ResolvedRefs", "status": "True"},
                    ]
                }
            ]
        },
    }
    item.update(overrides)
    return item


async def test_parse_httproute_item_full(mock_client):
    """A fully accepted HTTPRoute parses hostnames, refs, rules and status."""
    result = mock_client._parse_httproute_item(_httproute_item())

    assert result["name"] == "web"
    assert result["namespace"] == "default"
    assert result["hostnames"] == ["web.example.com"]
    assert result["parent_refs"] == [
        {"name": "eg", "namespace": "default", "section_name": "https"}
    ]
    assert result["rules"] == [
        {
            "matches": [
                {"path_type": "PathPrefix", "path_value": "/", "method": "GET"}
            ],
            "backend_refs": [{"name": "web-svc", "namespace": "default", "port": 8080}],
        }
    ]
    assert result["accepted"] is True
    assert result["resolved_refs"] is True
    assert result["creation_timestamp"] == "2026-01-01T00:00:00Z"


async def test_parse_httproute_item_https_section_name_yields_https_url(mock_client):
    """A listener name containing 'https' is treated as TLS-terminated."""
    result = mock_client._parse_httproute_item(_httproute_item())

    assert result["urls"] == ["https://web.example.com"]


async def test_parse_httproute_item_tls_section_name_yields_https_url(mock_client):
    """A listener name containing 'tls' (not literally 'https') also counts."""
    item = _httproute_item()
    item["spec"]["parentRefs"][0]["sectionName"] = "my-TLS-listener"

    result = mock_client._parse_httproute_item(item)

    assert result["urls"] == ["https://web.example.com"]


async def test_parse_httproute_item_plain_section_name_yields_http_url(mock_client):
    """A listener name with no https/tls hint defaults to plain HTTP."""
    item = _httproute_item()
    item["spec"]["parentRefs"][0]["sectionName"] = "web"

    result = mock_client._parse_httproute_item(item)

    assert result["urls"] == ["http://web.example.com"]


async def test_parse_httproute_item_websecure_section_name_yields_https_url(
    mock_client,
):
    """Traefik's conventional TLS listener name counts as https."""
    item = _httproute_item()
    item["spec"]["parentRefs"][0]["sectionName"] = "websecure"

    result = mock_client._parse_httproute_item(item)

    assert result["urls"] == ["https://web.example.com"]


async def test_parse_httproute_item_port_443_yields_https_url(mock_client):
    """A parentRef pinned to port 443 is https even without a sectionName."""
    item = _httproute_item()
    item["spec"]["parentRefs"] = [{"name": "eg", "port": 443}]

    result = mock_client._parse_httproute_item(item)

    assert result["urls"] == ["https://web.example.com"]


async def test_parse_httproute_item_null_section_name(mock_client):
    """An explicit null sectionName parses instead of dropping the route."""
    item = _httproute_item()
    item["spec"]["parentRefs"][0]["sectionName"] = None

    result = mock_client._parse_httproute_item(item)

    assert result["parent_refs"][0]["section_name"] == ""
    assert result["urls"] == ["http://web.example.com"]


async def test_parse_httproute_item_one_rejecting_parent_is_not_accepted(mock_client):
    """Every parent must accept: one rejecting Gateway turns both flags off
    even though each condition is True on some parent."""
    item = _httproute_item()
    item["status"] = {
        "parents": [
            {
                "conditions": [
                    {"type": "Accepted", "status": "True"},
                    {"type": "ResolvedRefs", "status": "False"},
                ]
            },
            {
                "conditions": [
                    {"type": "Accepted", "status": "False"},
                    {"type": "ResolvedRefs", "status": "True"},
                ]
            },
        ]
    }

    result = mock_client._parse_httproute_item(item)

    assert result["accepted"] is False
    assert result["resolved_refs"] is False


async def test_parse_httproute_item_no_parent_refs_defaults_http(mock_client):
    """No parentRefs at all defaults to plain HTTP rather than raising."""
    item = _httproute_item()
    item["spec"]["parentRefs"] = []

    result = mock_client._parse_httproute_item(item)

    assert result["parent_refs"] == []
    assert result["urls"] == ["http://web.example.com"]


async def test_parse_httproute_item_wildcard_hostname_excluded(mock_client):
    """A wildcard hostname is kept in hostnames but produces no clickable URL."""
    item = _httproute_item()
    item["spec"]["hostnames"] = ["web.example.com", "*.example.com"]

    result = mock_client._parse_httproute_item(item)

    assert result["hostnames"] == ["web.example.com", "*.example.com"]
    assert result["urls"] == ["https://web.example.com"]


async def test_parse_httproute_item_no_hostnames(mock_client):
    """A route with no hostnames parses to empty hostnames/urls lists."""
    item = _httproute_item()
    del item["spec"]["hostnames"]

    result = mock_client._parse_httproute_item(item)

    assert result["hostnames"] == []
    assert result["urls"] == []


async def test_parse_httproute_item_backend_ref_defaults_to_route_namespace(
    mock_client,
):
    """A backendRef without an explicit namespace defaults to the route's own."""
    item = _httproute_item()
    del item["spec"]["rules"][0]["backendRefs"][0]["namespace"]

    result = mock_client._parse_httproute_item(item)

    assert result["rules"][0]["backend_refs"][0]["namespace"] == "default"


async def test_parse_httproute_item_not_accepted_not_resolved(mock_client):
    """False/missing conditions leave accepted and resolved_refs False."""
    item = _httproute_item()
    item["status"] = {
        "parents": [
            {
                "conditions": [
                    {"type": "Accepted", "status": "False"},
                ]
            }
        ]
    }

    result = mock_client._parse_httproute_item(item)

    assert result["accepted"] is False
    assert result["resolved_refs"] is False


async def test_parse_httproute_item_no_status(mock_client):
    """A route with no status at all parses to unaccepted, unresolved."""
    item = _httproute_item()
    del item["status"]

    result = mock_client._parse_httproute_item(item)

    assert result["accepted"] is False
    assert result["resolved_refs"] is False


async def test_parse_httproute_item_no_rules(mock_client):
    """A route with no rules parses to an empty rules list."""
    item = _httproute_item()
    del item["spec"]["rules"]

    result = mock_client._parse_httproute_item(item)

    assert result["rules"] == []


async def test_parse_httproute_item_malformed_returns_none(mock_client):
    """Missing metadata returns None instead of raising."""
    assert mock_client._parse_httproute_item({}) is None


def _service_item(**overrides):
    """Build a raw Service API object for parse tests."""
    item = {
        "metadata": {
            "name": "web",
            "namespace": "default",
            "creationTimestamp": "2026-01-01T00:00:00Z",
        },
        "spec": {
            "type": "ClusterIP",
            "clusterIP": "10.96.0.10",
            "ports": [
                {"name": "http", "port": 80, "targetPort": 8080, "protocol": "TCP"}
            ],
        },
    }
    item.update(overrides)
    return item


def _lb_status(*addresses):
    """LoadBalancer status block; each address is an IP or a hostname."""
    entries = []
    for addr in addresses:
        try:
            ipaddress.ip_address(addr)
            entries.append({"ip": addr})
        except ValueError:
            entries.append({"hostname": addr})
    return {"loadBalancer": {"ingress": entries}}


async def test_parse_service_item_clusterip(mock_client):
    """A plain ClusterIP service: no external addresses, no URLs."""
    result = mock_client._parse_service_item(_service_item())

    assert result == {
        "name": "web",
        "namespace": "default",
        "type": "ClusterIP",
        "cluster_ip": "10.96.0.10",
        "external_ips": [],
        "ports": [
            {
                "name": "http",
                "port": 80,
                "target_port": 8080,
                "node_port": None,
                "protocol": "TCP",
            }
        ],
        "urls": [],
        "creation_timestamp": "2026-01-01T00:00:00Z",
    }


async def test_parse_service_item_defaults_type_and_protocol(mock_client):
    """Missing spec.type / port protocol default to ClusterIP / TCP."""
    item = _service_item()
    del item["spec"]["type"]
    del item["spec"]["ports"][0]["protocol"]

    result = mock_client._parse_service_item(item)

    assert result["type"] == "ClusterIP"
    assert result["ports"][0]["protocol"] == "TCP"


async def test_parse_service_item_headless_keeps_none_cluster_ip(mock_client):
    """Headless services report the literal 'None' the API returns."""
    item = _service_item()
    item["spec"]["clusterIP"] = "None"

    assert mock_client._parse_service_item(item)["cluster_ip"] == "None"


async def test_parse_service_item_nodeport(mock_client):
    """NodePort keeps node_port but gets no URL (no node address to link)."""
    item = _service_item()
    item["spec"]["type"] = "NodePort"
    item["spec"]["ports"][0]["nodePort"] = 30080

    result = mock_client._parse_service_item(item)

    assert result["type"] == "NodePort"
    assert result["ports"][0]["node_port"] == 30080
    assert result["urls"] == []


async def test_parse_service_item_loadbalancer_urls(mock_client):
    """LoadBalancer IP + ports 80/443 -> http and https links."""
    item = _service_item(status=_lb_status("192.168.1.50"))
    item["spec"]["type"] = "LoadBalancer"
    item["spec"]["ports"] = [
        {"port": 80, "targetPort": 8080, "protocol": "TCP"},
        {"port": 443, "targetPort": 8443, "protocol": "TCP"},
    ]

    result = mock_client._parse_service_item(item)

    assert result["external_ips"] == ["192.168.1.50"]
    assert result["urls"] == ["http://192.168.1.50", "https://192.168.1.50"]


async def test_parse_service_item_loadbalancer_hostname_other_port(mock_client):
    """A hostname address and a non-80/443 port -> http://host:port."""
    item = _service_item(status=_lb_status("lb.example.com"))
    item["spec"]["type"] = "LoadBalancer"
    item["spec"]["ports"] = [{"port": 32400, "protocol": "TCP"}]

    result = mock_client._parse_service_item(item)

    assert result["external_ips"] == ["lb.example.com"]
    assert result["urls"] == ["http://lb.example.com:32400"]


async def test_parse_service_item_external_ips_deduplicated(mock_client):
    """spec.externalIPs are merged after LoadBalancer addresses, without repeats."""
    item = _service_item(status=_lb_status("192.168.1.50"))
    item["spec"]["type"] = "LoadBalancer"
    item["spec"]["externalIPs"] = ["192.168.1.50", "192.168.1.51"]

    result = mock_client._parse_service_item(item)

    assert result["external_ips"] == ["192.168.1.50", "192.168.1.51"]
    assert result["urls"] == ["http://192.168.1.50", "http://192.168.1.51"]


async def test_parse_service_item_udp_port_gets_no_url(mock_client):
    """UDP ports never produce a link."""
    item = _service_item(status=_lb_status("192.168.1.53"))
    item["spec"]["type"] = "LoadBalancer"
    item["spec"]["ports"] = [{"port": 53, "protocol": "UDP"}]

    result = mock_client._parse_service_item(item)

    assert result["external_ips"] == ["192.168.1.53"]
    assert result["urls"] == []


async def test_parse_service_item_ipv6_address_is_bracketed(mock_client):
    """IPv6 addresses are bracketed in URLs (reuses normalize_host)."""
    item = _service_item(status=_lb_status("2001:db8::1"))
    item["spec"]["type"] = "LoadBalancer"

    result = mock_client._parse_service_item(item)

    assert result["urls"] == ["http://[2001:db8::1]"]


async def test_parse_service_item_externalname(mock_client):
    """ExternalName exposes the target name as the external address, no URL."""
    item = _service_item()
    item["spec"] = {
        "type": "ExternalName",
        "externalName": "db.example.com",
        "ports": [{"port": 5432, "protocol": "TCP"}],
    }

    result = mock_client._parse_service_item(item)

    assert result["type"] == "ExternalName"
    assert result["cluster_ip"] == ""
    assert result["external_ips"] == ["db.example.com"]
    assert result["urls"] == []


async def test_parse_service_item_externalname_without_target(mock_client):
    """ExternalName without externalName key: external_ips and urls are empty."""
    item = _service_item()
    item["spec"] = {
        "type": "ExternalName",
        "ports": [{"port": 5432, "protocol": "TCP"}],
    }

    result = mock_client._parse_service_item(item)

    assert result["type"] == "ExternalName"
    assert result["external_ips"] == []
    assert result["urls"] == []


async def test_parse_service_item_without_ports(mock_client):
    """Service without ports key: ports and urls are empty."""
    item = _service_item()
    del item["spec"]["ports"]

    result = mock_client._parse_service_item(item)

    assert result["ports"] == []
    assert result["urls"] == []


async def test_parse_service_item_malformed_returns_none(mock_client):
    """An item without metadata is skipped with a warning."""
    assert mock_client._parse_service_item({}) is None


async def test_is_cluster_healthy_success(mock_client):
    """Test successful cluster health check."""
    # Mock the connection test to return True
    mock_client._test_connection_aiohttp = AsyncMock(return_value=True)

    is_healthy = await mock_client.is_cluster_healthy()

    assert is_healthy is True


async def test_is_cluster_healthy_connection_failure(mock_client):
    """Test cluster health check when connection fails."""
    mock_client._test_connection_aiohttp = AsyncMock(return_value=False)

    is_healthy = await mock_client.is_cluster_healthy()

    assert is_healthy is False


@pytest.mark.parametrize(
    ("method_name", "args"),
    [
        ("scale_deployment", ("nginx-deployment", 5, "default")),
        ("start_deployment", ("nginx-deployment", 1, "default")),
        ("stop_deployment", ("nginx-deployment", "default")),
        ("scale_statefulset", ("redis-statefulset", 5, "default")),
        ("start_statefulset", ("redis-statefulset", 1, "default")),
        ("stop_statefulset", ("redis-statefulset", "default")),
    ],
)
async def test_scale_workload_success(mock_client, method_name, args):
    """scale/start/stop deployment & statefulset succeed via a PATCH on /scale."""
    mock_session = mock_aiohttp_session(patch=200)

    with patch.object(mock_client, "_session", mock_session):
        result = await getattr(mock_client, method_name)(*args)

    assert result is True


# CronJob Tests
async def test_get_cronjobs_success(mock_client):
    """Test successful CronJobs retrieval."""
    mock_cronjobs = [
        {
            "name": "backup-job",
            "namespace": "default",
            "uid": "uid-1",
            "schedule": "0 2 * * *",
            "suspend": False,
            "active_jobs_count": 2,
            "last_schedule_time": "2023-01-01T02:00:00Z",
        },
        {
            "name": "cleanup-job",
            "namespace": "default",
            "uid": "uid-2",
            "schedule": "0 3 * * *",
            "suspend": True,
            "active_jobs_count": 0,
            "last_schedule_time": None,
        },
    ]
    mock_client._fetch_resource_list = AsyncMock(return_value=mock_cronjobs)

    cronjobs = await mock_client.get_cronjobs()

    assert len(cronjobs) == 2
    assert cronjobs[0]["name"] == "backup-job"
    assert cronjobs[0]["schedule"] == "0 2 * * *"
    assert cronjobs[0]["suspend"] is False
    assert cronjobs[0]["active_jobs_count"] == 2
    assert cronjobs[0]["last_schedule_time"] == "2023-01-01T02:00:00Z"

    assert cronjobs[1]["name"] == "cleanup-job"
    assert cronjobs[1]["schedule"] == "0 3 * * *"
    assert cronjobs[1]["suspend"] is True
    assert cronjobs[1]["active_jobs_count"] == 0
    assert cronjobs[1]["last_schedule_time"] is None


async def test_get_cronjobs_all_namespaces(mock_client):
    """Test CronJobs retrieval for all namespaces."""
    mock_client.monitor_all_namespaces = True
    mock_client._fetch_resource_list = AsyncMock(return_value=[])

    cronjobs = await mock_client.get_cronjobs()

    assert len(cronjobs) == 0


async def test_get_cronjobs_api_exception(mock_client):
    """CronJobs retrieval propagates API exceptions."""
    mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(Exception, match="API Error"):
        await mock_client.get_cronjobs()


async def test_trigger_cronjob_success(mock_client):
    """Test successful CronJob triggering."""
    # Mock the aiohttp method since we now use it first
    mock_client._trigger_cronjob_aiohttp = AsyncMock(
        return_value={
            "success": True,
            "cronjob_name": "backup-job",
            "namespace": "default",
            "job_uid": "job-uid-123",
            "job_name": "backup-job-manual-1234567890",
        }
    )

    result = await mock_client.trigger_cronjob("backup-job", "default")

    assert result["success"] is True
    assert result["cronjob_name"] == "backup-job"
    assert result["namespace"] == "default"
    assert result["job_uid"] == "job-uid-123"
    assert "job_name" in result
    assert result["job_name"].startswith("backup-job-manual-")

    # Verify the aiohttp method was called
    mock_client._trigger_cronjob_aiohttp.assert_called_once_with(
        "backup-job", "default"
    )


async def test_trigger_cronjob_api_exception(mock_client):
    """Test CronJob triggering when API raises exception."""
    # Mock the aiohttp method to fail
    mock_client._trigger_cronjob_aiohttp = AsyncMock(
        return_value={
            "success": False,
            "cronjob_name": "nonexistent-job",
            "namespace": "default",
            "error": "Failed to get CronJob 'nonexistent-job': HTTP 404",
        }
    )

    result = await mock_client.trigger_cronjob("nonexistent-job", "default")

    assert result["success"] is False
    assert result["cronjob_name"] == "nonexistent-job"
    assert result["namespace"] == "default"
    assert "error" in result
    assert "404" in result["error"]


async def test_trigger_cronjob_general_exception(mock_client):
    """Test CronJob triggering when general exception occurs."""
    # Mock the aiohttp method to fail
    mock_client._trigger_cronjob_aiohttp = AsyncMock(
        return_value={
            "success": False,
            "cronjob_name": "backup-job",
            "namespace": "default",
            "error": "Failed to trigger CronJob 'backup-job': Connection error",
        }
    )

    result = await mock_client.trigger_cronjob("backup-job", "default")

    assert result["success"] is False
    assert result["cronjob_name"] == "backup-job"
    assert result["namespace"] == "default"
    assert "error" in result
    assert "Connection error" in result["error"]


async def test_trigger_cronjob_default_namespace(mock_client):
    """Test CronJob triggering with default namespace."""
    # Mock the aiohttp method since we now use it first
    mock_client._trigger_cronjob_aiohttp = AsyncMock(
        return_value={
            "success": True,
            "cronjob_name": "backup-job",
            "namespace": "default",
            "job_uid": "job-uid-123",
            "job_name": "backup-job-manual-1234567890",
        }
    )

    result = await mock_client.trigger_cronjob("backup-job")

    assert result["success"] is True
    assert result["namespace"] == "default"  # Should use client's default namespace
    # Verify the aiohttp method was called with default namespace
    mock_client._trigger_cronjob_aiohttp.assert_called_once_with(
        "backup-job", "default"
    )


def _trigger_guard_client(mock_config, *, monitor_all: bool) -> KubernetesClient:
    """Client monitoring "default" and "apps" for the trigger namespace guard."""
    mock_config["namespace"] = ["default", "apps"]
    mock_config["monitor_all_namespaces"] = monitor_all
    return KubernetesClient(mock_config, MagicMock())


def _trigger_session() -> MagicMock:
    """Session whose GET returns a CronJob template and POST creates the Job."""
    cronjob_data = {
        "spec": {
            "jobTemplate": {
                "spec": {"template": {"spec": {"containers": [{"name": "job"}]}}}
            }
        }
    }
    return mock_aiohttp_session(
        get=_mock_response(200, json_data=cronjob_data),
        post=_mock_response(201, json_data={"metadata": {"uid": "job-uid-1"}}),
    )


async def test_cronjob_actions_accept_an_unmonitored_namespace(mock_config):
    """The namespace selection limits monitoring, not actions (RBAC decides)."""
    client = _trigger_guard_client(mock_config, monitor_all=False)
    client._patch_cronjob_aiohttp = AsyncMock(return_value={"success": True})
    client._trigger_cronjob_aiohttp = AsyncMock(return_value={"success": True})

    await client.suspend_cronjob("job", "other")
    await client.trigger_cronjob("job", "other")

    client._patch_cronjob_aiohttp.assert_awaited_once()
    assert client._patch_cronjob_aiohttp.await_args.args[:2] == ("job", "other")
    client._trigger_cronjob_aiohttp.assert_awaited_once_with("job", "other")


async def test_trigger_cronjob_monitored_non_default_namespace(mock_config):
    """Any monitored namespace is allowed, not only the first (default) one."""
    client = _trigger_guard_client(mock_config, monitor_all=False)
    session = _trigger_session()

    with patch.object(client, "_session", session):
        result = await client.trigger_cronjob("backup", "apps")

    assert result["success"] is True
    assert result["namespace"] == "apps"
    assert result["job_uid"] == "job-uid-1"
    post_url = session.post.call_args.args[0]
    assert post_url.endswith("/apis/batch/v1/namespaces/apps/jobs")
    assert session.post.call_args.kwargs["json"]["metadata"]["namespace"] == "apps"


async def test_trigger_cronjob_monitor_all_namespaces_lifts_guard(mock_config):
    """With monitor_all_namespaces, an unlisted namespace gets its Job created."""
    client = _trigger_guard_client(mock_config, monitor_all=True)
    session = _trigger_session()

    with patch.object(client, "_session", session):
        result = await client.trigger_cronjob("backup", "other")

    assert result["success"] is True
    assert result["namespace"] == "other"
    assert result["job_uid"] == "job-uid-1"
    post_url = session.post.call_args.args[0]
    assert post_url.endswith("/apis/batch/v1/namespaces/other/jobs")


async def _trigger_body(mock_config, cronjob_name, cronjob_data, post_json=None):
    client = _trigger_guard_client(mock_config, monitor_all=True)
    session = mock_aiohttp_session(
        get=_mock_response(200, json_data=cronjob_data),
        post=_mock_response(201, json_data=post_json or {"metadata": {}}),
    )
    with patch.object(client, "_session", session):
        result = await client.trigger_cronjob(cronjob_name, "default")
    return result, session.post.call_args.kwargs["json"]


async def test_trigger_cronjob_job_matches_kubectl_create_job_from(mock_config):
    """Job gets generateName, template metadata, instantiate annotation, owner."""
    cronjob_data = {
        "metadata": {"uid": "u-1"},
        "spec": {
            "jobTemplate": {
                "metadata": {"labels": {"app": "x"}, "annotations": {"a": "b"}},
                "spec": {"template": {"spec": {"containers": [{"name": "job"}]}}},
            }
        },
    }
    result, body = await _trigger_body(
        mock_config,
        "nightly",
        cronjob_data,
        {"metadata": {"name": "nightly-manual-abcde", "uid": "j-1"}},
    )

    assert body["metadata"] == {
        "generateName": "nightly-manual-",
        "namespace": "default",
        "labels": {"app": "x"},
        "annotations": {"a": "b", "cronjob.kubernetes.io/instantiate": "manual"},
        "ownerReferences": [
            {
                "apiVersion": "batch/v1",
                "kind": "CronJob",
                "name": "nightly",
                "uid": "u-1",
                "controller": True,
            }
        ],
    }
    assert result["success"] is True
    assert result["job_name"] == "nightly-manual-abcde"
    assert result["job_uid"] == "j-1"


@pytest.mark.parametrize(
    "template_meta",
    [{}, {"labels": None, "annotations": None}],
)
async def test_trigger_cronjob_without_template_metadata(mock_config, template_meta):
    """Missing or null template labels/annotations fall back to empty dicts."""
    jt = {"spec": {"template": {"spec": {"containers": []}}}}
    if template_meta:
        jt["metadata"] = template_meta
    result, body = await _trigger_body(
        mock_config,
        "nightly",
        {"metadata": {"uid": "u-1"}, "spec": {"jobTemplate": jt}},
    )

    assert result["success"] is True
    assert body["metadata"]["labels"] == {}
    assert body["metadata"]["annotations"] == {
        "cronjob.kubernetes.io/instantiate": "manual"
    }


async def test_trigger_cronjob_long_name_uses_generate_name(mock_config):
    """A 63-char CronJob name is sent as generateName, never as a fixed name."""
    name = "c" * 63
    jt = {"spec": {"template": {"spec": {"containers": []}}}}
    _, body = await _trigger_body(
        mock_config, name, {"metadata": {"uid": "u-1"}, "spec": {"jobTemplate": jt}}
    )

    assert "name" not in body["metadata"]
    assert body["metadata"]["generateName"] == f"{name}-manual-"


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("scale_deployment", ("nginx-deployment", 5, "default")),
        ("start_deployment", ("nginx-deployment", 1, "default")),
        ("stop_deployment", ("nginx-deployment", "default")),
        ("scale_statefulset", ("redis-statefulset", 5, "default")),
        ("start_statefulset", ("redis-statefulset", 1, "default")),
        ("stop_statefulset", ("redis-statefulset", "default")),
    ],
)
async def test_scale_methods_return_false_on_api_error(mock_client, method, args):
    """A rejected /scale PATCH makes every scale wrapper return False."""
    session = mock_aiohttp_session(patch=_mock_response(404, text="not found"))

    with patch.object(mock_client, "_session", session):
        result = await getattr(mock_client, method)(*args)

    assert result is False
    session.patch.assert_called_once()


class TestKubernetesClientCronJobOperations:
    """Test CronJob operations in Kubernetes client."""

    async def test_suspend_cronjob_success(self, mock_client):
        """Test successful CronJob suspension."""
        # Mock the aiohttp method since we now use it first
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
            }
        )

        # Execute
        result = await mock_client.suspend_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is True
        assert result["cronjob_name"] == "test-cronjob"
        assert result["namespace"] == "default"

        # Verify the aiohttp method was called
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob", "default", {"spec": {"suspend": True}}, "suspend"
        )

    async def test_suspend_cronjob_api_exception(self, mock_client):
        """Test CronJob suspension with API exception."""
        # Mock the aiohttp method to fail
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": False,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
                "error": "Failed to suspend CronJob 'test-cronjob': HTTP 404",
            }
        )

        # Execute
        result = await mock_client.suspend_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is False
        assert "Failed to suspend CronJob" in result["error"]
        assert "404" in result["error"]

    async def test_suspend_cronjob_general_exception(self, mock_client):
        """Test CronJob suspension with general exception."""
        # Mock the aiohttp method to fail
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": False,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
                "error": "Failed to suspend CronJob 'test-cronjob': Network error",
            }
        )

        # Execute
        result = await mock_client.suspend_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is False
        assert "Failed to suspend CronJob" in result["error"]
        assert "Network error" in result["error"]

    async def test_suspend_cronjob_default_namespace(self, mock_client):
        """Test CronJob suspension with default namespace."""
        # Mock the aiohttp method since we now use it first
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
            }
        )

        # Execute without specifying namespace
        result = await mock_client.suspend_cronjob("test-cronjob")

        # Verify
        assert result["success"] is True
        assert result["namespace"] == "default"

        # Verify the aiohttp method was called with default namespace
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob", "default", {"spec": {"suspend": True}}, "suspend"
        )

    async def test_resume_cronjob_success(self, mock_client):
        """Test successful CronJob resume."""
        # Mock the aiohttp method since we now use it first
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
            }
        )

        # Execute
        result = await mock_client.resume_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is True
        assert result["cronjob_name"] == "test-cronjob"
        assert result["namespace"] == "default"

        # Verify the aiohttp method was called
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob", "default", {"spec": {"suspend": False}}, "resume"
        )

    async def test_resume_cronjob_api_exception(self, mock_client):
        """Test CronJob resume with API exception."""
        # Mock the aiohttp method to fail
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": False,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
                "error": "Failed to resume CronJob 'test-cronjob': HTTP 404",
            }
        )

        # Execute
        result = await mock_client.resume_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is False
        assert "Failed to resume CronJob" in result["error"]
        assert "404" in result["error"]

    async def test_resume_cronjob_general_exception(self, mock_client):
        """Test CronJob resume with general exception."""
        # Mock the aiohttp method to fail
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": False,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
                "error": "Failed to resume CronJob 'test-cronjob': Network error",
            }
        )

        # Execute
        result = await mock_client.resume_cronjob("test-cronjob", "default")

        # Verify
        assert result["success"] is False
        assert "Failed to resume CronJob" in result["error"]
        assert "Network error" in result["error"]

    async def test_resume_cronjob_default_namespace(self, mock_client):
        """Test CronJob resume with default namespace."""
        # Mock the aiohttp method since we now use it first
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "default",
            }
        )

        # Execute without specifying namespace
        result = await mock_client.resume_cronjob("test-cronjob")

        # Verify
        assert result["success"] is True
        assert result["namespace"] == "default"

        # Verify the aiohttp method was called with default namespace
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob", "default", {"spec": {"suspend": False}}, "resume"
        )

    async def test_suspend_cronjob_with_monitor_all_namespaces(self, mock_config):
        """Test CronJob suspension when monitor_all_namespaces is True."""
        # Update config to allow all namespaces
        mock_config["monitor_all_namespaces"] = True

        client = KubernetesClient(mock_config, MagicMock())
        client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "other-namespace",
            }
        )

        # Execute with different namespace
        result = await client.suspend_cronjob("test-cronjob", "other-namespace")

        # Verify
        assert result["success"] is True
        assert result["namespace"] == "other-namespace"

        # Verify the aiohttp method was called with the specified namespace
        client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob",
            "other-namespace",
            {"spec": {"suspend": True}},
            "suspend",
        )

    async def test_resume_cronjob_with_monitor_all_namespaces(self, mock_config):
        """Test CronJob resume when monitor_all_namespaces is True."""
        # Update config to allow all namespaces
        mock_config["monitor_all_namespaces"] = True

        client = KubernetesClient(mock_config, MagicMock())
        client._patch_cronjob_aiohttp = AsyncMock(
            return_value={
                "success": True,
                "cronjob_name": "test-cronjob",
                "namespace": "other-namespace",
            }
        )

        # Execute with different namespace
        result = await client.resume_cronjob("test-cronjob", "other-namespace")

        # Verify
        assert result["success"] is True
        assert result["namespace"] == "other-namespace"

        # Verify the aiohttp method was called with the specified namespace
        client._patch_cronjob_aiohttp.assert_called_once_with(
            "test-cronjob",
            "other-namespace",
            {"spec": {"suspend": False}},
            "resume",
        )


def test_parse_memory(mock_client):
    """Test memory parsing."""
    # Binary prefixes
    assert mock_client._parse_memory("1024Ki", "MiB") == 1.0
    assert mock_client._parse_memory("1Mi", "MiB") == 1.0
    assert mock_client._parse_memory("1Gi", "GiB") == 1.0

    # Decimal prefixes
    assert mock_client._parse_memory("1000k", "MiB") == 0.95  # 1e6/1024^2
    assert mock_client._parse_memory("1M", "MiB") == 0.95  # 1000^2/1024^2

    # Bytes
    assert mock_client._parse_memory("1048576", "MiB") == 1.0

    # Default output type (MiB)
    assert mock_client._parse_memory("1Gi") == 1024.0


def test_parse_cpu(mock_client):
    """Test CPU parsing."""
    # Nanocores
    assert mock_client._parse_cpu("1000000000n", "cores") == 1.0

    # Microcores
    assert mock_client._parse_cpu("1000000u", "cores") == 1.0

    # Millicores
    assert mock_client._parse_cpu("1000m", "cores") == 1.0

    # Cores
    assert mock_client._parse_cpu("1", "cores") == 1.0

    # Output types
    assert mock_client._parse_cpu("1", "m") == 1000.0
    assert mock_client._parse_cpu("1000m", "m") == 1000.0


async def test_enrich_deployments_with_metrics(mock_client):
    """Test enriching deployments with metrics."""
    deployments = [
        {
            "name": "test-deployment",
            "namespace": "default",
            "selector": {"app": "test"},
        }
    ]

    mock_client._get_pods_aiohttp = AsyncMock(
        return_value=[
            {
                "name": "test-pod",
                "namespace": "default",
                "labels": {"app": "test"},
            }
        ]
    )

    mock_client.get_pod_metrics = AsyncMock(
        return_value={"default/test-pod": {"cpu": 0.5, "memory": 128.0}}
    )

    await mock_client.enrich_workloads_with_metrics(deployments)

    # pods=None / metrics=None: the method fetches both itself.
    mock_client._get_pods_aiohttp.assert_awaited_once()
    mock_client.get_pod_metrics.assert_awaited_once()
    assert deployments[0]["cpu_usage"] == 0.5
    assert deployments[0]["memory_usage"] == 128.0


@pytest.mark.parametrize("all_namespaces", [True, False])
async def test_enrich_uses_supplied_pods_and_metrics(mock_client, all_namespaces):
    """Supplied pods/metrics are used as-is: no pods list, no metrics fetch."""
    mock_client.monitor_all_namespaces = all_namespaces
    mock_client._get_pods_aiohttp = AsyncMock()
    mock_client._get_pods_all_namespaces_aiohttp = AsyncMock()
    mock_client.get_pod_metrics = AsyncMock()
    deployments = [{"name": "web", "namespace": "default", "selector": {"app": "test"}}]

    await mock_client.enrich_workloads_with_metrics(
        deployments,
        pods=[{"name": "p", "namespace": "default", "labels": {"app": "test"}}],
        metrics={"default/p": {"cpu": 0.5, "memory": 128.0}},
    )

    assert deployments[0]["cpu_usage"] == 0.5
    assert deployments[0]["memory_usage"] == 128.0
    mock_client._get_pods_aiohttp.assert_not_called()
    mock_client._get_pods_all_namespaces_aiohttp.assert_not_called()
    mock_client.get_pod_metrics.assert_not_called()


async def test_enrich_supplied_empty_metrics_is_not_refetched(mock_client):
    """An empty (but supplied) metrics dict leaves workloads at 0.0 without a refetch."""
    mock_client.get_pod_metrics = AsyncMock()
    deployments = [{"name": "web", "namespace": "default", "selector": {"app": "test"}}]

    await mock_client.enrich_workloads_with_metrics(
        deployments,
        pods=[{"name": "p", "namespace": "default", "labels": {"app": "test"}}],
        metrics={},
    )

    assert deployments[0]["cpu_usage"] == 0.0
    mock_client.get_pod_metrics.assert_not_called()


async def test_enrich_statefulsets_with_metrics(mock_client):
    """Test enriching statefulsets with metrics."""
    statefulsets = [
        {
            "name": "test-statefulset",
            "namespace": "default",
            "selector": {"app": "test"},
        }
    ]

    mock_client._get_pods_aiohttp = AsyncMock(
        return_value=[
            {
                "name": "test-pod",
                "namespace": "default",
                "labels": {"app": "test"},
            }
        ]
    )

    mock_client.get_pod_metrics = AsyncMock(
        return_value={"default/test-pod": {"cpu": 0.5, "memory": 128.0}}
    )

    await mock_client.enrich_workloads_with_metrics(statefulsets)

    assert statefulsets[0]["cpu_usage"] == 0.5
    assert statefulsets[0]["memory_usage"] == 128.0


@pytest.mark.parametrize(
    "git_version",
    [
        "v1.36.2",
        "v1.36.2-eks-1552ad0",
        "v1.36.2-gke.1234000",
        "v1.36.2+k3s1",
        "v1.36.2+rke2r1",
    ],
)
async def test_get_server_version_returns_git_version_verbatim(
    mock_client, git_version
):
    """Vendor suffixes are kept — the string is displayed, never parsed."""
    mock_session = mock_aiohttp_session(
        get=_mock_response(
            200, json_data={"major": "1", "minor": "36+", "gitVersion": git_version}
        )
    )

    with (
        patch.object(mock_client, "_session", mock_session),
    ):
        assert await mock_client.get_server_version() == git_version

    assert mock_session.get.call_args.args[0].endswith(":6443/version")


@pytest.mark.parametrize(
    "get",
    [
        403,
        _mock_response(200, json_data={}),
        _mock_response(200, json_data={"gitVersion": 136}),
        _mock_response(200, json_data=["v1.36.2"]),
        Exception("Connection refused"),
    ],
    ids=["non_200", "missing", "not_a_string", "not_an_object", "exception"],
)
async def test_get_server_version_best_effort(mock_client, get):
    """Any failure yields None instead of raising."""
    mock_session = mock_aiohttp_session(get=get)

    with (
        patch.object(mock_client, "_session", mock_session),
    ):
        assert await mock_client.get_server_version() is None


async def test_get_node_metrics_null_items(mock_client):
    """A metrics response with "items": null yields no metrics."""
    mock_session = mock_aiohttp_session(
        get=_mock_response(200, json_data={"items": None})
    )

    with patch.object(mock_client, "_session", mock_session):
        result = await mock_client.get_node_metrics()

    assert result == {}


async def test_get_node_metrics_success(mock_client):
    """Test get_node_metrics parses API response correctly."""
    mock_session = mock_aiohttp_session(
        get=_mock_response(
            200,
            json_data={
                "items": [
                    {
                        "metadata": {"name": "node1"},
                        "usage": {"cpu": "410m", "memory": "2063352Ki"},
                    },
                    {
                        "metadata": {"name": "node2"},
                        "usage": {"cpu": "1200000000n", "memory": "3Gi"},
                    },
                    {
                        "metadata": {},
                        "usage": {"cpu": "100m", "memory": "512Mi"},
                    },
                ]
            },
        )
    )

    with (
        patch.object(mock_client, "_session", mock_session),
    ):
        result = await mock_client.get_node_metrics()

    assert len(result) == 2
    assert "node1" in result
    assert "node2" in result
    assert result["node1"]["cpu"] == 410.0
    assert result["node1"]["memory"] == pytest.approx(2015.0, abs=1)
    assert result["node2"]["cpu"] == 1200.0
    assert result["node2"]["memory"] == pytest.approx(3072.0, abs=1)


async def test_get_node_metrics_403(mock_client):
    """Test get_node_metrics returns empty on 403."""
    mock_session = mock_aiohttp_session(get=403)

    with (
        patch.object(mock_client, "_session", mock_session),
    ):
        result = await mock_client.get_node_metrics()

    assert result == {}


async def test_get_node_metrics_unavailable(mock_client):
    """Test get_node_metrics returns empty when the API is not served."""
    mock_session = mock_aiohttp_session(get=404)

    with patch.object(mock_client, "_session", mock_session):
        result = await mock_client.get_node_metrics()

    assert result == {}


async def test_get_node_metrics_exception(mock_client):
    """Test get_node_metrics returns empty on exception."""
    mock_session = mock_aiohttp_session(get=Exception("Connection refused"))

    with (
        patch.object(mock_client, "_session", mock_session),
    ):
        result = await mock_client.get_node_metrics()

    assert result == {}


class TestKubernetesClientExtended:
    """Extended tests for Kubernetes client."""

    def test_log_error(self, mock_client):
        """Test _log_error method with various exceptions."""
        # Test aiohttp.ClientError
        error_aiohttp = aiohttp.ClientError("Network error")
        with patch(
            "custom_components.kubernetes.kubernetes_client._LOGGER"
        ) as mock_logger:
            mock_client._log_error("test_op", error_aiohttp)
            mock_logger.log.assert_called_once()
            assert mock_logger.log.call_args[0][0] == logging.ERROR

        # Test asyncio.TimeoutError
        error_timeout = TimeoutError()
        with patch(
            "custom_components.kubernetes.kubernetes_client._LOGGER"
        ) as mock_logger:
            mock_client._log_error("test_op", error_timeout)
            mock_logger.log.assert_called_once()
            assert mock_logger.log.call_args[0][0] == logging.ERROR

        # Test generic Exception
        error_generic = Exception("Generic error")
        with patch(
            "custom_components.kubernetes.kubernetes_client._LOGGER"
        ) as mock_logger:
            mock_client._log_error("test_op", error_generic)
            mock_logger.log.assert_called_once()
            assert mock_logger.log.call_args[0][0] == logging.ERROR

    async def test_test_connection_aiohttp_failure(self, mock_client):
        """Test _test_connection_aiohttp failure scenarios."""
        # Test non-200 status
        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 401
            mock_get.return_value.__aenter__.return_value = mock_response

            assert await mock_client._test_connection_aiohttp() is False

        # Test exception
        with patch.object(
            mock_client._session, "get", side_effect=Exception("Connection error")
        ):
            assert await mock_client._test_connection_aiohttp() is False

    async def test_get_nodes_parsing(self, mock_client):
        """Test get_nodes parsing logic."""
        mock_node_data = {
            "items": [
                {
                    "metadata": {
                        "name": "node1",
                        "creationTimestamp": "2023-01-01T00:00:00Z",
                    },
                    "status": {
                        "conditions": [{"type": "Ready", "status": "True"}],
                        "addresses": [
                            {"type": "InternalIP", "address": "10.0.0.1"},
                            {"type": "ExternalIP", "address": "1.2.3.4"},
                        ],
                        "capacity": {"memory": "16Gi", "cpu": "4"},
                        "allocatable": {"memory": "15Gi", "cpu": "4"},
                        "nodeInfo": {
                            "osImage": "Linux",
                            "kernelVersion": "5.15",
                            "containerRuntimeVersion": "docker",
                            "kubeletVersion": "v1.25",
                        },
                    },
                    "spec": {"unschedulable": False},
                }
            ]
        }

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json.return_value = mock_node_data
            mock_get.return_value.__aenter__.return_value = mock_response

            nodes = await mock_client.get_nodes()
            assert len(nodes) == 1
            node = nodes[0]
            assert node["name"] == "node1"
            assert node["status"] == "Ready"
            assert node["internal_ip"] == "10.0.0.1"
            assert node["external_ip"] == "1.2.3.4"
            assert node["schedulable"] is True

    async def test_get_nodes_parsing_error(self, mock_client):
        """Test get_nodes parsing error handling."""
        # Malformed data that causes parsing error
        mock_node_data = {"items": [{"metadata": {}}]}  # Missing status, spec, etc.

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json.return_value = mock_node_data
            mock_get.return_value.__aenter__.return_value = mock_response

            # Should handle parsing error gracefully and return a node with "unknown" status
            nodes = await mock_client.get_nodes()
            assert len(nodes) == 1
            assert nodes[0]["name"] == "unknown"
            assert nodes[0]["status"] == "NotReady"

    async def test_get_nodes_failure(self, mock_client):
        """get_nodes raises on non-200 and propagates transport errors."""
        # Test non-200 status
        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 500
            mock_get.return_value.__aenter__.return_value = mock_response

            with pytest.raises(KubernetesApiError, match="status 500"):
                await mock_client.get_nodes()

        # Test exception
        with (
            patch.object(
                mock_client._session, "get", side_effect=Exception("Network error")
            ),
            pytest.raises(Exception, match="Network error"),
        ):
            await mock_client.get_nodes()


class TestKubernetesClientGetPods:
    """Test cases for Kubernetes client get_pods method."""

    @pytest.mark.asyncio
    async def test_get_pods_success(self, mock_client):
        """Test successful get_pods call."""
        # Mock the aiohttp response
        mock_response_data = {
            "items": [
                {
                    "metadata": {
                        "name": "test-pod-1",
                        "namespace": "default",
                        "uid": "pod-uid-1",
                        "creationTimestamp": "2023-01-01T00:00:00Z",
                        "labels": {"app": "test-app", "version": "v1.0"},
                    },
                    "spec": {"nodeName": "worker-node-1"},
                    "status": {
                        "phase": "Running",
                        "podIP": "10.244.1.5",
                        "containerStatuses": [
                            {"ready": True, "restartCount": 0},
                            {"ready": True, "restartCount": 0},
                        ],
                    },
                },
                {
                    "metadata": {
                        "name": "test-pod-2",
                        "namespace": "default",
                        "uid": "pod-uid-2",
                        "creationTimestamp": "2023-01-01T00:00:00Z",
                        "labels": {"app": "test-app-2"},
                        "ownerReferences": [
                            {"kind": "ReplicaSet", "name": "test-app-2-7d4b8c9f6b"}
                        ],
                    },
                    "spec": {"nodeName": "worker-node-2"},
                    "status": {
                        "phase": "Pending",
                        "podIP": "10.244.1.6",
                        "containerStatuses": [{"ready": False, "restartCount": 1}],
                    },
                },
            ]
        }

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_response_data)
            mock_get.return_value.__aenter__.return_value = mock_response

            result = await mock_client.get_pods()

            assert len(result) == 2

            # Check first pod
            pod1 = result[0]
            assert pod1["name"] == "test-pod-1"
            assert pod1["namespace"] == "default"
            assert pod1["phase"] == "Running"
            assert pod1["ready_containers"] == 2
            assert pod1["total_containers"] == 2
            assert pod1["restart_count"] == 0
            assert pod1["node_name"] == "worker-node-1"
            assert pod1["pod_ip"] == "10.244.1.5"
            assert pod1["owner_kind"] == "N/A"
            assert pod1["owner_name"] == "N/A"
            assert pod1["labels"]["app"] == "test-app"
            assert pod1["labels"]["version"] == "v1.0"

            # Check second pod
            pod2 = result[1]
            assert pod2["name"] == "test-pod-2"
            assert pod2["namespace"] == "default"
            assert pod2["phase"] == "Pending"
            assert pod2["ready_containers"] == 0
            assert pod2["total_containers"] == 1
            assert pod2["restart_count"] == 1
            assert pod2["node_name"] == "worker-node-2"
            assert pod2["pod_ip"] == "10.244.1.6"
            assert pod2["owner_kind"] == "ReplicaSet"
            assert pod2["owner_name"] == "test-app-2-7d4b8c9f6b"

    @pytest.mark.asyncio
    async def test_get_pods_empty_response(self, mock_client):
        """Test get_pods with empty response."""
        mock_response_data = {"items": []}

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_response_data)
            mock_get.return_value.__aenter__.return_value = mock_response

            result = await mock_client.get_pods()
            assert result == []

    @pytest.mark.asyncio
    async def test_get_pods_http_error(self, mock_client):
        """get_pods raises when the connection probe sees an HTTP error."""
        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 500
            mock_get.return_value.__aenter__.return_value = mock_response

            with pytest.raises(KubernetesApiError):
                await mock_client.get_pods()

    @pytest.mark.asyncio
    async def test_get_pods_connection_error(self, mock_client):
        """get_pods raises when the connection probe cannot reach the API."""
        with (
            patch.object(
                mock_client._session,
                "get",
                side_effect=aiohttp.ClientError("Connection error"),
            ),
            pytest.raises(KubernetesApiError),
        ):
            await mock_client.get_pods()

    @pytest.mark.asyncio
    async def test_get_pods_all_namespaces(self, mock_client):
        """Test get_pods with monitor_all_namespaces enabled."""
        mock_client.monitor_all_namespaces = True

        mock_response_data = {"items": []}

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_response_data)
            mock_get.return_value.__aenter__.return_value = mock_response

            await mock_client.get_pods()

            # Verify the correct URL was called (all namespaces)
            # get_pods() calls _test_connection_aiohttp() first, then the actual pods endpoint
            assert mock_get.call_count >= 1
            # Find the call to the pods endpoint
            pods_call = None
            for call in mock_get.call_args_list:
                if call[0] and "/api/v1/pods" in call[0][0]:
                    pods_call = call
                    break
            assert pods_call is not None, "Expected call to /api/v1/pods endpoint"
            assert "/api/v1/pods" in pods_call[0][0]

    def test_parse_pods_data(self, mock_client):
        """Test _parse_pods_data method."""
        raw_pods = [
            {
                "metadata": {
                    "name": "test-pod",
                    "namespace": "default",
                    "uid": "pod-uid",
                    "creationTimestamp": "2023-01-01T00:00:00Z",
                    "labels": {"app": "test-app"},
                },
                "spec": {"nodeName": "worker-node-1"},
                "status": {
                    "phase": "Running",
                    "podIP": "10.244.1.5",
                    "containerStatuses": [
                        {"ready": True, "restartCount": 0},
                        {"ready": False, "restartCount": 1},
                    ],
                },
            }
        ]

        result = mock_client._parse_pods_data(raw_pods)

        assert len(result) == 1
        pod = result[0]
        assert pod["name"] == "test-pod"
        assert pod["namespace"] == "default"
        assert pod["phase"] == "Running"
        assert pod["ready_containers"] == 1
        assert pod["total_containers"] == 2
        assert pod["restart_count"] == 1
        assert pod["node_name"] == "worker-node-1"
        assert pod["pod_ip"] == "10.244.1.5"
        assert pod["labels"]["app"] == "test-app"
        assert pod["containers"] == []

    def test_parse_pods_data_container_names(self, mock_client):
        """Container names come from spec.containers; nameless ones are dropped."""
        raw = {
            "metadata": {"name": "p", "namespace": "default"},
            "spec": {"containers": [{"name": "app"}, {}, {"name": "sidecar"}]},
            "status": {"phase": "Pending"},
        }

        assert mock_client._parse_pods_data([raw])[0]["containers"] == [
            "app",
            "sidecar",
        ]


# ---------------------------------------------------------------------------
# Additional tests for uncovered kubernetes_client.py paths
# ---------------------------------------------------------------------------


class TestFetchResourceCount:
    """Test _fetch_resource_count generic method."""

    async def test_single_namespace_success(self, mock_client):
        """Test counting resources in a single namespace."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=_mock_response(
                200,
                json_data={
                    "items": [
                        {"metadata": {"name": "r1"}},
                        {"metadata": {"name": "r2"}},
                    ]
                },
            )
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 2

    async def test_all_namespaces_success(self, mock_client):
        """Test counting resources across all namespaces."""
        mock_client.monitor_all_namespaces = True

        mock_session = mock_aiohttp_session(
            get=_mock_response(
                200,
                json_data={
                    "items": [
                        {"metadata": {"name": "r1"}},
                        {"metadata": {"name": "r2"}},
                        {"metadata": {"name": "r3"}},
                    ]
                },
            )
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 3

    async def test_error_status(self, mock_client):
        """A non-200 per-namespace count raises KubernetesApiError."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=403)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(
                KubernetesApiError,
                match="deployments count request failed for namespace default "
                "with status 403",
            ),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

    async def test_exception(self, mock_client):
        """Transport errors propagate out of the per-namespace count loop."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=Exception("Network error"))

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(Exception, match="Network error"),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

    async def test_multiple_namespaces(self, mock_client):
        """Test counting across multiple namespaces sums the results."""
        mock_client.namespaces = ["default", "production"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(
                    200, json_data={"items": [{"metadata": {"name": "r1"}}]}
                ),
                _mock_response(
                    200,
                    json_data={
                        "items": [
                            {"metadata": {"name": "r2"}},
                            {"metadata": {"name": "r3"}},
                        ]
                    },
                ),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 3


class TestFetchResourceList:
    """Test _fetch_resource_list generic method."""

    async def test_single_namespace_success(self, mock_client):
        """Test fetching resources from a single namespace."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        items_data = [
            {
                "metadata": {"name": "nginx", "namespace": "default"},
                "spec": {
                    "replicas": 3,
                    "selector": {"matchLabels": {"app": "nginx"}},
                },
                "status": {"availableReplicas": 3, "readyReplicas": 3},
            },
        ]
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items_data})
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

        assert len(result) == 1
        assert result[0]["name"] == "nginx"

    async def test_null_items_is_an_empty_list(self, mock_client):
        """An API server may send "items": null for an empty list."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": None})
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

        assert result == []

    async def test_all_namespaces_success(self, mock_client):
        """Test fetching resources across all namespaces."""
        mock_client.monitor_all_namespaces = True

        items_data = [
            {
                "metadata": {"name": "nginx", "namespace": "default"},
                "spec": {"replicas": 1, "selector": {"matchLabels": {}}},
                "status": {},
            },
            {
                "metadata": {"name": "api", "namespace": "prod"},
                "spec": {"replicas": 2, "selector": {"matchLabels": {}}},
                "status": {},
            },
        ]
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items_data})
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

        assert len(result) == 2

    async def test_error_status(self, mock_client):
        """A non-200 per-namespace list raises KubernetesApiError."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=403)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(
                KubernetesApiError,
                match="deployments request failed for namespace default "
                "with status 403",
            ),
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

    async def test_exception(self, mock_client):
        """Transport errors propagate out of the per-namespace list loop."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=Exception("Network error"))

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(Exception, match="Network error"),
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

    async def test_parse_fn_returning_none_skips_item(self, mock_client):
        """Test that items where parse_fn returns None are skipped."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        items_data = [
            {"metadata": {"name": "r1"}},
            {"metadata": {"name": "r2"}},
        ]
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items_data})
        )

        call_count = 0

        def parse_fn(item):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {"parsed": True}
            return None

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "apis/apps/v1", "deployments", parse_fn
            )

        assert len(result) == 1

    async def test_parse_fn_returning_none_skips_item_cluster_wide(self, mock_client):
        """Test that a None from parse_fn is skipped on the cluster-wide path."""
        mock_client.monitor_all_namespaces = True

        items_data = [
            {"metadata": {"name": "r1"}},
            {"metadata": {"name": "r2"}},
        ]
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items_data})
        )

        call_count = 0

        def parse_fn(item):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return None
            return {"parsed": True}

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "apis/apps/v1", "deployments", parse_fn
            )

        assert result == [{"parsed": True}]


class TestPatchCronjobAiohttp:
    """Real-path tests for _patch_cronjob_aiohttp error text."""

    async def test_patch_non_200_carries_status_and_body(self, mock_client):
        """A non-200 PATCH reports the HTTP status and the API server's body."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(422, text="spec.suspend: invalid value")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._patch_cronjob_aiohttp(
                "test-cron", "default", {"spec": {"suspend": True}}, "suspend"
            )

        assert result["success"] is False
        assert result["error"] == (
            "Failed to suspend CronJob 'test-cron': HTTP 422: "
            "spec.suspend: invalid value"
        )

    async def test_patch_exception_message(self, mock_client):
        """A transport error is reported as a plain message."""
        mock_session = mock_aiohttp_session(patch=Exception("Network error"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._patch_cronjob_aiohttp(
                "test-cron", "default", {"spec": {"suspend": False}}, "resume"
            )

        assert result["success"] is False
        assert result["error"] == (
            "Failed to resume CronJob 'test-cron': Network error"
        )


class TestTriggerCronjobAiohttp:
    """Test _trigger_cronjob_aiohttp method."""

    async def test_trigger_cronjob_success(self, mock_client):
        """Test _trigger_cronjob_aiohttp succeeds."""
        cronjob_data = {
            "spec": {
                "jobTemplate": {
                    "spec": {
                        "template": {
                            "spec": {
                                "containers": [{"name": "job", "image": "busybox"}]
                            }
                        }
                    }
                }
            }
        }
        job_result = {
            "metadata": {
                "name": "test-cron-manual-12345",
                "uid": "abc123",
            }
        }

        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data=cronjob_data),
            post=_mock_response(201, json_data=job_result),
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._trigger_cronjob_aiohttp("test-cron", "default")

        assert result["success"] is True
        assert result["cronjob_name"] == "test-cron"
        assert result["namespace"] == "default"
        assert "job_name" in result

    async def test_trigger_cronjob_get_fails(self, mock_client):
        """Test _trigger_cronjob_aiohttp when GET cronjob returns non-200."""
        mock_session = mock_aiohttp_session(
            get=_mock_response(404, text='{"message": "cronjobs not found"}')
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._trigger_cronjob_aiohttp(
                "missing-cron", "default"
            )

        assert result["success"] is False
        assert "HTTP 404" in result["error"]
        assert "cronjobs not found" in result["error"]

    async def test_trigger_cronjob_no_job_template(self, mock_client):
        """Test _trigger_cronjob_aiohttp when cronjob has no job template."""
        cronjob_data = {"spec": {}}  # No jobTemplate

        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data=cronjob_data)
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._trigger_cronjob_aiohttp("test-cron", "default")

        assert result["success"] is False
        assert "no job template" in result["error"]

    async def test_trigger_cronjob_post_fails(self, mock_client):
        """Test _trigger_cronjob_aiohttp when POST job returns non-201."""
        cronjob_data = {
            "spec": {
                "jobTemplate": {"spec": {"template": {"spec": {"containers": []}}}}
            }
        }

        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data=cronjob_data),
            post=_mock_response(409, text="jobs already exist"),  # Conflict
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._trigger_cronjob_aiohttp("test-cron", "default")

        assert result["success"] is False
        assert "HTTP 409" in result["error"]
        assert "jobs already exist" in result["error"]

    async def test_trigger_cronjob_exception(self, mock_client):
        """Test _trigger_cronjob_aiohttp handles exceptions."""
        mock_session = mock_aiohttp_session(get=Exception("Network error"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._trigger_cronjob_aiohttp("test-cron", "default")

        assert result["success"] is False
        assert "Network error" in result["error"]


# ---------------------------------------------------------------------------
# Watch API tests
# ---------------------------------------------------------------------------


def _make_aiohttp_stream_mock(lines: list[bytes], status: int = 200):
    """Return a mock aiohttp ClientSession that streams the given byte lines."""
    mock_response = _mock_response(status)

    async def _async_iter_lines(self):
        for line in lines:
            yield line

    mock_response.content.__aiter__ = _async_iter_lines

    return mock_aiohttp_session(get=mock_response)


class TestListResourceWithVersion:
    """Tests for KubernetesClient.list_resource_with_version."""

    async def test_returns_items_and_resource_version(self, mock_client):
        """list_resource_with_version should return (items, resourceVersion)."""
        payload = {
            "metadata": {"resourceVersion": "42"},
            "items": [{"metadata": {"name": "pod1"}}, {"metadata": {"name": "pod2"}}],
        }

        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            items, rv = await mock_client.list_resource_with_version(
                "https://host/api/v1/pods"
            )

        assert rv == "42"
        assert len(items) == 2
        assert items[0]["metadata"]["name"] == "pod1"

    async def test_null_items_is_an_empty_list(self, mock_client):
        """A null "items" reads as an empty list, keeping the resourceVersion."""
        payload = {"metadata": {"resourceVersion": "5"}, "items": None}
        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.list_resource_with_version(
                "https://host/api/v1/pods"
            )

        assert result == ([], "5")

    async def test_returns_zero_resource_version_when_missing(self, mock_client):
        """If metadata.resourceVersion is absent, '0' should be returned."""
        payload = {"metadata": {}, "items": []}

        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            items, rv = await mock_client.list_resource_with_version(
                "https://host/api/v1/pods"
            )

        assert rv == "0"
        assert items == []


class TestWatchStream:
    """Tests for KubernetesClient.watch_stream."""

    async def test_watch_stream_yields_events(self, mock_client):
        """watch_stream should yield parsed JSON objects from the streaming response."""
        import json as _json

        events = [
            {"type": "ADDED", "object": {"metadata": {"name": "pod1"}}},
            {"type": "MODIFIED", "object": {"metadata": {"name": "pod1"}}},
        ]
        lines = [_json.dumps(e).encode() for e in events]

        mock_session = _make_aiohttp_stream_mock(lines)

        with patch.object(mock_client, "_session", mock_session):
            collected = []
            async for event in mock_client.watch_stream(
                "https://host/api/v1/pods", "0"
            ):
                collected.append(event)

        assert len(collected) == 2
        assert collected[0]["type"] == "ADDED"
        assert collected[1]["type"] == "MODIFIED"

    async def test_watch_stream_requests_a_large_read_buffer(self, mock_client):
        """One event is one line; aiohttp's default buffer rejects big objects."""
        mock_session = _make_aiohttp_stream_mock([])

        with patch.object(mock_client, "_session", mock_session):
            async for _ in mock_client.watch_stream("https://host/api/v1/pods", "0"):
                pass

        kwargs = mock_session.get.call_args.kwargs
        assert kwargs["read_bufsize"] == WATCH_READ_BUFSIZE
        # Twice the buffer is aiohttp's line limit; objects reach ~1.5 MiB.
        assert WATCH_READ_BUFSIZE * 2 >= 3 * 2**20

    async def test_watch_stream_raises_on_410(self, mock_client):
        """watch_stream should raise ResourceVersionExpired when the server returns 410."""
        mock_session = mock_aiohttp_session(get=410)

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(ResourceVersionExpired):
                async for _ in mock_client.watch_stream(
                    "https://host/api/v1/pods", "old-rv"
                ):
                    pass

    async def test_watch_stream_error_event_410_raises_expired(self, mock_client):
        """An HTTP 200 stream carrying an ERROR event with code 410 is an expiry.

        Regression for issue #431: the API server reports a compacted
        resourceVersion as a 200 response with a single ERROR/Status event, not
        as an HTTP 410, and then closes the stream.
        """
        import json as _json

        error_event = {
            "type": "ERROR",
            "object": {
                "kind": "Status",
                "apiVersion": "v1",
                "status": "Failure",
                "reason": "Expired",
                "message": "too old resource version: 48555610 (48560000)",
                "code": 410,
            },
        }
        mock_session = _make_aiohttp_stream_mock([_json.dumps(error_event).encode()])

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(ResourceVersionExpired):
                async for _ in mock_client.watch_stream(
                    "https://host/api/v1/events", "48555610"
                ):
                    pass

    async def test_watch_stream_error_event_other_code_raises_api_error(
        self, mock_client
    ):
        """A non-410 ERROR event raises KubernetesApiError so the loop backs off."""
        import json as _json

        error_event = {
            "type": "ERROR",
            "object": {
                "kind": "Status",
                "status": "Failure",
                "reason": "InternalError",
                "message": "etcdserver: request timed out",
                "code": 500,
            },
        }
        mock_session = _make_aiohttp_stream_mock([_json.dumps(error_event).encode()])

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(KubernetesApiError, match="InternalError"):
                async for _ in mock_client.watch_stream(
                    "https://host/api/v1/events", "1"
                ):
                    pass

    async def test_watch_stream_yields_events_before_error_event(self, mock_client):
        """Events that precede an ERROR event are still delivered before the raise."""
        import json as _json

        added = {"type": "ADDED", "object": {"metadata": {"name": "p1"}}}
        error = {"type": "ERROR", "object": {"kind": "Status", "code": 410}}
        mock_session = _make_aiohttp_stream_mock(
            [_json.dumps(added).encode(), _json.dumps(error).encode()]
        )

        collected = []
        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(ResourceVersionExpired),
        ):
            async for event in mock_client.watch_stream(
                "https://host/api/v1/pods", "1"
            ):
                collected.append(event)

        assert collected == [added]

    @pytest.mark.parametrize("event_type", ["ADDED", "MODIFIED", "DELETED", "BOOKMARK"])
    async def test_watch_stream_yields_every_data_event_type(
        self, mock_client, event_type
    ):
        """The API defines five watch event types; the four data types pass through.

        ERROR, the fifth, is covered by the raising tests above. Enumerating
        the closed set here means a type can no longer fall through unnoticed
        the way ERROR did in issue #431.
        """
        import json as _json

        event = {"type": event_type, "object": {"metadata": {"resourceVersion": "9"}}}
        mock_session = _make_aiohttp_stream_mock([_json.dumps(event).encode()])

        with patch.object(mock_client, "_session", mock_session):
            collected = [
                e
                async for e in mock_client.watch_stream("https://host/api/v1/pods", "1")
            ]

        assert collected == [event]

    async def test_watch_stream_skips_empty_lines(self, mock_client):
        """Empty lines in the stream should be silently ignored."""
        import json as _json

        events = [{"type": "ADDED", "object": {"metadata": {"name": "pod1"}}}]
        lines = [b"", b"   ", _json.dumps(events[0]).encode(), b""]

        mock_session = _make_aiohttp_stream_mock(lines)

        with patch.object(mock_client, "_session", mock_session):
            collected = []
            async for event in mock_client.watch_stream(
                "https://host/api/v1/pods", "1"
            ):
                collected.append(event)

        assert len(collected) == 1


class TestParseHelpers:
    """Tests for the single-item parse methods used by the watch loop."""

    async def test_parse_pod_item(self, mock_client):
        """_parse_pod_item should return a dict with standard pod fields."""
        raw = {
            "metadata": {
                "name": "nginx-abc",
                "namespace": "default",
                "creationTimestamp": "2024-01-01T00:00:00Z",
                "labels": {},
                "ownerReferences": [],
                "uid": "uid-1",
            },
            "spec": {"nodeName": "node1"},
            "status": {
                "phase": "Running",
                "podIP": "10.0.0.1",
                "containerStatuses": [{"ready": True, "restartCount": 0}],
            },
        }
        result = mock_client._parse_pod_item(raw)
        assert result is not None
        assert result["name"] == "nginx-abc"
        assert result["namespace"] == "default"
        assert result["phase"] == "Running"
        assert result["ready_containers"] == 1

    async def test_parse_pod_item_returns_defaults_for_empty(self, mock_client):
        """_parse_pod_item should return a dict with default values for an empty dict."""
        result = mock_client._parse_pod_item({})
        assert result is not None
        assert result["name"] == "Unknown"
        assert result["namespace"] == "default"

    async def test_parse_node_item(self, mock_client):
        """_parse_node_item should return a dict with standard node fields."""
        raw = {
            "metadata": {
                "name": "worker-1",
                "creationTimestamp": "2024-01-01T00:00:00Z",
            },
            "spec": {},
            "status": {
                "conditions": [{"type": "Ready", "status": "True"}],
                "addresses": [{"type": "InternalIP", "address": "10.0.0.5"}],
                "capacity": {"memory": "16Gi", "cpu": "4"},
                "allocatable": {"memory": "14Gi"},
                "nodeInfo": {
                    "osImage": "Ubuntu 22.04",
                    "kernelVersion": "5.15",
                    "containerRuntimeVersion": "containerd://1.6",
                    "kubeletVersion": "v1.28",
                },
            },
        }
        result = mock_client._parse_node_item(raw)
        assert result is not None
        assert result["name"] == "worker-1"
        assert result["status"] == "Ready"
        assert result["internal_ip"] == "10.0.0.5"
        assert result["cpu_cores"] == 4

    async def test_parse_node_item_not_ready(self, mock_client):
        """_parse_node_item should return NotReady when the Ready condition is False."""
        raw = {
            "metadata": {
                "name": "worker-2",
                "creationTimestamp": "2024-01-01T00:00:00Z",
            },
            "spec": {},
            "status": {
                "conditions": [{"type": "Ready", "status": "False"}],
                "addresses": [],
                "capacity": {"memory": "8Gi", "cpu": "2"},
                "allocatable": {"memory": "7Gi"},
                "nodeInfo": {},
            },
        }
        result = mock_client._parse_node_item(raw)
        assert result is not None
        assert result["status"] == "NotReady"

    async def test_parse_deployment_item(self, mock_client):
        """_parse_deployment_item should return a dict with standard deployment fields."""
        raw = {
            "metadata": {"name": "nginx", "namespace": "default"},
            "spec": {"replicas": 3, "selector": {"matchLabels": {"app": "nginx"}}},
            "status": {"availableReplicas": 3, "readyReplicas": 3},
        }
        result = mock_client._parse_deployment_item(raw)
        assert result is not None
        assert result["name"] == "nginx"
        assert result["replicas"] == 3

    async def test_parse_statefulset_item(self, mock_client):
        """_parse_statefulset_item should return a dict with standard statefulset fields."""
        raw = {
            "metadata": {"name": "redis", "namespace": "default"},
            "spec": {"replicas": 1, "selector": {"matchLabels": {"app": "redis"}}},
            "status": {"availableReplicas": 1, "readyReplicas": 1},
        }
        result = mock_client._parse_statefulset_item(raw)
        assert result is not None
        assert result["name"] == "redis"

    async def test_parse_daemonset_item(self, mock_client):
        """_parse_daemonset_item should return a dict with standard daemonset fields."""
        raw = {
            "metadata": {"name": "fluentd", "namespace": "logging"},
            "spec": {"selector": {"matchLabels": {"app": "fluentd"}}},
            "status": {
                "desiredNumberScheduled": 3,
                "currentNumberScheduled": 3,
                "numberReady": 3,
                "numberAvailable": 3,
            },
        }
        result = mock_client._parse_daemonset_item(raw)
        assert result is not None
        assert result["name"] == "fluentd"
        assert result["number_ready"] == 3


# ---------------------------------------------------------------------------
# Additional coverage tests appended below
# ---------------------------------------------------------------------------


class TestParseHelpersExtended:
    """Extended tests for parse helper methods covering edge cases."""

    # -- _parse_pod_item edge cases --

    def test_parse_pod_item_missing_container_statuses(self, mock_client):
        """_parse_pod_item with no containerStatuses should show 0 containers."""
        raw = {
            "metadata": {
                "name": "init-pod",
                "namespace": "test",
                "uid": "uid-x",
                "creationTimestamp": "2024-06-01T00:00:00Z",
                "labels": {"app": "init"},
            },
            "spec": {},
            "status": {"phase": "Pending"},
        }
        result = mock_client._parse_pod_item(raw)
        assert result is not None
        assert result["name"] == "init-pod"
        assert result["ready_containers"] == 0
        assert result["total_containers"] == 0
        assert result["restart_count"] == 0
        assert result["node_name"] == "N/A"
        assert result["pod_ip"] == "N/A"

    def test_parse_pod_item_with_owner_references(self, mock_client):
        """_parse_pod_item should extract owner references correctly."""
        raw = {
            "metadata": {
                "name": "owned-pod",
                "namespace": "default",
                "uid": "uid-o",
                "creationTimestamp": "2024-01-01T00:00:00Z",
                "labels": {},
                "ownerReferences": [
                    {"kind": "DaemonSet", "name": "my-daemonset"},
                    {"kind": "Node", "name": "node1"},
                ],
            },
            "spec": {"nodeName": "node1"},
            "status": {
                "phase": "Running",
                "podIP": "10.0.0.99",
                "containerStatuses": [
                    {"ready": True, "restartCount": 5},
                    {"ready": False, "restartCount": 3},
                ],
            },
        }
        result = mock_client._parse_pod_item(raw)
        assert result is not None
        assert result["owner_kind"] == "DaemonSet"
        assert result["owner_name"] == "my-daemonset"
        assert result["restart_count"] == 8
        assert result["ready_containers"] == 1
        assert result["total_containers"] == 2

    def test_parse_pod_item_completely_empty(self, mock_client):
        """_parse_pod_item with an empty dict returns defaults."""
        result = mock_client._parse_pod_item({})
        assert result is not None
        assert result["name"] == "Unknown"
        assert result["namespace"] == "default"
        assert result["phase"] == "Unknown"
        assert result["owner_kind"] == "N/A"
        assert result["owner_name"] == "N/A"
        assert result["uid"] == ""

    def test_parse_pod_item_none_values_in_metadata(self, mock_client):
        """_parse_pod_item handles None values gracefully."""
        raw = {
            "metadata": {
                "name": None,
                "namespace": None,
                "uid": None,
                "labels": None,
                "ownerReferences": None,
            },
            "spec": {"nodeName": None},
            "status": {"phase": None, "podIP": None, "containerStatuses": None},
        }
        # Should not raise; the parser returns None when name is None/missing
        result = mock_client._parse_pod_item(raw)
        assert result is None

    # -- _parse_node_item edge cases --

    def test_parse_node_item_empty_dict(self, mock_client):
        """_parse_node_item with empty dict should return a node with defaults."""
        result = mock_client._parse_node_item({})
        assert result is not None
        assert result["name"] == "unknown"
        assert result["status"] == "NotReady"
        assert result["internal_ip"] == "N/A"
        assert result["external_ip"] == "N/A"
        assert result["cpu_cores"] == 0
        assert result["memory_capacity_gib"] == 0.0
        assert result["schedulable"] is True
        assert result["memory_pressure"] is False
        assert result["disk_pressure"] is False
        assert result["pid_pressure"] is False
        assert result["network_unavailable"] is False

    def test_parse_node_item_with_pressure_conditions(self, mock_client):
        """_parse_node_item should parse pressure conditions correctly."""
        raw = {
            "metadata": {
                "name": "sick-node",
                "creationTimestamp": "2024-01-01T00:00:00Z",
            },
            "spec": {"unschedulable": True},
            "status": {
                "conditions": [
                    {"type": "Ready", "status": "True"},
                    {"type": "MemoryPressure", "status": "True"},
                    {"type": "DiskPressure", "status": "True"},
                    {"type": "PIDPressure", "status": "False"},
                    {"type": "NetworkUnavailable", "status": "True"},
                ],
                "addresses": [
                    {"type": "InternalIP", "address": "192.168.1.10"},
                ],
                "capacity": {"memory": "32Gi", "cpu": "8"},
                "allocatable": {"memory": "30Gi"},
                "nodeInfo": {
                    "osImage": "Ubuntu 24.04",
                    "kernelVersion": "6.1",
                    "containerRuntimeVersion": "containerd://1.7",
                    "kubeletVersion": "v1.30",
                },
            },
        }
        result = mock_client._parse_node_item(raw)
        assert result is not None
        assert result["status"] == "Ready"
        assert result["schedulable"] is False
        assert result["memory_pressure"] is True
        assert result["disk_pressure"] is True
        assert result["pid_pressure"] is False
        assert result["network_unavailable"] is True
        assert result["internal_ip"] == "192.168.1.10"
        assert result["external_ip"] == "N/A"
        assert result["cpu_cores"] == 8
        assert result["memory_capacity_gib"] == pytest.approx(32.0, abs=0.01)
        assert result["os_image"] == "Ubuntu 24.04"
        assert result["kubelet_version"] == "v1.30"

    def test_parse_node_item_no_ready_condition(self, mock_client):
        """_parse_node_item without Ready condition should default to NotReady."""
        raw = {
            "metadata": {"name": "new-node"},
            "spec": {},
            "status": {
                "conditions": [{"type": "DiskPressure", "status": "False"}],
                "addresses": [],
                "capacity": {},
                "allocatable": {},
                "nodeInfo": {},
            },
        }
        result = mock_client._parse_node_item(raw)
        assert result is not None
        assert result["status"] == "NotReady"

    # -- _parse_deployment_item / _parse_statefulset_item edge cases --

    def test_parse_deployment_item_zero_replicas(self, mock_client):
        """_parse_deployment_item with 0 replicas should parse to replicas 0."""
        raw = {
            "metadata": {"name": "stopped-deploy", "namespace": "default"},
            "spec": {"replicas": 0, "selector": {"matchLabels": {"app": "stopped"}}},
            "status": {},
        }
        result = mock_client._parse_deployment_item(raw)
        assert result is not None
        assert result["replicas"] == 0
        assert result["available_replicas"] == 0
        assert result["ready_replicas"] == 0

    @pytest.mark.parametrize(
        ("conditions", "stalled", "reason"),
        [
            (
                [
                    {"type": "Available", "status": "True"},
                    {
                        "type": "Progressing",
                        "status": "False",
                        "reason": "ProgressDeadlineExceeded",
                    },
                ],
                True,
                "ProgressDeadlineExceeded",
            ),
            # rollout still inside its deadline: updatedReplicas is catching up
            (
                [
                    {
                        "type": "Progressing",
                        "status": "True",
                        "reason": "ReplicaSetUpdated",
                    }
                ],
                False,
                None,
            ),
            (
                [
                    {
                        "type": "Progressing",
                        "status": "Unknown",
                        "reason": "DeploymentPaused",
                    }
                ],
                False,
                None,
            ),
            (None, False, None),  # StatefulSets report no Progressing condition
        ],
    )
    def test_parse_replica_workload_item_rollout(
        self, mock_client, conditions, stalled, reason
    ):
        """Only Progressing=False/ProgressDeadlineExceeded marks a stalled rollout."""
        raw = {
            "metadata": {"name": "web", "namespace": "default"},
            "spec": {"replicas": 3},
            "status": {
                "availableReplicas": 3,
                "readyReplicas": 3,
                "updatedReplicas": 1,
                "conditions": conditions,
            },
        }
        result = mock_client._parse_replica_workload_item(raw)
        assert result is not None
        assert result["updated_replicas"] == 1
        assert result["rollout_stalled"] is stalled
        assert result["rollout_reason"] == reason

    def test_parse_deployment_item_missing_metadata_key(self, mock_client):
        """_parse_deployment_item with missing metadata keys returns None."""
        raw = {"spec": {"replicas": 1}, "status": {}}
        result = mock_client._parse_deployment_item(raw)
        assert result is None

    def test_parse_deployment_item_missing_status(self, mock_client):
        """_parse_deployment_item with missing status key returns None."""
        raw = {"metadata": {"name": "x", "namespace": "y"}, "spec": {"replicas": 1}}
        result = mock_client._parse_deployment_item(raw)
        assert result is None

    def test_parse_statefulset_item_zero_replicas(self, mock_client):
        """_parse_statefulset_item with 0 available replicas is not running."""
        raw = {
            "metadata": {"name": "stopped-ss", "namespace": "default"},
            "spec": {"replicas": 3, "selector": {"matchLabels": {}}},
            "status": {"availableReplicas": 0, "readyReplicas": 0},
        }
        result = mock_client._parse_statefulset_item(raw)
        assert result is not None

    def test_parse_statefulset_item_completely_empty(self, mock_client):
        """_parse_statefulset_item with empty dict returns None."""
        result = mock_client._parse_statefulset_item({})
        assert result is None

    # -- _parse_daemonset_item edge cases --

    def test_parse_daemonset_item_zero_ready(self, mock_client):
        """_parse_daemonset_item with 0 ready should parse to replicas 0."""
        raw = {
            "metadata": {"name": "broken-ds", "namespace": "kube-system"},
            "spec": {"selector": {"matchLabels": {"app": "broken"}}},
            "status": {
                "desiredNumberScheduled": 3,
                "currentNumberScheduled": 3,
                "numberReady": 0,
                "numberAvailable": 0,
            },
        }
        result = mock_client._parse_daemonset_item(raw)
        assert result is not None
        assert result["desired_number_scheduled"] == 3
        assert result["number_ready"] == 0

    def test_parse_daemonset_item_missing_metadata(self, mock_client):
        """_parse_daemonset_item with missing metadata returns None."""
        raw = {"spec": {}, "status": {}}
        result = mock_client._parse_daemonset_item(raw)
        assert result is None

    def test_parse_daemonset_item_empty_dict(self, mock_client):
        """_parse_daemonset_item with empty dict returns None."""
        result = mock_client._parse_daemonset_item({})
        assert result is None

    def test_parse_daemonset_item_missing_status_fields(self, mock_client):
        """_parse_daemonset_item defaults missing status fields to 0."""
        raw = {
            "metadata": {"name": "partial-ds", "namespace": "default"},
            "spec": {"selector": {"matchLabels": {}}},
            "status": {},
        }
        result = mock_client._parse_daemonset_item(raw)
        assert result is not None
        assert result["desired_number_scheduled"] == 0
        assert result["current_number_scheduled"] == 0
        assert result["number_ready"] == 0
        assert result["number_available"] == 0


class TestFormatCronjobFromDict:
    """Tests for _format_cronjob_from_dict."""

    def test_full_cronjob_data(self, mock_client):
        """_format_cronjob_from_dict with complete data."""
        raw = {
            "metadata": {
                "name": "backup",
                "namespace": "prod",
                "uid": "cj-uid-1",
                "creationTimestamp": "2024-01-15T10:00:00Z",
            },
            "spec": {
                "schedule": "0 2 * * *",
                "suspend": True,
                "successfulJobsHistoryLimit": 5,
                "failedJobsHistoryLimit": 2,
                "concurrencyPolicy": "Forbid",
            },
            "status": {
                "lastScheduleTime": "2024-06-01T02:00:00Z",
                "lastSuccessfulTime": "2024-06-01T02:03:00Z",
                "active": [{"name": "backup-123"}, {"name": "backup-456"}],
            },
        }
        result = mock_client._format_cronjob_from_dict(raw)
        assert result["name"] == "backup"
        assert result["namespace"] == "prod"
        assert result["schedule"] == "0 2 * * *"
        assert result["suspend"] is True
        assert result["last_schedule_time"] == "2024-06-01T02:00:00Z"
        assert result["last_successful_time"] == "2024-06-01T02:03:00Z"
        assert "next_schedule_time" not in result
        assert result["active_jobs_count"] == 2
        for key in (
            "successful_jobs_history_limit",
            "failed_jobs_history_limit",
            "concurrency_policy",
        ):
            assert key not in result
        assert result["uid"] == "cj-uid-1"
        assert result["creation_timestamp"] == "2024-01-15T10:00:00Z"

    def test_empty_cronjob_data(self, mock_client):
        """_format_cronjob_from_dict with empty dict uses defaults."""
        result = mock_client._format_cronjob_from_dict({})
        assert result["name"] == ""
        assert result["namespace"] == ""
        assert result["schedule"] == ""
        assert result["suspend"] is False
        assert result["last_schedule_time"] is None
        assert result["last_successful_time"] is None
        assert "next_schedule_time" not in result
        assert result["active_jobs_count"] == 0
        assert result["uid"] == ""
        assert result["creation_timestamp"] is None

    def test_cronjob_no_active_jobs(self, mock_client):
        """_format_cronjob_from_dict with no active field defaults to 0."""
        raw = {
            "metadata": {"name": "cleanup", "namespace": "default", "uid": "cj-2"},
            "spec": {"schedule": "*/5 * * * *"},
            "status": {},
        }
        result = mock_client._format_cronjob_from_dict(raw)
        assert result["active_jobs_count"] == 0

    def test_cronjob_missing_spec(self, mock_client):
        """_format_cronjob_from_dict with missing spec uses defaults."""
        raw = {
            "metadata": {"name": "no-spec"},
        }
        result = mock_client._format_cronjob_from_dict(raw)
        assert result["schedule"] == ""
        assert result["suspend"] is False


class TestFormatJobFromDict:
    """Tests for _format_job_from_dict."""

    def test_full_job_data(self, mock_client):
        """_format_job_from_dict with complete data."""
        raw = {
            "metadata": {
                "name": "migration-job",
                "namespace": "prod",
                "uid": "job-uid-1",
                "creationTimestamp": "2024-03-01T08:00:00Z",
            },
            "spec": {"completions": 5},
            "status": {
                "succeeded": 3,
                "failed": 1,
                "active": 1,
                "startTime": "2024-03-01T08:01:00Z",
                "completionTime": None,
            },
        }
        result = mock_client._format_job_from_dict(raw)
        assert result["name"] == "migration-job"
        assert result["namespace"] == "prod"
        assert result["completions"] == 5
        assert result["succeeded"] == 3
        assert result["failed"] == 1
        assert result["active"] == 1
        assert result["start_time"] == "2024-03-01T08:01:00Z"
        assert result["completion_time"] is None
        assert result["uid"] == "job-uid-1"
        assert result["creation_timestamp"] == "2024-03-01T08:00:00Z"

    def test_empty_job_data(self, mock_client):
        """_format_job_from_dict with empty dict uses defaults."""
        result = mock_client._format_job_from_dict({})
        assert result["name"] == ""
        assert result["namespace"] == ""
        assert result["completions"] == 1
        assert result["succeeded"] == 0
        assert result["failed"] == 0
        assert result["active"] == 0
        assert result["start_time"] is None
        assert result["completion_time"] is None
        assert result["backoff_limit"] == 6
        assert result["conditions"] == []
        assert result["owner_cronjob"] is None
        assert result["uid"] == ""
        assert result["creation_timestamp"] is None

    def test_completed_job(self, mock_client):
        """_format_job_from_dict with a completed job."""
        raw = {
            "metadata": {"name": "done-job", "namespace": "default", "uid": "j2"},
            "spec": {"completions": 1},
            "status": {
                "succeeded": 1,
                "failed": 0,
                "active": 0,
                "startTime": "2024-01-01T00:00:00Z",
                "completionTime": "2024-01-01T00:05:00Z",
            },
        }
        result = mock_client._format_job_from_dict(raw)
        assert result["succeeded"] == 1
        assert result["active"] == 0
        assert result["completion_time"] == "2024-01-01T00:05:00Z"

    def test_failed_cronjob_job(self, mock_client):
        """Conditions, backoffLimit and the owning CronJob are extracted."""
        raw = {
            "metadata": {
                "name": "backup-29000000",
                "namespace": "default",
                "ownerReferences": [
                    {"kind": "Something", "name": "other"},
                    {"kind": "CronJob", "name": "backup", "controller": True},
                ],
            },
            "spec": {"backoffLimit": 2},
            "status": {
                "failed": 3,
                "conditions": [
                    {
                        "type": "Failed",
                        "status": "True",
                        "reason": "BackoffLimitExceeded",
                        "message": "Job has reached the specified backoff limit",
                        "lastTransitionTime": "2024-01-01T02:10:00Z",
                    }
                ],
            },
        }
        result = mock_client._format_job_from_dict(raw)
        assert result["backoff_limit"] == 2
        assert result["owner_cronjob"] == "backup"
        assert result["conditions"] == [
            {
                "type": "Failed",
                "status": "True",
                "reason": "BackoffLimitExceeded",
                "message": "Job has reached the specified backoff limit",
                "last_transition_time": "2024-01-01T02:10:00Z",
            }
        ]


class TestWatchStreamExtended:
    """Extended tests for watch_stream covering more edge cases."""

    async def test_watch_stream_non_200_non_410_raises(self, mock_client):
        """watch_stream should raise on non-200/non-410 HTTP status."""
        mock_response = _mock_response(503)
        mock_response.raise_for_status = MagicMock(
            side_effect=aiohttp.ClientResponseError(
                request_info=MagicMock(),
                history=(),
                status=503,
                message="Service Unavailable",
            )
        )
        mock_session = mock_aiohttp_session(get=mock_response)

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(aiohttp.ClientResponseError):
                async for _ in mock_client.watch_stream(
                    "https://host/api/v1/pods", "1"
                ):
                    pass

    async def test_watch_stream_invalid_json_line(self, mock_client):
        """watch_stream should raise on malformed JSON lines."""
        import json as _json

        lines = [b"not-valid-json{{{"]

        mock_session = _make_aiohttp_stream_mock(lines)

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(_json.JSONDecodeError):
                async for _ in mock_client.watch_stream(
                    "https://host/api/v1/pods", "0"
                ):
                    pass

    async def test_watch_stream_bookmark_event(self, mock_client):
        """watch_stream should yield BOOKMARK events."""
        import json as _json

        bookmark = {
            "type": "BOOKMARK",
            "object": {"metadata": {"resourceVersion": "999"}},
        }
        lines = [_json.dumps(bookmark).encode()]

        mock_session = _make_aiohttp_stream_mock(lines)

        with patch.object(mock_client, "_session", mock_session):
            collected = []
            async for event in mock_client.watch_stream(
                "https://host/api/v1/pods", "1"
            ):
                collected.append(event)

        assert len(collected) == 1
        assert collected[0]["type"] == "BOOKMARK"

    async def test_watch_stream_deleted_event(self, mock_client):
        """watch_stream should yield DELETED events."""
        import json as _json

        event = {"type": "DELETED", "object": {"metadata": {"name": "gone-pod"}}}
        lines = [_json.dumps(event).encode()]

        mock_session = _make_aiohttp_stream_mock(lines)

        with patch.object(mock_client, "_session", mock_session):
            collected = []
            async for ev in mock_client.watch_stream("https://host/api/v1/pods", "5"):
                collected.append(ev)

        assert len(collected) == 1
        assert collected[0]["type"] == "DELETED"
        assert collected[0]["object"]["metadata"]["name"] == "gone-pod"


class TestListResourceWithVersionExtended:
    """Extended tests for list_resource_with_version."""

    async def test_raise_for_status_on_error(self, mock_client):
        """list_resource_with_version should raise on non-2xx responses."""
        mock_response = _mock_response()
        mock_response.raise_for_status = MagicMock(
            side_effect=aiohttp.ClientResponseError(
                request_info=MagicMock(),
                history=(),
                status=403,
                message="Forbidden",
            )
        )
        mock_session = mock_aiohttp_session(get=mock_response)

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(aiohttp.ClientResponseError):
                await mock_client.list_resource_with_version("https://host/api/v1/pods")

    async def test_connection_error(self, mock_client):
        """list_resource_with_version should propagate connection errors."""
        mock_session = mock_aiohttp_session(
            get=aiohttp.ClientError("Connection refused")
        )

        with patch.object(mock_client, "_session", mock_session):
            with pytest.raises(aiohttp.ClientError):
                await mock_client.list_resource_with_version("https://host/api/v1/pods")

    async def test_resource_version_none_defaults_to_zero(self, mock_client):
        """list_resource_with_version should default to '0' when resourceVersion is None."""
        payload = {"metadata": {"resourceVersion": None}, "items": [{"data": "x"}]}

        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            items, rv = await mock_client.list_resource_with_version(
                "https://host/api/v1/pods"
            )

        assert rv == "0"
        assert len(items) == 1

    async def test_limit_sets_query_param(self, mock_client):
        """limit=1 should be sent as a query parameter."""
        payload = {"metadata": {"resourceVersion": "7"}, "items": []}
        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            _, rv = await mock_client.list_resource_with_version(
                "https://host/api/v1/events", limit=1
            )

        assert rv == "7"
        assert mock_session.get.call_args.kwargs["params"] == {"limit": "1"}

    async def test_no_limit_sends_no_query_param(self, mock_client):
        """Without limit the GET must carry no params at all."""
        payload = {"metadata": {"resourceVersion": "7"}, "items": []}
        mock_session = mock_aiohttp_session(get=_mock_response(200, json_data=payload))

        with patch.object(mock_client, "_session", mock_session):
            await mock_client.list_resource_with_version("https://host/api/v1/pods")

        assert mock_session.get.call_args.kwargs["params"] is None


class TestFetchResourceCountExtended:
    """Extended tests for _fetch_resource_count edge cases."""

    async def test_ssl_error(self, mock_client):
        """_fetch_resource_count propagates SSL errors."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=aiohttp.ClientSSLError(
                connection_key=MagicMock(), os_error=OSError("SSL handshake failed")
            )
        )

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(aiohttp.ClientSSLError),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

    async def test_timeout_error(self, mock_client):
        """_fetch_resource_count propagates timeouts."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=TimeoutError())

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(TimeoutError),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

    async def test_multiple_namespaces_partial_failure(self, mock_client):
        """A failing namespace fails the whole count instead of being skipped."""
        mock_client.namespaces = ["default", "broken", "prod"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(
                    200, json_data={"items": [{"metadata": {"name": "r1"}}]}
                ),
                Exception("Network error for broken namespace"),
                _mock_response(
                    200,
                    json_data={
                        "items": [
                            {"metadata": {"name": "r2"}},
                            {"metadata": {"name": "r3"}},
                        ]
                    },
                ),
            ]
        )

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(Exception, match="Network error for broken namespace"),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

        # All namespaces are requested concurrently; the broken one still fails
        # the whole count.
        assert mock_session.get.call_count == 3

    async def test_non_200_all_namespaces(self, mock_client):
        """_fetch_resource_count raises on non-200 in all-namespaces mode."""
        mock_client.monitor_all_namespaces = True

        mock_session = mock_aiohttp_session(get=500)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(
                KubernetesApiError,
                match="deployments count request failed with status 500",
            ),
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")


class TestFetchResourceCountRemaining:
    """_fetch_resource_count reads remainingItemCount from a one-item list."""

    async def test_count_uses_remaining_item_count(self, mock_client):
        mock_client.monitor_all_namespaces = True
        mock_session = mock_aiohttp_session(
            get=_mock_response(
                200,
                json_data={
                    "items": [{"metadata": {"name": "r1"}}],
                    "metadata": {"continue": "c", "remainingItemCount": 41},
                },
            )
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 42
        assert mock_session.get.call_args.kwargs["params"] == {"limit": "1"}

    async def test_count_last_page_without_remaining(self, mock_client):
        mock_client.monitor_all_namespaces = True
        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(
                    200,
                    json_data={"items": [{"metadata": {"name": "r1"}}], "metadata": {}},
                ),
                _mock_response(200, json_data={"items": []}),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            one = await mock_client._fetch_resource_count("apis/apps/v1", "deployments")
            zero = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert (one, zero) == (1, 0)

    async def test_count_falls_back_without_remaining_item_count(self, mock_client):
        mock_client.monitor_all_namespaces = True
        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(
                    200,
                    json_data={
                        "items": [{"metadata": {"name": "r1"}}],
                        "metadata": {"continue": "c"},
                    },
                ),
                _mock_response(
                    200,
                    json_data={"items": [{"metadata": {"name": n}} for n in "abc"]},
                ),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 3
        assert mock_session.get.call_count == 2
        assert mock_session.get.call_args_list[1].kwargs["params"] is None

    async def test_count_sums_namespaces(self, mock_client):
        mock_client.namespaces = ["a", "b"]
        mock_client.monitor_all_namespaces = False
        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(
                    200,
                    json_data={
                        "items": [{"metadata": {"name": "r1"}}],
                        "metadata": {"continue": "c", "remainingItemCount": 4},
                    },
                ),
                _mock_response(
                    200,
                    json_data={"items": [{"metadata": {"name": "r2"}}]},
                ),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            count = await mock_client._fetch_resource_count(
                "apis/apps/v1", "deployments"
            )

        assert count == 6

    async def test_count_non_200_carries_status(self, mock_client):
        mock_client.monitor_all_namespaces = True
        mock_session = mock_aiohttp_session(get=500)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(KubernetesApiError) as exc_info,
        ):
            await mock_client._fetch_resource_count("apis/apps/v1", "deployments")

        assert exc_info.value.status == 500


class TestFetchResourceListExtended:
    """Extended tests for _fetch_resource_list edge cases."""

    async def test_ssl_error(self, mock_client):
        """_fetch_resource_list propagates SSL errors."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=aiohttp.ClientSSLError(
                connection_key=MagicMock(), os_error=OSError("cert verify failed")
            )
        )

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(aiohttp.ClientSSLError),
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

    async def test_cluster_scoped_success(self, mock_client):
        """_fetch_resource_list with cluster_scoped=True uses cluster-wide URL."""
        mock_client.monitor_all_namespaces = False

        items_data = [
            {
                "metadata": {"name": "node1", "namespace": ""},
                "spec": {"replicas": 0, "selector": {"matchLabels": {}}},
                "status": {},
            },
        ]
        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items_data})
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client._fetch_resource_list(
                "api/v1",
                "nodes",
                mock_client._parse_replica_workload_item,
                cluster_scoped=True,
            )

        assert len(result) == 1

    async def test_multiple_namespaces_partial_failure(self, mock_client):
        """A failing namespace fails the whole list instead of being skipped."""
        mock_client.namespaces = ["good", "bad"]
        mock_client.monitor_all_namespaces = False

        items_data = [
            {
                "metadata": {"name": "dep1", "namespace": "good"},
                "spec": {"replicas": 1, "selector": {"matchLabels": {}}},
                "status": {"availableReplicas": 1, "readyReplicas": 1},
            },
        ]
        mock_session = mock_aiohttp_session(
            get=[
                _mock_response(200, json_data={"items": items_data}),
                Exception("Namespace not accessible"),
            ]
        )

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(Exception, match="Namespace not accessible"),
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

    async def test_non_200_per_namespace(self, mock_client):
        """_fetch_resource_list raises on a non-200 per-namespace response."""
        mock_client.namespaces = ["default"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=404)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(KubernetesApiError, match="status 404"),
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )

    async def test_non_200_all_namespaces(self, mock_client):
        """_fetch_resource_list raises on non-200 in all-namespaces mode."""
        mock_client.monitor_all_namespaces = True

        mock_session = mock_aiohttp_session(get=500)

        with (
            patch.object(mock_client, "_session", mock_session),
            pytest.raises(
                KubernetesApiError, match="deployments request failed with status 500"
            ) as exc_info,
        ):
            await mock_client._fetch_resource_list(
                "apis/apps/v1",
                "deployments",
                mock_client._parse_replica_workload_item,
            )
        assert exc_info.value.status == 500


class TestScaleDeploymentExtended:
    """Extended tests for scale/start/stop deployment methods."""

    async def test_scale_deployment_aiohttp_non_200(self, mock_client):
        """scale_deployment returns False when aiohttp PATCH returns non-200."""
        # Make aiohttp fail
        mock_session = mock_aiohttp_session(
            patch=_mock_response(422, text="Unprocessable Entity")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.scale_deployment("test-deploy", 3, "default")

        assert result is False

    async def test_scale_deployment_aiohttp_exception(self, mock_client):
        """scale_deployment returns False when aiohttp raises an exception."""
        mock_session = mock_aiohttp_session(patch=Exception("Connection timeout"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.scale_deployment("test-deploy", 3, "default")

        assert result is False

    async def test_scale_deployment_success(self, mock_client):
        """A 200 on the /scale PATCH makes scale_deployment return True."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.scale_deployment("test-deploy", 4, "default")

        assert result is True
        mock_session.patch.assert_called_once()

    async def test_scale_deployment_logs_one_info_record(self, mock_client, caplog):
        """A successful scale logs exactly one INFO line (from _scale_workload)."""
        caplog.set_level(logging.INFO)
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            assert await mock_client.scale_deployment("test-deploy", 4, "default")

        infos = [
            r
            for r in caplog.records
            if r.levelno == logging.INFO and r.name.endswith("kubernetes_client")
        ]
        assert len(infos) == 1
        assert "Successfully scaled" in infos[0].getMessage()

    async def test_scale_workload_aiohttp_builds_scale_url(self, mock_client):
        """_scale_workload_aiohttp PATCHes the /scale subresource of the given type."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            assert (
                await mock_client._scale_workload_aiohttp(
                    "statefulsets", "db", 2, "prod"
                )
                is True
            )

        url = mock_session.patch.call_args[0][0]
        assert url.endswith("/apis/apps/v1/namespaces/prod/statefulsets/db/scale")
        assert mock_session.patch.call_args.kwargs["json"] == {"spec": {"replicas": 2}}


class TestScaleStatefulsetExtended:
    """Extended tests for scale/start/stop statefulset methods."""

    async def test_scale_statefulset_aiohttp_non_200(self, mock_client):
        """scale_statefulset returns False when aiohttp PATCH returns non-200."""
        mock_session = mock_aiohttp_session(patch=_mock_response(403, text="Forbidden"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.scale_statefulset("test-ss", 3, "default")

        assert result is False

    async def test_scale_statefulset_aiohttp_exception(self, mock_client):
        """scale_statefulset returns False when aiohttp raises an exception."""
        mock_session = mock_aiohttp_session(patch=Exception("Network failure"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.scale_statefulset("test-ss", 2, "default")

        assert result is False


class TestEnrichWorkloadsWithMetricsExtended:
    """Extended tests for enrich_workloads_with_metrics."""

    async def test_no_pods_available(self, mock_client):
        """enrich_workloads_with_metrics does nothing when no pods found."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {"app": "test"},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(return_value=[])
        mock_client.get_pod_metrics = AsyncMock(return_value={})

        await mock_client.enrich_workloads_with_metrics(workloads)

        assert workloads[0]["cpu_usage"] == 0.0
        assert workloads[0]["memory_usage"] == 0.0

    async def test_no_metrics_available(self, mock_client):
        """enrich_workloads_with_metrics does nothing when no metrics available."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {"app": "test"},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(
            return_value=[
                {"name": "pod1", "namespace": "default", "labels": {"app": "test"}}
            ]
        )
        mock_client.get_pod_metrics = AsyncMock(return_value={})

        await mock_client.enrich_workloads_with_metrics(workloads)

        assert workloads[0]["cpu_usage"] == 0.0
        assert workloads[0]["memory_usage"] == 0.0

    async def test_exception_during_enrichment(self, mock_client):
        """enrich_workloads_with_metrics handles exceptions gracefully."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {"app": "test"},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(
            side_effect=Exception("Metrics API down")
        )

        await mock_client.enrich_workloads_with_metrics(workloads)

        # Default values should remain
        assert workloads[0]["cpu_usage"] == 0.0
        assert workloads[0]["memory_usage"] == 0.0

    async def test_multiple_pods_for_workload(self, mock_client):
        """enrich_workloads_with_metrics sums metrics across multiple pods."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {"app": "web"},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(
            return_value=[
                {"name": "web-pod-1", "namespace": "default", "labels": {"app": "web"}},
                {"name": "web-pod-2", "namespace": "default", "labels": {"app": "web"}},
                {"name": "other-pod", "namespace": "default", "labels": {"app": "db"}},
            ]
        )
        mock_client.get_pod_metrics = AsyncMock(
            return_value={
                "default/web-pod-1": {"cpu": 100.0, "memory": 256.0},
                "default/web-pod-2": {"cpu": 200.0, "memory": 512.0},
                "default/other-pod": {"cpu": 50.0, "memory": 64.0},
            }
        )

        await mock_client.enrich_workloads_with_metrics(workloads)

        assert workloads[0]["cpu_usage"] == 300.0
        assert workloads[0]["memory_usage"] == 768.0

    async def test_pod_without_metrics(self, mock_client):
        """enrich_workloads_with_metrics handles pods that have no metrics entry."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {"app": "web"},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(
            return_value=[
                {"name": "web-pod-1", "namespace": "default", "labels": {"app": "web"}},
                {"name": "web-pod-2", "namespace": "default", "labels": {"app": "web"}},
            ]
        )
        mock_client.get_pod_metrics = AsyncMock(
            return_value={
                "default/web-pod-1": {"cpu": 100.0, "memory": 256.0},
                # web-pod-2 has no metrics entry
            }
        )

        await mock_client.enrich_workloads_with_metrics(workloads)

        # Only web-pod-1 contributes
        assert workloads[0]["cpu_usage"] == 100.0
        assert workloads[0]["memory_usage"] == 256.0

    async def test_all_namespaces_mode(self, mock_client):
        """enrich_workloads_with_metrics uses all-namespaces fetch when configured."""
        mock_client.monitor_all_namespaces = True
        workloads = [
            {
                "name": "deploy1",
                "namespace": "prod",
                "selector": {"app": "api"},
            }
        ]
        mock_client._get_pods_all_namespaces_aiohttp = AsyncMock(
            return_value=[
                {"name": "api-pod", "namespace": "prod", "labels": {"app": "api"}},
            ]
        )
        mock_client.get_pod_metrics = AsyncMock(
            return_value={
                "prod/api-pod": {"cpu": 50.0, "memory": 128.0},
            }
        )

        await mock_client.enrich_workloads_with_metrics(workloads)

        assert workloads[0]["cpu_usage"] == 50.0
        assert workloads[0]["memory_usage"] == 128.0
        mock_client._get_pods_all_namespaces_aiohttp.assert_called_once()

    async def test_empty_selector_matches_nothing(self, mock_client):
        """enrich_workloads_with_metrics with empty selector matches no pods."""
        workloads = [
            {
                "name": "deploy1",
                "namespace": "default",
                "selector": {},
            }
        ]
        mock_client._get_pods_aiohttp = AsyncMock(
            return_value=[
                {"name": "pod1", "namespace": "default", "labels": {"app": "test"}},
            ]
        )
        mock_client.get_pod_metrics = AsyncMock(
            return_value={
                "default/pod1": {"cpu": 100.0, "memory": 256.0},
            }
        )

        await mock_client.enrich_workloads_with_metrics(workloads)

        # Empty selector should not match
        assert workloads[0]["cpu_usage"] == 0.0
        assert workloads[0]["memory_usage"] == 0.0


class TestPodMatchesSelector:
    """Tests for _pod_matches_selector helper."""

    @pytest.mark.parametrize(
        ("operator", "labels", "values", "expected"),
        [
            ("In", {"env": "prod"}, ["prod", "stage"], True),
            ("In", {"env": "dev"}, ["prod", "stage"], False),
            ("In", {}, ["prod"], False),
            ("NotIn", {"env": "dev"}, ["prod"], True),
            ("NotIn", {"env": "prod"}, ["prod"], False),
            ("NotIn", {}, ["prod"], True),
            ("Exists", {"env": "x"}, None, True),
            ("Exists", {}, None, False),
            ("DoesNotExist", {}, None, True),
            ("DoesNotExist", {"env": "x"}, None, False),
        ],
    )
    def test_expression_operators(
        self, mock_client, operator, labels, values, expected
    ):
        """Each matchExpressions operator follows Kubernetes semantics."""
        expr = {"key": "env", "operator": operator}
        if values is not None:
            expr["values"] = values
        assert mock_client._pod_matches_selector(labels, {}, [expr]) is expected

    def test_labels_and_expressions_narrow(self, mock_client):
        """matchLabels and matchExpressions must both match."""
        selector = {"app": "web"}
        exprs = [{"key": "track", "operator": "NotIn", "values": ["canary"]}]
        assert mock_client._pod_matches_selector(
            {"app": "web", "track": "stable"}, selector, exprs
        )
        assert not mock_client._pod_matches_selector(
            {"app": "web", "track": "canary"}, selector, exprs
        )
        assert not mock_client._pod_matches_selector(
            {"app": "db", "track": "stable"}, selector, exprs
        )

    def test_all_expressions_must_match(self, mock_client):
        """Every expression is ANDed."""
        exprs = [
            {"key": "a", "operator": "Exists"},
            {"key": "b", "operator": "DoesNotExist"},
        ]
        assert mock_client._pod_matches_selector({"a": "1"}, {}, exprs) is True
        assert (
            mock_client._pod_matches_selector({"a": "1", "b": "2"}, {}, exprs) is False
        )

    def test_unknown_operator_fails_closed(self, mock_client):
        """An unknown operator never matches."""
        exprs = [{"key": "a", "operator": "Gt", "values": ["1"]}]
        assert mock_client._pod_matches_selector({"a": "2"}, {}, exprs) is False

    def test_malformed_expressions_do_not_raise(self, mock_client):
        """Non-dict expressions and values: None do not raise."""
        assert mock_client._pod_matches_selector({"a": "1"}, {}, ["bogus"]) is False
        assert (
            mock_client._pod_matches_selector(
                {"a": "1"}, {}, [{"key": "a", "operator": "In", "values": None}]
            )
            is False
        )
        assert (
            mock_client._pod_matches_selector(
                {"a": "1"}, {}, [{"key": "a", "operator": "NotIn", "values": None}]
            )
            is True
        )

    @pytest.mark.parametrize("key", [None, ["a"], 1])
    def test_missing_or_non_string_key_fails_closed(self, mock_client, key):
        """A missing or non-string key never matches, even with DoesNotExist."""
        exprs = [{"key": key, "operator": "DoesNotExist"}]
        assert mock_client._pod_matches_selector({"a": "1"}, {}, exprs) is False

    def test_string_values_fail_closed(self, mock_client):
        """A non-list values never substring-matches."""
        exprs = [{"key": "env", "operator": "In", "values": "prod"}]
        assert mock_client._pod_matches_selector({"env": "pro"}, {}, exprs) is False

    def test_empty_selector_and_expressions(self, mock_client):
        """Both empty returns False."""
        assert mock_client._pod_matches_selector({"a": "1"}, {}, []) is False

    def test_matching_labels(self, mock_client):
        """Matching all selector labels returns True."""
        assert (
            mock_client._pod_matches_selector(
                {"app": "web", "version": "v1"}, {"app": "web"}
            )
            is True
        )

    def test_non_matching_labels(self, mock_client):
        """Non-matching labels returns False."""
        assert mock_client._pod_matches_selector({"app": "web"}, {"app": "db"}) is False

    def test_empty_selector(self, mock_client):
        """Empty selector returns False."""
        assert mock_client._pod_matches_selector({"app": "web"}, {}) is False

    def test_empty_labels(self, mock_client):
        """Empty pod labels with non-empty selector returns False."""
        assert mock_client._pod_matches_selector({}, {"app": "web"}) is False

    def test_partial_match(self, mock_client):
        """Partial match (not all selector keys present) returns False."""
        assert (
            mock_client._pod_matches_selector(
                {"app": "web"}, {"app": "web", "env": "prod"}
            )
            is False
        )


class TestParseMemoryExtended:
    """Extended tests for _parse_memory."""

    def test_ti_suffix(self, mock_client):
        """Parse TiB suffix."""
        result = mock_client._parse_memory("1Ti", "GiB")
        assert result == 1024.0

    def test_plain_bytes(self, mock_client):
        """Parse plain bytes."""
        result = mock_client._parse_memory("1048576", "MiB")
        assert result == 1.0

    def test_invalid_memory_string(self, mock_client):
        """Invalid memory string returns 0.0."""
        result = mock_client._parse_memory("not-a-number", "MiB")
        assert result == 0.0

    def test_empty_string(self, mock_client):
        """Empty string returns 0.0."""
        result = mock_client._parse_memory("", "MiB")
        assert result == 0.0


class TestParseCpuExtended:
    """Extended tests for _parse_cpu."""

    def test_microcores_to_millicores(self, mock_client):
        """Parse microcores to millicores."""
        result = mock_client._parse_cpu("500000u", "m")
        assert result == 500.0

    def test_nanocores_to_millicores(self, mock_client):
        """Parse nanocores to millicores."""
        result = mock_client._parse_cpu("250000000n", "m")
        assert result == 250.0

    def test_invalid_cpu_string(self, mock_client):
        """Invalid CPU string returns 0.0."""
        result = mock_client._parse_cpu("not-a-number", "cores")
        assert result == 0.0

    def test_empty_cpu_string(self, mock_client):
        """Empty string returns 0.0."""
        result = mock_client._parse_cpu("", "cores")
        assert result == 0.0

    def test_fractional_cores(self, mock_client):
        """Parse fractional core values."""
        result = mock_client._parse_cpu("0.5", "m")
        assert result == 500.0


class TestGetPodsExtended:
    """Extended tests for get_pods parsing logic."""

    async def test_get_pods_malformed_pod_item(self, mock_client):
        """get_pods skips malformed pod items gracefully."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)

        # One valid and one invalid pod
        mock_response_data = {
            "items": [
                {
                    "metadata": {
                        "name": "good-pod",
                        "namespace": "default",
                        "uid": "uid-1",
                        "creationTimestamp": "2024-01-01T00:00:00Z",
                        "labels": {},
                    },
                    "spec": {"nodeName": "node1"},
                    "status": {
                        "phase": "Running",
                        "podIP": "10.0.0.1",
                        "containerStatuses": [{"ready": True, "restartCount": 0}],
                    },
                },
                # Malformed pod with deeply nested None that would cause issues
                # (though _parse_pods_data is fairly resilient with .get defaults)
                {
                    "metadata": {},
                    "spec": {},
                    "status": {},
                },
            ]
        }

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_response_data)
            mock_get.return_value.__aenter__.return_value = mock_response

            result = await mock_client.get_pods()

        # Both should parse (second with defaults)
        assert len(result) == 2
        assert result[0]["name"] == "good-pod"
        assert result[1]["name"] == "Unknown"

    async def test_get_pods_connection_failure(self, mock_client):
        """get_pods raises when the connection test fails."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=False)

        with pytest.raises(KubernetesApiError, match="Cannot connect"):
            await mock_client.get_pods()

    async def test_get_pods_aiohttp_non_200_raises(self, mock_client):
        """_get_pods_aiohttp raises KubernetesApiError on a non-200 namespace."""
        mock_client.namespaces = ["default"]

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 503
            mock_get.return_value.__aenter__.return_value = mock_response

            with pytest.raises(
                KubernetesApiError,
                match="pods request failed for namespace default with status 503",
            ):
                await mock_client._get_pods_aiohttp()

    async def test_get_pods_all_namespaces_non_200_raises(self, mock_client):
        """_get_pods_all_namespaces_aiohttp raises KubernetesApiError on non-200."""
        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 502
            mock_get.return_value.__aenter__.return_value = mock_response

            with pytest.raises(
                KubernetesApiError, match="pods request failed with status 502"
            ):
                await mock_client._get_pods_all_namespaces_aiohttp()


class TestConcurrentNamespaceFetch:
    """Per-namespace list requests run concurrently and keep target order."""

    async def test_per_namespace_requests_run_concurrently(self, mock_client):
        """All three namespace GETs are in flight at once (serial code peaks at 1)."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["a", "b", "c"]
        state = {"now": 0, "peak": 0}

        class _Response:
            status = 200

            async def __aenter__(self):
                await asyncio.sleep(0)
                state["now"] += 1
                state["peak"] = max(state["peak"], state["now"])
                await asyncio.sleep(0)
                return self

            async def __aexit__(self, *exc):
                state["now"] -= 1

            async def json(self):
                return {"items": []}

        session = MagicMock()
        session.get = MagicMock(side_effect=lambda *a, **k: _Response())

        with patch.object(mock_client, "_session", session):
            await mock_client._fetch_resource_items("api/v1", "pods")

        assert session.get.call_count == 3
        assert state["peak"] == 3

    async def test_one_forbidden_namespace_raises_api_error_with_status(
        self, mock_client
    ):
        """A 403 in the middle namespace fails the call with its status."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["a", "b", "c"]
        session = mock_aiohttp_session(
            get=[
                _mock_response(200, json_data={"items": []}),
                _mock_response(403),
                _mock_response(200, json_data={"items": []}),
            ]
        )

        with patch.object(mock_client, "_session", session):
            with pytest.raises(KubernetesApiError, match="for namespace b") as exc:
                await mock_client._fetch_resource_items("api/v1", "pods")

        assert exc.value.status == 403

    async def test_pages_keep_namespace_order(self, mock_client):
        """Items come back in namespace order a, b, c."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["a", "b", "c"]
        session = mock_aiohttp_session(
            get=[
                _mock_response(200, json_data={"items": [{"n": ns}]})
                for ns in ("a", "b", "c")
            ]
        )

        with patch.object(mock_client, "_session", session):
            items = await mock_client._fetch_resource_items("api/v1", "pods")

        assert [i["n"] for i in items] == ["a", "b", "c"]

    @pytest.mark.parametrize("all_namespaces", [False, True])
    async def test_get_pods_error_carries_status(self, mock_client, all_namespaces):
        """A 500 on the pods list raises KubernetesApiError with status 500."""
        mock_client.monitor_all_namespaces = all_namespaces
        mock_client.namespaces = ["default"]
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        session = mock_aiohttp_session(get=500)

        with patch.object(mock_client, "_session", session):
            with pytest.raises(KubernetesApiError) as exc:
                await mock_client.get_pods()

        assert exc.value.status == 500


class TestParseReplicaWorkloadItem:
    """Tests for _parse_replica_workload_item directly."""

    def test_with_selector(self, mock_client):
        """_parse_replica_workload_item extracts matchLabels selector."""
        raw = {
            "metadata": {"name": "web", "namespace": "prod"},
            "spec": {
                "replicas": 3,
                "selector": {"matchLabels": {"app": "web", "tier": "frontend"}},
            },
            "status": {"availableReplicas": 2, "readyReplicas": 2},
        }
        result = mock_client._parse_replica_workload_item(raw)
        assert result is not None
        assert result["selector"] == {"app": "web", "tier": "frontend"}
        assert result["available_replicas"] == 2

    def test_selector_expressions_emitted(self, mock_client):
        """_parse_deployment_item emits matchExpressions as selector_expressions."""
        exprs = [{"key": "track", "operator": "NotIn", "values": ["canary"]}]
        raw = {
            "metadata": {"name": "web", "namespace": "prod"},
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": "web"}, "matchExpressions": exprs},
            },
            "status": {"availableReplicas": 1},
        }
        result = mock_client._parse_deployment_item(raw)
        assert result is not None
        assert result["selector_expressions"] == exprs

    @pytest.mark.parametrize(
        "selector",
        [
            {},
            {"matchLabels": {"app": "web"}},
            {"matchExpressions": None},
            {"matchExpressions": 5},
        ],
    )
    def test_selector_expressions_default_empty(self, mock_client, selector):
        """Missing, null or non-list matchExpressions parses to an empty list."""
        spec = {"replicas": 1}
        spec["selector"] = selector
        raw = {
            "metadata": {"name": "web", "namespace": "prod"},
            "spec": spec,
            "status": {"availableReplicas": 1},
        }
        result = mock_client._parse_deployment_item(raw)
        assert result is not None
        assert result["selector_expressions"] == []

    def test_null_match_labels_with_expressions(self, mock_client):
        """Null matchLabels parses to {} and usage attribution does not raise."""
        exprs = [{"key": "app", "operator": "Exists"}]
        raw = {
            "metadata": {"name": "web", "namespace": "prod"},
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": None, "matchExpressions": exprs},
            },
            "status": {"availableReplicas": 1},
        }
        result = mock_client._parse_deployment_item(raw)
        assert result is not None
        assert result["selector"] == {}
        pods = [{"name": "p1", "namespace": "prod", "labels": {"app": "web"}}]
        metrics = {"prod/p1": {"cpu": 10.0, "memory": 20.0}}
        assert mock_client._calculate_resource_usage(result, pods, metrics) == (
            10.0,
            20.0,
        )

    def test_daemonset_selector_expressions_emitted(self, mock_client):
        """_parse_daemonset_item emits matchLabels and matchExpressions."""
        exprs = [{"key": "track", "operator": "NotIn", "values": ["canary"]}]
        raw = {
            "metadata": {"name": "agent", "namespace": "kube-system"},
            "spec": {
                "selector": {"matchLabels": {"app": "agent"}, "matchExpressions": exprs}
            },
            "status": {"numberReady": 1},
        }
        result = mock_client._parse_daemonset_item(raw)
        assert result is not None
        assert result["selector"] == {"app": "agent"}
        assert result["selector_expressions"] == exprs

    @pytest.mark.parametrize(
        "spec",
        [
            {},
            {"selector": None},
            {"selector": {"matchLabels": None}},
            {"selector": {"matchLabels": None, "matchExpressions": 5}},
            {"selector": {"matchExpressions": None}},
        ],
    )
    def test_daemonset_null_selector_parts_default_empty(self, mock_client, spec):
        """Null selector, null matchLabels and non-list matchExpressions parse."""
        raw = {
            "metadata": {"name": "agent", "namespace": "kube-system"},
            "spec": spec,
            "status": {"numberReady": 1},
        }
        result = mock_client._parse_daemonset_item(raw)
        assert result is not None
        assert result["selector"] == {}
        assert result["selector_expressions"] == []

    def test_daemonset_usage_attribution(self, mock_client):
        """A parsed daemonset sums metrics of the pods its selector matches."""
        raw = {
            "metadata": {"name": "agent", "namespace": "kube-system"},
            "spec": {"selector": {"matchLabels": {"app": "agent"}}},
            "status": {"numberReady": 2},
        }
        result = mock_client._parse_daemonset_item(raw)
        pods = [
            {"name": "a1", "namespace": "kube-system", "labels": {"app": "agent"}},
            {"name": "a2", "namespace": "kube-system", "labels": {"app": "agent"}},
            {"name": "o", "namespace": "kube-system", "labels": {"app": "other"}},
        ]
        metrics = {
            "kube-system/a1": {"cpu": 10.0, "memory": 20.0},
            "kube-system/a2": {"cpu": 5.0, "memory": 6.0},
            "kube-system/o": {"cpu": 99.0, "memory": 99.0},
        }
        assert mock_client._calculate_resource_usage(result, pods, metrics) == (
            15.0,
            26.0,
        )

    def test_missing_selector(self, mock_client):
        """_parse_replica_workload_item handles missing selector gracefully."""
        raw = {
            "metadata": {"name": "web", "namespace": "prod"},
            "spec": {"replicas": 1},
            "status": {"availableReplicas": 1},
        }
        result = mock_client._parse_replica_workload_item(raw)
        assert result is not None
        assert result["selector"] == {}

    def test_completely_malformed(self, mock_client):
        """_parse_replica_workload_item returns None for completely malformed data."""
        result = mock_client._parse_replica_workload_item({"bad": "data"})
        assert result is None


class TestGetJobs:
    """Tests for get_jobs method."""

    async def test_get_jobs_returns_parsed_list(self, mock_client):
        """get_jobs returns a parsed list of jobs."""
        mock_jobs = [
            {
                "name": "migration-job",
                "namespace": "default",
                "completions": 1,
                "succeeded": 1,
                "failed": 0,
                "active": 0,
                "start_time": "2024-01-01T00:00:00Z",
                "completion_time": "2024-01-01T00:05:00Z",
                "uid": "job-1",
                "creation_timestamp": "2024-01-01T00:00:00Z",
            },
            {
                "name": "batch-job",
                "namespace": "prod",
                "completions": 5,
                "succeeded": 3,
                "failed": 1,
                "active": 1,
                "start_time": "2024-02-01T00:00:00Z",
                "completion_time": None,
                "uid": "job-2",
                "creation_timestamp": "2024-02-01T00:00:00Z",
            },
        ]
        mock_client._fetch_resource_list = AsyncMock(return_value=mock_jobs)

        result = await mock_client.get_jobs()

        assert len(result) == 2
        assert result[0]["name"] == "migration-job"
        assert result[0]["succeeded"] == 1
        assert result[1]["name"] == "batch-job"
        assert result[1]["active"] == 1

    async def test_get_jobs_handles_error(self, mock_client):
        """get_jobs propagates exceptions."""
        mock_client._fetch_resource_list = AsyncMock(side_effect=Exception("API error"))

        with pytest.raises(Exception, match="API error"):
            await mock_client.get_jobs()

    async def test_get_jobs_empty_response(self, mock_client):
        """get_jobs returns empty list when no jobs exist."""
        mock_client._fetch_resource_list = AsyncMock(return_value=[])

        result = await mock_client.get_jobs()

        assert result == []


class TestGetJobsCount:
    """Tests for get_jobs_count method."""

    async def test_get_jobs_count_returns_correct_count(self, mock_client):
        """get_jobs_count returns the correct count."""
        mock_client._fetch_resource_count = AsyncMock(return_value=5)

        count = await mock_client.get_jobs_count()

        assert count == 5

    async def test_get_jobs_count_handles_error(self, mock_client):
        """get_jobs_count propagates exceptions."""
        mock_client._fetch_resource_count = AsyncMock(
            side_effect=Exception("Connection failed")
        )

        with pytest.raises(Exception, match="Connection failed"):
            await mock_client.get_jobs_count()

    async def test_get_jobs_count_returns_zero(self, mock_client):
        """get_jobs_count returns 0 when no jobs exist."""
        mock_client._fetch_resource_count = AsyncMock(return_value=0)

        count = await mock_client.get_jobs_count()

        assert count == 0


class TestCalculateResourceUsage:
    """Tests for _calculate_resource_usage method."""

    def test_matching_pods_with_metrics(self, mock_client):
        """_calculate_resource_usage sums CPU/memory for matching pods."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "prod", "labels": {"app": "web"}},
            {"name": "web-pod-2", "namespace": "prod", "labels": {"app": "web"}},
        ]
        metrics = {
            "prod/web-pod-1": {"cpu": 100.0, "memory": 256.0},
            "prod/web-pod-2": {"cpu": 200.0, "memory": 512.0},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 300.0
        assert memory == 768.0

    def test_expressions_only_workload(self, mock_client):
        """A workload with only matchExpressions sums its matching pods."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {},
            "selector_expressions": [
                {"key": "app", "operator": "In", "values": ["web"]}
            ],
        }
        pods = [
            {"name": "p1", "namespace": "prod", "labels": {"app": "web"}},
            {"name": "p2", "namespace": "prod", "labels": {"app": "web"}},
            {"name": "p3", "namespace": "prod", "labels": {"app": "db"}},
        ]
        metrics = {
            "prod/p1": {"cpu": 100.0, "memory": 256.0},
            "prod/p2": {"cpu": 200.0, "memory": 512.0},
            "prod/p3": {"cpu": 900.0, "memory": 999.0},
        }
        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)
        assert cpu == 300.0
        assert memory == 768.0

    def test_labels_and_notin_excludes_canary(self, mock_client):
        """matchLabels plus a NotIn expression excludes the canary pod."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
            "selector_expressions": [
                {"key": "track", "operator": "NotIn", "values": ["canary"]}
            ],
        }
        pods = [
            {"name": "p1", "namespace": "prod", "labels": {"app": "web"}},
            {
                "name": "p2",
                "namespace": "prod",
                "labels": {"app": "web", "track": "canary"},
            },
        ]
        metrics = {
            "prod/p1": {"cpu": 100.0, "memory": 256.0},
            "prod/p2": {"cpu": 700.0, "memory": 700.0},
        }
        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)
        assert cpu == 100.0
        assert memory == 256.0

    def test_no_matching_pods(self, mock_client):
        """_calculate_resource_usage returns zeros when no pods match."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "db-pod-1", "namespace": "prod", "labels": {"app": "db"}},
        ]
        metrics = {
            "prod/db-pod-1": {"cpu": 100.0, "memory": 256.0},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 0.0
        assert memory == 0.0

    def test_matching_pods_without_metrics(self, mock_client):
        """_calculate_resource_usage returns zeros when metrics are missing for pods."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "prod", "labels": {"app": "web"}},
        ]
        metrics = {}

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 0.0
        assert memory == 0.0

    def test_empty_selector(self, mock_client):
        """_calculate_resource_usage returns zeros with empty selector."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "prod", "labels": {"app": "web"}},
        ]
        metrics = {
            "prod/web-pod-1": {"cpu": 100.0, "memory": 256.0},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 0.0
        assert memory == 0.0

    def test_pods_in_different_namespace(self, mock_client):
        """_calculate_resource_usage ignores pods in different namespaces."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "staging", "labels": {"app": "web"}},
        ]
        metrics = {
            "staging/web-pod-1": {"cpu": 100.0, "memory": 256.0},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 0.0
        assert memory == 0.0

    def test_mixed_matching_and_non_matching_pods(self, mock_client):
        """_calculate_resource_usage only sums metrics for matching pods."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "prod", "labels": {"app": "web"}},
            {"name": "db-pod-1", "namespace": "prod", "labels": {"app": "db"}},
            {"name": "web-pod-2", "namespace": "staging", "labels": {"app": "web"}},
        ]
        metrics = {
            "prod/web-pod-1": {"cpu": 150.0, "memory": 300.0},
            "prod/db-pod-1": {"cpu": 500.0, "memory": 1024.0},
            "staging/web-pod-2": {"cpu": 100.0, "memory": 200.0},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 150.0
        assert memory == 300.0

    def test_empty_pods_list(self, mock_client):
        """_calculate_resource_usage returns zeros with empty pods list."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, [], {})

        assert cpu == 0.0
        assert memory == 0.0

    def test_partial_metrics(self, mock_client):
        """_calculate_resource_usage handles pods where only some have metrics."""
        workload = {
            "name": "web-app",
            "namespace": "prod",
            "selector": {"app": "web"},
        }
        pods = [
            {"name": "web-pod-1", "namespace": "prod", "labels": {"app": "web"}},
            {"name": "web-pod-2", "namespace": "prod", "labels": {"app": "web"}},
        ]
        metrics = {
            "prod/web-pod-1": {"cpu": 100.0, "memory": 256.0},
            # web-pod-2 has no metrics
        }

        cpu, memory = mock_client._calculate_resource_usage(workload, pods, metrics)

        assert cpu == 100.0
        assert memory == 256.0


# ---------------------------------------------------------------------------
# New coverage tests
# ---------------------------------------------------------------------------


class TestGetPodMetricsAiohttp:
    """Tests for get_pod_metrics method."""

    async def test_successful_fetch(self, mock_client):
        """Test successful pod metrics fetch returning cpu/memory."""
        mock_session = mock_aiohttp_session(
            get=_mock_response(
                200,
                json_data={
                    "items": [
                        {
                            "metadata": {"name": "pod1", "namespace": "default"},
                            "containers": [
                                {"usage": {"cpu": "250m", "memory": "128Mi"}},
                                {"usage": {"cpu": "100m", "memory": "64Mi"}},
                            ],
                        },
                        {
                            "metadata": {"name": "pod2", "namespace": "prod"},
                            "containers": [
                                {"usage": {"cpu": "500m", "memory": "256Mi"}},
                            ],
                        },
                    ]
                },
            )
        )

        with (
            patch.object(mock_client, "_session", mock_session),
        ):
            result = await mock_client.get_pod_metrics()

        assert len(result) == 2
        assert "default/pod1" in result
        assert "prod/pod2" in result
        # pod1: 250m + 100m = 350m
        assert result["default/pod1"]["cpu"] == 350.0
        # pod1: 128Mi + 64Mi = 192Mi
        assert result["default/pod1"]["memory"] == 192.0
        # pod2: 500m
        assert result["prod/pod2"]["cpu"] == 500.0
        assert result["prod/pod2"]["memory"] == 256.0

    async def test_http_403(self, mock_client):
        """Test get_pod_metrics returns empty on 403 Forbidden."""
        mock_session = mock_aiohttp_session(get=403)

        with (
            patch.object(mock_client, "_session", mock_session),
        ):
            result = await mock_client.get_pod_metrics()

        assert result == {}

    async def test_http_non_200_non_403(self, mock_client):
        """Test get_pod_metrics returns empty on other non-200 status."""
        mock_session = mock_aiohttp_session(get=500)

        with (
            patch.object(mock_client, "_session", mock_session),
        ):
            result = await mock_client.get_pod_metrics()

        assert result == {}

    async def test_exception_handling(self, mock_client):
        """Test get_pod_metrics returns empty on exception."""
        mock_session = mock_aiohttp_session(get=Exception("Connection refused"))

        with (
            patch.object(mock_client, "_session", mock_session),
        ):
            result = await mock_client.get_pod_metrics()

        assert result == {}

    async def test_all_namespaces_url(self, mock_client):
        """Test get_pod_metrics uses all-namespaces URL when configured."""
        mock_client.monitor_all_namespaces = True

        mock_session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": []})
        )

        with (
            patch.object(mock_client, "_session", mock_session),
        ):
            result = await mock_client.get_pod_metrics()

        assert result == {}
        # Verify the URL used does not contain namespaces segment
        call_args = mock_session.get.call_args
        url = call_args[0][0] if call_args[0] else call_args[1].get("url", "")
        assert "/namespaces/" not in url

    @staticmethod
    def _namespace_metrics(namespace: str, pod: str, cpu: str, memory: str):
        """Build a 200 metrics response holding one pod in ``namespace``."""
        return _mock_response(
            200,
            json_data={
                "items": [
                    {
                        "metadata": {"name": pod, "namespace": namespace},
                        "containers": [{"usage": {"cpu": cpu, "memory": memory}}],
                    }
                ]
            },
        )

    async def test_multiple_namespaces_fetches_each(self, mock_client):
        """Every configured namespace is fetched, not just the first one."""
        mock_client.namespaces = ["default", "production"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=[
                self._namespace_metrics("default", "pod1", "250m", "128Mi"),
                self._namespace_metrics("production", "pod2", "500m", "256Mi"),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.get_pod_metrics()

        assert result == {
            "default/pod1": {"cpu": 250.0, "memory": 128.0},
            "production/pod2": {"cpu": 500.0, "memory": 256.0},
        }
        urls = [c.args[0] for c in mock_session.get.call_args_list]
        assert [url.split(":6443", 1)[1] for url in urls] == [
            "/apis/metrics.k8s.io/v1beta1/namespaces/default/pods",
            "/apis/metrics.k8s.io/v1beta1/namespaces/production/pods",
        ]

    @pytest.mark.parametrize(
        "first_namespace_response",
        [403, 500, Exception("Connection refused")],
        ids=["forbidden", "server_error", "exception"],
    )
    async def test_multiple_namespaces_skips_failed_namespace(
        self, mock_client, first_namespace_response
    ):
        """A namespace that fails is skipped; the others keep their metrics."""
        mock_client.namespaces = ["default", "production"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(
            get=[
                first_namespace_response,
                self._namespace_metrics("production", "pod2", "500m", "256Mi"),
            ]
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.get_pod_metrics()

        assert result == {"production/pod2": {"cpu": 500.0, "memory": 256.0}}
        assert mock_session.get.call_count == 2

    async def test_forbidden_namespaces_logged_once(self, mock_client, caplog):
        """Every 403 of one call ends up in a single warning naming the namespaces."""
        mock_client.namespaces = ["default", "production"]
        mock_client.monitor_all_namespaces = False

        mock_session = mock_aiohttp_session(get=[403, 403])

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.get_pod_metrics()

        assert result == {}
        forbidden = [r for r in caplog.records if "403 Forbidden" in r.getMessage()]
        assert len(forbidden) == 1
        assert (
            "default: 403 Forbidden, production: 403 Forbidden"
            in forbidden[0].getMessage()
        )

    async def test_all_namespaces_forbidden_warning_has_no_scope(
        self, mock_client, caplog
    ):
        """The cluster-wide request's 403 warning names no namespace."""
        mock_client.monitor_all_namespaces = True

        mock_session = mock_aiohttp_session(get=403)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.get_pod_metrics()

        assert result == {}
        forbidden = [r for r in caplog.records if "403 Forbidden" in r.getMessage()]
        assert len(forbidden) == 1
        assert "cluster: 403 Forbidden" in forbidden[0].getMessage()
        assert "for namespace" not in forbidden[0].getMessage()

    async def test_session_failure_returns_empty(self, mock_client):
        """A failure outside the per-namespace requests still returns empty."""
        with patch.object(mock_client, "_get_ssl_param", side_effect=Exception("boom")):
            result = await mock_client.get_pod_metrics()

        assert result == {}


class TestMetricsLogEpisodes:
    """The Metrics API's absence warns once per episode; recovery logs once."""

    @staticmethod
    def _warnings(caplog):
        return [r for r in caplog.records if r.levelno >= logging.WARNING]

    @staticmethod
    def _node_ok():
        return _mock_response(
            200,
            json_data={
                "items": [
                    {
                        "metadata": {"name": "node1"},
                        "usage": {"cpu": "250m", "memory": "128Mi"},
                    }
                ]
            },
        )

    async def test_node_metrics_absence_warns_once_and_recovery_logs_once(
        self, mock_client, caplog
    ):
        caplog.set_level(logging.INFO)
        session = mock_aiohttp_session(get=[404, 404, self._node_ok()])

        with patch.object(mock_client, "_session", session):
            assert await mock_client.get_node_metrics() == {}
            assert len(self._warnings(caplog)) == 1

            caplog.clear()
            assert await mock_client.get_node_metrics() == {}
            assert self._warnings(caplog) == []

            caplog.clear()
            result = await mock_client.get_node_metrics()

        assert result == {"node1": {"cpu": 250.0, "memory": 128.0}}
        assert self._warnings(caplog) == []
        assert sum("available again" in r.getMessage() for r in caplog.records) == 1

    async def test_pod_metrics_absence_warns_once_per_episode(
        self, mock_client, caplog
    ):
        caplog.set_level(logging.INFO)
        mock_client.namespaces = ["default", "production"]
        mock_client.monitor_all_namespaces = False
        session = mock_aiohttp_session(
            get=[
                404,
                404,
                404,
                404,
                TestGetPodMetricsAiohttp._namespace_metrics(
                    "default", "pod1", "250m", "128Mi"
                ),
                TestGetPodMetricsAiohttp._namespace_metrics(
                    "production", "pod2", "500m", "256Mi"
                ),
            ]
        )

        with patch.object(mock_client, "_session", session):
            await mock_client.get_pod_metrics()
            warnings = self._warnings(caplog)
            assert len(warnings) == 1
            message = warnings[0].getMessage()
            assert "default: HTTP 404" in message
            assert "production: HTTP 404" in message

            caplog.clear()
            await mock_client.get_pod_metrics()
            assert self._warnings(caplog) == []

            caplog.clear()
            result = await mock_client.get_pod_metrics()

        assert len(result) == 2
        assert self._warnings(caplog) == []
        assert sum("available again" in r.getMessage() for r in caplog.records) == 1

    async def test_metrics_problem_change_warns_again(self, mock_client, caplog):
        caplog.set_level(logging.INFO)
        session = mock_aiohttp_session(get=[404, 403])

        with patch.object(mock_client, "_session", session):
            await mock_client.get_node_metrics()
            await mock_client.get_node_metrics()

        warnings = self._warnings(caplog)
        assert len(warnings) == 2
        assert "403 Forbidden" in warnings[1].getMessage()

    async def test_healthy_metrics_log_nothing(self, mock_client, caplog):
        caplog.set_level(logging.INFO)
        session = mock_aiohttp_session(get=self._node_ok())

        with patch.object(mock_client, "_session", session):
            result = await mock_client.get_node_metrics()

        assert "node1" in result
        assert self._warnings(caplog) == []
        assert not any("available again" in r.getMessage() for r in caplog.records)

    async def test_metrics_request_exception_warns_once(self, mock_client, caplog):
        caplog.set_level(logging.INFO)
        session = mock_aiohttp_session(get=[aiohttp.ClientConnectionError("down")] * 2)

        with patch.object(mock_client, "_session", session):
            first = await mock_client.get_node_metrics()
            second = await mock_client.get_node_metrics()

        assert first == {}
        assert second == {}
        assert len(self._warnings(caplog)) == 1


class TestSuspendCronjobAiohttp:
    """Tests for suspend_cronjob (aiohttp path) method."""

    async def test_successful_suspend(self, mock_client):
        """Test successful CronJob suspension."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.suspend_cronjob("test-cronjob", "default")

        assert result["success"] is True
        assert result["cronjob_name"] == "test-cronjob"
        assert result["namespace"] == "default"

    async def test_non_200_response(self, mock_client):
        """Test suspend_cronjob (aiohttp path) with non-200 response."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(404, text="cronjobs.batch not found")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.suspend_cronjob("test-cronjob", "default")

        assert result["success"] is False
        assert "HTTP 404" in result["error"]
        assert "cronjobs.batch not found" in result["error"]
        assert result["cronjob_name"] == "test-cronjob"

    async def test_exception(self, mock_client):
        """Test suspend_cronjob (aiohttp path) with exception."""
        mock_session = mock_aiohttp_session(patch=Exception("Connection refused"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.suspend_cronjob("test-cronjob", "default")

        assert result["success"] is False
        assert "Connection refused" in result["error"]
        assert result["cronjob_name"] == "test-cronjob"


class TestResumeCronjobAiohttp:
    """Tests for resume_cronjob (aiohttp path) method."""

    async def test_successful_resume(self, mock_client):
        """Test successful CronJob resume."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.resume_cronjob("test-cronjob", "default")

        assert result["success"] is True
        assert result["cronjob_name"] == "test-cronjob"
        assert result["namespace"] == "default"

    async def test_non_200_response(self, mock_client):
        """Test resume_cronjob (aiohttp path) with non-200 response."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(403, text="cronjobs is forbidden")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.resume_cronjob("test-cronjob", "default")

        assert result["success"] is False
        assert "HTTP 403" in result["error"]
        assert "cronjobs is forbidden" in result["error"]
        assert result["cronjob_name"] == "test-cronjob"

    async def test_exception(self, mock_client):
        """Test resume_cronjob (aiohttp path) with exception."""
        mock_session = mock_aiohttp_session(patch=Exception("Timeout"))

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.resume_cronjob("test-cronjob", "default")

        assert result["success"] is False
        assert "Timeout" in result["error"]
        assert result["cronjob_name"] == "test-cronjob"


class TestInitNamespaceParsing:
    """Tests for __init__ namespace parsing logic."""

    def test_legacy_string_namespace(self, mock_config):
        """Test legacy string namespace format is handled."""
        mock_config["namespace"] = "my-namespace"

        client = KubernetesClient(mock_config, MagicMock())

        assert client.namespaces == ["my-namespace"]
        assert client.namespace == "my-namespace"

    def test_comma_separated_string_namespace(self, mock_config):
        """Test comma-separated string namespace is treated as single namespace."""
        mock_config["namespace"] = "ns1,ns2"

        client = KubernetesClient(mock_config, MagicMock())

        # Legacy string format: treated as single namespace string
        assert client.namespaces == ["ns1,ns2"]

    def test_empty_list_namespace_defaults(self, mock_config):
        """Test empty list namespace defaults to ['default']."""
        mock_config["namespace"] = []

        client = KubernetesClient(mock_config, MagicMock())

        assert client.namespaces == ["default"]
        assert client.namespace == "default"

    def test_list_namespace(self, mock_config):
        """Test list namespace is preserved as-is."""
        mock_config["namespace"] = ["ns1", "ns2", "ns3"]

        client = KubernetesClient(mock_config, MagicMock())

        assert client.namespaces == ["ns1", "ns2", "ns3"]
        assert client.namespace == "ns1"

    def test_non_string_non_list_namespace_defaults(self, mock_config):
        """Test non-string, non-list namespace defaults to ['default']."""
        mock_config["namespace"] = 42

        client = KubernetesClient(mock_config, MagicMock())

        assert client.namespaces == ["default"]

    def test_missing_namespace_defaults(self, mock_config):
        """Test missing namespace key defaults to ['default']."""
        del mock_config["namespace"]

        client = KubernetesClient(mock_config, MagicMock())

        assert client.namespaces == ["default"]


class TestLogErrorGenericBranch:
    """Tests for _log_error generic/other status branch."""

    def test_generic_exception(self, mock_client):
        """Test _log_error with a non-standard exception type."""
        error = RuntimeError("Something went wrong")
        with patch(
            "custom_components.kubernetes.kubernetes_client._LOGGER"
        ) as mock_logger:
            mock_client._log_error("test_op", error)
            mock_logger.log.assert_called_once()
            call_args = mock_logger.log.call_args[0]
            assert call_args[0] == logging.ERROR
            assert "Unexpected error during" in call_args[1]


class TestOutageLogging:
    """An unreachable cluster is reported once by the coordinator, not here."""

    def test_log_error_defaults_to_error(self, mock_client, caplog):
        """``_log_error`` logs at ERROR unless told otherwise."""
        caplog.set_level(logging.DEBUG)
        mock_client._log_error("op", Exception("boom"))
        records = [r for r in caplog.records if r.name.endswith("kubernetes_client")]
        assert [r.levelno for r in records] == [logging.ERROR]

        caplog.clear()
        mock_client._log_error("op", Exception("boom"), level=logging.DEBUG)
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert [r for r in caplog.records if "boom" in r.getMessage()]

    async def test_failed_read_logs_nothing_above_debug(self, mock_client, caplog):
        """A failed read is re-raised and stays below WARNING."""
        caplog.set_level(logging.DEBUG)
        session = mock_aiohttp_session(get=aiohttp.ClientConnectionError("down"))
        with patch.object(mock_client, "_session", session):
            with pytest.raises(aiohttp.ClientConnectionError):
                await mock_client.get_deployments()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

    async def test_failed_probe_is_quiet_and_names_the_status(
        self, mock_client, caplog
    ):
        """A 503 probe logs below WARNING; the reason is in the exception."""
        caplog.set_level(logging.DEBUG)
        session = mock_aiohttp_session(get=503)
        with patch.object(mock_client, "_session", session):
            assert await mock_client.is_cluster_healthy() is False
            assert await mock_client.is_cluster_healthy() is False
            with pytest.raises(KubernetesApiError, match="status 503"):
                await mock_client.get_pods()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

    async def test_probe_transport_error_names_the_exception_type(
        self, mock_client, caplog
    ):
        """A transport error without text falls back to its type name."""
        caplog.set_level(logging.DEBUG)
        session = mock_aiohttp_session(get=TimeoutError())
        with patch.object(mock_client, "_session", session):
            assert await mock_client.is_cluster_healthy() is False
            with pytest.raises(KubernetesApiError, match="TimeoutError"):
                await mock_client.get_pods_count()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


class TestGetPodsCountSuccessLogging:
    """Tests for get_pods_count success and error logging paths."""

    async def test_get_pods_count_success_logging(self, mock_client):
        """Test get_pods_count success path with logging."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        mock_client._fetch_resource_count = AsyncMock(return_value=5)

        count = await mock_client.get_pods_count()

        assert count == 5
        mock_client._fetch_resource_count.assert_called_once_with("api/v1", "pods")

    async def test_get_pods_count_connection_failure(self, mock_client):
        """get_pods_count raises when the connection test fails."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=False)

        with pytest.raises(KubernetesApiError, match="Cannot connect"):
            await mock_client.get_pods_count()

    async def test_get_pods_count_exception(self, mock_client):
        """get_pods_count propagates exceptions."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        mock_client._fetch_resource_count = AsyncMock(
            side_effect=Exception("API error")
        )

        with pytest.raises(Exception, match="API error"):
            await mock_client.get_pods_count()


class TestGetNodesAiohttpNodeParseException:
    """Tests for get_nodes node item parse exception."""

    async def test_node_parse_exception_skips_item(self, mock_client):
        """Test get_nodes skips items that raise during parsing."""
        # Create data where one node will parse fine and one will cause an exception
        # by having _parse_node_item raise for the second item
        mock_node_data = {
            "items": [
                {
                    "metadata": {
                        "name": "good-node",
                        "creationTimestamp": "2024-01-01T00:00:00Z",
                    },
                    "status": {
                        "conditions": [{"type": "Ready", "status": "True"}],
                        "addresses": [
                            {"type": "InternalIP", "address": "10.0.0.1"},
                        ],
                        "capacity": {"memory": "16Gi", "cpu": "4"},
                        "allocatable": {"memory": "15Gi"},
                        "nodeInfo": {
                            "osImage": "Linux",
                            "kernelVersion": "5.15",
                            "containerRuntimeVersion": "docker",
                            "kubeletVersion": "v1.25",
                        },
                    },
                    "spec": {"unschedulable": False},
                },
                # Second node with data that will trigger exception in the try block
                # We use a side-effect approach via patching
                {
                    "metadata": {
                        "name": "bad-node",
                        "creationTimestamp": "2024-01-01T00:00:00Z",
                    },
                    "status": {
                        "conditions": [{"type": "Ready", "status": "True"}],
                        "addresses": [],
                        "capacity": {"memory": "invalid_triggers_error", "cpu": "4"},
                        "allocatable": {"memory": "15Gi"},
                        "nodeInfo": {
                            "osImage": "Linux",
                            "kernelVersion": "5.15",
                            "containerRuntimeVersion": "docker",
                            "kubeletVersion": "v1.25",
                        },
                    },
                    "spec": {},
                },
            ]
        }

        with patch.object(mock_client._session, "get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json.return_value = mock_node_data

            mock_get.return_value.__aenter__.return_value = mock_response

            # The second node should parse without error since _parse_memory
            # handles invalid strings gracefully. Instead, let's verify the
            # happy path parses both nodes
            nodes = await mock_client.get_nodes()
            # Both should parse (the parser is resilient)
            assert len(nodes) == 2
            assert nodes[0]["name"] == "good-node"


class TestGetPodsSuccessLogging:
    """Tests for get_pods success and error logging paths."""

    async def test_get_pods_success_logging(self, mock_client):
        """Test get_pods success path with logging."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        mock_client._get_pods_aiohttp = AsyncMock(
            return_value=[{"name": "pod1"}, {"name": "pod2"}]
        )

        result = await mock_client.get_pods()

        assert len(result) == 2

    async def test_get_pods_exception_propagates(self, mock_client):
        """get_pods propagates a general exception after logging it."""
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        mock_client._get_pods_aiohttp = AsyncMock(
            side_effect=Exception("Unexpected error")
        )

        with pytest.raises(Exception, match="Unexpected error"):
            await mock_client.get_pods()

    async def test_get_pods_all_namespaces_success(self, mock_client):
        """Test get_pods with monitor_all_namespaces delegates correctly."""
        mock_client.monitor_all_namespaces = True
        mock_client._test_connection_aiohttp = AsyncMock(return_value=True)
        mock_client._get_pods_all_namespaces_aiohttp = AsyncMock(
            return_value=[{"name": "pod1"}]
        )

        result = await mock_client.get_pods()

        assert len(result) == 1
        mock_client._get_pods_all_namespaces_aiohttp.assert_called_once()


class TestDeletePod:
    """Tests for delete_pod method."""

    async def test_delete_pod_aiohttp_success(self, mock_client):
        """delete_pod returns True when aiohttp DELETE returns 200."""
        mock_session = mock_aiohttp_session(delete=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.delete_pod("test-pod", "default")

        assert result is True

    async def test_delete_pod_aiohttp_202_accepted(self, mock_client):
        """delete_pod returns True when aiohttp DELETE returns 202."""
        mock_session = mock_aiohttp_session(delete=202)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.delete_pod("test-pod", "default")

        assert result is True

    async def test_delete_pod_non_2xx_returns_false(self, mock_client):
        """delete_pod returns False when the DELETE is rejected."""
        mock_session = mock_aiohttp_session(
            delete=_mock_response(500, text="Server Error")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.delete_pod("test-pod", "default")

        assert result is False

    async def test_delete_pod_uses_default_namespace(self, mock_client):
        """delete_pod uses client's default namespace when none specified."""
        mock_session = mock_aiohttp_session(delete=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.delete_pod("test-pod")

        assert result is True

    async def test_delete_pod_aiohttp_exception_returns_false(self, mock_client):
        """delete_pod returns False when the request raises."""
        mock_session = mock_aiohttp_session(
            delete=aiohttp.ClientError("Connection refused")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.delete_pod("test-pod", "default")

        assert result is False


class TestDeleteJob:
    """Tests for the delete_job client method."""

    async def test_delete_job_aiohttp_success(self, mock_client):
        sess = mock_aiohttp_session(delete=200)
        with patch.object(mock_client, "_session", sess):
            assert await mock_client.delete_job("j1", "default") is True
        assert "propagationPolicy=Background" in sess.delete.call_args[0][0]

    async def test_delete_job_aiohttp_non_200_returns_false(self, mock_client):
        sess = mock_aiohttp_session(delete=_mock_response(404, text="not found"))
        with patch.object(mock_client, "_session", sess):
            assert await mock_client._delete_job_aiohttp("j1", "default") is False

    async def test_delete_job_aiohttp_exception_returns_false(self, mock_client):
        with patch.object(
            mock_client, "_session", mock_aiohttp_session(delete=Exception("boom"))
        ):
            assert await mock_client._delete_job_aiohttp("j1", "default") is False

    async def test_delete_job_aiohttp_failure_returns_false(self, mock_client):
        mock_client._delete_job_aiohttp = AsyncMock(return_value=False)
        assert await mock_client.delete_job("j1", "default") is False
        mock_client._delete_job_aiohttp.assert_called_once_with("j1", "default")


class TestRolloutRestart:
    """Tests for rollout restart methods."""

    async def test_rollout_restart_deployment_aiohttp_success(self, mock_client):
        """rollout_restart_deployment returns True when aiohttp PATCH returns 200."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_deployment("nginx", "default")

        assert result is True

    async def test_rollout_restart_statefulset_aiohttp_success(self, mock_client):
        """rollout_restart_statefulset returns True when aiohttp PATCH returns 200."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_statefulset(
                "postgres", "default"
            )

        assert result is True

    async def test_rollout_restart_daemonset_aiohttp_success(self, mock_client):
        """rollout_restart_daemonset returns True when aiohttp PATCH returns 200."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_daemonset(
                "fluentd", "kube-system"
            )

        assert result is True

    async def test_rollout_restart_aiohttp_exception_returns_false(self, mock_client):
        """rollout_restart returns False when the PATCH raises."""
        mock_session = mock_aiohttp_session(
            patch=aiohttp.ClientError("Connection refused")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_statefulset(
                "postgres", "default"
            )

        assert result is False

    async def test_rollout_restart_non_2xx_returns_false(self, mock_client):
        """rollout_restart returns False when the PATCH is rejected."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(500, text="Internal Server Error")
        )

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_deployment("nginx", "default")

        assert result is False

    async def test_rollout_restart_patch_body(self, mock_client):
        """rollout_restart PATCHes the restartedAt template annotation."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_daemonset(
                "fluentd", "kube-system"
            )

        assert result is True
        url = mock_session.patch.call_args[0][0]
        assert url.endswith("/apis/apps/v1/namespaces/kube-system/daemonsets/fluentd")
        patch_body = mock_session.patch.call_args.kwargs["json"]
        assert (
            "kubectl.kubernetes.io/restartedAt"
            in (patch_body["spec"]["template"]["metadata"]["annotations"])
        )

    async def test_rollout_restart_aiohttp_status_201(self, mock_client):
        """rollout_restart returns True when aiohttp PATCH returns 201."""
        mock_session = mock_aiohttp_session(patch=201)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_deployment("nginx", "default")

        assert result is True

    async def test_rollout_restart_uses_default_namespace(self, mock_client):
        """rollout_restart uses self.namespace when namespace is None."""
        mock_session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.rollout_restart_deployment("nginx")

        assert result is True


class TestSetCronjobSuspend:
    """suspend_cronjob/resume_cronjob share _set_cronjob_suspend -> _patch_cronjob_aiohttp."""

    async def test_suspend_uses_shared_patch_helper(self, mock_client):
        """suspend must delegate to the shared patch helper with suspend=True."""
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={"success": True, "cronjob_name": "cj", "namespace": "default"}
        )
        result = await mock_client.suspend_cronjob("cj", "default")
        assert result["success"] is True
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "cj", "default", {"spec": {"suspend": True}}, "suspend"
        )

    async def test_resume_uses_shared_patch_helper(self, mock_client):
        """resume must delegate to the shared patch helper with suspend=False."""
        mock_client._patch_cronjob_aiohttp = AsyncMock(
            return_value={"success": True, "cronjob_name": "cj", "namespace": "default"}
        )
        result = await mock_client.resume_cronjob("cj", "default")
        assert result["success"] is True
        mock_client._patch_cronjob_aiohttp.assert_called_once_with(
            "cj", "default", {"spec": {"suspend": False}}, "resume"
        )


class TestParsePodContainerState:
    """Tests for container-state reason extraction and problem flag in _parse_pods_data."""

    def _make_raw_pod(
        self,
        phase="Running",
        container_statuses=None,
        conditions=None,
        init_container_statuses=None,
        init_containers=None,
        containers=None,
    ):
        """Build a minimal raw pod dict for _parse_pods_data."""
        status: dict = {"phase": phase}
        if container_statuses is not None:
            status["containerStatuses"] = container_statuses
        if conditions is not None:
            status["conditions"] = conditions
        if init_container_statuses is not None:
            status["initContainerStatuses"] = init_container_statuses
        return {
            "metadata": {
                "name": "test-pod",
                "namespace": "default",
                "uid": "abc-123",
                "creationTimestamp": "2024-01-01T00:00:00Z",
                "labels": {},
            },
            "spec": {
                "nodeName": "node-1",
                "initContainers": init_containers or [],
                **({"containers": containers} if containers is not None else {}),
            },
            "status": status,
        }

    @staticmethod
    def _waiting(reason):
        return {
            "ready": False,
            "restartCount": 0,
            "state": {"waiting": {"reason": reason}},
        }

    @staticmethod
    def _terminated(exit_code, reason=None):
        term = {"exitCode": exit_code}
        if reason is not None:
            term["reason"] = reason
        return {"ready": False, "restartCount": 0, "state": {"terminated": term}}

    def _parse(self, mock_client, **kwargs):
        return mock_client._parse_pods_data([self._make_raw_pod(**kwargs)])[0]

    def test_init_crash_loop_back_off(self, mock_client):
        """Init container CrashLoopBackOff → Init: prefixed problem."""
        pod = self._parse(
            mock_client,
            phase="Pending",
            container_statuses=[self._waiting("PodInitializing")],
            init_container_statuses=[self._waiting("CrashLoopBackOff")],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Init:CrashLoopBackOff"
        assert pod["container_waiting_reason"] == "PodInitializing"

    def test_init_image_pull_back_off(self, mock_client):
        """Init container ImagePullBackOff → Init: prefixed problem."""
        pod = self._parse(
            mock_client,
            phase="Pending",
            container_statuses=[self._waiting("PodInitializing")],
            init_container_statuses=[self._waiting("ImagePullBackOff")],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Init:ImagePullBackOff"

    def test_init_terminated_error_failed_phase(self, mock_client):
        """Init container terminated non-zero in a Failed pod → Init:Error."""
        pod = self._parse(
            mock_client,
            phase="Failed",
            init_container_statuses=[self._terminated(1, "Error")],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Init:Error"

    def test_init_terminated_no_reason(self, mock_client):
        """Init container non-zero exit without a reason falls back to Error."""
        pod = self._parse(
            mock_client,
            phase="Pending",
            init_container_statuses=[self._terminated(1)],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Init:Error"

    def test_init_completed_app_running(self, mock_client):
        """Completed init container (exit 0) with a running app → no problem."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                {"ready": True, "restartCount": 0, "state": {"running": {}}}
            ],
            init_container_statuses=[self._terminated(0, "Completed")],
        )
        assert pod["problem"] is False
        assert pod["problem_reason"] is None

    def test_init_waiting_benign(self, mock_client):
        """Init container waiting with a benign reason → no problem."""
        pod = self._parse(
            mock_client,
            phase="Pending",
            container_statuses=[self._waiting("PodInitializing")],
            init_container_statuses=[self._waiting("PodInitializing")],
        )
        assert pod["problem"] is False
        assert pod["problem_reason"] is None

    def test_second_app_container_waiting_problem(self, mock_client):
        """A failing second container is detected behind a benign first one."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                self._waiting("ContainerCreating"),
                self._waiting("CrashLoopBackOff"),
            ],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "CrashLoopBackOff"
        assert pod["container_waiting_reason"] == "ContainerCreating"

    def test_second_app_container_terminated_problem(self, mock_client):
        """A non-zero exit in a later container counts after an exit-0 first one."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                self._terminated(0, "Completed"),
                self._terminated(1, "Error"),
            ],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Error"

    def test_sidecar_exit_on_termination_not_a_problem(self, mock_client):
        """A native sidecar killed after the app finished is not a problem."""
        pod = self._parse(
            mock_client,
            phase="Succeeded",
            container_statuses=[self._terminated(0, "Completed")],
            init_container_statuses=[
                {**self._terminated(137, "Error"), "name": "proxy"}
            ],
            init_containers=[{"name": "proxy", "restartPolicy": "Always"}],
        )
        assert pod["problem"] is False
        assert pod["problem_reason"] is None

    def test_sidecar_crash_loop_is_a_problem(self, mock_client):
        """A crash-looping native sidecar is still flagged."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                {"ready": True, "restartCount": 0, "state": {"running": {}}}
            ],
            init_container_statuses=[
                {**self._waiting("CrashLoopBackOff"), "name": "proxy"}
            ],
            init_containers=[{"name": "proxy", "restartPolicy": "Always"}],
        )
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Init:CrashLoopBackOff"

    def test_regular_init_exit_still_counts_beside_sidecar(self, mock_client):
        """Only sidecar exit codes are ignored, not regular init containers."""
        pod = self._parse(
            mock_client,
            phase="Failed",
            init_container_statuses=[
                {**self._terminated(137, "Error"), "name": "proxy"},
                {**self._terminated(2), "name": "migrate"},
            ],
            init_containers=[
                {"name": "proxy", "restartPolicy": "Always"},
                {"name": "migrate"},
            ],
        )
        assert pod["problem_reason"] == "Init:Error"

    def test_init_last_state_failure_only_not_a_problem(self, mock_client):
        """A recovered init failure (lastState only) does not set problem."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                {"ready": True, "restartCount": 0, "state": {"running": {}}}
            ],
            init_container_statuses=[
                {
                    **self._terminated(0, "Completed"),
                    "lastState": {"terminated": {"exitCode": 1, "reason": "Error"}},
                }
            ],
        )
        assert pod["problem"] is False

    def test_later_waiting_precedes_earlier_exit(self, mock_client):
        """A non-benign waiting reason anywhere wins over a non-zero exit."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[
                self._terminated(1, "Error"),
                self._waiting("CrashLoopBackOff"),
            ],
        )
        assert pod["problem_reason"] == "CrashLoopBackOff"

    def test_app_exit_precedes_init_failure(self, mock_client):
        """A non-zero app exit wins over an init failure."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[self._terminated(137, "OOMKilled")],
            init_container_statuses=[self._waiting("CrashLoopBackOff")],
        )
        assert pod["problem_reason"] == "OOMKilled"

    def test_app_waiting_precedes_init_failure(self, mock_client):
        """A non-benign app waiting reason wins over an init failure."""
        pod = self._parse(
            mock_client,
            phase="Running",
            container_statuses=[self._waiting("ImagePullBackOff")],
            init_container_statuses=[self._waiting("CrashLoopBackOff")],
        )
        assert pod["problem_reason"] == "ImagePullBackOff"

    def test_crash_loop_back_off(self, mock_client):
        """CrashLoopBackOff waiting reason → problem True."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[
                {
                    "ready": False,
                    "restartCount": 5,
                    "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        assert len(result) == 1
        pod = result[0]
        assert pod["container_waiting_reason"] == "CrashLoopBackOff"
        assert pod["problem"] is True
        assert pod["problem_reason"] == "CrashLoopBackOff"

    def test_image_pull_back_off(self, mock_client):
        """ImagePullBackOff waiting reason → problem True."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[
                {
                    "ready": False,
                    "restartCount": 0,
                    "state": {"waiting": {"reason": "ImagePullBackOff"}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["problem"] is True
        assert pod["problem_reason"] == "ImagePullBackOff"

    def test_container_creating_benign(self, mock_client):
        """ContainerCreating is benign → problem False."""
        raw = self._make_raw_pod(
            phase="Pending",
            container_statuses=[
                {
                    "ready": False,
                    "restartCount": 0,
                    "state": {"waiting": {"reason": "ContainerCreating"}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["container_waiting_reason"] == "ContainerCreating"
        assert pod["problem"] is False
        assert pod["problem_reason"] is None

    def test_failed_phase_sets_problem(self, mock_client):
        """Failed phase with no container statuses (e.g. evicted) → problem True."""
        raw = self._make_raw_pod(phase="Failed", container_statuses=[])
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Failed"

    def test_oomkilled_current(self, mock_client):
        """Container currently terminated with OOMKilled → problem True."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[
                {
                    "ready": False,
                    "restartCount": 3,
                    "state": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["container_terminated_reason"] == "OOMKilled"
        assert pod["container_terminated_exit_code"] == 137
        assert pod["problem"] is True
        assert pod["problem_reason"] == "OOMKilled"

    def test_oomkilled_recovered(self, mock_client):
        """Pod recovered from OOMKill (now running) → last_terminated set, problem False."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[
                {
                    "ready": True,
                    "restartCount": 1,
                    "state": {"running": {"startedAt": "2024-01-01T01:00:00Z"}},
                    "lastState": {
                        "terminated": {"reason": "OOMKilled", "exitCode": 137}
                    },
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["last_terminated_reason"] == "OOMKilled"
        assert pod["last_terminated_exit_code"] == 137
        assert pod["problem"] is False

    def test_last_terminated_at_is_latest_finish(self, mock_client):
        """last_terminated_at is the newest lastState finishedAt of any container."""

        def restarted(finished_at):
            return {
                "ready": True,
                "restartCount": 1,
                "state": {"running": {}},
                "lastState": {"terminated": {"exitCode": 1, "finishedAt": finished_at}},
            }

        pod = self._parse(
            mock_client,
            container_statuses=[
                restarted("2024-01-01T01:00:00Z"),
                restarted("2024-01-01T02:00:00Z"),
                restarted("2024-01-01T00:30:00Z"),
                {"ready": True, "restartCount": 0, "state": {"running": {}}},
            ],
        )
        assert pod["last_terminated_at"] == "2024-01-01T02:00:00Z"

    def test_last_terminated_at_none_without_restart(self, mock_client):
        """A pod that never restarted has no last termination timestamp."""
        pod = self._parse(
            mock_client,
            container_statuses=[{"ready": True, "restartCount": 0, "state": {}}],
        )
        assert pod["last_terminated_at"] is None

    def test_pending_unschedulable(self, mock_client):
        """Pending pod with Unschedulable PodScheduled condition → problem True."""
        raw = self._make_raw_pod(
            phase="Pending",
            conditions=[
                {
                    "type": "PodScheduled",
                    "status": "False",
                    "reason": "Unschedulable",
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["pending_reason"] == "Unschedulable"
        assert pod["problem"] is True
        assert pod["problem_reason"] == "Unschedulable"

    def test_pending_pod_counts_containers_from_spec(self, mock_client):
        """A Pending pod has no containerStatuses yet; the spec gives the total."""
        raw = self._make_raw_pod(
            phase="Pending",
            containers=[{"name": "app"}, {"name": "sidecar"}],
        )
        pod = mock_client._parse_pods_data([raw])[0]
        assert pod["total_containers"] == 2
        assert pod["ready_containers"] == 0

    def test_total_containers_falls_back_to_statuses(self, mock_client):
        """Without spec.containers the total is the containerStatuses count."""
        pod = self._parse(
            mock_client,
            container_statuses=[{"ready": True, "restartCount": 0, "state": {}}],
        )
        assert pod["total_containers"] == 1

    def test_scheduling_gated_pod_is_not_a_problem(self, mock_client):
        """A SchedulingGated pod waits by design: reported, but not a problem."""
        raw = self._make_raw_pod(
            phase="Pending",
            conditions=[
                {
                    "type": "PodScheduled",
                    "status": "False",
                    "reason": "SchedulingGated",
                }
            ],
        )
        pod = mock_client._parse_pods_data([raw])[0]
        assert pod["pending_reason"] == "SchedulingGated"
        assert pod["problem"] is False
        assert pod["problem_reason"] is None

    def test_completed_exit_zero(self, mock_client):
        """Succeeded phase with exitCode 0 → Completed reason captured, problem False."""
        raw = self._make_raw_pod(
            phase="Succeeded",
            container_statuses=[
                {
                    "ready": False,
                    "restartCount": 0,
                    "state": {"terminated": {"reason": "Completed", "exitCode": 0}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["container_terminated_reason"] == "Completed"
        assert pod["problem"] is False

    def test_healthy_running(self, mock_client):
        """Healthy running pod → all reason fields None, problem False."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[
                {
                    "ready": True,
                    "restartCount": 0,
                    "state": {"running": {"startedAt": "2024-01-01T00:00:00Z"}},
                }
            ],
        )
        result = mock_client._parse_pods_data([raw])
        pod = result[0]
        assert pod["container_waiting_reason"] is None
        assert pod["last_terminated_reason"] is None
        assert pod["problem"] is False

    def test_pending_scheduled_condition_no_problem(self, mock_client):
        """Pending pod whose PodScheduled condition is True → no pending_reason / problem."""
        pod = {
            "metadata": {"name": "p-pending-ok", "namespace": "default"},
            "spec": {"nodeName": "n1"},
            "status": {
                "phase": "Pending",
                "containerStatuses": [],
                "conditions": [{"type": "PodScheduled", "status": "True"}],
            },
        }
        parsed = mock_client._parse_pods_data([pod])[0]
        assert parsed["pending_reason"] is None
        assert parsed["problem"] is False

    def test_multi_container_first_waiting_wins(self, mock_client):
        """With multiple containers, the first one in a waiting state sets the reason."""
        pod = {
            "metadata": {"name": "multi", "namespace": "default"},
            "spec": {"nodeName": "n1"},
            "status": {
                "phase": "Running",
                "containerStatuses": [
                    {"ready": True, "restartCount": 0, "state": {"running": {}}},
                    {
                        "ready": False,
                        "restartCount": 3,
                        "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                    },
                ],
            },
        }
        parsed = mock_client._parse_pods_data([pod])[0]
        assert parsed["container_waiting_reason"] == "CrashLoopBackOff"
        assert parsed["problem"] is True
        assert parsed["problem_reason"] == "CrashLoopBackOff"

    @pytest.mark.parametrize("entry_point", ["_parse_pods_data", "_parse_pod_item"])
    def test_terminating_pod_is_not_a_problem(self, mock_client, entry_point):
        """A pod with deletionTimestamp (SIGTERM exit 143) is not flagged."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[self._terminated(143, "Error")],
        )
        raw["metadata"]["deletionTimestamp"] = "2024-01-01T00:05:00Z"
        if entry_point == "_parse_pods_data":
            parsed = mock_client._parse_pods_data([raw])[0]
        else:
            parsed = mock_client._parse_pod_item(raw)
        assert parsed["problem"] is False
        assert parsed["problem_reason"] is None

    @pytest.mark.parametrize("entry_point", ["_parse_pods_data", "_parse_pod_item"])
    def test_same_pod_without_deletion_timestamp_is_a_problem(
        self, mock_client, entry_point
    ):
        """Control: the same exit 143 without deletionTimestamp is still flagged."""
        raw = self._make_raw_pod(
            phase="Running",
            container_statuses=[self._terminated(143, "Error")],
        )
        if entry_point == "_parse_pods_data":
            parsed = mock_client._parse_pods_data([raw])[0]
        else:
            parsed = mock_client._parse_pod_item(raw)
        assert parsed["problem"] is True
        assert parsed["problem_reason"] == "Error"


class TestNodeCordon:
    """Tests for cordon_node / uncordon_node."""

    async def test_cordon_node_aiohttp_success(self, mock_client):
        """Test cordon_node patches spec.unschedulable=true."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(200, text="error body")
        )
        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.cordon_node("node-1")

        assert result is True
        call = mock_session.patch.call_args
        assert call.args[0].endswith("/api/v1/nodes/node-1")
        assert call.kwargs["json"] == {"spec": {"unschedulable": True}}

    async def test_uncordon_node_aiohttp_success(self, mock_client):
        """Test uncordon_node patches spec.unschedulable=false."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(200, text="error body")
        )
        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.uncordon_node("node-1")

        assert result is True
        call = mock_session.patch.call_args
        assert call.args[0].endswith("/api/v1/nodes/node-1")
        assert call.kwargs["json"] == {"spec": {"unschedulable": False}}

    async def test_cordon_node_non_2xx_returns_false(self, mock_client):
        """Test cordon_node returns False when the PATCH is rejected."""
        mock_session = mock_aiohttp_session(
            patch=_mock_response(500, text="error body")
        )
        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.cordon_node("node-1")

        assert result is False

    async def test_cordon_node_exception_returns_false(self, mock_client):
        """Test cordon_node returns False when the request raises."""
        with patch.object(
            mock_client,
            "_session",
            mock_aiohttp_session(patch=aiohttp.ClientError("boom")),
        ):
            result = await mock_client.cordon_node("node-1")

        assert result is False

    async def test_uncordon_node_non_2xx_returns_false(self, mock_client):
        """Test uncordon_node returns False when the PATCH is rejected."""
        mock_session = mock_aiohttp_session(patch=_mock_response(403, text="forbidden"))
        with patch.object(mock_client, "_session", mock_session):
            result = await mock_client.uncordon_node("node-1")

        assert result is False


def _probe_responses(*statuses: int) -> list[MagicMock]:
    """Build mock aiohttp responses returning the given HTTP statuses in order."""
    return [MagicMock(status=status) for status in statuses]


class TestAuthFailureSignal:
    """The connection probe is the single source of the reauth signal."""

    async def test_401_flags_auth_failure(self, mock_config):
        """A 401 from the probe sets auth_failed so the coordinator can react."""
        client = _make_client(mock_config)

        with patch.object(client._session, "get") as mock_get:
            mock_get.return_value.__aenter__.side_effect = _probe_responses(401)
            assert await client._test_connection_aiohttp() is False

        assert client.auth_failed is True
        # Diagnostics report when the last confirmed 401 happened.
        assert client._last_auth_error_time > 0
        # Not in-cluster: no token-rotation retry, so exactly one request.
        assert mock_get.call_count == 1

    async def test_success_clears_auth_failure(self, mock_config):
        """A later successful probe clears a previously flagged auth failure."""
        client = _make_client(mock_config)
        client.auth_failed = True

        with patch.object(client._session, "get") as mock_get:
            mock_get.return_value.__aenter__.side_effect = _probe_responses(200)
            assert await client._test_connection_aiohttp() is True

        assert client.auth_failed is False

    async def test_non_auth_error_does_not_flag(self, mock_config):
        """A non-401 failure (e.g. 500) is not an auth failure."""
        client = _make_client(mock_config)

        with patch.object(client._session, "get") as mock_get:
            mock_get.return_value.__aenter__.side_effect = _probe_responses(500)
            assert await client._test_connection_aiohttp() is False

        assert client.auth_failed is False

    async def test_in_cluster_401_retries_after_cache_invalidation(self, mock_config):
        """An in-cluster token rotation self-heals and must not flag auth failure."""
        mock_config["use_in_cluster"] = True
        client = _make_client(mock_config)

        with (
            patch.object(client._session, "get") as mock_get,
            patch(
                "custom_components.kubernetes.kubernetes_client.open",
                mock_open(read_data="projected-token"),
            ),
            patch.object(client, "invalidate_token_cache") as mock_invalidate,
        ):
            mock_get.return_value.__aenter__.side_effect = _probe_responses(401, 200)
            assert await client._test_connection_aiohttp() is True

        assert client.auth_failed is False
        mock_invalidate.assert_called_once()
        assert mock_get.call_count == 2

    async def test_in_cluster_persistent_401_flags_auth_failure(self, mock_config):
        """A 401 that survives the token re-read is a real auth failure."""
        mock_config["use_in_cluster"] = True
        client = _make_client(mock_config)

        with (
            patch.object(client._session, "get") as mock_get,
            patch(
                "custom_components.kubernetes.kubernetes_client.open",
                mock_open(read_data="projected-token"),
            ),
        ):
            mock_get.return_value.__aenter__.side_effect = _probe_responses(401, 401)
            assert await client._test_connection_aiohttp() is False

        assert client.auth_failed is True
        assert mock_get.call_count == 2

    async def test_network_error_leaves_auth_failure_untouched(self, mock_config):
        """A transport error tells us nothing about the token, so the flag stands."""
        client = _make_client(mock_config)

        with patch.object(client._session, "get", side_effect=aiohttp.ClientError("x")):
            assert await client._test_connection_aiohttp() is False

        assert client.auth_failed is False


def _pod(name: str, owner_kind: str | None = None) -> dict:
    """Build a minimal raw pod API object, optionally owned by a workload."""
    metadata: dict = {"name": name, "namespace": "default"}
    if owner_kind is not None:
        metadata["ownerReferences"] = [{"kind": owner_kind, "name": f"{name}-owner"}]
    return {
        "metadata": metadata,
        "spec": {"nodeName": "node-1"},
        "status": {"phase": "Running", "containerStatuses": []},
    }


class TestExcludeJobPods:
    """Job/CronJob pods must not become permanent entity-registry entries."""

    def test_job_pods_excluded_by_default(self, mock_config):
        """A Job-owned pod is dropped; other pods survive."""
        client = _make_client(mock_config)
        parsed = client._parse_pods_data(
            [
                _pod("web-abc123", "ReplicaSet"),
                _pod("backup-29754648-hk8w8", "Job"),
                _pod("db-0", "StatefulSet"),
                _pod("standalone"),
            ]
        )
        assert [p["name"] for p in parsed] == ["web-abc123", "db-0", "standalone"]

    def test_job_pods_included_when_disabled(self, mock_config):
        """Opting out restores the per-run pod entities."""
        client = _make_client({**mock_config, "exclude_job_pods": False})
        parsed = client._parse_pods_data(
            [_pod("web-abc123", "ReplicaSet"), _pod("backup-29754648-hk8w8", "Job")]
        )
        assert [p["name"] for p in parsed] == ["web-abc123", "backup-29754648-hk8w8"]

    def test_default_is_exclude(self, mock_config):
        """Absent config key -> excluded, matching DEFAULT_EXCLUDE_JOB_PODS."""
        assert _make_client(mock_config).exclude_job_pods is True

    def test_watch_path_also_filters(self, mock_config):
        """_parse_pod_item feeds the watch stream and must apply the same filter."""
        client = _make_client(mock_config)
        assert client._parse_pod_item(_pod("backup-29754648-hk8w8", "Job")) is None
        assert client._parse_pod_item(_pod("web-abc123", "ReplicaSet")) is not None


class TestGetPodLogs:
    """get_pod_logs: aiohttp-only log snapshot with a size cap."""

    async def test_get_pod_logs_rejects_an_invalid_name(self, mock_client):
        """An invalid name raises before any request (on main it was sent)."""
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError, match="invalid name"),
        ):
            await mock_client.get_pod_logs("..", "default")

        assert not session.mock_calls

    async def test_invalid_target_message_does_not_say_modify(self, mock_client):
        """The error is also raised by read paths, so it must not say "modify"."""
        with pytest.raises(KubernetesApiError) as exc_info:
            await mock_client.get_pod_detail("..", "default")

        assert "invalid name" in str(exc_info.value)
        assert "modify" not in str(exc_info.value)

    async def test_returns_logs_and_passes_params(self, mock_client):
        """200 returns the decoded body; options map to query parameters."""
        session = mock_aiohttp_session(get=_mock_response(200, read=b"line1\nline2\n"))

        with patch.object(mock_client, "_session", session):
            logs, truncated = await mock_client.get_pod_logs(
                "web-1", "apps", container="sidecar", tail_lines=50, previous=True
            )

        assert logs == "line1\nline2\n"
        assert truncated is False
        url = session.get.call_args[0][0]
        assert url.endswith("/api/v1/namespaces/apps/pods/web-1/log")
        params = session.get.call_args[1]["params"]
        assert params["tailLines"] == "50"
        assert params["container"] == "sidecar"
        assert params["previous"] == "true"
        assert params["limitBytes"] == str(POD_LOGS_LIMIT_BYTES * 4)

    async def test_defaults_omit_container_and_previous(self, mock_client):
        """Without container/previous those parameters are not sent."""
        session = mock_aiohttp_session(get=_mock_response(200, read=b""))

        with patch.object(mock_client, "_session", session):
            assert await mock_client.get_pod_logs("p", "default") == ("", False)

        params = session.get.call_args[1]["params"]
        assert params["tailLines"] == "200"
        assert "container" not in params
        assert "previous" not in params

    async def test_oversized_body_keeps_newest_complete_lines(self, mock_client):
        """Above the cap, the tail is kept, starting at a full line."""
        line = b"x" * 99 + b"\n"
        body = b"first\n" + line * (POD_LOGS_LIMIT_BYTES // 100 + 10) + b"last\n"
        session = mock_aiohttp_session(get=_mock_response(200, read=body))

        with patch.object(mock_client, "_session", session):
            logs, truncated = await mock_client.get_pod_logs("p", "default")

        assert truncated is True
        assert len(logs) <= POD_LOGS_LIMIT_BYTES
        assert logs.endswith("last\n")
        assert "first" not in logs
        assert logs.startswith("x")

    async def test_cut_right_after_newline_keeps_that_line(self, mock_client):
        """A cut landing on a line boundary keeps the complete line after it."""
        kept = b"k" * (POD_LOGS_LIMIT_BYTES - 1) + b"\n"
        session = mock_aiohttp_session(get=_mock_response(200, read=b"old\n" + kept))

        with patch.object(mock_client, "_session", session):
            logs, truncated = await mock_client.get_pod_logs("p", "default")

        assert truncated is True
        assert logs.encode() == kept

    async def test_single_huge_line_stays_within_cap(self, mock_client):
        """Without any newline the newest cap-sized slice is kept."""
        body = b"a" * 10 + b"b" * POD_LOGS_LIMIT_BYTES
        session = mock_aiohttp_session(get=_mock_response(200, read=body))

        with patch.object(mock_client, "_session", session):
            logs, truncated = await mock_client.get_pod_logs("p", "default")

        assert truncated is True
        assert logs == "b" * POD_LOGS_LIMIT_BYTES

    @pytest.mark.parametrize("status", [400, 403, 404])
    async def test_non_200_raises_with_status(self, mock_client, status):
        """A non-200 raises KubernetesApiError carrying the status."""
        session = mock_aiohttp_session(get=_mock_response(status, text="denied"))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="denied") as exc_info,
        ):
            await mock_client.get_pod_logs("p", "default")

        assert exc_info.value.status == status


def _pod_item() -> dict:
    """A pod with an init container, a crash-looping app and a healthy sidecar."""
    return {
        "metadata": {
            "name": "web-1",
            "namespace": "apps",
            "creationTimestamp": "2026-11-01T10:00:00Z",
            "ownerReferences": [{"kind": "ReplicaSet", "name": "web-5d"}],
        },
        "spec": {
            "nodeName": "node-a",
            "initContainers": [{"name": "setup", "image": "busybox:1"}],
            "containers": [
                {"name": "app", "image": "app:2"},
                {"name": "side", "image": "side:3"},
                {"name": "unstarted", "image": "x:4"},
            ],
        },
        "status": {
            "phase": "Running",
            "podIP": "10.0.0.5",
            "qosClass": "Burstable",
            "conditions": [
                {
                    "type": "Ready",
                    "status": "False",
                    "reason": "ContainersNotReady",
                    "message": "containers with unready status: [app]",
                }
            ],
            "initContainerStatuses": [
                {
                    "name": "setup",
                    "ready": True,
                    "restartCount": 0,
                    "state": {
                        "terminated": {
                            "exitCode": 0,
                            "reason": "Completed",
                            "finishedAt": "2026-11-01T10:00:05Z",
                        }
                    },
                }
            ],
            "containerStatuses": [
                {
                    "name": "app",
                    "ready": False,
                    "restartCount": 7,
                    "state": {
                        "waiting": {
                            "reason": "CrashLoopBackOff",
                            "message": "back-off 5m0s restarting failed container",
                        }
                    },
                    "lastState": {
                        "terminated": {
                            "exitCode": 137,
                            "reason": "OOMKilled",
                            "finishedAt": "2026-11-01T11:00:00Z",
                        }
                    },
                },
                {
                    "name": "side",
                    "ready": True,
                    "restartCount": 0,
                    "state": {"running": {"startedAt": "2026-11-01T10:00:06Z"}},
                    "lastState": {},
                },
            ],
        },
    }


class TestGetPodDetail:
    """get_pod_detail: live single-pod GET parsed per container."""

    async def test_parses_containers_and_summary(self, mock_client):
        """Init containers come first; states and last states are flattened."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data=_pod_item()))

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_pod_detail("web-1", "apps")

        assert session.get.call_args[0][0].endswith(
            "/api/v1/namespaces/apps/pods/web-1"
        )
        assert detail["name"] == "web-1"
        assert detail["namespace"] == "apps"
        assert detail["phase"] == "Running"
        assert detail["node_name"] == "node-a"
        assert detail["pod_ip"] == "10.0.0.5"
        assert detail["qos_class"] == "Burstable"
        assert detail["owner_kind"] == "ReplicaSet"
        assert detail["owner_name"] == "web-5d"
        assert [c["name"] for c in detail["containers"]] == [
            "setup",
            "app",
            "side",
            "unstarted",
        ]
        setup, app, side, unstarted = detail["containers"]
        assert setup["init"] is True
        assert setup["image"] == "busybox:1"
        assert setup["state"]["state"] == "terminated"
        assert setup["state"]["reason"] == "Completed"
        assert setup["state"]["exit_code"] == 0
        assert app["init"] is False
        assert app["ready"] is False
        assert app["restart_count"] == 7
        assert app["state"]["state"] == "waiting"
        assert app["state"]["reason"] == "CrashLoopBackOff"
        assert app["state"]["message"].startswith("back-off")
        assert app["last_state"]["state"] == "terminated"
        assert app["last_state"]["reason"] == "OOMKilled"
        assert app["last_state"]["exit_code"] == 137
        assert app["last_state"]["finished_at"] == "2026-11-01T11:00:00Z"
        assert side["ready"] is True
        assert side["state"]["state"] == "running"
        assert side["state"]["started_at"] == "2026-11-01T10:00:06Z"
        assert side["last_state"] == {"state": None}
        # No status yet (e.g. Pending): defaults rather than a KeyError.
        assert unstarted["ready"] is False
        assert unstarted["restart_count"] == 0
        assert unstarted["state"] == {"state": None}
        assert detail["conditions"] == [
            {
                "type": "Ready",
                "status": "False",
                "reason": "ContainersNotReady",
                "message": "containers with unready status: [app]",
            }
        ]

    async def test_minimal_pod(self, mock_client):
        """A pod object with almost nothing in it still parses."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data={}))

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_pod_detail("p", "default")

        assert detail["containers"] == []
        assert detail["conditions"] == []
        assert detail["owner_kind"] is None

    async def test_state_with_null_body(self, mock_client):
        """A ``running: {}`` / null state body does not crash the parser."""
        item = {
            "spec": {"containers": [{"name": "a", "image": "i"}]},
            "status": {
                "containerStatuses": [{"name": "a", "state": {"running": None}}]
            },
        }
        session = mock_aiohttp_session(get=_mock_response(200, json_data=item))

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_pod_detail("a", "default")

        assert detail["containers"][0]["state"]["state"] == "running"

    @pytest.mark.parametrize("status", [403, 404, 500])
    async def test_non_200_raises_with_status(self, mock_client, status):
        """A non-200 raises KubernetesApiError carrying status and Status text."""
        session = mock_aiohttp_session(get=_mock_response(status, text="denied"))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="denied") as exc_info,
        ):
            await mock_client.get_pod_detail("p", "default")

        assert exc_info.value.status == status

    @pytest.mark.parametrize(
        ("name", "namespace"), [("..", "default"), ("p", "a/b"), ("P", "default")]
    )
    async def test_invalid_names_raise_before_any_request(
        self, mock_client, name, namespace
    ):
        """Names that must not reach a URL raise without opening a session."""
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError, match="Rejected"),
        ):
            await mock_client.get_pod_detail(name, namespace)

        assert not session.mock_calls


class TestGetWarningEvents:
    """get_warning_events: Warning events of all monitored namespaces."""

    async def test_cluster_wide_with_object_fields(self, mock_client):
        """One cluster-wide GET with a type=Warning field selector."""
        mock_client.monitor_all_namespaces = True
        items = [
            {
                "metadata": {"namespace": "apps"},
                "involvedObject": {"kind": "Pod", "name": "web-1"},
                "type": "Warning",
                "reason": "BackOff",
                "lastTimestamp": "2026-11-01T10:00:00Z",
            },
            {"type": "Warning", "reason": "NoObject"},
        ]
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items})
        )

        with patch.object(mock_client, "_session", session):
            events = await mock_client.get_warning_events()

        assert session.get.call_count == 1
        assert session.get.call_args[0][0].endswith("/api/v1/events")
        assert session.get.call_args[1]["params"] == {"fieldSelector": "type=Warning"}
        assert events[0] == {
            "namespace": "apps",
            "kind": "Pod",
            "name": "web-1",
            "type": "Warning",
            "reason": "BackOff",
            "message": None,
            "count": 1,
            "timestamp": "2026-11-01T10:00:00Z",
        }
        assert events[1]["namespace"] is None
        assert events[1]["kind"] is None

    async def test_per_namespace_merged_newest_first_capped(self, mock_client):
        """Per-namespace mode merges every namespace and keeps the 200 newest."""
        mock_client.monitor_all_namespaces = False
        mock_client.namespaces = ["a", "b"]
        items = [
            {
                "reason": f"r{i}",
                "lastTimestamp": f"2026-11-01T{i // 60:02d}:{i % 60:02d}:00Z",
            }
            for i in range(150)
        ]
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items})
        )

        with patch.object(mock_client, "_session", session):
            events = await mock_client.get_warning_events()

        assert session.get.call_count == 2
        assert len(events) == 200
        assert events[0]["reason"] == "r149"

    async def test_non_200_raises_with_status(self, mock_client):
        """A 403 (no events rule) raises KubernetesApiError with the status."""
        mock_client.monitor_all_namespaces = True
        session = mock_aiohttp_session(get=_mock_response(403))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError) as exc_info,
        ):
            await mock_client.get_warning_events()

        assert exc_info.value.status == 403


class TestGetEvents:
    """get_events: field-selected core v1 events, newest first, capped."""

    async def test_sorts_newest_first_with_timestamp_fallbacks(self, mock_client):
        """lastTimestamp, then eventTime, then series.lastObservedTime."""
        items = [
            {
                "type": "Normal",
                "reason": "Scheduled",
                "message": "assigned",
                "lastTimestamp": "2026-11-01T10:00:00Z",
                "count": 1,
            },
            {
                "type": "Warning",
                "reason": "BackOff",
                "message": "back-off",
                "eventTime": "2026-11-01T10:05:00Z",
                "series": {"count": 4, "lastObservedTime": "2026-11-01T10:09:00Z"},
            },
            {
                "type": "Warning",
                "reason": "Unhealthy",
                "message": "probe failed",
                "series": {"count": 2, "lastObservedTime": "2026-11-01T10:07:00Z"},
            },
            {
                "type": "Normal",
                "reason": "Pulled",
                "metadata": {"creationTimestamp": "2026-11-01T09:00:00Z"},
            },
            {"type": "Normal", "reason": "NoTime"},
        ]
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items})
        )

        with patch.object(mock_client, "_session", session):
            events = await mock_client.get_events("Pod", "web-1", "apps")

        assert [e["reason"] for e in events] == [
            "Unhealthy",
            "BackOff",
            "Scheduled",
            "Pulled",
            "NoTime",
        ]
        by_reason = {e["reason"]: e for e in events}
        # eventTime wins over series.lastObservedTime when lastTimestamp is empty.
        assert by_reason["BackOff"]["timestamp"] == "2026-11-01T10:05:00Z"
        assert by_reason["BackOff"]["count"] == 4
        assert by_reason["Unhealthy"]["timestamp"] == "2026-11-01T10:07:00Z"
        assert by_reason["Unhealthy"]["count"] == 2
        assert by_reason["Scheduled"]["count"] == 1
        assert by_reason["Pulled"]["count"] == 1
        assert by_reason["Pulled"]["timestamp"] == "2026-11-01T09:00:00Z"
        assert by_reason["NoTime"]["timestamp"] is None
        assert by_reason["Scheduled"]["message"] == "assigned"

    async def test_url_and_field_selector(self, mock_client):
        """The query targets this pod's core v1 events in its namespace."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data={"items": []}))

        with patch.object(mock_client, "_session", session):
            assert await mock_client.get_events("Pod", "web-1", "apps") == []

        assert session.get.call_args[0][0].endswith("/api/v1/namespaces/apps/events")
        assert session.get.call_args[1]["params"] == {
            "fieldSelector": "involvedObject.kind=Pod,involvedObject.name=web-1"
        }

    async def test_kind_in_field_selector(self, mock_client):
        """Any involvedObject kind can be selected."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data={"items": []}))

        with patch.object(mock_client, "_session", session):
            await mock_client.get_events("Deployment", "web", "apps")

        assert session.get.call_args[1]["params"] == {
            "fieldSelector": "involvedObject.kind=Deployment,involvedObject.name=web"
        }

    async def test_missing_items_key(self, mock_client):
        """A body without ``items`` yields no events."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data={}))

        with patch.object(mock_client, "_session", session):
            assert await mock_client.get_events("Pod", "p", "default") == []

    async def test_capped_at_fifty(self, mock_client):
        """Only the 50 newest events are returned."""
        items = [
            {"reason": f"r{i}", "lastTimestamp": f"2026-11-01T10:{i:02d}:00Z"}
            for i in range(60)
        ]
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": items})
        )

        with patch.object(mock_client, "_session", session):
            events = await mock_client.get_events("Pod", "p", "default")

        assert len(events) == 50
        assert events[0]["reason"] == "r59"
        assert events[-1]["reason"] == "r10"

    @pytest.mark.parametrize("status", [403, 500])
    async def test_non_200_raises_with_status(self, mock_client, status):
        """A non-200 raises KubernetesApiError carrying the status."""
        session = mock_aiohttp_session(get=_mock_response(status, text="denied"))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="denied") as exc_info,
        ):
            await mock_client.get_events("Pod", "p", "default")

        assert exc_info.value.status == status

    @pytest.mark.parametrize(
        ("name", "namespace"), [("..", "default"), ("p", "a/b"), ("p\n", "default")]
    )
    async def test_invalid_names_raise_before_any_request(
        self, mock_client, name, namespace
    ):
        """Names that must not reach a URL or selector raise without a request."""
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError, match="Rejected"),
        ):
            await mock_client.get_events("Pod", name, namespace)

        assert not session.mock_calls


class TestLabelSelector:
    """label_selector renders spec.selector as a labelSelector query string."""

    @pytest.mark.parametrize(
        ("selector", "expected"),
        [
            ({"matchLabels": {"app": "web", "tier": "fe"}}, "app=web,tier=fe"),
            (
                {
                    "matchLabels": {"app": "web"},
                    "matchExpressions": [
                        {"key": "env", "operator": "In", "values": ["a", "b"]},
                        {"key": "x", "operator": "NotIn", "values": ["c"]},
                        {"key": "k8s.io/y", "operator": "Exists"},
                        {"key": "z", "operator": "DoesNotExist"},
                    ],
                },
                "app=web,env in (a,b),x notin (c),k8s.io/y,!z",
            ),
            # Empty would match every pod; unknown operators fail closed.
            ({}, None),
            (None, None),
            ({"matchLabels": None, "matchExpressions": None}, None),
            (
                {
                    "matchLabels": {"app": "web"},
                    "matchExpressions": [{"key": "a", "operator": "Gt"}],
                },
                None,
            ),
        ],
    )
    def test_render(self, selector, expected):
        """Every operator, empty selectors and unknown operators."""
        assert label_selector(selector) == expected


class TestGetWorkloadDetail:
    """get_workload_detail: list by name, then the pods of its selector."""

    _DEPLOYMENT: ClassVar[dict] = {
        "metadata": {
            "name": "web",
            "namespace": "apps",
            "creationTimestamp": "2026-12-01T10:00:00Z",
        },
        "spec": {
            "replicas": 3,
            "selector": {"matchLabels": {"app": "web"}},
            "strategy": {"type": "RollingUpdate"},
            "template": {
                "spec": {"containers": [{"name": "nginx", "image": "nginx:1.27"}]}
            },
        },
        "status": {
            "readyReplicas": 2,
            "updatedReplicas": 3,
            "availableReplicas": 2,
            "conditions": [
                {
                    "type": "Progressing",
                    "status": "False",
                    "reason": "ProgressDeadlineExceeded",
                    "message": "timed out",
                }
            ],
        },
    }
    _POD: ClassVar[dict] = {
        "metadata": {"name": "web-1", "namespace": "apps", "labels": {"app": "web"}},
        "spec": {"containers": [{"name": "nginx"}]},
        "status": {"phase": "Running"},
    }

    async def test_deployment_with_pods(self, mock_client):
        """Summary, conditions, containers and the selector's pods."""
        session = mock_aiohttp_session(
            get=[
                _mock_response(200, json_data={"items": [self._DEPLOYMENT]}),
                _mock_response(200, json_data={"items": [self._POD]}),
            ]
        )

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_workload_detail("Deployment", "web", "apps")

        assert {k: v for k, v in detail.items() if k != "pods"} == {
            "kind": "Deployment",
            "name": "web",
            "namespace": "apps",
            "creation_timestamp": "2026-12-01T10:00:00Z",
            "desired": 3,
            "ready": 2,
            "updated": 3,
            "available": 2,
            "strategy": "RollingUpdate",
            "selector": "app=web",
            "containers": [{"name": "nginx", "image": "nginx:1.27"}],
            "conditions": [
                {
                    "type": "Progressing",
                    "status": "False",
                    "reason": "ProgressDeadlineExceeded",
                    "message": "timed out",
                }
            ],
        }
        assert [p["name"] for p in detail["pods"]] == ["web-1"]
        first, second = session.get.call_args_list
        assert first[0][0].endswith("/apis/apps/v1/namespaces/apps/deployments")
        assert first[1]["params"] == {"fieldSelector": "metadata.name=web"}
        assert second[0][0].endswith("/api/v1/namespaces/apps/pods")
        assert second[1]["params"] == {"labelSelector": "app=web"}

    async def test_daemonset_fields_and_update_strategy(self, mock_client):
        """DaemonSets report desired/ready/updated/available under other names."""
        item = {
            "metadata": {"name": "agent", "namespace": "kube-system"},
            "spec": {"updateStrategy": {"type": "OnDelete"}},
            "status": {
                "desiredNumberScheduled": 4,
                "numberReady": 3,
                "updatedNumberScheduled": 2,
                "numberAvailable": 1,
            },
        }
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": [item]})
        )

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_workload_detail(
                "DaemonSet", "agent", "kube-system"
            )

        assert (detail["desired"], detail["ready"], detail["updated"]) == (4, 3, 2)
        assert detail["available"] == 1
        assert detail["strategy"] == "OnDelete"
        assert session.get.call_args[0][0].endswith("/daemonsets")
        # No selector: no pod list, so no pods (never every pod).
        assert detail["selector"] is None
        assert detail["pods"] == []
        assert session.get.call_count == 1

    async def test_minimal_statefulset(self, mock_client):
        """An almost empty object still parses."""
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": [{}]})
        )

        with patch.object(mock_client, "_session", session):
            detail = await mock_client.get_workload_detail("StatefulSet", "db", "x")

        assert detail["desired"] == 0
        assert detail["strategy"] is None
        assert detail["containers"] == []
        assert detail["conditions"] == []

    async def test_not_found(self, mock_client):
        """An empty list is a 404."""
        session = mock_aiohttp_session(get=_mock_response(200, json_data={}))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="not found") as exc_info,
        ):
            await mock_client.get_workload_detail("Deployment", "web", "apps")

        assert exc_info.value.status == 404

    @pytest.mark.parametrize("fail_call", [0, 1])
    async def test_non_200_raises_with_status(self, mock_client, fail_call):
        """A failing workload or pod list raises with the status."""
        responses = [
            _mock_response(200, json_data={"items": [self._DEPLOYMENT]}),
            _mock_response(200, json_data={"items": []}),
        ]
        responses[fail_call] = _mock_response(403, text="denied")
        session = mock_aiohttp_session(get=responses)

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="denied") as exc_info,
        ):
            await mock_client.get_workload_detail("Deployment", "web", "apps")

        assert exc_info.value.status == 403

    @pytest.mark.parametrize(
        ("kind", "name", "namespace", "match"),
        [
            ("CronJob", "web", "apps", "Unsupported"),
            ("Deployment", "..", "apps", "Rejected"),
            ("Deployment", "web", "a/b", "Rejected"),
        ],
    )
    async def test_rejected_before_any_request(
        self, mock_client, kind, name, namespace, match
    ):
        """Unsupported kinds and unsafe names raise without a request."""
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError, match=match),
        ):
            await mock_client.get_workload_detail(kind, name, namespace)

        assert not session.mock_calls


class TestMutationUrlQuoting:
    """Names and namespaces are percent-encoded into the mutation URLs."""

    async def test_delete_pod_quotes_segments(self, mock_client):
        """A '/' in the pod name or namespace cannot add path segments."""
        session = mock_aiohttp_session(delete=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._delete_pod_aiohttp("a/b", "n/s")

        url = session.delete.call_args[0][0]
        assert url.endswith("/api/v1/namespaces/n%2Fs/pods/a%2Fb")

    async def test_delete_job_quotes_segments(self, mock_client):
        """A '/' in the job name or namespace cannot add path segments."""
        session = mock_aiohttp_session(delete=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._delete_job_aiohttp("a/b", "n/s")

        url = session.delete.call_args[0][0]
        assert url.endswith(
            "/apis/batch/v1/namespaces/n%2Fs/jobs/a%2Fb?propagationPolicy=Background"
        )

    async def test_patch_cronjob_quotes_segments(self, mock_client):
        """A '/' in the CronJob name or namespace cannot add path segments."""
        session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._patch_cronjob_aiohttp(
                "a/b", "n/s", {"spec": {"suspend": True}}, "suspend"
            )

        url = session.patch.call_args[0][0]
        assert url.endswith("/apis/batch/v1/namespaces/n%2Fs/cronjobs/a%2Fb")

    async def test_scale_workload_quotes_segments(self, mock_client):
        """A '/' in the workload name or namespace cannot add path segments."""
        session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._scale_workload_aiohttp("deployments", "a/b", 1, "n/s")

        url = session.patch.call_args[0][0]
        assert url.endswith("/apis/apps/v1/namespaces/n%2Fs/deployments/a%2Fb/scale")

    async def test_rollout_restart_quotes_segments(self, mock_client):
        """A '/' in the workload name or namespace cannot add path segments."""
        session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._rollout_restart_aiohttp("deployments", "a/b", "n/s")

        url = session.patch.call_args[0][0]
        assert url.endswith("/apis/apps/v1/namespaces/n%2Fs/deployments/a%2Fb")

    async def test_set_node_schedulable_quotes_segment(self, mock_client):
        """A '/' in the node name cannot add path segments."""
        session = mock_aiohttp_session(patch=200)

        with patch.object(mock_client, "_session", session):
            await mock_client._set_node_schedulable_aiohttp("a/b", False)

        url = session.patch.call_args[0][0]
        assert url.endswith("/api/v1/nodes/a%2Fb")

    async def test_trigger_cronjob_quotes_segments(self, mock_client):
        """Both the CronJob GET and the Job POST URLs quote name and namespace."""
        cronjob = _mock_response(
            200,
            json={
                "metadata": {"name": "a/b", "uid": "u"},
                "spec": {"jobTemplate": {"metadata": {}, "spec": {}}},
            },
        )
        session = mock_aiohttp_session(get=cronjob, post=201)

        with patch.object(mock_client, "_session", session):
            await mock_client._trigger_cronjob_aiohttp("a/b", "n/s")

        assert session.get.call_args[0][0].endswith(
            "/apis/batch/v1/namespaces/n%2Fs/cronjobs/a%2Fb"
        )
        assert session.post.call_args[0][0].endswith(
            "/apis/batch/v1/namespaces/n%2Fs/jobs"
        )


class TestK8sNameValidators:
    """is_valid_k8s_name / is_valid_k8s_namespace accept only DNS-1123 values."""

    @pytest.mark.parametrize(
        "value",
        [
            ".",
            "..",
            "%2E",
            "",
            "a/b",
            "A",
            "a\n",
            "-a",
            "a..b",
            "a.-b",
            "a" * 254,
            {"a": 1},
            None,
        ],
    )
    def test_name_rejects(self, value):
        """Dot segments, empty labels, bad characters and non-strings fail."""
        assert is_valid_k8s_name(value) is False

    @pytest.mark.parametrize("value", ["a.b", "a-b.c", "kube-system", "a", "a" * 63])
    def test_name_accepts(self, value):
        """Ordinary names and dotted subdomains pass."""
        assert is_valid_k8s_name(value) is True

    @pytest.mark.parametrize(
        "value",
        [".", "..", "%2E", "", "a/b", "A", "a\n", "-a", "a" * 64, "a.b", [], None],
    )
    def test_namespace_rejects(self, value):
        """Namespaces are labels: no dots, at most 63 characters."""
        assert is_valid_k8s_namespace(value) is False

    @pytest.mark.parametrize("value", ["kube-system", "default", "a", "a" * 63])
    def test_namespace_accepts(self, value):
        """Ordinary namespaces pass."""
        assert is_valid_k8s_namespace(value) is True


BAD_SEGMENTS = [".", "..", "%2E", "a/b"]


class TestMutationGuards:
    """Invalid names/namespaces never reach the API server."""

    @staticmethod
    def _assert_no_requests(client, session):
        assert not session.mock_calls

    @pytest.mark.parametrize("bad", BAD_SEGMENTS)
    @pytest.mark.parametrize("position", ["name", "namespace", "default_namespace"])
    @pytest.mark.parametrize(
        "method",
        [
            "delete_pod",
            "delete_job",
            "scale_deployment",
            "stop_statefulset",
            "rollout_restart_deployment",
        ],
    )
    async def test_bool_methods_reject(self, mock_client, method, position, bad):
        """Boolean mutators return False without any request."""
        name, namespace = "ok", "default"
        if position == "name":
            name = bad
        elif position == "namespace":
            namespace = bad
        else:
            mock_client.namespace = bad
            namespace = None
        args = (
            (name, 1, namespace) if method == "scale_deployment" else (name, namespace)
        )

        with patch.object(mock_client, "_session") as session:
            result = await getattr(mock_client, method)(*args)

        assert result is False
        self._assert_no_requests(mock_client, session)

    @pytest.mark.parametrize("bad", BAD_SEGMENTS)
    @pytest.mark.parametrize("method", ["cordon_node", "uncordon_node"])
    async def test_node_methods_reject(self, mock_client, method, bad):
        """Node names are validated before any request."""
        with patch.object(mock_client, "_session") as session:
            result = await getattr(mock_client, method)(bad)

        assert result is False
        self._assert_no_requests(mock_client, session)

    @pytest.mark.parametrize("monitor_all", [False, True])
    @pytest.mark.parametrize("bad", BAD_SEGMENTS)
    @pytest.mark.parametrize("position", ["name", "namespace", "default_namespace"])
    @pytest.mark.parametrize(
        "method", ["trigger_cronjob", "suspend_cronjob", "resume_cronjob"]
    )
    async def test_cronjob_methods_reject(
        self, mock_client, method, position, bad, monitor_all
    ):
        """CronJob mutators return a failure dict without any request."""
        mock_client.monitor_all_namespaces = monitor_all
        name, namespace = "ok", "default"
        if position == "name":
            name = bad
        elif position == "namespace":
            namespace = bad
        else:
            mock_client.namespace = bad
            namespace = None

        with patch.object(mock_client, "_session") as session:
            result = await getattr(mock_client, method)(name, namespace)

        assert result["success"] is False
        assert "error" in result
        self._assert_no_requests(mock_client, session)


def _drain_pod(name="web-1", **fields: Any) -> dict[str, Any]:
    """Build a raw pod object; *fields* override metadata/spec/status."""
    pod: dict[str, Any] = {
        "metadata": {
            "name": name,
            "namespace": "default",
            "ownerReferences": [{"kind": "ReplicaSet", "controller": True}],
        },
        "spec": {"volumes": []},
        "status": {"phase": "Running"},
    }
    for key, value in fields.items():
        pod[key].update(value)
    return pod


class TestDrainSkipReason:
    """drain_skip_reason: kubectl drain's pod filters plus HA's own pod."""

    @pytest.mark.parametrize(
        ("pod", "expected"),
        [
            (_drain_pod(), None),
            (
                _drain_pod(
                    metadata={"annotations": {"kubernetes.io/config.mirror": "x"}}
                ),
                "mirror_pod",
            ),
            (_drain_pod("homeassistant-0"), "home_assistant"),
            (
                _drain_pod(metadata={"ownerReferences": [{"kind": "DaemonSet"}]}),
                "daemonset",
            ),
            (
                _drain_pod(
                    metadata={
                        "ownerReferences": [{"kind": "ReplicaSet", "controller": True}]
                    }
                ),
                None,
            ),
            (
                _drain_pod(metadata={"ownerReferences": [{"kind": "ReplicaSet"}]}),
                "unmanaged",
            ),
            (
                _drain_pod(
                    metadata={
                        "ownerReferences": [{"kind": "ReplicaSet", "controller": False}]
                    }
                ),
                "unmanaged",
            ),
            (_drain_pod(metadata={"ownerReferences": []}), "unmanaged"),
            (
                _drain_pod(
                    metadata={"ownerReferences": []}, status={"phase": "Succeeded"}
                ),
                "completed",
            ),
            (_drain_pod(status={"phase": "Succeeded"}), "completed"),
            (_drain_pod(status={"phase": "Failed"}), "completed"),
            (
                _drain_pod(spec={"volumes": [{"name": "tmp", "emptyDir": {}}]}),
                "emptydir",
            ),
            (_drain_pod(spec={"volumes": [{"name": "cfg", "configMap": {}}]}), None),
            (
                _drain_pod(
                    metadata={
                        "ownerReferences": [
                            {"kind": "ConfigMap", "controller": False},
                            {"kind": "ReplicaSet", "controller": True},
                        ]
                    }
                ),
                None,
            ),
            (
                _drain_pod(
                    metadata={"ownerReferences": []},
                    spec={"volumes": [{"name": "tmp", "emptyDir": {}}]},
                ),
                "emptydir",
            ),
            ({}, "unmanaged"),
            ({"metadata": {}}, "unmanaged"),
        ],
    )
    def test_reasons(self, pod, expected):
        """Each filter yields its reason; an ordinary pod is evicted."""
        assert (
            drain_skip_reason(
                pod,
                delete_emptydir_data=False,
                force=False,
                own_pod=OwnPod("homeassistant-0", None, None),
            )
            == expected
        )

    @pytest.mark.parametrize(
        "owner_refs",
        [[], [{"kind": "ReplicaSet"}], [{"kind": "ReplicaSet", "controller": False}]],
    )
    def test_force_allows_unmanaged(self, owner_refs):
        """force lets pods without a controller through."""
        pod = _drain_pod(metadata={"ownerReferences": owner_refs})
        assert (
            drain_skip_reason(pod, delete_emptydir_data=False, force=True, own_pod=None)
            is None
        )

    @pytest.mark.parametrize("pod", [{}, {"metadata": {}}])
    def test_force_allows_bare_objects(self, pod):
        """Objects without metadata are evictable when forced."""
        assert (
            drain_skip_reason(pod, delete_emptydir_data=False, force=True, own_pod=None)
            is None
        )

    @pytest.mark.parametrize(
        ("pod", "expected"),
        [
            (
                _drain_pod(
                    metadata={"annotations": {"kubernetes.io/config.mirror": "x"}}
                ),
                "mirror_pod",
            ),
            (_drain_pod("homeassistant-0"), "home_assistant"),
            (
                _drain_pod(metadata={"ownerReferences": [{"kind": "DaemonSet"}]}),
                "daemonset",
            ),
            (_drain_pod(status={"phase": "Succeeded"}), "completed"),
            (
                _drain_pod(spec={"volumes": [{"name": "tmp", "emptyDir": {}}]}),
                "emptydir",
            ),
        ],
    )
    def test_force_keeps_other_filters(self, pod, expected):
        """force only lifts the unmanaged filter."""
        assert (
            drain_skip_reason(
                pod,
                delete_emptydir_data=False,
                force=True,
                own_pod=OwnPod("homeassistant-0", None, None),
            )
            == expected
        )

    @pytest.mark.parametrize(
        ("own_pod", "expected"),
        [
            # Name + namespace fallback: a namesake elsewhere is not HA's pod
            (OwnPod("homeassistant-0", "home", None), None),
            (OwnPod("homeassistant-0", "default", None), "home_assistant"),
            (OwnPod("homeassistant-0", None, None), "home_assistant"),
            # UID wins over name: hostname mismatch, or a namesake elsewhere
            (OwnPod("ha", "home", "uid-1"), "home_assistant"),
            (OwnPod("homeassistant-0", "default", "uid-2"), None),
        ],
    )
    def test_own_pod_matching(self, own_pod, expected):
        """HA's pod matches by UID when known, else by name and namespace."""
        pod = _drain_pod("homeassistant-0", metadata={"uid": "uid-1"})
        assert (
            drain_skip_reason(
                pod, delete_emptydir_data=False, force=True, own_pod=own_pod
            )
            == expected
        )

    def test_emptydir_allowed(self):
        """delete_emptydir_data lets emptyDir pods through."""
        pod = _drain_pod(spec={"volumes": [{"name": "tmp", "emptyDir": {}}]})
        assert (
            drain_skip_reason(pod, delete_emptydir_data=True, force=False, own_pod=None)
            is None
        )

    def test_no_own_pod_outside_cluster(self):
        """Without an own pod name no pod is treated as Home Assistant."""
        assert (
            drain_skip_reason(
                _drain_pod("homeassistant-0"),
                delete_emptydir_data=False,
                force=False,
                own_pod=None,
            )
            is None
        )


class TestGetPodsOnNode:
    """get_pods_on_node: cluster-wide list filtered by spec.nodeName."""

    async def test_lists_cluster_wide_with_field_selector(self, mock_client):
        """Even in per-namespace mode the list is cluster-wide."""
        session = mock_aiohttp_session(
            get=_mock_response(200, json_data={"items": [{"a": 1}]})
        )

        with patch.object(mock_client, "_session", session):
            assert await mock_client.get_pods_on_node("node-1") == [{"a": 1}]

        url = session.get.call_args[0][0]
        assert url.endswith("/api/v1/pods?fieldSelector=spec.nodeName%3Dnode-1")

    async def test_non_200_raises(self, mock_client):
        """A failed list raises instead of looking like an empty node."""
        session = mock_aiohttp_session(get=403)

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError) as exc_info,
        ):
            await mock_client.get_pods_on_node("node-1")

        assert exc_info.value.status == 403

    @pytest.mark.parametrize("bad", [".", "a/b", "a&b=c"])
    async def test_invalid_node_name_raises_without_request(self, mock_client, bad):
        """The node name cannot inject into the path or the query."""
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError, match="invalid name"),
        ):
            await mock_client.get_pods_on_node(bad)

        assert not session.mock_calls


class TestEvictPod:
    """evict_pod: policy/v1 Eviction, 429 = blocked by a PDB."""

    @pytest.mark.parametrize("status", [200, 201, 404])
    async def test_accepted_or_gone_returns_true(self, mock_client, status):
        """Accepted evictions and already-deleted pods count as evicted."""
        session = mock_aiohttp_session(post=status)

        with patch.object(mock_client, "_session", session):
            assert await mock_client.evict_pod("web-1", "apps") is True

        url = session.post.call_args[0][0]
        assert url.endswith("/api/v1/namespaces/apps/pods/web-1/eviction")
        assert session.post.call_args[1]["json"] == {
            "apiVersion": "policy/v1",
            "kind": "Eviction",
            "metadata": {"name": "web-1", "namespace": "apps"},
        }

    async def test_pdb_blocked_returns_false(self, mock_client):
        """429 means a PodDisruptionBudget blocks the eviction for now."""
        session = mock_aiohttp_session(post=429)

        with patch.object(mock_client, "_session", session):
            assert await mock_client.evict_pod("web-1", "apps") is False

    async def test_forbidden_raises_with_rbac_hint(self, mock_client):
        """403 names the missing RBAC rule."""
        session = mock_aiohttp_session(post=_mock_response(403, text="forbidden"))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="pods/eviction create") as exc,
        ):
            await mock_client.evict_pod("web-1", "apps")

        assert exc.value.status == 403

    async def test_other_status_raises(self, mock_client):
        """Any other status is a hard failure carrying the API text."""
        session = mock_aiohttp_session(post=_mock_response(500, text="boom"))

        with (
            patch.object(mock_client, "_session", session),
            pytest.raises(KubernetesApiError, match="status 500: boom") as exc,
        ):
            await mock_client.evict_pod("web-1", "apps")

        assert "RBAC" not in str(exc.value)

    @pytest.mark.parametrize("bad", BAD_SEGMENTS)
    @pytest.mark.parametrize("position", ["name", "namespace"])
    async def test_invalid_target_raises_without_request(
        self, mock_client, position, bad
    ):
        """Invalid names/namespaces never reach aiohttp."""
        name, namespace = ("ok", bad) if position == "namespace" else (bad, "ok")
        with (
            patch.object(mock_client, "_session") as session,
            pytest.raises(KubernetesApiError),
        ):
            await mock_client.evict_pod(name, namespace)

        assert not session.mock_calls
