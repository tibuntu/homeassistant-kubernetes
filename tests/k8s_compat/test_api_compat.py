"""Kubernetes API compatibility tests.

Run against a real kind cluster to verify that every API path the
integration uses returns parseable responses on the tested k8s version.

Marked with ``k8s_compat`` — the main test suite skips these (no cluster),
and the k8s-compat workflow runs only these.
"""

from __future__ import annotations

import asyncio
import sys

import pytest

pytestmark = pytest.mark.k8s_compat


async def _poll_until(check, timeout: int = 30, interval: int = 1) -> None:
    """Poll an async predicate until it's True, bounded by a timeout."""
    async with asyncio.timeout(timeout):
        while not await check():
            await asyncio.sleep(interval)


class TestClusterHealth:
    async def test_is_cluster_healthy(self, k8s_client):
        assert await k8s_client.is_cluster_healthy() is True

    async def test_get_server_version(self, k8s_client):
        # Readable via system:public-info-viewer — the chart grants nothing.
        version = await k8s_client.get_server_version()
        assert isinstance(version, str)
        assert version.startswith("v1.")


class TestPods:
    async def test_get_pods(self, k8s_client):
        pods = await k8s_client.get_pods()
        assert isinstance(pods, list)
        assert len(pods) > 0
        pod = pods[0]
        assert "name" in pod
        assert "namespace" in pod
        assert "phase" in pod

    async def test_get_pod_logs(self, k8s_client):
        # The nginx image logs its entrypoint steps on start.
        pods = await k8s_client.get_pods()
        pod = next(
            p
            for p in pods
            if p["owner_name"].startswith("test-nginx-") and p["phase"] == "Running"
        )
        logs, truncated = await k8s_client.get_pod_logs(
            pod["name"], pod["namespace"], tail_lines=50
        )
        assert logs.strip()
        assert truncated is False

    async def test_get_pod_logs_previous_without_restart_raises(self, k8s_client):
        # No previous container exists: the API server answers 400, which must
        # surface as KubernetesApiError rather than empty logs or a crash.
        pods = await k8s_client.get_pods()
        pod = next(
            p
            for p in pods
            if p["owner_name"].startswith("test-nginx-") and p["restart_count"] == 0
        )
        # conftest loads the client module standalone; use its exception class.
        api_error = sys.modules[type(k8s_client).__module__].KubernetesApiError
        with pytest.raises(api_error) as exc_info:
            await k8s_client.get_pod_logs(pod["name"], pod["namespace"], previous=True)
        assert exc_info.value.status == 400

    async def test_get_pod_detail_and_events(self, k8s_client):
        # The panel's pod dialog: live detail plus the pod's core v1 events.
        pods = await k8s_client.get_pods()
        pod = next(
            p
            for p in pods
            if p["owner_name"].startswith("test-nginx-") and p["phase"] == "Running"
        )
        detail = await k8s_client.get_pod_detail(pod["name"], pod["namespace"])
        assert detail["name"] == pod["name"]
        assert detail["phase"] == "Running"
        nginx = next(c for c in detail["containers"] if not c["init"])
        assert nginx["image"]
        assert nginx["state"]["state"] == "running"

        events = await k8s_client.get_events("Pod", pod["name"], pod["namespace"])
        # Scheduled/Pulled/Created/Started are recorded for every pod start.
        assert len(events) >= 1
        assert {"type", "reason", "message", "count", "timestamp"} <= set(events[0])

    async def test_get_workload_detail_and_events(self, k8s_client):
        # The panel's workload dialog: list by fieldSelector (no `get` verb),
        # then the pods of the workload's label selector.
        dep = next(
            d for d in await k8s_client.get_deployments() if d["name"] == "test-nginx"
        )
        detail = await k8s_client.get_workload_detail(
            "Deployment", "test-nginx", dep["namespace"]
        )
        assert detail["name"] == "test-nginx"
        assert detail["selector"] == "app=test-nginx"
        assert detail["containers"][0]["image"]
        assert detail["pods"]
        assert all(p["name"].startswith("test-nginx-") for p in detail["pods"])

        events = await k8s_client.get_events(
            "Deployment", "test-nginx", dep["namespace"]
        )
        assert isinstance(events, list)

    async def test_get_warning_events(self, k8s_client):
        # The panel's Events tab: proves the API server accepts the
        # type=Warning field selector (a fresh kind cluster may have none).
        events = await k8s_client.get_warning_events()
        assert isinstance(events, list)
        assert all(e["type"] == "Warning" for e in events)

    async def test_get_pods_count(self, k8s_client):
        count = await k8s_client.get_pods_count()
        assert isinstance(count, int)
        assert count > 0

    async def test_pod_container_state_fields(self, k8s_client):
        pods = await k8s_client.get_pods()
        for pod in pods:
            assert "problem" in pod
            assert isinstance(pod["problem"], bool)


class TestNodes:
    async def test_get_nodes(self, k8s_client):
        nodes = await k8s_client.get_nodes()
        assert isinstance(nodes, list)
        assert len(nodes) > 0
        node = nodes[0]
        assert "name" in node
        assert "status" in node
        assert "cpu_cores" in node
        assert "memory_capacity_gib" in node


class TestDeployments:
    async def test_get_deployments(self, k8s_client):
        deployments = await k8s_client.get_deployments()
        assert isinstance(deployments, list)
        names = [d["name"] for d in deployments]
        assert "test-nginx" in names
        dep = next(d for d in deployments if d["name"] == "test-nginx")
        assert "replicas" in dep
        assert "available_replicas" in dep
        assert "namespace" in dep


class TestStatefulSets:
    async def test_get_statefulsets(self, k8s_client):
        statefulsets = await k8s_client.get_statefulsets()
        assert isinstance(statefulsets, list)
        names = [s["name"] for s in statefulsets]
        assert "test-statefulset" in names


class TestDaemonSets:
    async def test_get_daemonsets(self, k8s_client):
        daemonsets = await k8s_client.get_daemonsets()
        assert isinstance(daemonsets, list)
        names = [d["name"] for d in daemonsets]
        assert "test-daemonset" in names

    async def test_get_daemonsets_count(self, k8s_client):
        count = await k8s_client.get_daemonsets_count()
        assert isinstance(count, int)
        assert count >= 1


class TestCronJobs:
    async def test_get_cronjobs(self, k8s_client):
        cronjobs = await k8s_client.get_cronjobs()
        assert isinstance(cronjobs, list)
        names = [c["name"] for c in cronjobs]
        assert "test-cronjob" in names
        cj = next(c for c in cronjobs if c["name"] == "test-cronjob")
        assert "schedule" in cj
        assert "suspend" in cj


class TestJobs:
    async def test_get_jobs(self, k8s_client):
        jobs = await k8s_client.get_jobs()
        assert isinstance(jobs, list)
        names = [j["name"] for j in jobs]
        assert "test-job" in names

    async def test_get_jobs_count(self, k8s_client):
        count = await k8s_client.get_jobs_count()
        assert isinstance(count, int)
        assert count >= 1


class TestIngresses:
    async def test_get_ingresses(self, k8s_client):
        ingresses = await k8s_client.get_ingresses()
        assert isinstance(ingresses, list)
        names = [i["name"] for i in ingresses]
        assert "test-ingress" in names
        ing = next(i for i in ingresses if i["name"] == "test-ingress")
        assert "rules" in ing

    async def test_get_ingresses_count(self, k8s_client):
        count = await k8s_client.get_ingresses_count()
        assert isinstance(count, int)
        assert count >= 1


class TestServices:
    async def test_get_services(self, k8s_client):
        services = await k8s_client.get_services()
        assert isinstance(services, list)
        names = [s["name"] for s in services]
        assert "test-nginx-svc" in names

    async def test_get_services_count(self, k8s_client):
        count = await k8s_client.get_services_count()
        assert isinstance(count, int)
        assert count >= 1


class TestHTTPRoutes:
    async def test_get_httproutes_without_gateway_api_raises_404(self, k8s_client):
        # kind ships no Gateway API CRDs. The coordinator relies on the real
        # server answering a list of an unserved group with 404 (not an empty
        # list, and not 403 since the chart grants the rule).
        api_error = sys.modules[type(k8s_client).__module__].KubernetesApiError
        with pytest.raises(api_error) as exc_info:
            await k8s_client.get_httproutes()
        assert exc_info.value.status == 404


class TestCertificates:
    async def test_get_certificates_without_cert_manager_raises_404(self, k8s_client):
        # kind ships no cert-manager. The coordinator relies on a 404 (with
        # the chart's rule applied) to leave the certificates bucket empty.
        api_error = sys.modules[type(k8s_client).__module__].KubernetesApiError
        with pytest.raises(api_error) as exc_info:
            await k8s_client.get_certificates()
        assert exc_info.value.status == 404


class TestStorage:
    async def test_get_pvcs_finds_test_pvc(self, k8s_client):
        pvcs = await k8s_client.get_pvcs()
        pvc = next(p for p in pvcs if p["name"] == "test-pvc")
        assert pvc["namespace"] == "default"
        assert pvc["requested"] == "1Mi"
        assert pvc["access_modes"] == ["ReadWriteOnce"]
        assert await k8s_client.get_pvcs_count() >= 1

    async def test_get_storage_classes_finds_kind_default(self, k8s_client):
        # kind installs local-path as its default class, cluster-scoped, so
        # the list works in per-namespace mode too.
        classes = await k8s_client.get_storage_classes()
        default = next(c for c in classes if c["is_default"])
        assert default["volume_binding_mode"] == "WaitForFirstConsumer"
        assert default["provisioner"]


class TestHPAs:
    async def test_get_hpas_finds_target_deployment(self, k8s_client):
        hpas = await k8s_client.get_hpas()
        hpa = next(h for h in hpas if h["name"] == "test-hpa")
        assert hpa["namespace"] == "default"
        assert hpa["target_kind"] == "Deployment"
        assert hpa["min_replicas"] == 1
        assert hpa["max_replicas"] == 3

        # The reverse lookup key (kind, namespace, name) matches a real workload
        deployments = await k8s_client.get_deployments()
        assert any(
            d["namespace"] == hpa["namespace"] and d["name"] == hpa["target_name"]
            for d in deployments
        )


class TestMetrics:
    async def test_get_node_metrics_no_crash(self, k8s_client):
        """Metrics API may or may not be available — must not raise."""
        metrics = await k8s_client.get_node_metrics()
        assert isinstance(metrics, dict)

    async def test_get_pod_metrics_no_crash(self, k8s_client):
        """Metrics API may or may not be available — must not raise."""
        metrics = await k8s_client.get_pod_metrics()
        assert isinstance(metrics, dict)


class TestWatch:
    async def test_watch_stream_replays_existing_pods(self, k8s_client):
        """A watch from resourceVersion 0 starts with ADDED events for the pods.

        The API server replays the current state as synthetic ADDED events
        for ``resourceVersion=0``, so an event arrives without anything
        changing in the cluster. A timeout or an empty stream fails the test.
        """
        base = f"https://{k8s_client.host}:{k8s_client.port}"
        url = f"{base}/api/v1/pods"
        items, rv = await k8s_client.list_resource_with_version(url)
        assert items
        assert rv != "0"

        event = None
        async with asyncio.timeout(10):
            async for first in k8s_client.watch_stream(url, "0"):
                event = first
                break

        assert event is not None
        assert event["type"] == "ADDED"
        assert event["object"]["metadata"]["name"]

    async def test_list_resource_with_version_limit(self, k8s_client):
        """A one-item events list still reports the snapshot resourceVersion."""
        url = f"https://{k8s_client.host}:{k8s_client.port}/api/v1/events"
        items, rv = await k8s_client.list_resource_with_version(url, limit=1)
        assert len(items) <= 1
        assert rv != "0"

    async def test_watch_stream_expired_resource_version_raises(self, k8s_client):
        """A compacted resourceVersion must surface as ResourceVersionExpired.

        The API server does not answer HTTP 410 here: it returns HTTP 200 and
        a single ``ERROR`` event carrying ``code: 410``, then closes (issue
        #431). Events have no watch cache, so a watch from resourceVersion 1
        goes straight to etcd — and the k8s-compat workflow compacts etcd right
        before the tests, so that revision is guaranteed gone (the apiserver
        itself only compacts every 5 minutes; without the forced compaction
        etcd simply replays history and this test times out). Mocked unit
        tests cannot prove the real response shape; this test does.
        """
        expired = sys.modules[type(k8s_client).__module__].ResourceVersionExpired
        url = f"https://{k8s_client.host}:{k8s_client.port}/api/v1/events"

        with pytest.raises(expired):
            async with asyncio.timeout(10):
                async for _ in k8s_client.watch_stream(url, "1"):
                    pass


class TestMutations:
    """Write operations against the real cluster."""

    async def test_suspend_resume_cronjob(self, k8s_client):
        result = await k8s_client.suspend_cronjob("test-cronjob", "default")
        assert result["success"] is True
        cronjobs = await k8s_client.get_cronjobs()
        cj = next(c for c in cronjobs if c["name"] == "test-cronjob")
        assert cj["suspend"] is True

        result = await k8s_client.resume_cronjob("test-cronjob", "default")
        assert result["success"] is True
        cronjobs = await k8s_client.get_cronjobs()
        cj = next(c for c in cronjobs if c["name"] == "test-cronjob")
        assert cj["suspend"] is False

    async def test_rollout_restart_deployment(self, k8s_client):
        result = await k8s_client.rollout_restart_deployment("test-nginx", "default")
        assert result is True

    async def test_rollout_restart_statefulset(self, k8s_client):
        result = await k8s_client.rollout_restart_statefulset(
            "test-statefulset", "default"
        )
        assert result is True

    async def test_rollout_restart_daemonset(self, k8s_client):
        result = await k8s_client.rollout_restart_daemonset("test-daemonset", "default")
        assert result is True

    async def test_cordon_uncordon_node(self, k8s_client):
        nodes = await k8s_client.get_nodes()
        node_name = nodes[0]["name"]

        result = await k8s_client.cordon_node(node_name)
        assert result is True

        result = await k8s_client.uncordon_node(node_name)
        assert result is True

    async def test_scale_deployment_and_restore(self, k8s_client):
        try:
            assert await k8s_client.scale_deployment("test-nginx", 2, "default") is True

            async def _scaled_up():
                deployments = await k8s_client.get_deployments()
                dep = next(d for d in deployments if d["name"] == "test-nginx")
                return dep["replicas"] == 2

            await _poll_until(_scaled_up)
        finally:
            await k8s_client.scale_deployment("test-nginx", 1, "default")

        async def _scaled_back():
            deployments = await k8s_client.get_deployments()
            dep = next(d for d in deployments if d["name"] == "test-nginx")
            return dep["replicas"] == 1

        await _poll_until(_scaled_back, timeout=60)

    async def test_scale_statefulset_and_restore(self, k8s_client):
        try:
            assert (
                await k8s_client.scale_statefulset("test-statefulset", 2, "default")
                is True
            )

            async def _scaled_up():
                statefulsets = await k8s_client.get_statefulsets()
                sts = next(s for s in statefulsets if s["name"] == "test-statefulset")
                return sts["replicas"] == 2

            await _poll_until(_scaled_up)
        finally:
            await k8s_client.scale_statefulset("test-statefulset", 1, "default")

        async def _scaled_back():
            statefulsets = await k8s_client.get_statefulsets()
            sts = next(s for s in statefulsets if s["name"] == "test-statefulset")
            return sts["replicas"] == 1

        await _poll_until(_scaled_back, timeout=60)

    async def test_stop_start_deployment_restores_replicas(self, k8s_client):
        try:
            assert await k8s_client.stop_deployment("test-nginx", "default") is True

            async def _scaled_to_zero():
                deployments = await k8s_client.get_deployments()
                dep = next(d for d in deployments if d["name"] == "test-nginx")
                return dep["replicas"] == 0

            await _poll_until(_scaled_to_zero)
        finally:
            await k8s_client.start_deployment("test-nginx", 1, "default")

        async def _scaled_back_up():
            deployments = await k8s_client.get_deployments()
            dep = next(d for d in deployments if d["name"] == "test-nginx")
            return dep["replicas"] == 1 and dep["available_replicas"] == 1

        await _poll_until(_scaled_back_up, timeout=60)

    async def test_delete_pod_recreated(self, k8s_client):
        pods = await k8s_client.get_pods()
        pod = next(
            p
            for p in pods
            if p["namespace"] == "default" and p["name"].startswith("test-nginx-")
        )
        assert await k8s_client.delete_pod(pod["name"], "default") is True

        async def _replacement_ready():
            deployments = await k8s_client.get_deployments()
            dep = next(d for d in deployments if d["name"] == "test-nginx")
            return dep["available_replicas"] == 1

        await _poll_until(_replacement_ready, timeout=60)

    async def test_evict_pod_recreated(self, k8s_client):
        """The Eviction body is accepted by a real API server (drain_node)."""
        pods = await k8s_client.get_pods()
        pod = next(
            p
            for p in pods
            if p["namespace"] == "default" and p["name"].startswith("test-nginx-")
        )
        on_node = await k8s_client.get_pods_on_node(pod["node_name"])
        assert pod["name"] in {p["metadata"]["name"] for p in on_node}

        assert await k8s_client.evict_pod(pod["name"], "default") is True

        async def _replacement_ready():
            deployments = await k8s_client.get_deployments()
            dep = next(d for d in deployments if d["name"] == "test-nginx")
            return dep["available_replicas"] == 1

        await _poll_until(_replacement_ready, timeout=60)

    async def test_trigger_cronjob_creates_and_cleans_up_job(self, k8s_client):
        result = await k8s_client.trigger_cronjob("test-cronjob", "default")
        assert result["success"] is True
        job_name = result["job_name"]

        try:

            async def _job_exists():
                jobs = await k8s_client.get_jobs()
                return any(j["name"] == job_name for j in jobs)

            await _poll_until(_job_exists)
            jobs = await k8s_client.get_jobs()
            job = next(j for j in jobs if j["name"] == job_name)
            assert job["owner_cronjob"] == "test-cronjob"
        finally:
            assert await k8s_client.delete_job(job_name, "default") is True
