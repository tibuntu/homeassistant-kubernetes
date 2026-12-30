# Changelog

Changes to the `homeassistant-kubernetes-rbac` Helm chart. The chart is versioned independently of the integration; `appVersion` in `Chart.yaml` names the oldest integration release it supports.

## 3.0.0

### Breaking

- **`mode: read-only` replaces `mode: minimal`.** The new mode grants everything `minimal` did, plus `watch` on every monitored resource and `list` and `watch` on `events`, so the Watch API and the Cluster Events platform work without write access. It grants nothing that can change the cluster, and no pod logs (`pods/log`), because logs can contain secrets. `mode: minimal` is rejected; upgrade with `--reset-then-reuse-values --set mode=read-only`. The plain manifests move from `manifests/minimal/` to `manifests/read-only/` and keep the object names, so applying the new set updates the existing objects. The permissions of `full` are unchanged.

## 2.1.0

### Added

- **PersistentVolumeClaims and StorageClasses.** Both roles may list `persistentvolumeclaims` (core) and `storageclasses` (`storage.k8s.io`), `full` also watch them. They feed the PersistentVolumeClaims count, the PVC Problems sensor and the panel's Storage tab. Older integration releases do not send these requests and work as before. With an integration release that does, a ServiceAccount without these rules gets the *Missing permissions* repair issue for `pvcs` and `storageclasses` until the chart is upgraded; the rest keeps working.

## 2.0.2

### Fixed

- **Renovate shows this changelog in chart update pull requests.** The chart's `sources` URL now points at the `chart/` directory, so the OCI annotation `org.opencontainers.image.source` leads Renovate to `chart/CHANGELOG.md` instead of the integration's changelog in the repository root.

## 2.0.1

### Fixed

- **A missing `mode` or `rbac` is rejected.** `--set mode=null` used to render without an error and `--set rbac=null` failed with a template nil-pointer error; `values.schema.json` now requires both keys and rejects them with a clear message.
- **Unknown `rbac.*` keys are rejected.** A typo such as `rbac.writeNamespace` (singular) used to be ignored, so `rbac.writeNamespaces` kept its cluster-wide default `["*"]`. The schema now rejects any key under `rbac` other than `create`, `writeNamespaces` and `extraRules`.
- The `values.yaml` comment no longer calls the Watch API experimental.

## 2.0.0

The chart version no longer follows the integration version. Chart versions up to 1.18.0 carried the integration's version number.

### Breaking

- **Both roles grant only the verbs the integration requests.** Removed: `update` everywhere, `get` except on `pods`, `cronjobs` and `pods/log`, the resources `replicasets`, `statefulsets/status` and `cronjobs/status`, `create` and `delete` on `cronjobs`, and the `extensions` API group. The [permission matrix](https://tibuntu.github.io/homeassistant-kubernetes/RBAC/#complete-permission-matrix) lists what remains. Needs integration 1.18.0 or newer. If you use the ServiceAccount token for anything else, check that it does not rely on a removed verb.
- **`rbac.writeNamespaces` is a required value.** `helm upgrade --reuse-values` from an earlier chart version fails with `missing property 'writeNamespaces'`; upgrade with `--reset-then-reuse-values`.

### Added

- **`rbac.writeNamespaces`** limits where `mode: full` may change resources: `["*"]` (the default, cluster-wide as before), a list of namespaces, or `[]`. See [Limiting write access to namespaces](https://tibuntu.github.io/homeassistant-kubernetes/RBAC/#limiting-write-access-to-namespaces).
