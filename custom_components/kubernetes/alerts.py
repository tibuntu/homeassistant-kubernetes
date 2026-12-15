"""Cluster alert lists and Job state shared by the panel and the sensors."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

# ponytail: fixed thresholds; make them options when someone needs other values
RESTART_ALERT_THRESHOLD = 3
RESTART_ALERT_WINDOW = timedelta(minutes=60)
FAILED_JOB_ALERT_WINDOW = timedelta(hours=24)
CERTIFICATE_RENEWAL_GRACE = timedelta(hours=24)
PVC_PENDING_GRACE = timedelta(minutes=15)

_PRESSURE_KEYS: tuple[str, ...] = (
    "memory_pressure",
    "disk_pressure",
    "pid_pressure",
    "network_unavailable",
)

# (bucket, display type, desired key, ready/available key)
_WORKLOAD_REPLICA_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("deployments", "Deployment", "replicas", "available_replicas"),
    ("statefulsets", "StatefulSet", "replicas", "ready_replicas"),
    ("daemonsets", "DaemonSet", "desired_number_scheduled", "number_available"),
)


def nodes_under_pressure(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return nodes with any pressure / network-unavailable condition set."""
    alerts = []
    for node_name, node in data.get("nodes", {}).items():
        conditions = [k for k in _PRESSURE_KEYS if node.get(k)]
        if conditions:
            alerts.append({"name": node_name, "conditions": conditions})
    return alerts


def degraded_workloads(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return workloads with fewer ready/available replicas than desired.

    A Deployment whose rollout is stalled (``ProgressDeadlineExceeded``) is
    listed too, even while its old pods keep every replica available; its
    ``reason`` is the rollout reason, ``None`` for a plain replica shortfall.
    """
    alerts = []
    for bucket, workload_type, desired_key, ready_key in _WORKLOAD_REPLICA_KEYS:
        for workload in data.get(bucket, {}).values():
            desired = workload.get(desired_key, 0)
            ready = workload.get(ready_key) or 0
            stalled = bool(workload.get("rollout_stalled"))
            if desired > 0 and (ready < desired or stalled):
                alerts.append(
                    {
                        "name": workload.get("name", ""),
                        "type": workload_type,
                        "namespace": workload.get("namespace", "unknown"),
                        "ready": ready,
                        "desired": desired,
                        "reason": workload.get("rollout_reason") if stalled else None,
                    }
                )
    return alerts


def problem_pods(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return pods the parser flagged as ``problem`` or in phase Failed/Unknown.

    The ``problem`` flag covers CrashLoopBackOff, image pull errors, non-zero
    exit codes (in any container, init containers included), phase Failed and
    Unschedulable pods; phase Unknown (node lost) is the one case it does not
    derive from container state. ``Failed`` is
    checked again on purpose, so pod data parsed without the flag still alerts.
    ``reason`` is ``problem_reason``, falling back to the phase.
    """
    alerts = []
    for pod in data.get("pods", {}).values():
        phase = pod.get("phase", "")
        if pod.get("problem") or phase in ("Failed", "Unknown"):
            alerts.append(
                {
                    "name": pod.get("name", ""),
                    "namespace": pod.get("namespace", "unknown"),
                    "phase": phase,
                    "reason": pod.get("problem_reason") or phase,
                }
            )
    return alerts


def restarting_pods(
    data: dict[str, Any], now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return pods in a restart loop that may look healthy right now.

    A pod counts when it restarted at least ``RESTART_ALERT_THRESHOLD`` times
    in total and its latest container termination finished within
    ``RESTART_ALERT_WINDOW``. Kubernetes records that timestamp itself, so no
    restart history is kept here and detection survives a Home Assistant
    restart.
    """
    cutoff = (now or datetime.now(UTC)) - RESTART_ALERT_WINDOW
    alerts = []
    for pod in data.get("pods", {}).values():
        restarts = pod.get("restart_count") or 0
        finished_at = pod.get("last_terminated_at")
        if restarts < RESTART_ALERT_THRESHOLD or not finished_at:
            continue
        try:
            recent = datetime.fromisoformat(finished_at) >= cutoff
        except (TypeError, ValueError):  # malformed or naive timestamp
            continue
        if recent:
            alerts.append(
                {
                    "name": pod.get("name", ""),
                    "namespace": pod.get("namespace", "unknown"),
                    "restarts": restarts,
                    "last_terminated_reason": pod.get("last_terminated_reason"),
                    "last_terminated_exit_code": pod.get("last_terminated_exit_code"),
                    "last_terminated_at": finished_at,
                }
            )
    return alerts


def _recovered(data: dict[str, Any], job: dict[str, Any], failed_at: datetime) -> bool:
    """Return True when the Job's CronJob succeeded after ``failed_at``."""
    cronjob = data.get("cronjobs", {}).get(
        f"{job.get('namespace')}_{job.get('owner_cronjob')}"
    )
    try:
        return datetime.fromisoformat(cronjob["last_successful_time"]) > failed_at
    except (KeyError, TypeError, ValueError):  # no CronJob, never succeeded, bad
        return False


def failed_jobs(
    data: dict[str, Any], now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return Jobs that failed within ``FAILED_JOB_ALERT_WINDOW``.

    Only the terminal ``Failed`` condition counts, so a Job still retrying
    below its ``backoffLimit`` is not listed (nor is the interim
    ``FailureTarget`` condition). The window keeps a nightly CronJob failure
    visible until the next run, without alerting forever on failed Jobs kept
    by ``failedJobsHistoryLimit``. A Job deleted earlier (``ttlSecondsAfterFinished``)
    drops out with it. A CronJob's failed run also drops out once a later run
    of the same CronJob succeeded (``last_successful_time`` after the failure).
    """
    cutoff = (now or datetime.now(UTC)) - FAILED_JOB_ALERT_WINDOW
    alerts = []
    for job in data.get("jobs", {}).values():
        failed = next(
            (
                cond
                for cond in job.get("conditions") or []
                if cond.get("type") == "Failed" and cond.get("status") == "True"
            ),
            None,
        )
        if not failed:
            continue
        failed_at = failed.get("last_transition_time")
        try:
            failed_time = datetime.fromisoformat(failed_at)
            recent = failed_time >= cutoff
        except (TypeError, ValueError):  # missing, malformed or naive timestamp
            continue
        if recent and not _recovered(data, job, failed_time):
            alerts.append(
                {
                    "name": job.get("name", ""),
                    "namespace": job.get("namespace", "unknown"),
                    "cronjob": job.get("owner_cronjob"),
                    "reason": failed.get("reason"),
                    "message": failed.get("message"),
                    "failed_at": failed_at,
                }
            )
    return alerts


def _parse_time(value: Any) -> datetime | None:
    """Parse an RFC 3339 timestamp; None when missing, malformed or naive."""
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else None


def certificate_problems(
    data: dict[str, Any], now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return cert-manager Certificates that need attention.

    A Certificate is listed when it is not Ready, when its ``renewal_time``
    passed more than ``CERTIFICATE_RENEWAL_GRACE`` ago (cert-manager failed to
    renew it), or when ``not_after`` is in the past. Independent of the
    certificate lifetime, so 90-day and 6-day certificates are judged alike.
    ``reason`` is ``Expired``, else the Ready condition's reason (``NotReady``
    without one), else ``RenewalOverdue``.
    """
    now = now or datetime.now(UTC)
    alerts = []
    for cert in data.get("certificates", {}).values():
        not_after = _parse_time(cert.get("not_after"))
        renewal_time = _parse_time(cert.get("renewal_time"))
        if not_after and not_after < now:
            reason = "Expired"
        elif not cert.get("ready"):
            reason = cert.get("reason") or "NotReady"
        elif renewal_time and renewal_time < now - CERTIFICATE_RENEWAL_GRACE:
            reason = "RenewalOverdue"
        else:
            continue
        alerts.append(
            {
                "name": cert.get("name", ""),
                "namespace": cert.get("namespace", "unknown"),
                "reason": reason,
                "message": cert.get("message"),
                "not_after": cert.get("not_after"),
                "renewal_time": cert.get("renewal_time"),
            }
        )
    return alerts


def pvc_problem(
    pvc: dict[str, Any],
    storageclasses: dict[str, Any],
    now: datetime | None = None,
) -> str | None:
    """Return why a PersistentVolumeClaim needs attention, else None.

    ``Lost`` (its volume is gone) always counts. ``Pending`` counts once the
    claim is older than ``PVC_PENDING_GRACE``, except while its StorageClass
    binds ``WaitForFirstConsumer`` and no pod has been scheduled for it yet
    (no ``selected_node``): such a claim waits for a consumer by design. A
    claim without a class uses the default class; an unknown class (not
    listed, or the explicit ``""``) binds immediately. While no StorageClass
    is known at all, only explicitly classless claims are judged.
    """
    phase = pvc.get("phase")
    if phase == "Lost":
        return "Lost"
    if phase != "Pending":
        return None
    created = _parse_time(pvc.get("creation_timestamp"))
    if created is None or created > (now or datetime.now(UTC)) - PVC_PENDING_GRACE:
        return None
    class_name = pvc.get("storage_class")
    if not storageclasses and class_name != "":
        # No StorageClass listed (RBAC without the storageclasses rule, or
        # none fetched yet): the binding mode is unknown, so don't guess.
        # An explicitly classless claim needs no class to be judged.
        return None
    if class_name is None:
        # ponytail: first default wins; Kubernetes discourages several defaults
        storage_class = next(
            (sc for sc in storageclasses.values() if sc.get("is_default")), None
        )
    else:
        storage_class = storageclasses.get(class_name)
    waits = (storage_class or {}).get("volume_binding_mode") == "WaitForFirstConsumer"
    if waits and not pvc.get("selected_node"):
        return None
    return "Pending"


def pvc_problems(
    data: dict[str, Any], now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return the PersistentVolumeClaims ``pvc_problem`` flags."""
    storageclasses = data.get("storageclasses", {})
    alerts = []
    for pvc in data.get("pvcs", {}).values():
        reason = pvc_problem(pvc, storageclasses, now)
        if reason:
            alerts.append(
                {
                    "name": pvc.get("name", ""),
                    "namespace": pvc.get("namespace", "unknown"),
                    "reason": reason,
                    "storage_class": pvc.get("storage_class"),
                    "creation_timestamp": pvc.get("creation_timestamp"),
                }
            )
    return alerts


def build_alerts(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Build all alert lists for one cluster's coordinator data."""
    return {
        "nodes_with_pressure": nodes_under_pressure(data),
        "degraded_workloads": degraded_workloads(data),
        "failed_pods": problem_pods(data),
        "restarting_pods": restarting_pods(data),
        "failed_jobs": failed_jobs(data),
        "certificate_problems": certificate_problems(data),
        "pvc_problems": pvc_problems(data),
    }


def _true_job_conditions(job_data: dict[str, Any]) -> set[str]:
    """Return the types of the Job conditions whose status is ``True``."""
    return {
        cond.get("type")
        for cond in job_data.get("conditions") or []
        if cond.get("status") == "True"
    }


def job_state(job: dict[str, Any]) -> str:
    """Return the status of a Job.

    ``Complete``/``Failed`` come from the Job's terminal conditions, so a
    Job retrying below its ``backoffLimit`` reads ``Retrying``, not
    ``Failed``. The interim ``SuccessCriteriaMet``/``FailureTarget``
    conditions are ignored until the terminal one follows.
    """
    true_conditions = _true_job_conditions(job)
    if "Complete" in true_conditions:
        return "Complete"
    if "Failed" in true_conditions:
        return "Failed"
    # Pods still running: not done, whatever the counters say. A work-queue
    # Job (no ``completions``, parsed as 1) has its first success long before
    # its other pods finish.
    if job.get("active", 0) > 0:
        return "Running"
    # Counter fallback for job data without a terminal condition
    if job.get("succeeded", 0) >= job.get("completions", 1):
        return "Complete"
    if "Suspended" in true_conditions:
        return "Suspended"
    if job.get("failed", 0) > 0:
        return "Retrying"
    return "Pending"
