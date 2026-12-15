# Changelog

## [1.19.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.18.2...v1.19.0) (2026-12-15)

A feature release that brings **storage** and **events** into view. PersistentVolumeClaims get a count, a **PVC Problems** sensor and a new **Storage tab**, and a new **Events tab** lists every cluster's recent warnings. Deployments, StatefulSets and DaemonSets get a **detail dialog** like the pods have, pod logs can be **searched and downloaded**, `drain_node` can **wait** for the evicted pods, and the integration now speaks **German**. PVCs need new permissions, see *Upgrading*.

### New features

**PersistentVolumeClaims and the Storage tab.** A new *PersistentVolumeClaims Count* sensor and a *PVC Problems* sensor on the cluster device. A claim counts as a problem when its volume is `Lost`, or when it has been `Pending` for more than 15 minutes — except while its StorageClass binds `WaitForFirstConsumer` and no pod has been scheduled for it yet, since such a claim waits for a consumer by design. The panel gains a Storage tab listing every PVC (status, capacity, storage class, access modes, volume, age) and the cluster's StorageClasses, and the Overview gets a PVC card and PVC alerts. Disable **PersistentVolumeClaims** under *Disable data collection for* to turn all of it off.

**Events tab.** A new panel tab lists the 200 newest Warning events of each cluster, much like `kubectl get events --field-selector type=Warning`. Search and the namespace filter live in the URL, and an event's Pod, workload or Node links to its tab. The events are fetched when you open the tab and never stored. With the read-only `minimal` role, which cannot read events, the tab shows a link to the RBAC docs instead.

**Workload detail dialog.** Clicking a Deployment, StatefulSet or DaemonSet name on the Workloads tab opens a `kubectl describe`-style dialog: replica counts, update strategy, selector, conditions, container images, the workload's pods (each linking to the Pods tab) and its recent events. Like the pod dialog it is available to non-admin users and needs no new permission; with the `minimal` role it shows everything except the events.

**Search and download pod logs.** The pod log dialog gets a search box that narrows the log to the lines containing the text (case-insensitive) and shows how many lines match. A *Download* button saves the whole fetched log as `<pod>-<container>.log`, also while a search is active.

**`drain_node` can wait for the pods.** The new `wait` option makes `drain_node` return only once the evicted pods are gone from the node, like `kubectl drain` does, within the same `timeout` as the PodDisruptionBudget retries. Pods still terminating when the time runs out are listed under `terminating` in the response instead of failing the call. The panel's Drain dialog has a matching checkbox and shows the pods still terminating. See the updated maintenance example in the docs.

**From a node to its pods.** The node name on the Nodes tab now opens the Pods tab searched for that node. The search matches substrings, so `node-1` also lists the pods of `node-10`.

**Cluster filter in the URL.** With more than one cluster configured, every filtered tab gets a *Cluster* dropdown, stored in the URL as `cluster=<entry_id>`. Links between tabs (Overview cards and alerts, node to pods, events, the workload dialog's pods) keep the cluster. Single-cluster URLs are unchanged.

**German translation.** Home Assistant set to German now shows the config and options flows, services, repair issues, error messages and entity names in German, for example *Anzahl Pods* instead of *Pods Count*. Kubernetes kinds (Pod, Node, Deployment, …) stay in English.

> **Upgrading — RBAC:** PVC support needs `list` and `watch` on `persistentvolumeclaims` (core) and on `storageclasses` in `storage.k8s.io` (`minimal` mode: `list`). Helm users upgrade to chart **2.1.0** with `--reset-then-reuse-values`; manifest users re-apply `manifests/full/` or `manifests/minimal/`. Until you do, the PVC data stays empty with one warning in the log and the *Missing permissions* repair issue names `pvcs` and `storageclasses`; everything else keeps working. If you do not want to grant the rules, disable **PersistentVolumeClaims** under **Configure → Disable data collection for**.
>
> **German installations:** existing entity IDs do not change, so automations keep working, but entities created from now on get IDs derived from the German name (for example a new node's sensors).
>
> **New entities:** the *PersistentVolumeClaims Count* and *PVC Problems* sensors appear on each cluster after the upgrade.

## [1.18.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.18.1...v1.18.2) (2026-11-28)


### Bug Fixes

* act once on a workload that is targeted twice in one service call ([b69f011](https://github.com/tibuntu/homeassistant-kubernetes/commit/b69f0119a2ae41f6795ca6295d534187fffaa96c))
* **config-flow:** reject an empty token when re-authenticating an in-cluster entry ([79343ff](https://github.com/tibuntu/homeassistant-kubernetes/commit/79343ff60ca8e227dfa6d60dc882c1c1fb912e74))
* **config-flow:** report a duplicate cluster name before the namespace step ([b415035](https://github.com/tibuntu/homeassistant-kubernetes/commit/b415035dc98e115d250b740fa87e85a156471286))
* count a pending pod's containers from its spec ([aa4621c](https://github.com/tibuntu/homeassistant-kubernetes/commit/aa4621c4acc78b40a90244f3a7e8866435b51fa3))
* create manually triggered Jobs like kubectl create job --from ([67df3ff](https://github.com/tibuntu/homeassistant-kubernetes/commit/67df3ff01735f824322c08bfb456d943cf41af13))
* disable panel scale and drain while their number input is empty ([e9588f8](https://github.com/tibuntu/homeassistant-kubernetes/commit/e9588f8c8fe9e56df2f10323633ef2d918515364))
* do not flag a scheduling-gated pod as a problem pod ([0c6fb0a](https://github.com/tibuntu/homeassistant-kubernetes/commit/0c6fb0a2ff1aa0c3410055ba2b20d1537672f874))
* give the workload services' namespace field a selector and an accurate description ([2e78dc2](https://github.com/tibuntu/homeassistant-kubernetes/commit/2e78dc29b072ea5819354cb89f2bbe736420381f))
* keep panel live updates working after a config entry reloads ([44e369e](https://github.com/tibuntu/homeassistant-kubernetes/commit/44e369ef1bc7238564ba676267377d69f08a7ce1))
* let CronJob actions target any namespace, like every other action ([f25f756](https://github.com/tibuntu/homeassistant-kubernetes/commit/f25f7566bfdfc25231b848dfe8209aa01cecac21))
* log an unreachable cluster once per outage instead of on every poll and probe ([0fdecfb](https://github.com/tibuntu/homeassistant-kubernetes/commit/0fdecfbf9d95da18da60ec198f4b95b540ee64dd))
* make pods sort headers buttons with aria-sort ([a215fc6](https://github.com/tibuntu/homeassistant-kubernetes/commit/a215fc601b4ba5053c1bb0025c59dbd615bf73b1))
* mask API tokens and reject invalid numbers in the config flow ([f34687a](https://github.com/tibuntu/homeassistant-kubernetes/commit/f34687a6ea6094b84e1eca1210a7ee31613616fe))
* poll at the fast interval on minimal RBAC without optional CRDs ([e3e9b4c](https://github.com/tibuntu/homeassistant-kubernetes/commit/e3e9b4c341c1f0ea58faad3ac001b3bae892bec3))
* probe for a rejected token only after a 401 ([df8b4cc](https://github.com/tibuntu/homeassistant-kubernetes/commit/df8b4ccc8e59ed005af878845b2d86c136b763ec))
* raise translated errors when a switch fails to scale or suspend ([1896927](https://github.com/tibuntu/homeassistant-kubernetes/commit/18969276698b3aedf43109c7e125603372823a0b))
* read "items": null in a list response as an empty list ([0206a12](https://github.com/tibuntu/homeassistant-kubernetes/commit/0206a128666ad9b7dc71215553afe6d48a9015cf))
* refresh cluster data after workload and Job services ([a2fd0d1](https://github.com/tibuntu/homeassistant-kubernetes/commit/a2fd0d1a0834908429445bc7b569162fb1bacc6b))
* reject service calls with unresolvable workload targets ([f79cd8b](https://github.com/tibuntu/homeassistant-kubernetes/commit/f79cd8b0342b1d56ca4faf92d3da943b53b7fe62))
* remove the next_schedule_time attribute that was always empty ([8afbd4a](https://github.com/tibuntu/homeassistant-kubernetes/commit/8afbd4ab4fdaf499775d1177dd884a098036700a))
* render one panel filter bar for all clusters ([63e90d1](https://github.com/tibuntu/homeassistant-kubernetes/commit/63e90d124e328a82a01359107e75f6c1b0ac9fca))
* restart panel refreshes when a view is re-attached ([6f22bf0](https://github.com/tibuntu/homeassistant-kubernetes/commit/6f22bf04f871c791623c18ba8282e5c263610ab5))
* say when no workload matches the panel filters ([0756fc5](https://github.com/tibuntu/homeassistant-kubernetes/commit/0756fc5c66ecf93644fcad8c19bab2a907f42327))
* set up binary sensors when the coordinator has no data ([232adab](https://github.com/tibuntu/homeassistant-kubernetes/commit/232adab13846054f9f8c3742d424129b4a282f29))
* show a replica switch as on while the workload has replicas, not only available pods ([c8ba204](https://github.com/tibuntu/homeassistant-kubernetes/commit/c8ba204387d06983c6a1b3a4ff600140acdbb4ea))
* show ingresses and services in the overview namespace table ([c69f8ac](https://github.com/tibuntu/homeassistant-kubernetes/commit/c69f8ac20bdaa3597d502675e2e83db31b61dcbd))
* show the cluster health sensor as connected right after setup ([75bf64e](https://github.com/tibuntu/homeassistant-kubernetes/commit/75bf64e934e814486033f07e40ef8996f38a5870))
* show when the panel's last refresh failed ([b810bd6](https://github.com/tibuntu/homeassistant-kubernetes/commit/b810bd61be5032cce9db3c303f460ce6225b6fa3))
* stop counting gracefully terminating pods as problem pods ([cd59fe7](https://github.com/tibuntu/homeassistant-kubernetes/commit/cd59fe7dbd0a67b0fdc7a698a6b93a19e93d9a2f))
* stop warning on every lookup of a node that no longer exists ([8e9355f](https://github.com/tibuntu/homeassistant-kubernetes/commit/8e9355f7d41e0b7454583cdbb087a74f156ec259))
* target the right workload kind when names are shared across kinds ([f6c6a47](https://github.com/tibuntu/homeassistant-kubernetes/commit/f6c6a47dfc48deca3cea679f3a41a07da272432f))
* translate the labels of the System Health card ([ee67d64](https://github.com/tibuntu/homeassistant-kubernetes/commit/ee67d64d6d95dc88860e4e0c0b1d3883489fe2a8))
* treat only suspended jobs as stopped in the panel ([93da40f](https://github.com/tibuntu/homeassistant-kubernetes/commit/93da40fa0d917037139601caca82f99fcaf16dea))
* validate pod log targets in the client and reword the invalid-target error ([f98a831](https://github.com/tibuntu/homeassistant-kubernetes/commit/f98a8310a3ff443becaee6a4901a535a804297e8))
* warn about an unavailable Metrics API once per episode, not on every poll ([c3328f6](https://github.com/tibuntu/homeassistant-kubernetes/commit/c3328f6cab5f013a45781253cd304ca629b2111a))

## [1.18.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.18.0...v1.18.1) (2026-11-27)


### Bug Fixes

* fetch the node list once per poll instead of twice ([637a980](https://github.com/tibuntu/homeassistant-kubernetes/commit/637a9809204bdf68aa9b1bd84130fe7a67ee1714))
* keep Job sensors in Job-only namespaces from being re-created every poll ([29b55e6](https://github.com/tibuntu/homeassistant-kubernetes/commit/29b55e689919f3c2e993143c10a71e065b9c16a1))
* keep the panel flags when the last entry unloads ([e1853d0](https://github.com/tibuntu/homeassistant-kubernetes/commit/e1853d0555f47944e2f93ee28746094f4d2d4c65))
* keep watch streams alive for large objects ([f3fcb71](https://github.com/tibuntu/homeassistant-kubernetes/commit/f3fcb71efb83203b6449a848939cf2c8e487851d))
* name the right RBAC verbs and resources in option and repair texts ([5edd330](https://github.com/tibuntu/homeassistant-kubernetes/commit/5edd3306a0f7b08ea6566f1e4cedfc5154b1b421))
* **panel:** keyboard access to node actions, stale drain options and four more panel bugs ([b46dedc](https://github.com/tibuntu/homeassistant-kubernetes/commit/b46dedc8913857bc29775114755197e4fac3973f))
* report a Job with running pods as Running, not Complete ([31ebd2d](https://github.com/tibuntu/homeassistant-kubernetes/commit/31ebd2da9198ec16c18b63c00fe22ae9604ec937))
* resolve the delete_job namespace fallback when namespaces are selected ([323dc7e](https://github.com/tibuntu/homeassistant-kubernetes/commit/323dc7e8ecf232eed5825020ea7d392094103c69))

## [1.18.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.17.0...v1.18.0) (2026-11-21)

A feature release built around one question: **why is this pod broken?** The panel now shows a pod's real status, its containers and its events, plus CPU and memory usage per pod. Nodes get **CPU and memory usage sensors**, **cert-manager certificates** are monitored, and the panel remembers its tab and filters in the URL. The integration also no longer installs the `kubernetes` Python package. Certificates need one new permission, see *Upgrading*.

### New features

**Pod status and detail in the panel.** The Pods tab shows a pod's status the way `kubectl get pods` does: a pod stuck in `CrashLoopBackOff`, `ImagePullBackOff` or `Init:Error` now says so in red instead of showing a green *Running*. A new *Problems* filter lists exactly the pods the *Problem Pods* sensor counts. Clicking a pod name opens a detail dialog with every container (image, ready, restarts, current and last state with reason and exit code), the pod's conditions and its recent Kubernetes events, much like `kubectl describe pod`. The dialog is available to non-admin users too. Its *Logs* button opens the previous container's log for a pod that has restarted. With the read-only `minimal` role the dialog shows containers but no events.

**Clickable alerts.** Every alert on the Overview tab now takes you to the thing it is about, with the search already filled in: pod alerts open the Pods tab, workload and failed-Job alerts the Workloads tab, node alerts the Nodes tab, certificate alerts the Network tab. The pod alert shows the reason (`CrashLoopBackOff`) instead of the phase.

**CPU and memory usage in the panel.** The Pods tab gains sortable *CPU* and *Memory* columns, and the Deployment, StatefulSet and DaemonSet cards on the Workloads tab show their usage. Both need metrics-server and show a dash without it. If you had customised the Pods columns, the two new columns are added once; hide them again from the column menu if you don't want them.

**Node CPU and memory usage sensors.** Every node gets four sensors: *CPU Usage* (millicores), *Memory Usage* (MiB), and both as a percentage of the node's capacity, the same base the panel's Nodes tab uses (`kubectl top node` uses allocatable, so its numbers are slightly higher). You can graph them and trigger automations with a plain numeric-state trigger. They need metrics-server, refresh with each poll (every 5 minutes with the Watch API on), and are not created when **Nodes** or **Metrics** data collection is disabled. The *Monitor Node Resource Usage* example in the docs now uses them; the old example measured the kubelet's reservation, not load.

**cert-manager certificates.** A new *Certificate Problems* sensor counts cert-manager Certificates that are not Ready, more than 24 hours overdue for renewal, or expired, and lists them in an attribute. This works for 90-day and for 6-day certificates alike. The Network tab gains a Certificates section with DNS names, issuer, expiry and status, and problem certificates appear among the Overview alerts. Without cert-manager the section stays hidden and the sensor stays at 0; disable **Certificates** under *Disable data collection for* to remove it. The integration never reads the certificates' TLS Secrets.

**Panel links and the back button.** The panel's tab and filters now live in the URL. A reload keeps you where you were, the browser's back button moves between tabs, and you can link straight to a filtered view, for example from a notification: `/kubernetes_panel/pods?phase=problems`. The docs have a notification example and the full list of parameters.

**Pod logs: line wrapping and auto-refresh.** Long log lines now wrap instead of scrolling sideways (untick *Wrap lines* for the old behaviour; the choice is remembered). *Auto-refresh* reloads the log every 5 seconds while the dialog is open, and keeps your scroll position unless you are at the bottom. Logs are still fetched snapshots, not a live stream.

### Fixes & improvements

* **No more `kubernetes` Python package.** The integration now talks to the Kubernetes API through aiohttp only and installs no Python requirements, so a release of that package can no longer make the integration uninstallable next to Home Assistant's own pins, as happened with 1.13.1. All API calls also share one connection pool per cluster instead of opening a new TLS connection each time.
* **Entity registry no longer grows without bound.** Every replaced pod, every CronJob run and every autoscaled node left a deleted-entity record in Home Assistant's entity registry that was never cleaned up. On a busy cluster that grew to tens of thousands of records and could get Home Assistant OOM-killed. These records are now purged an hour after the pod, Job or node is gone, including the existing backlog. Records of workloads and CronJobs are kept, so their customizations survive a delete and re-create.
* **No deprecation warning on reconfigure and reauth.** Reconfiguring or re-authenticating an entry logged a deprecation warning since Home Assistant 2026.6 and reloaded the entry twice. It now reloads once, quietly.
* **Panel loading spinner is back.** Home Assistant removed the spinner element the panel used, so every loading state was blank.
* **Themes can set the panel background.** The panel no longer paints over a theme's panel background (Home Assistant 2026.11+); older versions look as before.

> **Upgrading — RBAC:** cert-manager support needs `get`, `list` and `watch` on `certificates` in `cert-manager.io` (`minimal` mode: `get` and `list`). Helm users run `helm upgrade` with `--reset-then-reuse-values`; manifest users re-apply `manifests/full/` or `manifests/minimal/`. Until you do, **every** cluster gets a *Missing permissions* repair issue naming `certificates`, also clusters without cert-manager, because Kubernetes checks permissions before it checks whether the API exists. Everything else keeps working. If you do not want to grant the rule, disable **Certificates** under **Configure → Disable data collection for**.
>
> **Custom roles and scaling:** scaling used to fall back to replacing the whole Deployment or StatefulSet when patching its `/scale` subresource failed. That fallback is gone. The shipped chart and manifests are not affected, but a hand-written role that grants `update` on `deployments`/`statefulsets` without `patch` on `deployments/scale`/`statefulsets/scale` can no longer scale; add the `patch` rule.
>
> **New entities:** four sensors per node (with metrics-server) and one *Certificate Problems* sensor per cluster appear after the upgrade.

## [1.17.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.16.0...v1.17.0) (2026-11-11)

A feature release: **Gateway API HTTPRoutes** in the panel's Network tab and **CPU and memory usage sensors for DaemonSets**. It also stops the *Missing permissions* repair issue from flapping with the read-only `minimal` role and brings the panel's Job cards in line with the Job sensors. HTTPRoutes need one new permission, see *Upgrading*.

### New features

**Gateway API HTTPRoutes.** The panel's Network tab now lists HTTPRoutes between Ingresses and Services: clickable hostname URLs, the referenced Gateways, the backend services, age and an *Accepted* / *Not Ready* badge. A route reads *Accepted* only when every parent Gateway accepted it and resolved its references. The link scheme is a guess, because the Gateway itself is not read: `https` when the route pins port 443 or a listener whose name contains `https`, `tls` or `websecure`, otherwise `http`. Routes update live through the Watch API, and the type filter and search box cover them too. Clusters without the Gateway API see no extra section, and **HTTPRoutes** can be turned off under *Disable data collection for*. Thanks to @lukashankeln for the contribution. ([#543](https://github.com/tibuntu/homeassistant-kubernetes/pull/543))

**DaemonSet CPU and memory usage.** Every DaemonSet now gets the same *CPU Usage* and *Memory Usage* sensors as Deployments and StatefulSets, summed over its pods. Like the others they need metrics-server and are not created when **Metrics** data collection is disabled. If a DaemonSet shares its name with a Deployment or StatefulSet in the same namespace, Home Assistant adds `_2` to one of the entity IDs.

### Fixes & improvements

* **No more flapping *Missing permissions* issue with the `minimal` role.** A role that may list but not watch made the repair issue disappear and come back about once a minute, with a misleading "access granted again" line in the log each time. The issue now stays until the watch itself works.
* **Workload status no longer flaps to *Degraded* during rollouts.** During a surge rollout or right after a scale-down, more replicas can be ready than desired, which the status sensors of Deployments, StatefulSets and DaemonSets read as *Degraded*. That now counts as *Ready*.
* **Job cards in the panel show the real Job state.** The Workloads tab still judged Jobs by their success count, so a Job that had given up looked like one still retrying, and a Job completed by a success policy never read *Complete*. The cards now show the same state as the Job sensor (*Complete*, *Failed*, *Suspended*, *Running*, *Retrying*, *Pending*), and the healthy/degraded filters use it.
* **Fewer API calls for workload metrics.** Pods and pod metrics are fetched once per poll for all workload kinds instead of once per kind.

> **Upgrading — RBAC:** HTTPRoutes need `get`, `list` and `watch` on `httproutes` in `gateway.networking.k8s.io` (`minimal` mode: `get` and `list`). Helm users run `helm upgrade` with `--reset-then-reuse-values`; manifest users re-apply `manifests/full/` or `manifests/minimal/`. The rule is harmless on clusters without the Gateway API. Without it, clusters that have the Gateway API installed get a *Missing permissions* repair issue naming `httproutes`; everything else keeps working. If you do not want to grant the rule, disable **HTTPRoutes** under **Configure → Disable data collection for**.
>
> **New entities:** two sensors appear for every DaemonSet after the upgrade.

## [1.16.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.15.0...v1.16.0) (2026-11-05)

A feature release: a **Failed Jobs** alert sensor, **more accurate Job and CronJob state**, and an option to **keep the sidebar panel away from non-admins**. It also makes `drain_node` safer. No new permissions are needed, but two behaviour changes are listed under *Upgrading*.

### New features

**Failed Jobs sensor.** The new *Failed Jobs* sensor on the cluster device lists Jobs that finally failed (out of retries or past their deadline) within the last 24 hours, with the owning CronJob, reason and message. A Job that is still retrying is not counted, and a failed CronJob run drops out as soon as a later run succeeds. The panel's Overview shows them as an alert too. ([#534](https://github.com/tibuntu/homeassistant-kubernetes/issues/534))

**Job and CronJob details.** Job sensors now read their state from the Job's own conditions and can report *Complete*, *Failed*, *Suspended*, *Running*, *Retrying* or *Pending*. They gain `reason`, `backoff_limit` and `cronjob` attributes. CronJob sensors gain `last_successful_time`, which also catches runs that never started: alert when it is older than the schedule interval plus some slack. See the examples in the docs.

**Admin-only sidebar panel.** The new *Admin-only Sidebar Panel* option under **Configure** hides the panel from non-admin users, and the panel's data stops reaching them as well. The panel shows every cluster, so it is restricted as soon as one cluster entry turns the option on. Thanks to @wittdennis for the contribution. ([#537](https://github.com/tibuntu/homeassistant-kubernetes/pull/537))

### Fixes & improvements

* **`drain_node` no longer loses bare pods.** Pods that no controller manages were evicted, and nothing recreated them. They are now skipped and reported as `unmanaged`, like `kubectl drain` does. The new `force` option (also in the panel's Drain dialog) evicts them anyway.
* **`drain_node` recognises Home Assistant's own pod reliably.** The guard matched by pod name only, so a same-named pod in another namespace was wrongly skipped. It now uses the pod UID from the ServiceAccount token, which also works with `hostNetwork` and custom hostnames.

> **Behaviour changes:**
> - A Job with failed pods used to read *Failed* while it was still retrying. It now reads *Retrying* until it gives up, and a Job that has not started reads *Pending* instead of *Unknown*. Automations matching *Failed* now fire on the final failure only.
> - `drain_node` now skips pods without a controller. Automations that ignore the service response may assume a node is empty while such pods still run on it; check `skipped` or pass `force: true`.

## [1.15.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.14.3...v1.15.0) (2026-11-02)

A feature release: **node drain** as a service and in the panel, **stalled rollout detection**, and a **Restarting Pods** alert sensor. It also fixes workload CPU/memory usage for several setups and hardens name handling in every action that changes the cluster. Node drain needs one new permission, see *Upgrading*.

### New features

**Drain a node.** The new `drain_node` service cordons one or more nodes and evicts their pods, much like `kubectl drain`. It goes through the Eviction API, so PodDisruptionBudgets are respected: a blocked eviction is retried until the timeout (120 s by default), and the service response lists the evicted, skipped and still-blocked pods. Mirror pods, DaemonSet pods, finished pods and the pod Home Assistant itself runs in are skipped; pods with `emptyDir` volumes are skipped unless you set `delete_emptydir_data`. Admins also get a *Drain* button next to Cordon/Uncordon in the panel's Nodes tab, with the same options and the result shown in the dialog. ([#529](https://github.com/tibuntu/homeassistant-kubernetes/issues/529))

**Stalled rollouts.** A Deployment whose rollout has exceeded its progress deadline is now detected. Its status sensor reports the new *Rollout Stalled* state and gains `updated_replicas` and `rollout_reason` attributes. The Deployment also shows up in the *Degraded Workloads* sensor, the panel's Overview alerts and as *Degraded* in the Workloads tab, even while its old pods still keep every replica available. ([#509](https://github.com/tibuntu/homeassistant-kubernetes/issues/509))

**Restarting Pods sensor.** *Problem Pods* only sees a pod's current state, so a pod that crashes or runs out of memory and then restarts cleanly looks healthy. The new *Restarting Pods* sensor on the cluster device lists pods with at least 3 restarts whose last container exit was within the past hour. The panel's Overview shows them as an alert too. ([#525](https://github.com/tibuntu/homeassistant-kubernetes/issues/525))

### Fixes & improvements

* **Workload CPU/memory usage in more setups.** With several namespaces selected (instead of all namespaces), only the first one got pod metrics, so every Deployment and StatefulSet in the others reported 0. All configured namespaces are now fetched, in parallel, and a forbidden namespace logs one warning instead of one per poll. Workloads whose selector uses `matchExpressions` also report their real usage now instead of 0.
* **Cluster events entity no longer disappears.** With the Cluster Events platform enabled, the event entity was removed from the entity registry on the next poll and only came back after a reload.
* **Safer name handling.** Every action that changes the cluster (delete, scale, restart, cordon, suspend, trigger) now rejects invalid Kubernetes names before sending a request. A pod name of `.` could previously turn a single-pod delete into a delete of every pod in the namespace.

> **Upgrading — RBAC:** `drain_node` needs `create` on `pods/eviction`. Helm users run `helm upgrade` with `--reset-then-reuse-values`; manifest users re-apply `manifests/full/`. The `minimal` mode does not grant it, so draining is not available there. Everything else works without the new rule.
>
> **Behaviour change:** a Deployment whose rollout is stuck used to read *Ready* and now reads *Rollout Stalled*. Automations that trigger on *Ready* may need adjusting.

## [1.14.3](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.14.2...v1.14.3) (2026-10-30)


### Bug Fixes

* accept every Kubernetes quantity suffix when parsing CPU and memory ([294f610](https://github.com/tibuntu/homeassistant-kubernetes/commit/294f610e74149320e33d013dcefb2818ea821d97))
* flag init-container and non-first-container failures as pod problems ([5aae95a](https://github.com/tibuntu/homeassistant-kubernetes/commit/5aae95ae2ac157df77c3453a2c76dcee5418a182))
* ignore native sidecar exit codes in the pod problem flag ([f33cea5](https://github.com/tibuntu/homeassistant-kubernetes/commit/f33cea5ed027659e5c0f6a09665e22c04a8a3fcb))
* keep entity resolution and entry_not_loaded for explicit entry_id ([677d039](https://github.com/tibuntu/homeassistant-kubernetes/commit/677d039f70b03147dc35f8d53826feab39557e7f))
* keep entries whose relist item fails to parse ([6c9bc81](https://github.com/tibuntu/homeassistant-kubernetes/commit/6c9bc81d9053cd7332e782e75dad5c4e7ef879aa))
* keep large CPU quantities exact and never raise on overflow ([5a1ebd4](https://github.com/tibuntu/homeassistant-kubernetes/commit/5a1ebd44ec0d380a902e610ab8e214c385746f36))
* prune objects deleted during a watch gap when a watch relists ([d7e7710](https://github.com/tibuntu/homeassistant-kubernetes/commit/d7e77107c3a3cc7cb43f23e7177642262699972c))
* publish CronJob switch state after suspend/resume ([f6a890e](https://github.com/tibuntu/homeassistant-kubernetes/commit/f6a890efa7ea9b5ff2384d82a5d7f8d7880880ba))
* resolve raw workload names in workload_names ([5fafb12](https://github.com/tibuntu/homeassistant-kubernetes/commit/5fafb1248c78833e36432346f540037ea01b9073))
* route workload services to the cluster that owns the target ([9a2c58c](https://github.com/tibuntu/homeassistant-kubernetes/commit/9a2c58c0341cd8f1904b7ea162cd8f888ba2ead4))

## [1.14.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.14.1...v1.14.2) (2026-10-29)


### Bug Fixes

* provide existing replica number entities again after a restart ([86fd37b](https://github.com/tibuntu/homeassistant-kubernetes/commit/86fd37bfdd735b5e0421804e34ec8c33347d6212))

## [1.14.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.14.0...v1.14.1) (2026-10-27)


### Bug Fixes

* list pods live in the panel when pod collection is disabled ([137e58a](https://github.com/tibuntu/homeassistant-kubernetes/commit/137e58ae7f8b3ae9c84a3dde0278f33459d18a44))

## [1.14.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.7...v1.14.0) (2026-10-27)

A feature release: **cluster-wide alert sensors**, a **replica count you can set directly**, **HPA awareness**, and **pod log snapshots** in the panel. Entity names, icons and service errors are now translatable. The new permissions are listed under *Upgrading*.

### New features

**Cluster alert sensors.** Three new sensors on the cluster device count what needs attention: *Degraded Workloads* (Deployments, StatefulSets and DaemonSets with fewer replicas available than desired), *Problem Pods* (CrashLoopBackOff, image pull failures, failed or unschedulable pods) and *Nodes Under Pressure*. Each lists the affected resources in an attribute, so one automation covers the whole cluster. They use the same rules as the panel's Overview alerts. Each node also gets a *Ready* binary sensor next to its pressure sensors. ([#476](https://github.com/tibuntu/homeassistant-kubernetes/issues/476))

**Replica count as a number entity.** Every Deployment and StatefulSet gets a `number` entity that sets an exact replica count (0–100) from a dashboard or automation. The on/off switch stays as it is. ([#477](https://github.com/tibuntu/homeassistant-kubernetes/issues/477))

**HPA awareness.** Workloads managed by a HorizontalPodAutoscaler are now detected. Their switch and number entities carry `hpa_managed`, `hpa_name`, `hpa_min_replicas` and `hpa_max_replicas` attributes, and the panel shows an HPA badge. Scaling such a workload to a non-zero count, which the HPA would simply revert, is now rejected with an error. Scaling to 0 and turning the switch back on still work. ([#478](https://github.com/tibuntu/homeassistant-kubernetes/issues/478))

**Pod log snapshots in the panel (experimental).** Admins can open the recent log output of a pod from the Pods tab: pick a container, the number of lines, or the previous run of a restarted container. It is off by default; turn it on under **Configure → Enable pod logs in the panel**. Logs are fetched on demand and never stored in Home Assistant. Output is capped at 256 KiB, and there is no live streaming.

**Panel actions only for admins.** Buttons that change the cluster (start/stop, restart, scale, delete, cordon, suspend, logs) are now hidden from non-admin users instead of failing when clicked. Note that Home Assistant services have no admin check, so this does not restrict automations or scripts.

### Fixes & improvements

* **Translated entity names, icons and errors.** Entity names and icons now come from Home Assistant's translation files, and service errors carry a translatable message. Friendly names stay the same, so existing dashboards and entity IDs are unaffected.
* **Entity categories and device classes.** The cluster-health and node-condition binary sensors are now *diagnostic* entities, and workload memory sensors use the *data size* device class, so Home Assistant can convert their unit.

> **Upgrading — RBAC:** HPA detection needs `get`/`list`/`watch` on `horizontalpodautoscalers` (`autoscaling` API group), and pod logs need `get` on `pods/log`. Helm users run `helm upgrade` with `--reset-then-reuse-values`; manifest users re-apply `manifests/full/` (or `manifests/minimal/`, which grants HPA `get`/`list` only and no pod logs). Without the HPA rule, HPA detection is off (one warning in the log) and everything else keeps working.
>
> **Dashboards:** because the cluster-health and node-condition binary sensors are now diagnostic, auto-generated dashboards list them under *Diagnostic* rather than with the other entities. Dashboards you built yourself are unchanged.

## [1.13.7](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.6...v1.13.7) (2026-10-26)


### Bug Fixes

* **hacs:** attach the integration zip to every release ([5bac676](https://github.com/tibuntu/homeassistant-kubernetes/commit/5bac6767d68e1979288cc0a67596cc93b78883bc))

## [1.13.6](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.5...v1.13.6) (2026-10-24)


### Bug Fixes

* **panel:** register sidebar panel before awaiting static path ([8ef45a3](https://github.com/tibuntu/homeassistant-kubernetes/commit/8ef45a31e8547f115f6fd0a33e8db7d7b8110e61)), closes [#464](https://github.com/tibuntu/homeassistant-kubernetes/issues/464)

## [1.13.5](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.4...v1.13.5) (2026-10-21)


### Bug Fixes

* **coordinator:** preserve node and workload metrics across watch events ([5dd6b82](https://github.com/tibuntu/homeassistant-kubernetes/commit/5dd6b827bfafa84e14a3baec0e0e65a998751d8d))
* **coordinator:** trim metrics preservation to watch/relist paths, add tests ([9160bc6](https://github.com/tibuntu/homeassistant-kubernetes/commit/9160bc6ebef88caf389da701587bfe6b06be25da))
* **frontend:** focus dialog overlays on first render so Escape closes them ([9f4b065](https://github.com/tibuntu/homeassistant-kubernetes/commit/9f4b0656def57007be24941942efeea7fd4b4e91))
* **frontend:** invoke overlay Escape close handlers with the view as this ([54f38b0](https://github.com/tibuntu/homeassistant-kubernetes/commit/54f38b06e0f01809fbc94a794c7deaf82f4533b1))
* **panel:** overview count cards honour {type}_count for fully-disabled resources ([3838c00](https://github.com/tibuntu/homeassistant-kubernetes/commit/3838c0084990b730d30a88b5654961adbffda3d1))

## [1.13.4](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.3...v1.13.4) (2026-10-09)


### Bug Fixes

* make the API token optional while in-cluster mode is on ([72610de](https://github.com/tibuntu/homeassistant-kubernetes/commit/72610de072afff0461d185322ee08a2d487d1d86))
* report a missing API token as token_required ([6cddea6](https://github.com/tibuntu/homeassistant-kubernetes/commit/6cddea650bb7b941587c3efdb798d5add73fc171))
* retry forbidden watches so a transient 403 clears on its own ([32e4d8a](https://github.com/tibuntu/homeassistant-kubernetes/commit/32e4d8ac419420b6b11287ceb0b8d462796e147b))

## [1.13.3](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.2...v1.13.3) (2026-10-09)


### Bug Fixes

* treat an empty watch stream that closes at once as a failure ([34f1b34](https://github.com/tibuntu/homeassistant-kubernetes/commit/34f1b34744f7cf5d2b59325c02dfb87c7cc357ba)), closes [#431](https://github.com/tibuntu/homeassistant-kubernetes/issues/431)
* treat an ERROR watch event with code 410 as an expired resourceVersion ([5ce18e8](https://github.com/tibuntu/homeassistant-kubernetes/commit/5ce18e8e7849e0632e06d0583b75cac1b45b1230)), closes [#431](https://github.com/tibuntu/homeassistant-kubernetes/issues/431)

## [1.13.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.1...v1.13.2) (2026-10-07)


### Bug Fixes

* **deps:** revert kubernetes to 36.0.3 so the integration installs on Home Assistant 2026.9 ([80d76c8](https://github.com/tibuntu/homeassistant-kubernetes/commit/80d76c80bdefdcd49b1ebacd42bafaf831c3fa6f))

## [1.13.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.13.0...v1.13.1) (2026-10-07)


### Bug Fixes

* **deps:** update dependency kubernetes to v37 ([b92757a](https://github.com/tibuntu/homeassistant-kubernetes/commit/b92757a0ce555fe82064566f7c993fccc35f89a2))
* send a single Bearer prefix from the official kubernetes client ([73fe326](https://github.com/tibuntu/homeassistant-kubernetes/commit/73fe32641b74ec0623057cc163064809e21a917d))

## [1.13.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.12.1...v1.13.0) (2026-10-01)

A small panel release: the Overview tab now shows **which Kubernetes version each cluster runs**, and its **count cards take you straight to the matching resources**.

### New features

**Kubernetes version on the Overview tab.** Each cluster section shows its API server version next to the last-update time, exactly as the cluster reports it, distro suffixes included (`v1.36.2-eks-1552ad0`, `v1.36.2+k3s1`). With several clusters configured, each shows its own version. The same value appears as the cluster device's firmware version under **Settings → Devices & services** and follows cluster upgrades automatically. No RBAC changes are needed: Kubernetes lets every authenticated user read the version.

**Clickable count cards.** Clicking a resource count on the Overview tab opens the matching tab, already filtered: Pods and Nodes open their tabs, each workload type opens the Workloads tab on that category, and Ingresses and Services open the Network tab filtered to that type (the Network tab gains a Services-only filter for this). The cards work from the keyboard too.

## [1.12.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.12.0...v1.12.1) (2026-09-26)


### Bug Fixes

* use mounted in-cluster token from the first request and reauth on early 401 ([fae9357](https://github.com/tibuntu/homeassistant-kubernetes/commit/fae93570fd4b38121018124c76d2ce5f4a6a1276))

## [1.12.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.11.0...v1.12.0) (2026-09-23)

A hardening release from a repository-wide audit: two real bugs fixed, documentation corrected to match the code, and about 7,400 net lines of duplication removed with no change to entities, services or panel features. Three behaviour changes are listed under *Upgrading*.

### Fixes & improvements

* **An unreachable cluster no longer deletes your entities.** API failures used to look like an empty cluster, and the orphan cleanup removed every entity and namespace device (losing renames, areas and assistant exposure). Entities now become *unavailable* instead.
* **Entities no longer force coordinator refreshes.** Home Assistant polled every sensor and switch every 30 s, and each poll triggered a refresh, so the configured 300 s / 60 s interval was never respected. Entities now update only from coordinator data; the CronJob switch follows cluster-side changes the same way, and `scale_cooldown` now really protects a freshly scaled switch from being overwritten.
* **In-cluster token reads** run off the event loop, and the 401 retry re-reads the token file directly.
* **`entry_id`** is selectable in the UI for `scale_workload`, `start_workload`, `stop_workload` and `restart_workload`.
* **Panel:** keyboard-operable tabs, rows and sort headers; dialogs close with Escape; the Pods table no longer re-sorts its data in place; a failed pod deletion shows a dismissible banner.
* **Docs:** entity IDs now use the real `sensor.<cluster>_…` / `switch.<cluster>_<namespace>_<name>` form; switch attributes and the RBAC matrix match the code; the example `configuration.yaml` drops its non-functional YAML block; the README states the actual minimum Home Assistant version (2025.7); the manifest declares `local_push`.

### Under the hood

Shared base class, styles and helpers for the six panel views (bundle 158 KB → 116 KB, TypeScript type checking in CI); one implementation for the nine count sensors, one request loop and one scale path in the Kubernetes client, table-driven watch configs and WebSocket handlers; shared test fixtures and a wider real-cluster compatibility suite.

> **Upgrading:**
>
> * A failing list call (missing RBAC for one resource, or one unreadable namespace) now makes **all** entities unavailable until fixed or the resource is disabled under **Configure → Disable data collection for**. The chart's `full` and `minimal` modes are unaffected.
> * Entity state now updates at the coordinator cadence: live via the Watch API plus a 300 s fallback, or every 60 s with the Watch API off. The cluster-health sensor keeps its own 30 s probe.
> * A cluster unreachable at Home Assistant start now shows *Retrying setup* instead of loading empty entities.

## [1.11.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.10.2...v1.11.0) (2026-09-20)

A panel-focused release that brings the sidebar closer to a real dashboard: **scale workloads from the UI**, **choose which columns the Pods table shows**, and a visual consistency pass across every tab.

### New features

**Scale deployments and statefulsets from the panel.** Click the replica count on any deployment or statefulset card to open a scale dialog with +/- buttons and a number input. The dialog calls the existing `scale_workload` service — no RBAC changes needed.

**Column visibility on the Pods table.** A new column-toggle button in the filter bar lets you show or hide optional columns (Ready, Restarts, Node, IP, Owner, Age). Your selection is saved in the browser so it sticks across visits. Namespace, Name and Phase are always visible.

**Ingress and Service counts on the Overview tab.** The resource-count grid now includes Ingresses and Services alongside Pods, Nodes and the workload types. The per-namespace breakdown includes them too.

### Improvements

* **Visual consistency across all tabs.** The Network tab now wraps its tables in `ha-card` containers, uses a dropdown instead of filter chips for the type selector (matching the Workloads category dropdown), subscribes to WebSocket updates for live data, and polls at 60 s like every other tab. An "Ingress" entry was added to the type filter so you can view ingresses or services separately.
* **Collapsible workload sections.** Each category in the Workloads tab (Deployments, StatefulSets, DaemonSets, CronJobs, Jobs) can be collapsed by clicking its header. The item count stays visible when collapsed. All headers are keyboard-accessible.
* **Watch badge removed from the Overview tab.** The "Watch Active" / "Polling" badge was added when watch was opt-in; now that it is the default, the badge is noise and has been removed. The backend field (`watch_enabled`) is still sent in the config list endpoint for the Settings tab but no longer in the overview response.

## [1.10.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.10.1...v1.10.2) (2026-09-16)


### Bug Fixes

* replace deprecated async_get_device with async_get_device_by_identifier ([058406b](https://github.com/tibuntu/homeassistant-kubernetes/commit/058406bf2c09ddd31d2b615ffae0fa3aa42f535a))

## [1.10.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.10.0...v1.10.1) (2026-09-16)


### Bug Fixes

* replace deprecated via_device with via_device_id ([33ecf3b](https://github.com/tibuntu/homeassistant-kubernetes/commit/33ecf3b26a87549f1db8c98041c2bf32a7010d23))

## [1.10.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.9.2...v1.10.0) (2026-09-09)

This release brings **Kubernetes Services into the sidebar panel**, adds the **CronJob and node controls** the panel documentation had been promising, and closes a **TLS gap in the setup flow**. It also changes how a missing RBAC permission is reported. Two behaviour changes are called out in the upgrade notes below.

### New features

**Services in the Network tab.** Home labs expose most applications through MetalLB LoadBalancer IPs and NodePorts rather than Ingresses, and until now the Network tab could not see them. It now lists every Service below the Ingress table with its type, cluster IP, external addresses, ports and age. LoadBalancer and external IPs become clickable links: port 443 opens `https://`, port 80 opens `http://`, and any other TCP port opens `http://address:port` — a simple rule, documented as such. Filter by type with the new chips (LoadBalancer, NodePort, ClusterIP, ExternalName); the search box matches both tables. A *Services Count* sensor joins the other aggregate counts, and a *Services* entry under **Configure → Disable data collection for** switches the fetch off entirely when you don't need it. Services are watched in real time like every other resource.

**Suspend, resume and cordon from the panel.** Every CronJob card in the Workloads tab has a **Suspend** / **Resume** button next to *Trigger now*, and every node row in the Nodes tab has a **Cordon** / **Uncordon** button — the same operations as the CronJob and *Schedulable* switches, one click away in the panel. Suspending and resuming require the Home Assistant admin role, like the existing delete buttons; cordoning calls the existing `kubernetes.cordon_node` / `kubernetes.uncordon_node` services.

**A repair issue that names the missing permission.** When the ServiceAccount is not allowed to list or watch a resource, the Kubernetes API answers 403. Previously that fed the generic *Watch connection failing* issue, pinned the integration to fast polling and logged a reconnect attempt every minute. Now the affected stream stops, every other stream keeps running, and a new **Missing permissions** repair issue lists exactly which resources the ServiceAccount cannot read, with a link to the RBAC reference. If every stream is forbidden — the `minimal` RBAC mode grants `list` but not `watch` — the integration polls at the regular interval as before. The issue clears once you add the rule and reload the integration; to stay on interval polling instead, disable the Watch API under **Configure**.

### Fixes & improvements

* **Setup validates with your real TLS settings.** The connection test's fallback and the namespace discovery step both ignored **Verify SSL** and the **CA Certificate** and connected without verification. Because the fallback runs exactly when the official client fails, a certificate problem passed validation and the entry then broke at runtime. Both now use the same TLS settings the running integration uses, and the *Failed to connect* error points at the CA certificate and Verify SSL fields. The configuration guide also wrongly stated that Verify SSL defaults to off; it has always defaulted to on.
* The panel documentation described controls that did not exist (scale-to-N, node sorting, a role filter) and omitted ones that did (rolling restart, Job deletion). It now matches the panel. An unused `kubernetes/workloads/restart` WebSocket command and a dead "coming soon" tab branch were removed.
* Dependency updates: ruff, the Home Assistant test tooling, ESLint and the frontend dev dependencies.

> **Upgrading — RBAC:** Service support needs read access to `services` in the core API group. The chart's `full` and `minimal` modes and both bundled manifests already include it — run `helm upgrade` (with `--reset-then-reuse-values`) or re-apply the manifests. Custom RBAC needs `get, list` (plus `watch` for the Watch API); without it you will see the new *Missing permissions* repair issue and an empty Services table until the rule is added and the integration reloaded.
>
> **Upgrading — TLS:** a cluster whose certificate cannot be verified with the entered settings now fails setup, reconfiguration and re-authentication with *Failed to connect* instead of appearing to work. For a self-signed or private CA, either enter the CA certificate path or turn **Verify SSL** off. Entries that are already running are unaffected — the running integration always honoured these settings.

## [1.9.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.9.1...v1.9.2) (2026-09-01)


### Bug Fixes

* drop deprecated device_registry.async_get_device usage ([7e5515f](https://github.com/tibuntu/homeassistant-kubernetes/commit/7e5515fb6e5fe6653b413b6a377080c1e97e54c8))

## [1.9.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.9.0...v1.9.1) (2026-08-31)


### Bug Fixes

* emphasize that the API token is only a fallback in in-cluster mode ([a28521c](https://github.com/tibuntu/homeassistant-kubernetes/commit/a28521cf5ee6ac1af99460802add8bb9c001c846)), closes [#360](https://github.com/tibuntu/homeassistant-kubernetes/issues/360)

## [1.9.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.8.1...v1.9.0) (2026-08-27)

This release stops **Job and CronJob pods from becoming Home Assistant entities**, which keeps Home Assistant's entity registry from growing without bound on clusters that run scheduled jobs. The filter is on by default and can be switched off in the integration's options — this is a behaviour change, so please read the upgrade note below.

### New features

**Job and CronJob pods are no longer tracked by default.** Every run of a Job or CronJob creates a pod with a new, single-use name. Until now each of those pods became a pod sensor, and because Home Assistant keeps a record of every entity it has ever seen, every run left a permanent entry in `core.entity_registry` — the contributor who reported this measured 265,000 such records (200 MB) from this integration alone, enough to make Home Assistant run out of memory on start. Pods owned by a Job are now skipped before they reach Home Assistant; since a CronJob owns a Job which owns the pod, this covers both. Pods owned by Deployments, StatefulSets, DaemonSets and ReplicaSets, and pods without an owner, are unaffected. The *Pods* count sensor counts only the tracked pods, so it excludes Job pods while the filter is on. A new *Exclude Job and CronJob pods* option under **Configure** turns the filter off if you genuinely need an entity per run. Thanks to @kryptt for the investigation and the fix.

### Fixes & improvements

* Dependency updates: ruff, mypy, pre-commit, Home Assistant test tooling, and the Helm CLI used in CI.

> **Upgrading:** this changes the default behaviour. Existing per-run pod sensors for Jobs and CronJobs are removed on the first refresh after the update, and Job pods disappear from the panel's Pods tab and its *failed pods* alert. To keep an eye on a Job's outcome, use the Job sensor's `failed` / `succeeded` / `active` attributes or the *Cluster events* entity (`BackOff`, `OOMKilling`, `Failed`, …) — both are keyed by the Job name, which does not change between runs. To restore the old behaviour, untick *Exclude Job and CronJob pods* under **Configure**. The filter only stops new registry records from accumulating; records already in `core.entity_registry` stay until the integration's config entry is removed, so if your registry has already grown very large, remove and re-add the integration once to let Home Assistant purge them.

## [1.8.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.8.0...v1.8.1) (2026-08-15)


### Bug Fixes

* **panel:** show update mode in settings instead of Watch API feature flag ([aa2b67d](https://github.com/tibuntu/homeassistant-kubernetes/commit/aa2b67de60e58b767cbcd6a7c4a2d7fa53205fd5))
* **repairs:** clear stale watch/metrics repair issues when their feature is disabled ([5575f5a](https://github.com/tibuntu/homeassistant-kubernetes/commit/5575f5a55f2eb3a78168bf94dc096a0f884458cd)), closes [#349](https://github.com/tibuntu/homeassistant-kubernetes/issues/349)

## [1.8.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.7.0...v1.8.0) (2026-08-10)

This release makes **real-time updates the default**, lets you **choose what data the integration collects**, and completes a quality push: the integration now meets all Bronze and Silver requirements of Home Assistant's [Integration Quality Scale](https://www.home-assistant.io/docs/quality_scale/) — including service calls that fail loudly instead of silently and a re-authentication prompt when your API token stops working.

### New features

**Real-time updates by default.** The Watch API loses its experimental label and becomes the default update mechanism — changes in the cluster show up in Home Assistant the moment they happen, with a five-minute fallback poll as a safety net. Entries that explicitly disabled watching keep the classic interval polling. If a watch stream cannot be established (for example because the ServiceAccount lacks the `watch` verb), the integration raises a repair issue and temporarily returns to fast polling, so data stays fresh either way.

**Choose what gets collected.** A new *Disabled resources* multi-select in the integration's options lets you switch off data categories you don't need — useful to cut entity count, recorder database growth, and Kubernetes API load. Pods, DaemonSets, Jobs, and Ingresses stop being fetched entirely; Nodes, Deployments, StatefulSets, and CronJobs only drop their sensors so the scale, suspend, and cordon switches keep working. Disabling *metrics* stops all Metrics API calls (and silences the metrics-server repair issue); *counts* removes the aggregate count sensors. Entities of a disabled category are cleaned up automatically.

**Re-authentication without re-adding the integration.** When the cluster starts rejecting the stored API token, Home Assistant now shows its standard *Re-authenticate* prompt — enter a fresh token and the connection is restored; host, port, and TLS settings stay untouched. Routine in-cluster ServiceAccount token rotation never triggers the prompt (the integration retries with a freshly read token first), and an authentication outage can no longer clean up your entities as if the cluster had been emptied.

**Service calls now fail loudly.** The `kubernetes.*` services raise proper errors instead of only logging: an invalid call — unknown workload, unsupported workload type, stale `entry_id` — is rejected before anything in the cluster is touched, and failed operations surface in the UI and in automation traces. Multi-target calls attempt every target first, then report all failures in a single message. The services are also registered as soon as Home Assistant starts, so automations validate even before the first cluster connects.

### Fixes & improvements

* Fixed a multi-cluster bug where the second cluster overwrote the first cluster's entity-discovery callback — with two clusters configured, workloads created later in the first cluster no longer received switches.
* The integration now voluntarily meets all **Bronze and Silver** requirements of Home Assistant's Integration Quality Scale, enforced by a 95% test-coverage gate (100% for the config flow). See the new *Quality* section in the README.
* Dependency updates: Home Assistant test tooling, ruff, frontend dev dependencies, and GitHub Actions.

> **Upgrading:** Real-time updates need the `watch` verb in your RBAC. The bundled **full** manifest and the chart's `full` mode already include it; the **minimal** manifest and mode do not — there you will see a repair issue and the integration keeps polling until you either add the verb or disable the Watch API in the options. Also note the stricter service behavior: calls that reference a stale `entry_id`, or pass a CronJob to `scale_workload`/`stop_workload`, now fail with an error instead of being silently skipped — worth checking automations that relied on that.

## [1.7.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.6.0...v1.7.0) (2026-08-04)

This release packages the integration's ServiceAccount and RBAC as a **Helm chart**, so keeping cluster permissions up to date becomes a `helm upgrade` instead of re-applying manifests by hand. Nothing changes inside Home Assistant and no new permissions are needed — existing setups keep working unchanged.

### New features

**RBAC as a Helm chart.** The ServiceAccount, ClusterRole, ClusterRoleBinding and token Secret are now available as a versioned chart, published to the GitHub Container Registry:

```bash
helm install ha-k8s-rbac oci://ghcr.io/tibuntu/charts/homeassistant-kubernetes-rbac \
  --namespace homeassistant --create-namespace
```

Choose the permission set with `mode` — the default `full` covers everything (switches, rollout restart, node cordon/uncordon, cluster events, Watch API), while `minimal` stays read-only for sensors only. Other values let you skip the long-lived token Secret when Home Assistant runs inside the cluster (`tokenSecret.create=false`), rename the objects, bind to a ServiceAccount you already manage, or append your own rules via `rbac.extraRules` — handy for adding just `events` on top of `minimal`. The chart version tracks the integration version, so after updating the integration a single `helm upgrade` picks up any permissions that new features need.

**The plain manifests still work — and can no longer drift.** `manifests/full/` and `manifests/minimal/` keep the same paths, filenames and permissions, so every existing `kubectl apply` command is untouched. They are now generated from the chart and checked in CI, which means the YAML you apply and the chart can no longer disagree about what the integration needs.

### Fixes & improvements

* Documentation: the RBAC permission list is no longer duplicated across pages (it drifted), and the setup and troubleshooting guides no longer point at manifest paths, a token Secret name and a helper script that did not exist.
* Dependency updates: Home Assistant, ruff and frontend tooling.

> **Upgrading:** nothing to do — the permissions in this release are identical to 1.6.0, and the manifest paths are unchanged. If you'd like to switch from `kubectl apply` to the chart, add `--take-ownership` to the first `helm install` so Helm adopts the objects you already applied (Helm 3.17+); the names and rules are the same, so nothing is recreated and there is no gap in access. On later upgrades use `--reset-then-reuse-values` rather than `--reuse-values`, so newly added chart defaults actually apply.

## [1.6.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.5.1...v1.6.0) (2026-07-31)

This release adds **node scheduling control** — cordon and uncordon cluster nodes straight from Home Assistant. Everything is additive; existing setups keep working unchanged.

### New features

**Cordon and uncordon nodes.** Every node now gets a *Schedulable* switch — on means schedulable, off means cordoned — the equivalent of `kubectl cordon` / `kubectl uncordon`. Turn it off to stop the scheduler placing new pods on a node before maintenance, and back on when you're done; pods already running on the node stay put. Two matching services, `kubernetes.cordon_node` and `kubernetes.uncordon_node`, take one or more node names (`node_name` / `node_names`) for automations — nodes are cluster-scoped, so no namespace is needed. Switches reflect the change immediately and reconcile with the cluster on the next refresh, so an out-of-band `kubectl cordon` still wins, and newly added nodes are discovered automatically.

### Fixes & improvements

* Corrected the CronJob automation examples in the documentation.
* CodeQL now runs from a committed workflow instead of GitHub's default setup, so code scanning also runs on pull requests from forks.
* Dependency updates: Home Assistant, ruff, frontend tooling and GitHub Actions.

> **Upgrading — RBAC:** cordoning needs the `patch` verb on `nodes`. The bundled **full** manifest already includes it; the **minimal** manifest stays read-only, so minimal and custom manifests need that rule added before the switch and services will work. Everything else works as before.

## [1.5.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.5.0...v1.5.1) (2026-07-19)


### Bug Fixes

* **deps:** update kubernetes to v36.0.3 ([99bfd6c](https://github.com/tibuntu/homeassistant-kubernetes/commit/99bfd6cc276ddbea7b92b99a078bcbd5931087ee))

## [1.5.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.4.1...v1.5.0) (2026-07-11)

This release adds **Ingress support** and makes the dashboard panel update live. Everything is additive — existing setups keep working unchanged.

### New features

**Ingresses in the dashboard panel.** A new **Network** tab lists every Ingress with its class, backing service, TLS status, age — and clickable URLs derived from each Ingress's rules and TLS configuration, so you can jump straight to your services. Comes with an *Ingresses Count* sensor on the cluster device, and Ingresses are covered by the experimental Watch API for real-time updates.

**Live panel updates.** The panel now subscribes to cluster updates over the websocket, so every tab refreshes the moment new data arrives instead of waiting for the next 30-second poll.

> **Upgrading — RBAC:** Ingress support needs read access to `ingresses` in the `networking.k8s.io` API group. Both bundled manifests (**full** and **minimal**) already include the new rule; custom manifests need `get, list` (plus `watch` for the Watch API) added to see Ingresses.

## [1.4.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.4.0...v1.4.1) (2026-07-10)


### Bug Fixes

* distinguish same-named workloads across namespaces ([67d43b2](https://github.com/tibuntu/homeassistant-kubernetes/commit/67d43b2ea55e121527236f97b29f9cad7fd12b98)), closes [#302](https://github.com/tibuntu/homeassistant-kubernetes/issues/302)

## [1.4.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.5...v1.4.0) (2026-06-28)

This release is about **observability** — understanding *why* something in your cluster is unhealthy, not just *that* it is — and adds the ability to clean up failed Jobs straight from Home Assistant. Everything new is either opt-in or purely additive, so existing setups keep working unchanged after upgrading.

### New features

**Cluster events in Home Assistant (opt-in).** A new *Cluster events* entity turns noteworthy Kubernetes activity into Home Assistant events you can build automations and notifications on — OOM kills, failed scheduling, image-pull failures, evictions, failing health probes, and more. It's **off by default**; enable it under the integration's *Configure* dialog, where you can also choose between *Warning only* (the default) and *All events*. Great for "notify me whenever any pod gets OOM-killed".

**Delete Jobs without `kubectl`.** Failed or finished Jobs can now be removed directly from Home Assistant — there's a delete button (with a confirmation prompt) on each Job in the dashboard panel, plus a new `kubernetes.delete_job` service for automations. Deleting a Job also cleans up the pods it created.

**See *why* a pod is unhealthy.** Pod sensors now expose the reason behind a problem instead of just a status — the container's waiting reason (e.g. `CrashLoopBackOff`, `ImagePullBackOff`), its termination reason and exit code, the *previous* run's termination reason (so a pod that was OOM-killed and then recovered is still visible), and the scheduling reason for pods stuck in *Pending*. A roll-up `problem` / `problem_reason` attribute lets you alert on "this pod is genuinely broken" in a single automation.

**More reliable live updates.** The experimental Watch API now reconnects with jittered exponential backoff and raises a Home Assistant *Repair* if the connection keeps failing — so a degraded real-time feed surfaces clearly instead of silently falling back to polling.

### Fixes & improvements

* The cluster-events option is now a proper dropdown, and the watch/event Repair message and recurring-event behaviour read more clearly.
* Watch *Repair* issues are tracked per resource **and** namespace, so one namespace reconnecting no longer hides another that's still failing.
* Replaced a deprecated `asyncio` call to stay compatible with current Python and Home Assistant releases.
* Internal logging and test tidy-ups.

> **Upgrading — RBAC:** the two headline features need a little extra access — reading `events` (for the Cluster events entity) and `delete` on `jobs` (for deleting Jobs). If you deploy the bundled **full** RBAC manifest you already have both; minimal or custom manifests need updating to use these features. Everything else works as before.

## [1.3.5](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.4...v1.3.5) (2026-06-13)


### Bug Fixes

* bracket bare IPv6 host literals when building URLs ([#264](https://github.com/tibuntu/homeassistant-kubernetes/issues/264)) ([9dc4a6a](https://github.com/tibuntu/homeassistant-kubernetes/commit/9dc4a6a4420ed35d52b29872a9ebcfd2065ac7a7))
* **ssl:** honor ca_cert in aiohttp API calls ([#265](https://github.com/tibuntu/homeassistant-kubernetes/issues/265)) ([eaa76d5](https://github.com/tibuntu/homeassistant-kubernetes/commit/eaa76d511f16c094e72891c2fbf3da089b04a087))
* **ssl:** route test_authentication fallback through shared SSL param ([49861f1](https://github.com/tibuntu/homeassistant-kubernetes/commit/49861f163894b82efea750cd0eda96f3cadb31d7))

## [1.3.4](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.3...v1.3.4) (2026-06-07)


### Bug Fixes

* **deps:** update dependency kubernetes to v36.0.2 ([14cee87](https://github.com/tibuntu/homeassistant-kubernetes/commit/14cee87066e25eae0c2b08ef15af5113089bcc4c))

## [1.3.3](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.2...v1.3.3) (2026-05-31)


### Bug Fixes

* **deps:** update dependency kubernetes to v36.0.1 ([f11de48](https://github.com/tibuntu/homeassistant-kubernetes/commit/f11de4885d4732d06c70d12129406ba3c9526f13))

## [1.3.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.1...v1.3.2) (2026-05-21)


### Bug Fixes

* **deps-frontend:** update dependency lit to ^3.3.3 ([d54d227](https://github.com/tibuntu/homeassistant-kubernetes/commit/d54d22765ef3520732e50ab92a867763de6ba25e))
* **deps:** update dependency kubernetes to v36 ([5fd00a5](https://github.com/tibuntu/homeassistant-kubernetes/commit/5fd00a54f98367c262ea7a977e25490590d4657d))
* **deps:** update dependency mypy to v2.1.0 ([0272d41](https://github.com/tibuntu/homeassistant-kubernetes/commit/0272d4114c8e3ad2b0021ae8dde2fddaf8007e69))
* **deps:** update pre-commit hook pre-commit/mirrors-mypy to v2.1.0 ([2e2c5cd](https://github.com/tibuntu/homeassistant-kubernetes/commit/2e2c5cdfa732517eb5fb752cb3cc809135dd1064))

## [1.3.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.3.0...v1.3.1) (2026-05-10)


### Bug Fixes

* **deps-frontend:** lock file maintenance ([a5568b9](https://github.com/tibuntu/homeassistant-kubernetes/commit/a5568b9d4a63359488d703b70e94343a12a42a3a))
* ensure release-please bumps all versions in the frontend package-log.json ([db9a4cf](https://github.com/tibuntu/homeassistant-kubernetes/commit/db9a4cf156464d7cb17db0fbc3c86ed2ae44ffd8))

## [1.3.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.2.4...v1.3.0) (2026-05-10)


### Features

* add HA diagnostics platform ([2a54de6](https://github.com/tibuntu/homeassistant-kubernetes/commit/2a54de652a5a090bbbd78b1635c37e5d5adf5181))
* add HA system_health platform ([5b08a85](https://github.com/tibuntu/homeassistant-kubernetes/commit/5b08a859db98f0599079dd4d1aa043c015471403))
* in-cluster ServiceAccount support (auto-fill + runtime refresh) ([9851077](https://github.com/tibuntu/homeassistant-kubernetes/commit/9851077fe58e3659311e9a50526c00a63d5c38a9))
* surface silent failures as repair issues ([3433492](https://github.com/tibuntu/homeassistant-kubernetes/commit/3433492e6a0dc3319997c409e0d9ffe19a5bb69d))


### Bug Fixes

* **deps-frontend:** lock file maintenance ([f500804](https://github.com/tibuntu/homeassistant-kubernetes/commit/f500804e676de6c96e42a4d639cd97e98be2dd5b))
* **deps-frontend:** update dependency vite to v8.0.11 ([0e64150](https://github.com/tibuntu/homeassistant-kubernetes/commit/0e64150dbb8c20731668254b9612f7755ae08e90))
* **deps-frontend:** update frontend dependencies ([16025f2](https://github.com/tibuntu/homeassistant-kubernetes/commit/16025f2dc96ef2bf6b0d312e2011deba5f86e6c8))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.330 ([9dda894](https://github.com/tibuntu/homeassistant-kubernetes/commit/9dda894229bd1b3703ae9174c8f64f44ae5a5006))
* **deps:** update mypy to v2 ([8fdb4e4](https://github.com/tibuntu/homeassistant-kubernetes/commit/8fdb4e41534d93599b9af7dd6ba680cc108f3ce8))

## [1.2.4](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.2.3...v1.2.4) (2026-05-05)


### Bug Fixes

* **deps-frontend:** lock file maintenance ([d82cc2a](https://github.com/tibuntu/homeassistant-kubernetes/commit/d82cc2a089bdf60c3e388a071a0e5c7abdeaa961))
* **deps-frontend:** lock file maintenance ([1b331b6](https://github.com/tibuntu/homeassistant-kubernetes/commit/1b331b65ae70b9f7247025d67c423f4c0d036092))
* **deps-frontend:** update frontend dependencies to v8.59.2 ([9d3e365](https://github.com/tibuntu/homeassistant-kubernetes/commit/9d3e365eb7091aaf1fe55bf444e586e87a354ad7))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.327 ([4dda98a](https://github.com/tibuntu/homeassistant-kubernetes/commit/4dda98ad17ec231148155938ede86a57da2b4c9e))

## [1.2.3](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.2.2...v1.2.3) (2026-05-02)


### Bug Fixes

* **deps-frontend:** lock file maintenance ([645da82](https://github.com/tibuntu/homeassistant-kubernetes/commit/645da82a9fb7a79b026b9ba4df46179a7e6c7960))
* **deps-frontend:** update dependency eslint to v10.3.0 ([7873dc4](https://github.com/tibuntu/homeassistant-kubernetes/commit/7873dc4dc4ce7dd82b4a1a0e04bfa8e9621aa142))

## [1.2.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.2.1...v1.2.2) (2026-05-01)


### Bug Fixes

* **deps-frontend:** lock file maintenance ([83465c4](https://github.com/tibuntu/homeassistant-kubernetes/commit/83465c4d08b7beed5a9248ed0633d0d8641c5e55))
* **deps-frontend:** update frontend dependencies to v8.59.1 ([5b6c928](https://github.com/tibuntu/homeassistant-kubernetes/commit/5b6c928e6fad8b2ef2be59cd0360dd42dfcc05dc))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.326 ([de74ed2](https://github.com/tibuntu/homeassistant-kubernetes/commit/de74ed2d640262db35e24da70f4030ac11d5ce44))
* **Renovate:** ensure dependency updates trigger releases ([94f4274](https://github.com/tibuntu/homeassistant-kubernetes/commit/94f42745953e62f4f3e7f1fa00060d9fa619759a))

## [1.2.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.2.0...v1.2.1) (2026-04-06)


### Bug Fixes

* **frontend:** exclude cronjobs from degraded status filter ([f9a2045](https://github.com/tibuntu/homeassistant-kubernetes/commit/f9a2045ccda69dccc3d2d61892a72b34d9811369))

## [1.2.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.1.2...v1.2.0) (2026-04-04)


### Features

* add rollout restart for deployments, statefulsets, and daemonsets ([1d913b1](https://github.com/tibuntu/homeassistant-kubernetes/commit/1d913b1c1c5323d3ec301521630e766a3fa19171))

## [1.1.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.1.1...v1.1.2) (2026-03-27)


### Bug Fixes

* **deps:** group pytest-cov with homeassistant dependencies in Renovate ([675d420](https://github.com/tibuntu/homeassistant-kubernetes/commit/675d420681f7d8e60bd4e7ccca4022874d62805b))
* **deps:** group typescript with typescript-eslint in Renovate ([1001445](https://github.com/tibuntu/homeassistant-kubernetes/commit/10014454b2d15a8a2d0c7f4512d5ada6ea2528ed))
* **deps:** use npm install in Renovate postUpgradeTasks for lock file sync ([4c862f8](https://github.com/tibuntu/homeassistant-kubernetes/commit/4c862f8f84e8b9fde95cf5da340d329f852c1a9f))


### Other

* **deps-frontend:** update dependency vite to v8.0.2 ([22683f2](https://github.com/tibuntu/homeassistant-kubernetes/commit/22683f213e7561006f16e538300ecf948e528b0a))
* **deps-frontend:** update dependency vite to v8.0.3 ([7145dca](https://github.com/tibuntu/homeassistant-kubernetes/commit/7145dcae2d73e839b7c06fd69c140dd726d45e9a))
* **deps-frontend:** update frontend dependencies to v8.57.2 ([e3c9eba](https://github.com/tibuntu/homeassistant-kubernetes/commit/e3c9eba2be96b2f4f777ee5a88dd8a5fad84227b))
* **deps:** update actions/deploy-pages action to v5 ([746fed9](https://github.com/tibuntu/homeassistant-kubernetes/commit/746fed96823cafc7093532301286575a77b94ab1))
* **deps:** update codecov/codecov-action action to v6 ([f340f72](https://github.com/tibuntu/homeassistant-kubernetes/commit/f340f72532745db6254952ad46efdbb936ed189c))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.320 ([b314d15](https://github.com/tibuntu/homeassistant-kubernetes/commit/b314d15443dd22be85b9f482e68706bcf7e297b2))
* **deps:** update dependency ruff to v0.15.8 ([8a86a20](https://github.com/tibuntu/homeassistant-kubernetes/commit/8a86a20340fd9e84fea5b6dced58b52eed9eba69))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.15.8 ([ac7c785](https://github.com/tibuntu/homeassistant-kubernetes/commit/ac7c785a4d94fc77d0eb6cd6b513d8b980db7225))

## [1.1.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.1.0...v1.1.1) (2026-03-21)


### Bug Fixes

* ensure delete button column is visible in pods table ([535f8b5](https://github.com/tibuntu/homeassistant-kubernetes/commit/535f8b5297fa28b8ba1121e5c7fba8de43ca34a9))

## [1.1.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v1.0.0...v1.1.0) (2026-03-21)


### Features

* add pod deletion from sidebar panel ([bb2baeb](https://github.com/tibuntu/homeassistant-kubernetes/commit/bb2baeb758089ad28d7d85f241a3939584fb1346))


### Other

* **deps-frontend:** update frontend dependencies ([0b92458](https://github.com/tibuntu/homeassistant-kubernetes/commit/0b92458b79df86ab174ccef53d2723e84b8f67c1))
* **deps-frontend:** update frontend dependencies to v8.57.1 ([fedbb82](https://github.com/tibuntu/homeassistant-kubernetes/commit/fedbb82e39abad54f9117e76766a834e6e6592f4))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.318 ([f3d7385](https://github.com/tibuntu/homeassistant-kubernetes/commit/f3d73858bb81a49d0f2a5a6beef14d2ec2ecd93a))
* **deps:** update dependency pytest-homeassistant-custom-component to v0.13.319 ([13f8465](https://github.com/tibuntu/homeassistant-kubernetes/commit/13f8465a63d20a4fc79c7837530e42fd214d1e80))
* **deps:** update ruff to v0.15.7 ([1da97f6](https://github.com/tibuntu/homeassistant-kubernetes/commit/1da97f602349579f892dc61ee990227e814886f8))
* update .gitignore ([16b6e83](https://github.com/tibuntu/homeassistant-kubernetes/commit/16b6e8315ff6563eb0df13cfd6b9285a800cc80a))

## [1.0.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.12.0...v1.0.0) (2026-03-14)


### Features

* add dynamic node discovery for binary sensors ([bf2858d](https://github.com/tibuntu/homeassistant-kubernetes/commit/bf2858dabf8a4c4b29996f6025480ef0493d3fe0))


### Bug Fixes

* add data lock to coordinator to prevent watch/poll race condition ([53e3c42](https://github.com/tibuntu/homeassistant-kubernetes/commit/53e3c429b71f7cf341a5839304968085f450ed82))
* add missing daemonset prefix handler in entity cleanup ([40f19a8](https://github.com/tibuntu/homeassistant-kubernetes/commit/40f19a88bad3c40bb63f649862ebae02225e5997))
* change SSL verification default to True for secure-by-default behavior ([e338ff0](https://github.com/tibuntu/homeassistant-kubernetes/commit/e338ff0bb3ef5966d5bce381f9b020c3ed92b67c))
* guard against None coordinator.data in sensor setup ([04cef70](https://github.com/tibuntu/homeassistant-kubernetes/commit/04cef705d6d212205093e35969bf38195678fe50))
* remove redundant coordinator refresh in sensor and binary_sensor setup ([a4126d2](https://github.com/tibuntu/homeassistant-kubernetes/commit/a4126d290157516abd027851bd02710d9e98faaa))
* return None instead of 0.0 when workload metrics are unavailable ([c2745f8](https://github.com/tibuntu/homeassistant-kubernetes/commit/c2745f87f156168fae2a299f5be65db1637b1419))


### Documentation

* add license, tests, coverage, release, and ko-fi badges to README ([3a10b32](https://github.com/tibuntu/homeassistant-kubernetes/commit/3a10b3210f6cfd538e10b299f1703bf8c6b3d2ab))
* update CLAUDE.md for coordinator data lock and switch refactoring ([da87c8f](https://github.com/tibuntu/homeassistant-kubernetes/commit/da87c8f1ade2d6351f651fccd56ac2a3d8c525de))
* update CLAUDE.md for kubernetes_client, services, and config_flow refactoring ([aba6b55](https://github.com/tibuntu/homeassistant-kubernetes/commit/aba6b55bdab4eb776b962737f675396b906918c5))


### Other

* add generic fetch infrastructure in kubernetes_client.py ([1bded64](https://github.com/tibuntu/homeassistant-kubernetes/commit/1bded64fea5e83385c40c1189da2e58458d05ced))
* add tests for coordinator watch loop, populate, and apply_watch_event ([7246057](https://github.com/tibuntu/homeassistant-kubernetes/commit/72460577b448391d357b1d1b39d54ec7a73ef41f))
* add tests for CronJob switch suspend/resume/update operations ([391772f](https://github.com/tibuntu/homeassistant-kubernetes/commit/391772f332f46f9d17daf53c2eec481a44b96fa8))
* add thread-safe lazy import in config_flow.py ([a7f0a30](https://github.com/tibuntu/homeassistant-kubernetes/commit/a7f0a3070cb8f8acda75c68055bd39cc8ebe62eb))
* consolidate deployment and statefulset switch classes into parameterized base ([6bfe74f](https://github.com/tibuntu/homeassistant-kubernetes/commit/6bfe74f6e247fa97250e1af79a954e6f35c22c52))
* **deps-frontend:** update dependency vite to v8 ([132debf](https://github.com/tibuntu/homeassistant-kubernetes/commit/132debff3bf1a3512523889551fe8baf588b982f))
* **deps-frontend:** update frontend dependencies to v8.57.0 ([176cac0](https://github.com/tibuntu/homeassistant-kubernetes/commit/176cac07b5e6f6ddef5fd0a658d13bad5c5fa8bb))
* **deps:** update ruff to v0.15.6 ([69f3349](https://github.com/tibuntu/homeassistant-kubernetes/commit/69f334914276849335014c4b15d193fd3b18d0b5))
* improve test coverage across all modules for &gt;90% target ([edc4eb2](https://github.com/tibuntu/homeassistant-kubernetes/commit/edc4eb2f9f0abb564d341f46d2953ef123a18852))
* move test_kubernetes_client.py to tests/unit/ ([b3f4acc](https://github.com/tibuntu/homeassistant-kubernetes/commit/b3f4accc1a6f2f4eb5f023e86d3756c86ef2d5e1))
* release 1.0.0 ([d97abfa](https://github.com/tibuntu/homeassistant-kubernetes/commit/d97abfa0eadb23b9d8bbcfa892ec019bd67b6a8f))
* replace fragile unique_id parsing with set-based lookup in entity cleanup ([64e4eb2](https://github.com/tibuntu/homeassistant-kubernetes/commit/64e4eb2f12d785029246e60797a8bcd227b9b8ad))
* simplify workload extraction in services.py ([9f9d056](https://github.com/tibuntu/homeassistant-kubernetes/commit/9f9d0562d137b624030ed35a2250f17d8a0c565f))

## [0.12.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.11.0...v0.12.0) (2026-03-07)


### Features

* add real-time node CPU/memory usage to sidebar panel ([9dd0f01](https://github.com/tibuntu/homeassistant-kubernetes/commit/9dd0f01895634f996d750870e7486b4e39691764))


### Bug Fixes

* **frontend:** type hass as HomeAssistant instead of any ([#124](https://github.com/tibuntu/homeassistant-kubernetes/issues/124)) ([178202c](https://github.com/tibuntu/homeassistant-kubernetes/commit/178202cf2025f6641519e6b6f87d4148bf11d530))
* prevent duplicate entity registration on coordinator updates ([7b49b43](https://github.com/tibuntu/homeassistant-kubernetes/commit/7b49b43186424ef3ebc80398d3471119c276f9cb))
* reuse coordinator's KubernetesClient in service handlers ([#135](https://github.com/tibuntu/homeassistant-kubernetes/issues/135)) ([504d8a1](https://github.com/tibuntu/homeassistant-kubernetes/commit/504d8a15c186ddfc10f94abcae52cc9012360f0f))


### Documentation

* document future test directory structure and update migration status ([6f26a62](https://github.com/tibuntu/homeassistant-kubernetes/commit/6f26a62c1eb18adf8406ec1c41925e029f8b604e))


### Other

* add pytest-homeassistant-custom-component and clean up conftest ([3b93b3a](https://github.com/tibuntu/homeassistant-kubernetes/commit/3b93b3ad38b51b903f5368a066a60a1287233551)), closes [#116](https://github.com/tibuntu/homeassistant-kubernetes/issues/116)
* **deps:** drop redundant pytest pin ([f643634](https://github.com/tibuntu/homeassistant-kubernetes/commit/f6436347f6cb0e0a320180e0dd81d9c2a9e5bc14))
* **deps:** update actions/cache action to v5 ([daba3fb](https://github.com/tibuntu/homeassistant-kubernetes/commit/daba3fb62f0e8e048368165e1d8d3b7a814a5ba9))
* migrate entity platform tests to real HA fixtures ([#120](https://github.com/tibuntu/homeassistant-kubernetes/issues/120)) ([6eb2fee](https://github.com/tibuntu/homeassistant-kubernetes/commit/6eb2fee60496419d1e2c438f3b67ed73e1793b98))
* migrate test_config_flow.py to real HA config flow fixtures ([80d808e](https://github.com/tibuntu/homeassistant-kubernetes/commit/80d808e1c575da609378c9b8af82d4dc9e4883ea)), closes [#118](https://github.com/tibuntu/homeassistant-kubernetes/issues/118)
* migrate test_coordinator.py and test_services.py to real HA fixtures ([5d60568](https://github.com/tibuntu/homeassistant-kubernetes/commit/5d605685fef1117b0bb8b6f86dae1918e198ae86))
* migrate test_init.py and test_device.py to real HA fixtures ([19a0dc5](https://github.com/tibuntu/homeassistant-kubernetes/commit/19a0dc58b9ac049989c8cd93dc24209c430aa5d9)), closes [#117](https://github.com/tibuntu/homeassistant-kubernetes/issues/117)

## [0.11.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.10.0...v0.11.0) (2026-03-07)


### Features

* add WebSocket API and sidebar panel with overview tab ([132fea3](https://github.com/tibuntu/homeassistant-kubernetes/commit/132fea34872026f70c38d19414100c827ca43eee)), closes [#112](https://github.com/tibuntu/homeassistant-kubernetes/issues/112)
* **panel:** add nodes and pods tabs ([38a578a](https://github.com/tibuntu/homeassistant-kubernetes/commit/38a578a993ec381605779f92e01bd0c2720ab764)), closes [#112](https://github.com/tibuntu/homeassistant-kubernetes/issues/112)
* **panel:** add settings tab and enable_panel toggle ([a7e5a88](https://github.com/tibuntu/homeassistant-kubernetes/commit/a7e5a88ae50d73a32668d5b5ef2ce651000563b6)), closes [#112](https://github.com/tibuntu/homeassistant-kubernetes/issues/112)
* **panel:** add workloads tab with management controls ([512edcd](https://github.com/tibuntu/homeassistant-kubernetes/commit/512edcdefe668d1756f0fed7a619378c73d54eb8)), closes [#112](https://github.com/tibuntu/homeassistant-kubernetes/issues/112)


### Bug Fixes

* **panel:** polish UI, fix timestamps, and address review feedback ([343e936](https://github.com/tibuntu/homeassistant-kubernetes/commit/343e9362f0d072bbde2fa3bd6d686073418d9f7e)), closes [#112](https://github.com/tibuntu/homeassistant-kubernetes/issues/112)


### Other

* **deps-frontend:** update dependency eslint to v9.39.4 ([#125](https://github.com/tibuntu/homeassistant-kubernetes/issues/125)) ([1b6a047](https://github.com/tibuntu/homeassistant-kubernetes/commit/1b6a0478b213f99a106e96e0e5965cda165f6807))
* **deps-frontend:** update frontend dependencies ([ce75f27](https://github.com/tibuntu/homeassistant-kubernetes/commit/ce75f273334a5145bf8250658cc1220b713cecee))
* **deps:** update actions/setup-node action to v6 ([ab9f9ae](https://github.com/tibuntu/homeassistant-kubernetes/commit/ab9f9ae54b59a6279a49a87349dd2164574f2e00))
* **deps:** update dependency homeassistant to v2026.3.1 ([95f5290](https://github.com/tibuntu/homeassistant-kubernetes/commit/95f529070c5e795521612d95bdd2d99a1a29a360))
* **deps:** update dependency node to v24 ([88e1440](https://github.com/tibuntu/homeassistant-kubernetes/commit/88e1440398ecad22e2af9e0c1f15e9a550bc96b8))
* **deps:** update ruff to v0.15.5 ([#121](https://github.com/tibuntu/homeassistant-kubernetes/issues/121)) ([f6a71c1](https://github.com/tibuntu/homeassistant-kubernetes/commit/f6a71c1ef96640ceeed16d257fa7b19fca9e5bb0))
* **frontend:** rebuild panel bundle with vite 7.3.1 ([31a1f01](https://github.com/tibuntu/homeassistant-kubernetes/commit/31a1f012c06ab9f174cdbc8ac39ad3a08de90892))

## [0.10.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.9.0...v0.10.0) (2026-03-02)


### Features

* add experimental Watch API with opt-in options flow ([55e1528](https://github.com/tibuntu/homeassistant-kubernetes/commit/55e1528483d50213aa7c724ad81f01a2203b6fdd))
* add reconfigure flow for modifying existing integration entries ([82f4d4b](https://github.com/tibuntu/homeassistant-kubernetes/commit/82f4d4b20f6b8363655861c8cd9d5fbc8411615c))


### Bug Fixes

* **devcontainer:** replace default_config with individual components in devcontainer ([5cdc802](https://github.com/tibuntu/homeassistant-kubernetes/commit/5cdc80241b416b18bb9fdeb0a2bb37392c25395b))
* **tests:** resolve options flow and coordinator test fixtures ([6743343](https://github.com/tibuntu/homeassistant-kubernetes/commit/6743343152506cecb1c0ed6e1dc916529dc0c858))


### Other

* add Watch API coverage ([ac90d46](https://github.com/tibuntu/homeassistant-kubernetes/commit/ac90d46cdb93bf455778d4b0e2b72be7807b0534))
* **deps:** update ruff to v0.15.4 ([#108](https://github.com/tibuntu/homeassistant-kubernetes/issues/108)) ([6fbb137](https://github.com/tibuntu/homeassistant-kubernetes/commit/6fbb1379541512d08647d3387d9de9a554d999c6))
* restructure manifests and update docs ([ac13d41](https://github.com/tibuntu/homeassistant-kubernetes/commit/ac13d413a8d74af27092d0e5e2c3fff620aa1b72))

## [0.9.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.8.0...v0.9.0) (2026-02-26)


### Features

* add individual CronJob status sensors ([f37814a](https://github.com/tibuntu/homeassistant-kubernetes/commit/f37814a386a1607738e41df8cdb3eecb70c49939)), closes [#99](https://github.com/tibuntu/homeassistant-kubernetes/issues/99)
* add Kubernetes Jobs monitoring ([543384f](https://github.com/tibuntu/homeassistant-kubernetes/commit/543384f64cf4dcf37e22ad45d6930d515c9b6e0c)), closes [#100](https://github.com/tibuntu/homeassistant-kubernetes/issues/100)
* add node condition binary sensors ([2c35999](https://github.com/tibuntu/homeassistant-kubernetes/commit/2c359991149268b23696ce5a03cbf119d4b70c6e)), closes [#101](https://github.com/tibuntu/homeassistant-kubernetes/issues/101)


### Other

* boost coverage to 80% threshold ([e7bef57](https://github.com/tibuntu/homeassistant-kubernetes/commit/e7bef5783c7b26ba06bbfb734938106eb3e0dc97))
* **deps:** fix pre-commit hook grouping for ruff, mypy and bandit ([a4808cd](https://github.com/tibuntu/homeassistant-kubernetes/commit/a4808cdd589f27064496f9d2d3d9d1ddaaf8aa97))
* **deps:** group ruff pip and pre-commit updates together ([725faa9](https://github.com/tibuntu/homeassistant-kubernetes/commit/725faa99248712dd965bc4ea7ba66d36153cd1f1))
* **deps:** update dependency bandit to v1.9.4 ([#103](https://github.com/tibuntu/homeassistant-kubernetes/issues/103)) ([6a654be](https://github.com/tibuntu/homeassistant-kubernetes/commit/6a654be8ffc6dc7c0377335080e1e2f7bc24824f))
* **deps:** update dependency ruff to v0.15.3 ([54a6431](https://github.com/tibuntu/homeassistant-kubernetes/commit/54a643114d4236f1249bfa0b82b129049c798c4f))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.15.3 ([#106](https://github.com/tibuntu/homeassistant-kubernetes/issues/106)) ([b9bb934](https://github.com/tibuntu/homeassistant-kubernetes/commit/b9bb9341376e820eca8d287c47523add8a9be434))
* **deps:** update pre-commit hook pycqa/bandit to v1.9.4 ([#104](https://github.com/tibuntu/homeassistant-kubernetes/issues/104)) ([74af939](https://github.com/tibuntu/homeassistant-kubernetes/commit/74af939ec371cda5ca138079714748c74c0b11a5))
* **docs:** migrate from mkdocs to zensical ([6d28093](https://github.com/tibuntu/homeassistant-kubernetes/commit/6d2809302e41d3215262630b648ec69e0287ca0e))

## [0.8.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.7.2...v0.8.0) (2026-02-22)


### Features

* add CPU and memory usage sensors for deployments and statefulsets ([5219a5b](https://github.com/tibuntu/homeassistant-kubernetes/commit/5219a5b7b7b43387044901e29955e9d7360dc5d2))
* add individual DaemonSet status sensors ([71b05bd](https://github.com/tibuntu/homeassistant-kubernetes/commit/71b05bd181f3b1d7c5e96c78a9e4ecc7bd82f787))
* add readiness status sensors for deployments and statefulsets ([be8bf2c](https://github.com/tibuntu/homeassistant-kubernetes/commit/be8bf2c56b7d4a671abd60e4e79c0d82ff1d7897))


### Bug Fixes

* resolve all mypy type errors ([04a189f](https://github.com/tibuntu/homeassistant-kubernetes/commit/04a189f91a3f176ed1baf67a65ea5863fc015671))


### Documentation

* add missing pages to navigation ([e904be3](https://github.com/tibuntu/homeassistant-kubernetes/commit/e904be3d5a4013f355e67712e4bb6ba8e8c6e728))
* clean up README ([1118f9d](https://github.com/tibuntu/homeassistant-kubernetes/commit/1118f9d4225772a6e2f21e933c1d5dccc3cd16d8))


### Other

* add instruction to auto-update CLAUDE.md ([a0be942](https://github.com/tibuntu/homeassistant-kubernetes/commit/a0be942881324298c3a44850a1a94cb86be6d256))
* add test coverage instruction to CLAUDE.md ([5fb885b](https://github.com/tibuntu/homeassistant-kubernetes/commit/5fb885b05a1d3573bf9cbd8989a0eb26044a99d5))
* add version management and documentation instructions ([f42c587](https://github.com/tibuntu/homeassistant-kubernetes/commit/f42c5873132d706a9eec4eb902c5206da69bb693))
* **config:** enable pre-commit manager, group updates ([ae956ee](https://github.com/tibuntu/homeassistant-kubernetes/commit/ae956ee5f5377bddbd651a17e16c92bfdee97761))
* **deps:** align kubernetes version with manifest.json ([56eb90c](https://github.com/tibuntu/homeassistant-kubernetes/commit/56eb90c6b4ac41b83684f5bcaf07f271a15e9879))
* **deps:** update dependency homeassistant to v2026.2.3 ([3f335f5](https://github.com/tibuntu/homeassistant-kubernetes/commit/3f335f5303e0363b1e567e03a17b69a2c19907a6))
* **deps:** update pre-commit hook pre-commit/pre-commit-hooks to v6 ([bbb92f2](https://github.com/tibuntu/homeassistant-kubernetes/commit/bbb92f2e03f6300b0c6b4dd841572c5833f3007d))
* **deps:** update pre-commit hooks ([58e4e53](https://github.com/tibuntu/homeassistant-kubernetes/commit/58e4e53365425717e9db710b9a8f90a16bd98db5))
* remove unused flake8 config ([79cae7d](https://github.com/tibuntu/homeassistant-kubernetes/commit/79cae7d0678f643e90b19bddc6f411833b1f8d7b))
* **Renovate:** automerge patch updates from pyproject.toml ([e861914](https://github.com/tibuntu/homeassistant-kubernetes/commit/e8619144e678bdd51a758d03e5e47a0599825dd5))
* **Renovate:** enforce build(deps) prefix for pyproject.toml updates ([4173c40](https://github.com/tibuntu/homeassistant-kubernetes/commit/4173c40b83fbd34aa1138c5c5055cee92348e816))

## [0.7.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.7.1...v0.7.2) (2026-02-20)


### Bug Fixes

* **deps:** update dependency bandit to v1.9.3 ([48fdc5f](https://github.com/tibuntu/homeassistant-kubernetes/commit/48fdc5f4297637bfd599ea387158e5d883ec9ea9))
* **deps:** update dependency mkdocs-material to v9.7.2 ([2a1b047](https://github.com/tibuntu/homeassistant-kubernetes/commit/2a1b047c38ffca2214d58d32341f649ade741345))
* **deps:** update dependency mypy to v1.19.1 ([ab80cf4](https://github.com/tibuntu/homeassistant-kubernetes/commit/ab80cf4a69b79946c84f22e061a7bb9e8ace4a5a))
* **deps:** update dependency pre-commit to v4.5.1 ([2569c61](https://github.com/tibuntu/homeassistant-kubernetes/commit/2569c6190f41e18f990cebb1f26cbf71eb6bd890))
* **deps:** update dependency pytest to v8.4.2 ([3abac7d](https://github.com/tibuntu/homeassistant-kubernetes/commit/3abac7d6d15462acaa29b21d8d21f9b65d5728b1))
* **deps:** update dependency pytest to v9 ([5aab780](https://github.com/tibuntu/homeassistant-kubernetes/commit/5aab78067fc730df572f777dd1a9f1900de00815))
* **deps:** update dependency pytest-asyncio to v1.3.0 ([18d8b08](https://github.com/tibuntu/homeassistant-kubernetes/commit/18d8b084974f4f5cb70de0910a047076d6a7c0e9))
* **deps:** update dependency pytest-cov to v7 ([9d8d33b](https://github.com/tibuntu/homeassistant-kubernetes/commit/9d8d33bb191eaab0b3b776fc52b787f43bbe9147))
* **deps:** update dependency ruff to v0.15.2 ([7ae996a](https://github.com/tibuntu/homeassistant-kubernetes/commit/7ae996a7bf8d04b155674452d070b5f016a39143))


### Other

* add .claude/ to gitignore ([4a2c3fa](https://github.com/tibuntu/homeassistant-kubernetes/commit/4a2c3fab56815a7586fb3d19bb142f6172302f4a))
* **ci:** add Claude PR Assistant workflow ([3be7e9c](https://github.com/tibuntu/homeassistant-kubernetes/commit/3be7e9c87702ad46af9a219c470cc689474ef722))
* **ci:** only trigger claude on-demand and with specific permissions ([91eca28](https://github.com/tibuntu/homeassistant-kubernetes/commit/91eca2893e61b7f747a82c90840a9895babd958e))
* **config:** migrate config renovate.json ([729800f](https://github.com/tibuntu/homeassistant-kubernetes/commit/729800f2a7227817c839b5ecb402639a3d5cc42c))
* **deps:** update actions/checkout action to v6 ([cb5c4a9](https://github.com/tibuntu/homeassistant-kubernetes/commit/cb5c4a9a20be13118dcd89ef5777f5fbe9d36b1b))
* **deps:** update dependency kubernetes to v35 ([3f47940](https://github.com/tibuntu/homeassistant-kubernetes/commit/3f4794024fde804169652ec4d54b7d25b32604dd))
* migrate to ruff, clean up dependencies, and improve Renovate tracking ([a868b68](https://github.com/tibuntu/homeassistant-kubernetes/commit/a868b68c966ee44c351c0c5256a8ac6fa9caaba9))
* **Renovate:** do not longer create fix commits for any kind of updates ([3972f58](https://github.com/tibuntu/homeassistant-kubernetes/commit/3972f58709acba56bc5320a5ccdd742d3de16adc))

## [0.7.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.7.0...v0.7.1) (2026-02-11)


### Bug Fixes

* service data not being parsed and thus called correctly selecting multiple workloads ([7ff332b](https://github.com/tibuntu/homeassistant-kubernetes/commit/7ff332b0a45d6495e8772dab7efedf868cf3d97a))


### Documentation

* update README to improve contribution section ([0f43109](https://github.com/tibuntu/homeassistant-kubernetes/commit/0f43109476305b4165980497b4724d26bd7bd410))


### Other

* add test for service calls with multiple entities (workloads) ([cbf6511](https://github.com/tibuntu/homeassistant-kubernetes/commit/cbf6511c71bddfbeab7fec0b156fbe99969b1ce6))

## [0.7.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.6.0...v0.7.0) (2026-01-02)


### Features

* enhance integration setup process ([8a3a93c](https://github.com/tibuntu/homeassistant-kubernetes/commit/8a3a93c2b90a90ceff69685ce2f610e34ae71699)), closes [#71](https://github.com/tibuntu/homeassistant-kubernetes/issues/71)
* ensure consistency in workload type attribute usage across components ([a9dd208](https://github.com/tibuntu/homeassistant-kubernetes/commit/a9dd208058eb86e7d5837b2167f25f2935199d98))
* group all entities, sensors, etc. by devices wich represent k8s clusters and their namespaces for better organization ([6dd2286](https://github.com/tibuntu/homeassistant-kubernetes/commit/6dd2286bb3e28d972e3d146c7e07f1de6fc71190)), closes [#66](https://github.com/tibuntu/homeassistant-kubernetes/issues/66)

## [0.6.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.5.0...v0.6.0) (2025-12-31)


### Features

* add counter for DaemonSets ([864e7a1](https://github.com/tibuntu/homeassistant-kubernetes/commit/864e7a1172032616af4b4007df5878dcc5a21ea6)), closes [#70](https://github.com/tibuntu/homeassistant-kubernetes/issues/70)
* add metrics support for deployments to get cpu usage & memory usage per deployment ([35267f7](https://github.com/tibuntu/homeassistant-kubernetes/commit/35267f7392a65060f52c66c80341ac2c3714a220))
* add metrics support for statefulsets (cpu and memory usage) ([44811ac](https://github.com/tibuntu/homeassistant-kubernetes/commit/44811ac4d0b6f4560b72fcf8aef3e8ab9b3e86dc))
* add pod entities support ([285211b](https://github.com/tibuntu/homeassistant-kubernetes/commit/285211b8789a9da0dc3575e826d0d608fd2d5184)), closes [#59](https://github.com/tibuntu/homeassistant-kubernetes/issues/59)


### Bug Fixes

* ensure pod metrics are fetched from all namespaces ([05f7036](https://github.com/tibuntu/homeassistant-kubernetes/commit/05f70360cd9fb012bb183fa1d9eb8ad265914a90))
* remove device_info property from Kubernetes switch entities ([c70a85d](https://github.com/tibuntu/homeassistant-kubernetes/commit/c70a85db8df05f9cc30dfd551ea6184ae0fb27e4))


### Other

* add configuration schema for Kubernetes integration ([154b924](https://github.com/tibuntu/homeassistant-kubernetes/commit/154b924f7c7737925a5966e3c06ca1d143c2c9e5))
* add daemonset counter and reflect pod icon changes ([5125967](https://github.com/tibuntu/homeassistant-kubernetes/commit/5125967ead2dc6d80a0f0c18b5c32ae5d4ddb286))
* consolidate Kubernetes service operations under a unified workload model ([80302e6](https://github.com/tibuntu/homeassistant-kubernetes/commit/80302e6823b786e0194eb981590854eb3e43af23)), closes [#61](https://github.com/tibuntu/homeassistant-kubernetes/issues/61)
* **deps:** update actions/checkout action to v6 ([aac02c6](https://github.com/tibuntu/homeassistant-kubernetes/commit/aac02c6e5805f4017f2cf26e039c262002a0bca8))
* **deps:** update dependency python to 3.14 ([23b27b1](https://github.com/tibuntu/homeassistant-kubernetes/commit/23b27b1d646451dedc4012b55f7653a7cc5f1e8d))
* **deps:** update mcr.microsoft.com/devcontainers/python docker tag to v3.14 ([267bde6](https://github.com/tibuntu/homeassistant-kubernetes/commit/267bde6c5433ee3802a367bec9f7a4d62edeab97))
* ensure pod entity tests match current sensor attributes ([a53b5c5](https://github.com/tibuntu/homeassistant-kubernetes/commit/a53b5c558fbe397a447c9f30d9b7494411ce61cb))
* reflect update to Python 3.14 ([9525c22](https://github.com/tibuntu/homeassistant-kubernetes/commit/9525c22c74ba3d356964c6eb7569d6a5505e8c50))
* remove uid and label attributes from pod entities ([bc917f2](https://github.com/tibuntu/homeassistant-kubernetes/commit/bc917f29dae152261e848be4c823923a234056db))
* use Kubernetes logo for pod entities ([727e2a5](https://github.com/tibuntu/homeassistant-kubernetes/commit/727e2a5e7a45d8368532218ca0fa24b2aee09203))

## [0.5.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.4.1...v0.5.0) (2025-10-05)


### Features

* add detailed kubernetes node information functionality ([e148276](https://github.com/tibuntu/homeassistant-kubernetes/commit/e1482762d91b6b90de45a79bcbe9ea9beb733f24))
* enhance Kubernetes sensor functionality with dynamic discovery and recovery tests ([4b597ad](https://github.com/tibuntu/homeassistant-kubernetes/commit/4b597ad1458ce9017617569f6717f81af3e8b99b))


### Bug Fixes

* streamline logging in get_nodes() and enhance type hinting ([5385488](https://github.com/tibuntu/homeassistant-kubernetes/commit/53854886e747e2065dbd9b759a02f6313db7d692))


### Documentation

* improve RBAC configuration to allow usage of manifests without cloning the repo ([52e959b](https://github.com/tibuntu/homeassistant-kubernetes/commit/52e959b443273aa0343980415a11f94ed5fd6dcd))


### Other

* add network host argument to devcontainer configuration ([764f57f](https://github.com/tibuntu/homeassistant-kubernetes/commit/764f57f934a834320d379a0aa99df46a4713c891))
* **deps:** update actions/setup-python action to v6 ([6ea39f9](https://github.com/tibuntu/homeassistant-kubernetes/commit/6ea39f9cd338569be96f3dd71ea9ef38f1f9e7fe))
* improve KubernetesNodeSensor and tests for better readability ([276bd04](https://github.com/tibuntu/homeassistant-kubernetes/commit/276bd04c41d7a064f8d7a587f9ac9065337f1155))
* remove debug logging from coordinator and sensor ([e86451e](https://github.com/tibuntu/homeassistant-kubernetes/commit/e86451e76d4986bb8065dc210e8e29aa8f10ebea))

## [0.4.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.4.0...v0.4.1) (2025-09-12)


### Bug Fixes

* restore pyproject.toml after accidental replacement ([6202d2f](https://github.com/tibuntu/homeassistant-kubernetes/commit/6202d2f664e257eaaa42c12fbaad84e17f3c7d01))


### Other

* **ci:** do not longer ignore brands category within HACS action ([0086b94](https://github.com/tibuntu/homeassistant-kubernetes/commit/0086b94ee596e5e0ffa047ae6d2c713a3680326c))
* **deps:** update dependency python to 3.13 ([2019644](https://github.com/tibuntu/homeassistant-kubernetes/commit/20196449448be4ce0683f742c59946b7fd6b90f6))
* ensure pyproject.toml is updated during releases ([5ed2d62](https://github.com/tibuntu/homeassistant-kubernetes/commit/5ed2d62c7414a3c959911213fae568a810450f14))
* revert to release please release-type python ([18f52f7](https://github.com/tibuntu/homeassistant-kubernetes/commit/18f52f715e87fd0608cded9a8c516b2862346132))

## [0.4.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.3.0...v0.4.0) (2025-08-30)


### Features

* enhance workload type validation and error handling in Kubernetes services ([a6c9901](https://github.com/tibuntu/homeassistant-kubernetes/commit/a6c9901cb754c0e8ac03142d24430e30b4e48883))


### Bug Fixes

* remove direct update logic from sensor classes and skip cleanup for count sensors ([3ab183b](https://github.com/tibuntu/homeassistant-kubernetes/commit/3ab183bfae135caf91f84da480ae3e04d24bbaa2))


### Other

* remove file parameter from codecov action in CI workflow ([90190c4](https://github.com/tibuntu/homeassistant-kubernetes/commit/90190c4d04a1ab846d506b2298f5a74e3bc5f49c))
* update release configuration to enhance changelog structure and visibility ([b38b99c](https://github.com/tibuntu/homeassistant-kubernetes/commit/b38b99c57d2f4ed882765b039df1095d0c9d4e6f))

## [0.3.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.5...v0.3.0) (2025-08-24)


### Features

* add support for CronJobs ([2151238](https://github.com/tibuntu/homeassistant-kubernetes/commit/2151238f52ed8b4bc941402e3fd884049ac9a588)), closes [#38](https://github.com/tibuntu/homeassistant-kubernetes/issues/38)


### Documentation

* simplify README.md ([ea0bd9c](https://github.com/tibuntu/homeassistant-kubernetes/commit/ea0bd9c09d2c5f07f6cd86b49aefb3b00bdd26ce))

## [0.2.5](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.4...v0.2.5) (2025-08-23)


### Bug Fixes

* improve cleanup of callbacks and services in Kubernetes integration ([d4a8737](https://github.com/tibuntu/homeassistant-kubernetes/commit/d4a87374cbee7547be412679299cc96bde74743a))

## [0.2.4](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.3...v0.2.4) (2025-08-23)


### Bug Fixes

* sensors not longer being properly exposed ([32c8cf1](https://github.com/tibuntu/homeassistant-kubernetes/commit/32c8cf1547ff918560d0269d8a5cc541adf0a4c0))

## [0.2.3](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.2...v0.2.3) (2025-08-23)


### Bug Fixes

* add async_setup function and improve domain usage in Kubernetes integration ([5463ba6](https://github.com/tibuntu/homeassistant-kubernetes/commit/5463ba69ac1edd5da676061fe12e3be84d64671e))

## [0.2.2](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.1...v0.2.2) (2025-08-17)


### Bug Fixes

* import KubernetesConfigFlow in __init__.py for proper configuration flow handling ([a3ec065](https://github.com/tibuntu/homeassistant-kubernetes/commit/a3ec06501a769a5e6b1ded962391876a4859097e))

## [0.2.1](https://github.com/tibuntu/homeassistant-kubernetes/compare/v0.2.0...v0.2.1) (2025-08-17)


### Bug Fixes

* update Kubernetes binary sensor and sensor setup to use shared coordinator and client ([7871ec0](https://github.com/tibuntu/homeassistant-kubernetes/commit/7871ec0b7015d3ded40c2fe717db0b2da9bb06b4))

## [0.2.0](https://github.com/tibuntu/homeassistant-kubernetes/compare/0.1.0...v0.2.0) (2025-08-16)

### Features

* implement automatic entity cleanup and dynamic discovery ([5ea04fa](https://github.com/tibuntu/homeassistant-kubernetes/commit/5ea04fa9e061b144085df11bf2583444f763b267))

### Bug Fixes

* **deps:** update dependency mypy to v1.17.1 ([ca3d733](https://github.com/tibuntu/homeassistant-kubernetes/commit/ca3d733192953a00a017cd434bd32e34f64e4021))
