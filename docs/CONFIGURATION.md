# Configuration Guide

This guide covers all configuration options for the Kubernetes Home Assistant Integration.

## Required Settings

| Setting | Description | Example |
|---------|-------------|---------|
| **Cluster Name** | A friendly name to identify this Kubernetes cluster in Home Assistant | `Production Cluster` |
| **Host** | Your Kubernetes API server host (IP address or hostname) | `192.168.1.100` |
| **API Token** | A valid Kubernetes service account token | `eyJhbGciOiJSUzI1NiIs...` |

## Optional Settings

| Setting | Description | Default |
|---------|-------------|---------|
| **Port** | Kubernetes API port | `6443` |
| **CA Certificate** | Path to your cluster's CA certificate | `null` |
| **Verify SSL** | Whether to verify SSL certificates | `true` |
| **Monitor All Namespaces** | Enable to monitor all namespaces | `true` |
| **Namespaces** | List of namespaces to monitor (only shown when "Monitor All Namespaces" is disabled) | Selected from cluster |
| **Device Grouping Mode** | How entities are organized: `namespace` creates a separate device per monitored namespace, `cluster` puts every entity on the single cluster device | `namespace` |
| **Poll Interval Without Watch API** | How often the integration polls the cluster for resource updates (seconds); all entities are refreshed from that one poll | `60` |
| **Scale Cooldown** | Seconds after a scaling operation during which cluster refreshes do not overwrite the switch's new state | `10` |

## Configuration via UI

The integration uses a two-step configuration process:

1. Go to **Settings → Devices & Services**
2. Click **Add Integration**
3. Search for "Kubernetes"
4. **Step 1 - Connection Details**: Fill in the required connection information:
   - Cluster Name (used as the integration name)
   - Kubernetes API Host
   - API Token
   - Optional: Port, CA Certificate, Verify SSL, and other settings
   - **Monitor All Namespaces** (defaults to `true`)
5. **Step 2 - Namespace Selection** (only if "Monitor All Namespaces" is disabled):
   - The integration will automatically fetch available namespaces from your cluster
   - Select one or more namespaces from the dropdown list
   - You can select multiple namespaces by clicking on them

## Reconfiguring the Integration

To change connection details or settings for an existing integration entry:

1. Go to **Settings → Devices & Services**
2. Find the Kubernetes integration card
3. Click the three-dot menu (**...**) and select **Reconfigure**
4. Update the desired settings (host, port, API token, SSL, namespaces, polling intervals, grouping mode)
5. If "Monitor All Namespaces" is disabled, you will be prompted to select namespaces in a second step

**Note:** The cluster name cannot be changed during reconfiguration as it serves as the unique identifier for the integration entry. To change the cluster name, remove and re-add the integration.

## Re-authentication

If the Kubernetes API starts rejecting the stored API token (HTTP 401 — the token expired, was revoked, or its ServiceAccount was deleted), the integration stops polling and Home Assistant raises a **"Reauthentication needed"** notification for that entry. Opening it shows a form that asks for a new API token only; the host, port, CA certificate, SSL, and namespace settings stay as configured. Once a valid token is submitted, the entry is updated and reloaded automatically.

Entries using **Prefer in-cluster ServiceAccount token** re-read the projected token file and retry before reporting an authentication failure, so ordinary token rotation never triggers this prompt. If such an entry does reach re-authentication, the projected token is being rejected persistently — submitting a token therefore also turns **Prefer in-cluster ServiceAccount token** off for that entry, so the token you entered is the one actually used. Re-enable the checkbox via **Reconfigure** once the ServiceAccount is healthy again. See [Authentication Issues](TROUBLESHOOTING.md#authentication-issues-401-unauthorized) for how to obtain a fresh token.

## Dashboard Panel

Once the integration is set up, a **Kubernetes** entry appears in the Home Assistant sidebar. The panel provides a built-in cluster dashboard with eight tabs:

- **Overview** — Cluster health badge, Kubernetes version (shown verbatim from the API server, including distro suffixes like `-eks-…` or `+k3s1`), resource count cards (click one to open the matching tab, pre-filtered via the URL — e.g. Ingresses opens Network filtered to Ingresses), namespace breakdown, and alerts (nodes with pressure, degraded workloads, problem pods, restarting pods, failed jobs, certificate problems, PVC problems — the same lists the [cluster alert sensors](ENTITIES.md#cluster-alert-sensors) expose; a pod alert shows the pod's reason such as `CrashLoopBackOff`, and clicking any alert opens the matching tab — Pods, Workloads (Jobs for failed Jobs), Nodes, Network (Certificates for certificate problems) or Storage (PVC problems, narrowed to the claim's namespace) — with the resource name in the search field). Updates live whenever cluster data changes — immediately via the Watch API (enabled by default), otherwise on each coordinator poll cycle — with a 60-second fallback refresh.
- **Nodes** — Expandable list of all cluster nodes with status, real-time CPU/memory usage (requires metrics-server), and, when expanded, IPs, capacity, OS/kernel/runtime/kubelet details and conditions. Filterable by name and status. Click a node's name to open the Pods tab searched for it, listing the pods running there (the search matches substrings, so `node-1` also lists the pods of `node-10`). Each node has a **Cordon** / **Uncordon** button (the equivalent of the *Schedulable* switch) and a **Drain** button, which opens a dialog with the `drain_node` options (including **Wait until the evicted pods are gone**) and then lists the evicted, skipped and still-blocked pods, and with that option the pods still terminating.
- **Workloads** — Management view for Deployments, StatefulSets, DaemonSets, CronJobs, and Jobs. Deployments, StatefulSets and DaemonSets show their summed CPU/memory usage when metrics-server is available. Deployments and StatefulSets can be started (scale to 1), stopped (scale to 0), and rolling-restarted; an **HPA** badge marks HPA-managed ones, whose scale dialog only allows scaling to 0; a **Rollout stalled** badge marks Deployments whose rollout hit `ProgressDeadlineExceeded`, which count as Degraded even while every old replica is still ready; DaemonSets rolling-restarted; CronJobs suspended, resumed, and triggered; Jobs deleted (requires HA admin role). Click a Deployment, StatefulSet or DaemonSet name to open a detail dialog with its replica counts, update strategy, label selector, conditions, container images, the pods its selector matches (click one to open the Pods tab searched for it) and its recent Kubernetes events, like `kubectl describe` (fetched live when opened, nothing is stored; open to non-admins unless the panel is admin-only; without `list` on `events`, as in `minimal`, the dialog shows an RBAC hint instead of events). Filterable by type, namespace, and status.
- **Pods** — Sortable table of all pods with status, containers, restarts, CPU and memory usage (like `kubectl top`, e.g. `120m` and `256 Mi`; requires metrics-server, a dash otherwise and with *Pods* data collection off), node, IP, and age. Existing users who customised the visible columns get the CPU and Memory columns added once; hide them again via the column menu. The Status column reads like `kubectl get pods`: a broken pod shows its reason (`CrashLoopBackOff`, `ImagePullBackOff`, `Init:Error`, `Unschedulable`, …) in red, every other pod its phase. Filterable by name, namespace, and phase, plus a **Problems** chip (pods the Problem Pods sensor counts); click a pod name to open a detail dialog with its summary, every container (init containers included; image, ready, restarts, current and last state with reason and exit code) and its recent Kubernetes events, like `kubectl describe pod` (fetched live when opened, nothing is stored; open to non-admins unless the panel is admin-only; the events need `list` on `events`, which `minimal` lacks - the dialog then shows the containers and an RBAC hint); each pod can be deleted (requires HA admin role). With the experimental [pod logs](#pod-logs-experimental) option on, admins can also open a read-only log snapshot per pod.
- **Network** — Up to four tables. Ingresses with class, clickable URLs (derived from TLS coverage), backing service, TLS status, and age. Gateway API HTTPRoutes (optional — the section only appears when the cluster has HTTPRoutes the integration may list) with clickable hostname URLs, the referenced Gateway(s), backend service(s), Accepted/Not Ready status (Accepted only when every parent Gateway accepted the route and resolved its references), and age; the clickable URL guesses `https` only when the route's parentRef pins port 443 or names a listener containing "https", "tls" or "websecure" (the integration doesn't fetch the Gateway itself, so it has no authoritative TLS info), else `http`. cert-manager Certificates (optional — the section only appears when the cluster has Certificates the integration may list) with DNS names, issuer, expiry (relative, plus the absolute date) and a status badge: Ready, Not Ready, Renewal Overdue (renewal time passed more than 24 hours ago) or Expired — the same rule as the [Certificate Problems sensor](ENTITIES.md#cluster-alert-sensors). Services with type, cluster IP, external addresses, ports, and age — LoadBalancer and external IPs render as clickable links using a simple rule (port 443 → https, port 80 → http, any other TCP port → http://address:port). Filter by type with the dropdown (Ingress, HTTPRoute, Certificate, Services, or a single Service type); the search box matches every table by name, namespace, Ingress/HTTPRoute host, Certificate DNS name, or Service external address. Auto-refreshes every 60 seconds.
- **Storage** — PersistentVolumeClaims with namespace, status, capacity (the requested size until bound), storage class (`(default)` when the claim names none), access modes (`RWO`, `ROX`, `RWX`, `RWOP`), bound volume and age, followed by the cluster's StorageClasses with provisioner, binding mode, reclaim policy, volume expansion and a **default** badge. The status badge is red for claims the [PVC Problems sensor](ENTITIES.md#cluster-alert-sensors) counts: Lost, or Pending for more than 15 minutes while the claim's StorageClass binds immediately or a pod has already been scheduled for it. Filterable by name, namespace, storage class or volume, and by status (Bound, Pending, Lost, or **Problems**). Updates live like the other tabs. Disabling **PersistentVolumeClaims** under data collection empties the tab.
- **Events** — Recent Warning events of every monitored namespace (the 200 newest per cluster), with namespace, object, reason, age, count and message. The object links to its Pods, Workloads or Nodes tab, searched for its name. Search matches namespace, object, reason and message; the namespace dropdown narrows the list. Events are fetched live from the API server on each load and every 60 seconds while the tab is open, never stored. Needs `list` on `events`, which the `minimal` RBAC mode does not grant — the tab then shows a hint instead.
- **Settings** — Read-only view of current integration configuration (connection, namespaces, update mode — Watch or polling —, timing, features). Links to the HA integration page for editing settings.

**Links and reloads:** the active tab and its filters live in the URL, so a reload keeps you where you were, the browser's back button moves between tabs, and a notification or dashboard button can link straight to a filtered view. Tabs are `/kubernetes` (Overview), `/kubernetes/nodes`, `/workloads`, `/pods`, `/network`, `/storage`, `/events` and `/settings`; an unknown path opens Overview. Filters are query parameters, and a value that does not exist (a typo, a deleted namespace) falls back to "all":

| Tab | Parameters |
|-----|------------|
| Pods | `search`, `namespace`, `phase` (`Running`, `Pending`, `Succeeded`, `Failed`, `Unknown`, or `problems` for the Problems chip), `sort` (`namespace`, `name`, `phase`, `restarts`, `cpu`, `memory`, `node_name`, `age`), `dir` (`desc`; ascending is the default) |
| Workloads | `search`, `namespace`, `category` (`deployments`, `statefulsets`, `daemonsets`, `cronjobs`, `jobs`), `status` (`healthy`, `degraded`, `stopped`) |
| Nodes | `search`, `status` (`ready`, `not-ready`) |
| Storage | `search`, `namespace`, `status` (`Bound`, `Pending`, `Lost`, or `problems` for the Problems chip) |
| Events | `search`, `namespace` |
| Network | `search`, `type` (`Ingress`, `HTTPRoute`, `Certificate`, `Services`, `LoadBalancer`, `NodePort`, `ClusterIP`, `ExternalName`) |

Every tab except Overview and Settings also takes `cluster`, the config entry ID of one cluster (with more than one cluster a **Cluster** dropdown appears in the filter bar and sets it). Links from Overview cards and alerts, from a node to its pods, from an event to its object and from the workload dialog to a pod carry the cluster they came from when several are configured.

Example: `/kubernetes/pods?phase=problems&namespace=default`. The pods table's column selection is a per-browser preference, not a link parameter. See the [notification example](EXAMPLES.md#link-a-notification-to-the-panel).

**Who sees the action buttons:** every mutation control in the panel (start, stop, restart, scale, delete pod, delete Job, suspend/resume and trigger CronJob, cordon/uncordon node) is shown only to Home Assistant **administrators**, and so is the opt-in **Logs** button; non-admin users get the same tables without the buttons. The hiding is a convenience, not a security boundary: pod deletion, Job deletion and CronJob suspend/resume are also enforced server-side (admin-only WebSocket commands), but start/stop/restart/scale and cordon/uncordon go through the integration's [services](SERVICES.md), and Home Assistant has no per-service admin restriction — a non-admin user can still call them from Developer Tools, a script or an automation. If you need a hard boundary, keep non-admin users away from the panel and the services via Home Assistant's user and dashboard settings.

The panel is registered automatically by default. To disable it, go to **Settings > Devices & Services > Kubernetes > Configure** and set **Enable Sidebar Panel** to off. The panel is shown if any configured cluster entry has it enabled.

**Admin-only panel:** turn on **Admin-only Sidebar Panel** in the same dialog to register the panel with Home Assistant's `require_admin` flag. Non-admin users then no longer see the sidebar entry, cannot open the panel's URL, and are refused by the WebSocket commands that serve the panel's cluster data. The panel shows all clusters, so it is admin-only as soon as one cluster entry sets the option, even an entry that has the panel itself turned off or is still starting up or retrying its connection. The WebSocket commands stay restricted while no entry shows the panel. The integration's services and entities are not affected: every user can still call the services and see the entities.

## Advanced Configuration

### Namespace Monitoring

- **All Namespaces** (default): Set "Monitor All Namespaces" to `true` to monitor all namespaces in your cluster. Requires cluster-wide permissions.
- **Selected Namespaces**: Set "Monitor All Namespaces" to `false` to select specific namespaces. You'll be prompted in a second step to choose which namespaces to monitor from a dropdown list populated from your cluster.

### SSL Configuration

**Verify SSL** defaults to `true`. The connection test during setup, reconfiguration, and re-authentication uses exactly the TLS settings you enter, so a cluster whose certificate cannot be verified fails setup with *Failed to connect* instead of appearing to work and then breaking once the integration runs.

For clusters with a self-signed or custom Certificate Authority, do one of:

- Provide the **CA Certificate** path (a file readable by Home Assistant) and keep **Verify SSL** on — this is the secure option
- Turn **Verify SSL** off, which disables certificate verification entirely

### Performance Tuning

- **Poll Interval Without Watch API**: Lower values provide more responsive entities but increase API load. Entities themselves are never polled individually — they all update from the coordinator's single poll (or from the Watch API).
- **Scale Cooldown**: After you switch a Deployment/StatefulSet on or off, the switch keeps showing the requested state for this many seconds even if a cluster refresh still reports the old replica count; increase it on slow clusters if switches flicker back briefly after scaling

## Options (post-setup)

After the integration is set up, you can configure additional options by clicking **Configure** on the integration card in **Settings → Devices & Services**.

### Watch API

| Option | Description | Default |
|--------|-------------|---------|
| **Enable Watch API** | Use the Kubernetes watch API for real-time updates instead of interval polling | `true` |

When enabled (the default), the integration establishes long-lived HTTP streams to the Kubernetes API server and receives `ADDED`, `MODIFIED`, and `DELETED` events as they happen. Pod and resource state changes typically appear in Home Assistant within seconds. Polling continues every 5 minutes as a fallback. Disable the option to use interval polling only (the **Poll Interval Without Watch API**, 60 seconds by default).

> **RBAC:** The watch feature requires the service account to have `watch` permission on all monitored resources — granted by the `full` permission set, but **not** by `minimal`. If a watch *connection* keeps failing (network issues, an unreachable API server, or a server that keeps closing the stream right away without sending anything), the integration raises a repair issue and automatically falls back to regular interval polling, so data stays current. If the ServiceAccount is not allowed to watch a resource (HTTP 403), that stream retries once a minute and a **Missing permissions** repair issue names it; when every stream is forbidden (for example with the `minimal` RBAC mode) the integration polls at the regular interval instead. Add the RBAC rule (the chart's `full` mode and `manifests/full/` include every rule the integration needs); the issue clears on its own once the watch delivers an event or stays open (after a list 403, on the next successful list). A short-lived 403 right after an API server restart (the RBAC authorizer has not loaded its rules yet) resolves the same way. See the [RBAC guide](RBAC.md) for details.

Changing this option reloads the integration automatically.

### Job and CronJob Pods

| Option | Description | Default |
|--------|-------------|---------|
| **Exclude Job and CronJob pods** | Skip pods owned by a Job or CronJob so they never become entities | `true` |

Every run of a Job or CronJob creates a pod with a fresh, single-use name. Tracking those pods means one new entity per run. Before the integration started purging pod tombstones (see [Entity Management](ENTITY_MANAGEMENT.md)), Home Assistant kept a record of each one in its entity registry forever: one deployment reached **265,000 registry records (200 MB)** from this alone. The records are now dropped an hour after the pod is gone, but every run still adds an entity, a recorder history and registry churn.

Excluding them is the default. Pods owned by a Deployment, StatefulSet, DaemonSet or ReplicaSet, and pods with no owner at all, are unaffected — only `ownerReferences[0].kind == "Job"` is filtered. Because a CronJob owns a Job which owns the pod, this covers both.

One side effect to be aware of:

- **Failed Job runs are no longer visible as pods.** A Job pod that ends in phase `Failed` does not appear in the panel's failed-pods alerts, and there is no pod sensor with a `problem` attribute for it. Use the [Failed Jobs sensor](ENTITIES.md#cluster-alert-sensors), the [Job sensor](ENTITIES.md#individual-job-sensors) (`failed` / `succeeded` / `active` attributes) or the [Cluster Events](#cluster-events) entity (`BackOff`, `OOMKilling`, `Failed`, …) to alert on failing Jobs instead.

Turn the option off if you genuinely need an entity per Job run. Note that the **Pods** count sensor then also counts Job pods; with the filter on it counts only the tracked pods.

Changing this option reloads the integration automatically.

### Cluster Events

| Option | Description | Default |
|--------|-------------|---------|
| **Enable Cluster Events** | Create a "Cluster events" event entity that fires Home Assistant events for Kubernetes cluster activity | `false` |
| **Event Types** | Which Kubernetes event types to surface — **Warning only** (Warning-type events) or **All events** (Warning and Normal) | Warning only |

When **Enable Cluster Events** is on, the integration creates one `event` entity per cluster named **Cluster events**. It tails the Kubernetes Events API using the same hardened watch infrastructure as the Watch API feature and dispatches matching events to Home Assistant.

The Kubernetes event `reason` becomes the HA `event_type`. A curated set of reasons (OOMKilling, FailedScheduling, BackOff, Evicted, Unhealthy, ImagePullBackOff, and others) are surfaced as distinct types; any unrecognised reason maps to `other`. Each event carries attributes for the involved object kind, name, namespace, message, count, and timestamp.

> **Note:** The cluster event watch loop is independent of the Watch API toggle — enabling one does not enable the other.

**RBAC:** Reading Kubernetes events requires `list` and `watch` verbs on the core `v1` `events` resource. The `full` permission set (`mode: full` / `manifests/full/`) already grants these. The `minimal` set does **not** include events — with the Helm chart, add them via `rbac.extraRules`:

```yaml
rbac:
  extraRules:
    - apiGroups: [""]
      resources: ["events"]
      verbs: ["list", "watch"]
```

With the plain manifests, add the same rule to `manifests/minimal/clusterrole.yaml` by hand. See the [RBAC guide](RBAC.md) for details.

Changing these options reloads the integration automatically.

### Pod Logs (experimental)

| Option | Description | Default |
|--------|-------------|---------|
| **Enable pod logs in the panel (experimental)** | Adds a **Logs** button to each row of the panel's Pods tab | `false` |

The button opens a read-only snapshot of the pod's logs: pick the container (multi-container pods), the number of lines (100 / 500 / 2000), or the **Previous container** (the run before the last restart — usually where a crash is explained), then refresh, copy, or download it as `<pod>-<container>.log`. The search box narrows the view to the lines containing the text (case-insensitive, no regular expressions) and shows how many lines match; copy and download always take the full snapshot, and the search starts empty each time the dialog opens. Long lines wrap by default (untick **Wrap lines** for horizontal scrolling; the choice is remembered in the browser). **Auto-refresh** (off whenever the dialog opens) re-fetches every 5 seconds while the dialog is open and the browser tab is visible, and stops on close, on an error, or when **Previous container** is ticked; the view only follows the newest line while it is scrolled to the bottom. There is no live streaming — each refresh is a new snapshot. A snapshot is capped at 256 KiB; when the cap is hit, the newest part is shown and the dialog says so.

**Security:** logs routinely contain tokens, connection strings and personal data, which is why this is off by default. When it is on:

- only Home Assistant **administrators** can fetch logs — the panel shows the button only to them, the WebSocket command rejects everyone else, and it refuses for every user while the option is off;
- logs are fetched on demand and passed straight to the browser — they are never stored in the integration's data, never exposed as an entity or attribute, and not part of diagnostics.

**RBAC:** needs `get` on `pods/log`, which `mode: full` / `manifests/full/` grants. The `minimal` set does not — add it via `rbac.extraRules` if you want logs there too, or remove the rule from your `full` ClusterRole if logs must never be readable. With `rbac.writeNamespaces` set to namespace names, logs are readable only in the listed namespaces. A missing rule shows up as an error in the log dialog, not as a repair issue.

### Data Collection Opt-Out

| Option | Description | Default |
|--------|-------------|---------|
| **Disable data collection for** | Multi-select of data categories to stop collecting | *(empty — everything collected)* |

Large clusters can produce hundreds of entities and constant recorder writes. This option lets you opt out of categories you don't need, reducing entity count, database growth, and Kubernetes API load.

The categories come in two tiers:

| Category | Effect when disabled |
|----------|----------------------|
| **Pods** | Pod detail fetch skipped entirely; no per-pod sensors and no Problem Pods or Restarting Pods sensor. The panel's Pods tab still works: it lists pods live from the API on each refresh while the tab is open (nothing is stored), so pod deletion and pod logs stay available |
| **DaemonSets** | Fetch skipped entirely; no DaemonSet sensors |
| **Jobs** | Fetch skipped entirely; no Job sensors and no Failed Jobs sensor |
| **Ingresses** | Fetch skipped entirely; ingress data disappears from the panel |
| **Services** | Fetch skipped entirely; service data disappears from the panel |
| **HorizontalPodAutoscalers** | Fetch skipped entirely; workloads are never reported as HPA-managed, so the HPA scale guard and the panel's HPA badge are off. Use this if you don't want to grant the `autoscaling` RBAC rule |
| **HTTPRoutes** | Fetch skipped entirely; the HTTPRoutes section disappears from the panel's Network tab. Use this if you don't use the Gateway API and don't want to grant the `gateway.networking.k8s.io` RBAC rule |
| **Certificates** | Fetch skipped entirely; no Certificate Problems sensor and no Certificates section in the panel's Network tab. Use this if you don't run cert-manager (the sensor otherwise stays at 0) or don't want to grant the `cert-manager.io` RBAC rule |
| **PersistentVolumeClaims** | Fetch of PersistentVolumeClaims and StorageClasses skipped entirely; no PVC Problems sensor and an empty Storage tab (the PersistentVolumeClaims Count sensor stays, from the cheap count endpoint, unless counts are disabled too). Use this if you don't want to grant the `persistentvolumeclaims` and `storageclasses` RBAC rules |
| **Node sensors** | Node status sensors, the 4 usage sensors, the 5 condition binary sensors (Ready + pressure) and the Nodes Under Pressure sensor are removed; the fetch continues so the cordon/uncordon switches keep working |
| **Deployment sensors** | Status and CPU/memory sensors and the replica number entities removed; scale switches keep working |
| **StatefulSet sensors** | Same as Deployment sensors |
| **CronJob sensors** | CronJob status sensors removed; suspend switches keep working |
| **CPU/memory metrics** | The Kubernetes Metrics API is never called — removes all workload and node CPU/memory sensors and node usage data (the "metrics server unavailable" repair issue is suppressed too) |
| **Aggregate count sensors** | The 10 per-cluster count sensors (Pods Count, Nodes Count, …) are removed and their count API calls skipped |

Notes:

- Fully-skipped categories (Pods, DaemonSets, Jobs, Ingresses, Services, HorizontalPodAutoscalers, HTTPRoutes, Certificates, PersistentVolumeClaims) also stop their watch streams when the Watch API is enabled.
- The Degraded Workloads sensor is removed only when Deployment sensors, StatefulSet sensors and DaemonSets are all disabled.
- Existing entities of a disabled category are removed from Home Assistant automatically on the next update cycle.
- If a fully-skipped category is disabled while **Aggregate count sensors** stay enabled, its count sensor keeps working via a lightweight count API call, and the panel's Overview count card shows the same number.
- The `delete_job` service still works with Jobs disabled, but can no longer resolve a Job's namespace automatically — it falls back to the configured default namespace, so pass the namespace explicitly.

Changing this option reloads the integration automatically.
