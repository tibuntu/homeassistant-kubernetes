# Home Assistant Kubernetes Integration

[![Home Assistant Marketplace](https://img.shields.io/badge/Marketplace-Catalog-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![codecov](https://codecov.io/gh/tibuntu/homeassistant-kubernetes/graph/badge.svg)](https://codecov.io/gh/tibuntu/homeassistant-kubernetes)
[![GitHub Release](https://img.shields.io/github/v/release/tibuntu/homeassistant-kubernetes)](https://github.com/tibuntu/homeassistant-kubernetes/releases/latest)

[![Open your Home Assistant instance and open this repository in the Marketplace (or HACS on Home Assistant 2026.10 and older).](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Tibuntu&repository=homeassistant-kubernetes)

A Home Assistant integration for monitoring and controlling Kubernetes clusters.

## Features

- **Cluster Monitoring**: Monitor pods, nodes, deployments, statefulsets, daemonsets, cronjobs, ingresses, services, Gateway API HTTPRoutes, HorizontalPodAutoscalers, cert-manager Certificates, PersistentVolumeClaims and StorageClasses
- **Real-Time Updates**: The Kubernetes Watch API streams resource changes into Home Assistant within seconds (enabled by default; falls back to interval polling automatically when watch is unavailable; a missing `watch` permission surfaces as a *Missing permissions* repair issue)
- **Node Sensors**: Per-node sensors for status, IP addresses, memory/CPU resources, real-time CPU/memory usage sensors (absolute and percent of capacity), and system information, plus per-node Ready and pressure binary sensors
- **Cluster Alert Sensors**: *Degraded Workloads*, *Problem Pods*, *Restarting Pods*, *Nodes Under Pressure*, *Failed Jobs*, *Certificate Problems* (cert-manager Certificates that are not Ready, overdue for renewal, or expired), and *PVC Problems* (PersistentVolumeClaims that are Lost or stuck Pending) count what needs attention cluster-wide and list the offending resources in an attribute — one automation covers the whole cluster
- **Multi-Namespace Support**: Monitor a single namespace or all namespaces
- **Workload Control**: Scale, start, stop, and rolling-restart deployments, statefulsets, and daemonsets from Home Assistant; a per-workload replica `number` entity sets an exact replica count from a dashboard or automation. HPA-managed workloads are detected and flagged, and scaling them to a count the HPA would revert is rejected instead of silently undone
- **Pod Management**: Click a pod in the panel for a `kubectl describe`-style dialog (containers with current and last state, recent events); delete individual pods directly from the sidebar panel (requires HA admin role); per-pod sensors expose container-state diagnostics — CrashLoopBackOff, ImagePullBackOff, OOMKilled (including a recovered OOMKill that already restarted, via `last_terminated_reason`), and scheduling failures — plus a derived `problem`/`problem_reason` attribute for easy automations and alerts; opt-in, admin-only pod log snapshots in the panel's Pods tab (experimental, **Configure → Enable pod logs in the panel**)
- **Job Management**: Delete Jobs (including failed Jobs) via the sidebar panel or `kubernetes.delete_job` service; cascades to pods
- **CronJob Management**: Suspend, resume, and trigger CronJobs from the sidebar panel, via the per-CronJob switch, or via `kubernetes.start_workload`
- **Node Management**: Cordon and uncordon nodes from the sidebar panel, via per-node switches (on = schedulable), or via the `kubernetes.cordon_node` / `kubernetes.uncordon_node` services; drain nodes for maintenance with `kubernetes.drain_node` (Eviction API, honours PodDisruptionBudgets)
- **Dynamic Entity Management**: Automatic entity creation and cleanup as cluster resources change
- **Dashboard Panel**: Built-in sidebar panel with cluster overview (incl. Kubernetes version), resource counts, health monitoring, and alerts; Workloads tab with start/stop/rolling-restart, CronJob suspend/resume/trigger, Job deletion, and a `kubectl describe`-style dialog per Deployment, StatefulSet and DaemonSet (conditions, pods, events); Nodes tab with cordon/uncordon, drain, and a link from each node to its pods; a Network tab lists Ingresses with clickable URLs, backing service, and TLS status, Gateway API HTTPRoutes with clickable hostname URLs, Gateway and backend references, and Accepted/Not Ready status, cert-manager Certificates with DNS names, issuer, expiry, and status, and Services with type, cluster IP, external addresses (LoadBalancer IPs as clickable links), and ports; a Storage tab lists PersistentVolumeClaims with status, capacity, storage class and access modes, plus the StorageClasses; an Events tab lists recent Warning events across the cluster
- **Diagnostics**: Native Home Assistant Diagnostics download with redacted credentials for easier bug reporting
- **System Health**: Cluster reachability and aggregate pod/node counts shown in *Settings → System → Repairs → System Information*
- **Repair Issues**: Surfaces silent failures (metrics-server unavailable, watch connection failing, missing RBAC permission for a watched resource) as actionable repair issues with auto-clear once resolved
- **In-Cluster ServiceAccount Support**: When Home Assistant runs inside the Kubernetes cluster, the config flow auto-fills host/port/token/CA cert from the pod's ServiceAccount, and an opt-in runtime mode re-reads the bearer token on each request to handle automatic projected-token rotation
- **Cluster Event Platform**: Opt-in HA event entity ("Cluster events") per cluster that fires Home Assistant events for Kubernetes cluster activity — OOMKilling, FailedScheduling, BackOff, Evicted, Unhealthy, ImagePullBackOff, and more. Use events to drive automations and alerts. Warning-type events only by default; configurable to include all events. Enable via **Configure → Enable Cluster Events**
- **Data Collection Opt-Out**: Opt out of collecting selected data categories (pods, jobs, ingresses, services, CPU/memory metrics, count sensors, …) to reduce entity count, recorder/database growth, and Kubernetes API load. Switches keep working for opted-out workload types. Configure via **Configure → Disable data collection for** — see the [configuration guide](docs/CONFIGURATION.md#data-collection-opt-out)

## Requirements

| Component | Version |
|-----------|---------|
| Home Assistant | 2026.4+ |
| Python | 3.13+ |
| Kubernetes | **1.36 – 1.38** (the three most recent stable releases) |

The core features use only stable (GA) Kubernetes APIs (`apps/v1`, `batch/v1`, `networking.k8s.io/v1`, `autoscaling/v2`, `policy/v1`, `storage.k8s.io/v1`, core `v1`), so older clusters may work but are not tested. Three optional features read APIs outside that set: CPU and memory usage comes from the Metrics API (`metrics.k8s.io/v1beta1`, served by metrics-server), HTTPRoutes need the Gateway API (`gateway.networking.k8s.io/v1`) and Certificates need cert-manager (`cert-manager.io/v1`). CI runs the full API compatibility suite against all three listed versions on every PR that changes the integration, its tests or the chart — see [`.github/workflows/k8s-compat.yaml`](.github/workflows/k8s-compat.yaml). The supported range updates automatically when a new Kubernetes stable release is published.

## Installation

### Marketplace (Recommended, Home Assistant 2026.11+)

Since Home Assistant 2026.11, HACS is built into Home Assistant as the [Marketplace](https://www.home-assistant.io/integrations/marketplace/) — there is nothing extra to install.

1. Open **Settings → Marketplace** (or use the button above)
2. Search for "Kubernetes" on the **Browse** tab and select **Install**
3. The setup dialog opens right away, no restart needed — continue with [Setup](#setup) for the token it asks for

### HACS (Home Assistant 2026.10 and older)

1. Ensure [HACS](https://hacs.xyz/) is installed
2. Search for "Kubernetes" and install
3. Restart Home Assistant

Upgrading Home Assistant to 2026.11 or newer moves the HACS installation, this integration included, into the Marketplace automatically.

### Manual Installation

1. Copy `custom_components/kubernetes` to your `config/custom_components/` directory
2. Restart Home Assistant

## Setup

1. **Configure Kubernetes Service Account** — with the Helm chart (recommended, so `helm upgrade` keeps the permissions current):

   ```bash
   # Full permissions: monitoring + switches + Watch API
   helm install ha-k8s-rbac oci://ghcr.io/tibuntu/charts/homeassistant-kubernetes-rbac \
     --namespace homeassistant --create-namespace

   # Extract the token
   kubectl get secret homeassistant-kubernetes-integration-token -n homeassistant -o jsonpath='{.data.token}' | base64 -d
   ```

   Or with plain manifests, if you don't use Helm:

   ```bash
   kubectl apply -f https://raw.githubusercontent.com/tibuntu/homeassistant-kubernetes/refs/heads/main/manifests/full/serviceaccount.yaml
   kubectl apply -f https://raw.githubusercontent.com/tibuntu/homeassistant-kubernetes/refs/heads/main/manifests/full/clusterrole.yaml
   kubectl apply -f https://raw.githubusercontent.com/tibuntu/homeassistant-kubernetes/refs/heads/main/manifests/full/clusterrolebinding.yaml
   kubectl apply -f https://raw.githubusercontent.com/tibuntu/homeassistant-kubernetes/refs/heads/main/manifests/full/serviceaccount-token-secret.yaml
   ```

   > **Already applied the manifests?** Add `--take-ownership` to the `helm install` so Helm adopts the existing objects instead of failing on ownership metadata (Helm 3.17+). Same names, same permissions — nothing is recreated. See [RBAC](docs/RBAC.md#already-applied-the-plain-manifests).
   >
   > **Read-only permissions:** For monitoring with live updates and cluster events but without write access, add `--set mode=read-only` to the Helm command, or replace `full` with `read-only` in the manifest URLs. Pod logs are not included. See the [RBAC Reference Guide](docs/RBAC.md) for a full comparison and all chart values.
   >
   > **Limit write access:** To let the integration change things (scale, restart, delete, drain) only in some namespaces, add `--set 'rbac.writeNamespaces={media,home}'`. Reading stays cluster-wide. See [Limiting write access to namespaces](docs/RBAC.md#limiting-write-access-to-namespaces).
   >
   > **Home Assistant inside the cluster?** Add `--set tokenSecret.create=false` and bind the ServiceAccount to the HA pod instead — see the [Setup Guide](docs/SETUP.md) for automatic token rotation.

2. **Add Integration**:
   - Go to **Settings → Devices & Services**
   - Add "Kubernetes" integration
   - Enter your cluster details and the token from step 1
   - Uncheck **Prefer in-cluster ServiceAccount token** if it is enabled — while it is on, the integration authenticates with the token file mounted into the Home Assistant pod and only uses the token you entered as a fallback

## Known limitations

- **CPU and memory need metrics-server.** Without it the workload CPU/memory sensors read 0, the node usage sensors show `unknown`, and a repair issue says so. The panel's Pods table and workload cards show the same usage, as `-` or hidden when the cluster has no metrics. With the Watch API on (the default), metrics refresh every 5 minutes, because the Metrics API cannot be watched. Usage of a workload only counts pods the integration collects, so Job-owned pods do not count while *Exclude Job pods* is on.
- **Pod, Job and node customizations expire an hour after the resource is gone.** Their names are usually generated, so the entity-registry records of removed ones are purged to keep the registry from growing without bound. A StatefulSet pod or node that comes back later than that gets a fresh entity without its earlier entity_id, name or area.
- **HPA-managed workloads cannot be scaled to a fixed count.** The HorizontalPodAutoscaler would revert it, so scaling to anything but 0 is rejected; change the HPA's min/max replicas instead. Turning the switch back on hands control back to the HPA. See [HPA-managed workloads](https://tibuntu.github.io/homeassistant-kubernetes/ENTITIES/#hpa-managed-workloads).
- **With `rbac.writeNamespaces` set to namespace names, actions only work in the listed namespaces.** Outside them the API server answers 403; services, the replica number entity, the CronJob switch and the panel report an error, while the Deployment/StatefulSet on/off switch only logs it and returns to its previous state; `drain_node` only evicts pods in listed namespaces, so it fails on a node that runs other non-DaemonSet pods, and pod logs are readable only there. See [Limiting write access to namespaces](https://tibuntu.github.io/homeassistant-kubernetes/RBAC/#limiting-write-access-to-namespaces).
- **Ingresses, HTTPRoutes, and Services have no per-resource entities** — only count sensors and the sidebar panel's Network tab (HTTPRoutes have no count sensor at all). There are no PersistentVolumeClaim / storage sensors.
- **HTTPRoutes need the Gateway API CRDs installed** (`gateway.networking.k8s.io/v1`, Gateway API 1.0+) and are entirely optional — without them, or without the RBAC rule, the Network tab simply shows no HTTPRoutes section. The integration does not fetch the referenced Gateway, so it cannot know whether a route is TLS-terminated; the clickable link is `https` only when the route's parentRef pins port 443 or names a listener containing "https", "tls" or "websecure", else `http` — it may be wrong for other listener names or routes that attach to every listener.
- **Certificates need cert-manager** (`cert-manager.io/v1`): without it there is no Certificates section, and the *Certificate Problems* sensor stays at 0 — disable **Certificates** under **Configure → Disable data collection for** to remove it. There are no per-certificate entities, and the TLS Secret is never read, so only what cert-manager reports in the Certificate's status is known (certificates managed outside cert-manager are not seen).
- **PVC Problems judges Pending claims by a fixed rule**: a claim counts once it has been Pending for more than 15 minutes, unless its StorageClass binds `WaitForFirstConsumer` and no pod has been scheduled for it yet. A claim that is meant to wait longer (a slow manual provisioner, a pre-created PersistentVolume that arrives later) is counted too. Volume usage (how full a volume is) is not shown: it needs the kubelet stats API via `nodes/proxy`, which also permits exec into pods.
- **Pods of Jobs and CronJobs are hidden by default**, so a failed Job run does not show up as a problem pod. Use the *Failed Jobs* sensor, the Job sensor or the Cluster Events entity instead, or switch the filter off ([details](https://tibuntu.github.io/homeassistant-kubernetes/CONFIGURATION/#job-and-cronjob-pods)).
- **The `read-only` RBAC set grants no actions and no pod logs:** switches, replica numbers and panel buttons still exist, but using them fails with HTTP 403 ([details](https://tibuntu.github.io/homeassistant-kubernetes/RBAC/#read-only-manifestsread-only)).
- **A namespace-scoped ServiceAccount still needs a ClusterRole** for nodes and namespaces; without it every poll fails and all entities go unavailable ([details](https://tibuntu.github.io/homeassistant-kubernetes/RBAC/#namespace-scoped-example)).
- **Services have no admin check.** The sidebar panel hides mutation buttons from non-admin users, but Home Assistant cannot restrict who calls `scale_workload`, `cordon_node` and the other services ([details](https://tibuntu.github.io/homeassistant-kubernetes/CONFIGURATION/#dashboard-panel)).
- **Large clusters create many entities** — one sensor per pod, plus per-workload, per-node and per-Job entities. Turn off categories you don't need under **Configure → Disable data collection for** ([details](https://tibuntu.github.io/homeassistant-kubernetes/CONFIGURATION/#data-collection-opt-out)).
- **Replica numbers go up to 100**, and **pod logs are polled snapshots** (experimental; long lines wrap, line search, download, optional 5 s auto-refresh, but no live streaming; capped at 256 KiB).
- **`drain_node` skips pods without a controller** (unless `force` is set) **and the pod Home Assistant runs in**. Without a mounted ServiceAccount token, it recognises that pod only by hostname and namespace: then it misses it with `hostNetwork: true` or a custom hostname, and it can skip a same-named pod in another cluster ([details](https://tibuntu.github.io/homeassistant-kubernetes/SERVICES/#drain-node)).
- **The cluster name cannot be changed** after setup; it identifies the config entry. Remove and re-add the integration to rename it.
- **Upgrading from 1.5 or older needs a stop at 1.18.1.** Releases up to 1.18.1 migrated the unique IDs of namespaced workloads' entities on setup; later releases no longer do. Going straight from 1.5 or older creates new switch and sensor entities for namespaced workloads and leaves the old ones orphaned. Upgrade to 1.18.1 first, then to the latest release.

## Removal

1. Go to **Settings → Devices & Services → Kubernetes**, open the ⋮ menu of each cluster entry and choose **Delete**. This removes its devices, entities and repair issues; the sidebar panel disappears with the last entry.
2. Uninstall the integration: in the **Marketplace**, open its page and choose **⋮ → Uninstall** (Home Assistant also offers this when you delete the last entry in step 1); in HACS on Home Assistant 2026.10 and older, uninstall it there and restart; for a manual installation, delete `custom_components/kubernetes/` and restart.
3. Remove the cluster-side RBAC: `helm uninstall ha-k8s-rbac --namespace homeassistant`, or `kubectl delete -f` on the four manifest URLs from step 1 of [Setup](#setup). Either way the token Secret is deleted and the token stops working; the `homeassistant` namespace itself stays (`kubectl delete namespace homeassistant` if nothing else lives there).

## Documentation

For full documentation, visit the [documentation site](https://tibuntu.github.io/homeassistant-kubernetes/).

## Quality

Custom integrations are not part of Home Assistant's official [Integration Quality Scale](https://www.home-assistant.io/docs/quality_scale/), but this integration voluntarily meets all **Bronze**, **Silver**, **Gold** and **Platinum** tier requirements. In practice this means:

- Fully UI-based setup with connection validation, duplicate detection, a reconfigure flow, and a re-authentication prompt when the API token becomes invalid
- Service calls that surface errors in the UI and in automation traces instead of failing silently
- An enforced test-coverage gate of 95% overall; the config flow is kept at 100% by convention
- Clean config entry lifecycle handling (typed runtime data, proper unload, no leftovers)
- Fully async, an injected web session, and strict type checking
- Translated entity names, icons and error messages (English and German), diagnostic entity categories, and automatic removal of devices and entities for resources that no longer exist

These requirements are maintained for every change as part of code review. The status of every rule is tracked in [`quality_scale.yaml`](custom_components/kubernetes/quality_scale.yaml).

## Contributing

Contributions are welcome. Please submit a [Pull Request](https://github.com/tibuntu/homeassistant-kubernetes/pulls) or refer to the [Development Guide](https://tibuntu.github.io/homeassistant-kubernetes/DEVELOPMENT/) to get started.

[![Contributors](https://contrib.rocks/image?repo=tibuntu/homeassistant-kubernetes)](https://github.com/tibuntu/homeassistant-kubernetes/graphs/contributors)

## License

This project is licensed under the MIT License - see the LICENSE file for details.
