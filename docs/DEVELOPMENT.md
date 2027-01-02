# Development Guide

This document provides detailed instructions for developing and contributing to the Home Assistant Kubernetes integration.

## Prerequisites

- Python 3.14.2 or higher for the dev environment (the integration itself runs on 3.13+)
- Home Assistant 2026.4 or higher
- A Kubernetes cluster for testing (minikube, kind, or cloud-based)
- Git
- Helm — only needed when changing RBAC. Use the version pinned in `.github/workflows/helm.yaml` (`azure/setup-helm`); see [RBAC and the Helm Chart](#rbac-and-the-helm-chart)

## Development Environment Setup

### 1. Clone the Repository

```bash
git clone https://github.com/tibuntu/homeassistant-kubernetes.git
cd homeassistant-kubernetes
```

### 2. Set Up a Virtual Environment

CI installs the exact versions pinned in `uv.lock`. The quickest way to get the same environment is [uv](https://docs.astral.sh/uv/) (Python 3.14.2+, the minimum of the pinned Home Assistant):

```bash
# Create .venv and install the locked dev dependencies
uv sync --extra dev
source .venv/bin/activate
```

Without uv, a plain virtual environment works too, but it resolves the unpinned transitive dependencies afresh:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit the updated `uv.lock` — CI's `uv sync --locked` fails when the two disagree. Renovate refreshes the lock file's transitive dependencies weekly (lock file maintenance, Sundays).

Then link the integration into a Home Assistant config directory:

```bash
# Create Home Assistant config directory
mkdir -p config/custom_components
ln -sf "$(pwd)/custom_components/kubernetes" "config/custom_components/kubernetes"
```

## Project Structure

```
homeassistant-kubernetes/
├── custom_components/
│   └── kubernetes/
│       ├── __init__.py              # Main integration file (panel registration, WS setup)
│       ├── manifest.json            # Integration metadata
│       ├── config_flow.py           # Configuration flow
│       ├── const.py                 # Constants and configuration keys
│       ├── coordinator.py           # Data coordinator + entry runtime-data types
│       ├── sensor.py                # Sensor platform
│       ├── binary_sensor.py         # Binary sensor platform
│       ├── switch.py                # Switch platform (workload control)
│       ├── number.py                # Number platform (replica count)
│       ├── event.py                 # Event platform (Cluster Events, opt-in)
│       ├── alerts.py                # Alert rules shared by the alert sensors and the panel
│       ├── services.py              # HA services (scale, start, stop, restart, delete Job, cordon, uncordon, drain)
│       ├── services.yaml            # Service descriptions for the HA UI
│       ├── device.py                # Device registry management
│       ├── kubernetes_client.py     # Kubernetes API client
│       ├── metrics_parser.py        # CPU/memory quantity parsing
│       ├── websocket_api.py         # WebSocket API for the sidebar panel
│       ├── diagnostics.py           # Diagnostics download
│       ├── system_health.py         # System Health info
│       ├── quality_scale.yaml       # Status of every HA quality-scale rule
│       ├── icons.json               # Entity icons (icon translations)
│       ├── frontend/
│       │   └── kubernetes-panel.js  # Built panel JS bundle (committed)
│       └── translations/
│           ├── en.json              # Entity names, exceptions, config flow strings (source)
│           └── de.json              # German; same keys and placeholders as en.json
├── frontend/                        # Panel source (Lit + TypeScript + Vite)
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── eslint.config.js
│   ├── .prettierrc
│   ├── e2e/                         # Playwright panel tests (harness, fixtures, specs)
│   └── src/
│       ├── kubernetes-panel.ts      # Root panel element with tab navigation
│       ├── views/
│       │   ├── base-view.ts         # K8sDataView: shared load/poll/subscribe lifecycle
│       │   ├── k8s-overview.ts      # Overview tab
│       │   ├── k8s-nodes-table.ts   # Nodes tab
│       │   ├── k8s-workloads.ts     # Workloads tab
│       │   ├── k8s-pods-table.ts    # Pods tab
│       │   ├── k8s-network.ts       # Network tab
│       │   ├── k8s-events.ts        # Events tab
│       │   └── k8s-settings.ts      # Settings tab
│       ├── styles/
│       │   ├── shared.ts            # Loading/error/empty state, filter and cluster-section styles
│       │   └── actions.ts           # Round action-button + action-error banner styles
│       ├── types/
│       │   └── homeassistant.ts     # The slice of the `hass` object the panel uses
│       └── utils/
│           ├── load-ha-elements.ts  # HA element lazy loader
│           ├── nav.ts               # URL navigation and query-parameter helpers
│           └── format.ts            # Pure formatting helpers (age, relative time, errors)
├── chart/                            # Helm chart for the ServiceAccount + RBAC
│   ├── Chart.yaml
│   ├── CHANGELOG.md
│   ├── values.yaml
│   ├── values.schema.json
│   └── templates/
├── manifests/                        # Generated from chart/ — do not edit by hand
│   ├── full/
│   └── read-only/
├── scripts/
│   ├── render-manifests.sh           # chart/ → manifests/
│   └── update-k8s-support-range.sh   # Renovate hook: supported-version range in the docs
├── tests/
│   ├── conftest.py
│   ├── test_init.py
│   ├── test_websocket_api.py
│   └── ...
├── docs/
├── pyproject.toml
└── README.md
```

## RBAC and the Helm Chart

`chart/` is the **single source of truth** for the integration's RBAC. The plain manifests in `manifests/{full,read-only}/` are rendered from it and committed so the `kubectl apply -f <raw URL>` install path keeps working without Helm.

When a new feature needs a new verb or resource:

1. Add the rule to `chart/templates/clusterrole.yaml` — where a read rule reaches both modes; a rule that only serves an action goes inside `if eq .Values.mode "full"`. A `full` rule that changes a namespaced resource goes into `rbac.writeRules` in `chart/templates/_helpers.tpl` instead, so it follows `rbac.writeNamespaces`.
2. Re-render the plain manifests:

   ```bash
   scripts/render-manifests.sh
   ```

3. Commit both `chart/` and the regenerated `manifests/`.
4. Update the permission matrix in [`docs/RBAC.md`](RBAC.md#complete-permission-matrix).

Adding a new value? Add it to `chart/values.schema.json` too — Helm validates values against that schema on every `install`/`upgrade`/`lint`/`template`, which is why `mode` is an `enum` there rather than a template-level `fail` (a `fail` inside `if rbac.create` would be skipped when `rbac.create=false`).

`.github/workflows/helm.yaml` lints every variant (both modes, with and without `rbac.writeNamespaces`), asserts the schema rejections (an invalid, missing or `null` `mode`, an unknown `rbac` key, a missing `writeNamespaces`, `read-only` with named namespaces, `"*"` mixed with names, an invalid namespace name), pins that namespace names such as `null` and `123` render as quoted strings, that `rbac.writeNamespaces=[]` renders no RoleBinding or write rule and that `read-only` renders only the verbs `get`, `list` and `watch` and no subresource such as `pods/log`, and fails if `manifests/` does not match a fresh render — the same drift guard used for the committed frontend bundle. It compares with `git status --porcelain` rather than `git diff`, so a new template rendering a new (untracked) manifest is caught too. Never edit files under `manifests/` directly; the next render will overwrite them.

The workflow pins the Helm version (`azure/setup-helm`) so the rendered output is byte-stable; use the same version locally if the drift check disagrees with you.

The chart is versioned and released on its own — see [Releasing the chart](#releasing-the-chart).

### Chart internals

`chart/` is the **single source of truth** for the integration's Kubernetes RBAC — a Helm chart rendering the ServiceAccount, ClusterRole, ClusterRoleBinding, and the long-lived token Secret. `values.yaml` exposes `mode` (`full` | `read-only`), `nameOverride`, `serviceAccount.create`/`.annotations`, `tokenSecret.create`, `rbac.create`, `rbac.writeNamespaces`, and `rbac.extraRules`. `rbac.writeNamespaces` (default `["*"]`) says where `full` may change things: `["*"]` keeps every rule in the one ClusterRole (cluster-wide, the behaviour before the value existed; `"*"` must stand alone — the schema rejects a list that mixes it with names), names move the namespaced control rules into a second ClusterRole `<name>-write` that `chart/templates/rolebindings.yaml` binds with one RoleBinding of the same name per listed namespace (the ClusterRole keeps every read rule plus `patch` on `nodes`, which is cluster-scoped), `[]` grants no namespaced control. `full` and `read-only` share the read rules in `clusterrole.yaml`; `patch` on `nodes`, `get` on `cronjobs` (only sent when triggering) and the control rules are gated on `full`. Those control rules live in the named template `rbac.writeRules` in `chart/templates/_helpers.tpl`, included by `clusterrole.yaml` (for `["*"]`) or `rolebindings.yaml` (for names) — a new `full` rule on a namespaced resource goes there, never directly into `clusterrole.yaml`. The schema makes `writeNamespaces` a required key (a missing or `null` value — what `helm upgrade --reuse-values` from an older release produces — is rejected instead of silently changing permissions) and rejects `mode: read-only` with named namespaces. Plain manifests are rendered with `["*"]` only; users who want names render the chart. Every verb maps to a request the client actually sends: when a client call goes away, its verb goes too, and `get` is granted only for single-object fetches. Values are validated by `chart/values.schema.json` (Helm enforces it on every `install`/`upgrade`/`lint`/`template`) — `mode` is an `enum` there rather than a template-level `fail`, because a `fail` inside `if rbac.create` is skipped when `rbac.create=false`. Add every new value to the schema. The schema requires `mode` and `rbac` and forbids unknown keys under `rbac` (a typo such as `rbac.writeNamespace` fails instead of being ignored).

`manifests/{full,read-only}/*.yaml` are **generated** from the chart by `scripts/render-manifests.sh` and committed so the `kubectl apply -f <raw URL>` path keeps working. Never hand-edit them. `.github/workflows/helm.yaml` lints five variants (both modes, `rbac.writeNamespaces` with names and `[]`), asserts invalid values are rejected (an invalid `mode`, a `null` `mode`, an unknown `rbac` key, a `null` `writeNamespaces`, both with and without `rbac.create=false`, plus `read-only` with named namespaces, `"*"` mixed with names and an invalid namespace name), pins that namespaces such as `null`/`123` render as quoted strings in the RoleBindings and that `[]` renders no RoleBinding, `-write` object, `pods/log` or `delete`, pins that `read-only` renders only `get`, `list` and `watch` and no subresource such as `pods/log`, and fails the build if `manifests/` drifts from a fresh render — compared via `git status --porcelain`, not `git diff`, so a new template rendering a new *untracked* manifest is caught. It pins the Helm CLI version so output stays byte-stable — Renovate's built-in github-actions manager tracks that pin (the `version:` input of `azure/setup-helm`).

When adding a feature that needs a new verb or resource: edit `chart/templates/clusterrole.yaml` (a `full` rule that changes a namespaced resource goes into `rbac.writeRules` in `chart/templates/_helpers.tpl` instead, so it follows `rbac.writeNamespaces`), run `scripts/render-manifests.sh`, commit both, and update the permission matrix in `docs/RBAC.md`. `chart/templates/` is excluded from the `check-yaml` and `prettier` pre-commit hooks (Go templates); `manifests/` is excluded from `prettier` (generated).

Docs tell users migrating from the plain manifests to pass `--take-ownership` on the first `helm install` (Helm 3.17+; the objects already exist and are unowned), and `--reset-then-reuse-values` — not `--reuse-values` — on upgrade so newly added chart defaults actually apply.

The chart is versioned and released independently of the integration (chart 2.0.0 was the first version that no longer equals the integration's). Bump `version` in `chart/Chart.yaml` by hand in the PR that changes anything under `chart/` and add a `chart/CHANGELOG.md` entry; `helm.yaml` fails when `chart/` differs from the last `chart-v*` tag while the version is unchanged (a `chart/CHANGELOG.md`-only edit is exempt, and the check is skipped while no `chart-v*` tag exists). On every push to `main` the `publish-chart` job in `release.yaml` pushes the chart to `oci://ghcr.io/tibuntu/charts` and then creates the tag `chart-v<version>`, unless that tag already exists — the tag is the "already published" marker, and it is created last so a failed push is retried. **Never create a GitHub Release for the chart**: the Marketplace (HACS, built into Home Assistant since 2026.11) lists this repository's releases as integration versions and a chart release has no `kubernetes.zip`. `appVersion` is the oldest integration release the chart supports, raised by hand only when a chart release stops working with older ones. release-please ignores commits whose files all lie under `chart/`, `manifests/`, `docs/` or `.github/` (`exclude-paths` on the `.` package), so chart-only `fix:`/`feat:` commits never release the integration; never put a `!`/`BREAKING CHANGE` marker meant for the chart on a commit that also touches other paths. The `release-asset` job in the same workflow attaches `kubernetes.zip` (the contents of `custom_components/kubernetes/`, built with `git archive`) to every release: `hacs.json` sets `zip_release` + `filename`, so the Marketplace/HACS installs from that asset and reads its download count — a release without it is not installable through HACS.

## Releases

Integration releases are cut by [release-please](https://github.com/googleapis/release-please) from conventional-commit subjects on `main`: `fix:` bumps the patch version, `feat:` the minor version; `refactor:`, `test:`, `build:`, `docs:` and `chore:` do not trigger a release or appear in the changelog. A commit whose files all lie under `chart/`, `manifests/`, `docs/` or `.github/` is ignored (`exclude-paths` in `.release-please-config.json`), so a chart-only `fix:` or `feat:` does not release the integration. The Helm chart has its own version and release path, described [below](#releasing-the-chart). When a release contains more than its `fix:` commits express — a large refactor, a behaviour change shipped under `fix:` — force the version with a `Release-As` footer:

```bash
git commit -m "chore: release 1.12.0" -m "Release-As: 1.12.0"
```

The release PR bumps the version in `pyproject.toml`, `manifest.json`, the two frontend package files and `uv.lock` (`extra-files` in `.release-please-config.json`). `uv.lock` records the project's own version, and CI installs with `uv sync --locked`, so a version bump that misses the lock file fails every later PR.

The commit must not be empty: pull requests are rebase-merged, and a rebase silently drops empty commits, so the footer never reaches `main` (this happened with #404). Attach the footer to a small real change instead — a documentation note, for example.

Every release carries a `kubernetes.zip` asset, built from `custom_components/kubernetes/` by the `release-asset` job in `.github/workflows/release.yaml`. `hacs.json` sets `zip_release`, so the Marketplace (and HACS on Home Assistant 2026.10 and older) installs from that asset and shows its download count. If the job fails, attach it by hand:

```bash
git archive --format=zip -o kubernetes.zip vX.Y.Z:custom_components/kubernetes ':!kubernetes'
gh release upload vX.Y.Z kubernetes.zip --clobber
```

For minor releases the generated changelog section is rewritten as end-user prose on the `release-please--branches--main` branch before the release PR is merged (intro paragraph, `### New features` / `### Fixes & improvements`, an `> **Upgrading**` note for behaviour changes), and the release PR body is replaced with the same text.

### Releasing the chart

The chart (`chart/`) is versioned independently of the integration and is released by merging, not by release-please:

1. In the pull request that changes anything under `chart/`, bump `version` in `chart/Chart.yaml` by hand — patch for a fix, minor for a new value or rule, major when users must act — and add an entry to `chart/CHANGELOG.md`. `.github/workflows/helm.yaml` fails when `chart/` differs from the last `chart-v*` tag while the version is unchanged (a `chart/CHANGELOG.md`-only edit is exempt).
2. Merge. On `main`, the `publish-chart` job in `.github/workflows/release.yaml` pushes the chart to `oci://ghcr.io/tibuntu/charts` and then creates the git tag `chart-v<version>`. If that tag already exists the job does nothing, so every other push to `main` is a no-op for the chart. If the push fails no tag is created, and the next push to `main` or a re-run of the job retries.

`appVersion` is the oldest integration release the chart supports. Raise it only when a chart release stops working with older integration releases. A feature that needs a new RBAC rule changes both `custom_components/` and `chart/` in one pull request: the chart is published when that pull request merges, the integration with its next release — name the chart version it needs in the integration's release notes.

The chart never gets a GitHub Release, only the tag. The Marketplace (formerly HACS) lists this repository's releases as integration versions and installs the `kubernetes.zip` asset from them, so a chart release would be offered to users as an integration update that cannot be installed.

## Dependency Management

Renovate handles all dependency updates. When making any change that involves version pinning or introduces a new dependency, always check `renovate.json` and ensure the version is tracked and grouped correctly:

- Versions pinned in `pyproject.toml` are managed by Renovate's `pep621` manager, which also updates `uv.lock`. Lock file maintenance (Sundays) is enabled globally and refreshes `uv.lock`'s transitive dependencies; it is disabled for `npm` in `renovate.json` because a `frontend/package-lock.json` refresh can change the committed panel bundle, which CI diffs against a fresh build and Renovate cannot rebuild. `uv.lock` covers only the dev environment: `[tool.uv] environments` in `pyproject.toml` limits it to Home Assistant's minimum Python (`>= 3.14.2`) while `requires-python` stays at 3.13 for users of older Home Assistant releases — raise that marker when a `pytest-homeassistant` bump raises Home Assistant's minimum Python, or `uv lock` (and Renovate's PR) cannot resolve. The docs workflow (`.github/workflows/mkdocs.yaml`) greps its `zensical==` pin from there instead of hard-coding one, so a Zensical bump also redeploys the site. `zensical.toml` lists every Markdown extension explicitly — defining `markdown_extensions` replaces Zensical's defaults rather than extending them. The k8s-compat job reads its `aiohttp`, `pytest` and `pytest-asyncio` versions from `uv.lock` as well (an `awk` over the lock file, since `uv sync` would pull in Home Assistant), so it never installs an untracked version.
- `uv.lock` also records the project's own version. release-please bumps it through a `toml` entry in `extra-files` of `.release-please-config.json` (jsonpath `$.package[?(@.name.value=='homeassistant-kubernetes')].version` — the `.value` is required, release-please's TOML parser wraps every scalar); without it `uv sync --locked` fails on the first PR after a release. Keep that entry when touching the config.
- `custom_components/kubernetes/manifest.json` has no `requirements`. Adding one would bring back an install-time risk: Home Assistant installs manifest requirements under its own `package_constraints.txt` (pydantic, aiohttp, urllib3, …), which the test suite does not apply — v1.13.1 shipped `kubernetes==37.0.0`, which needed `pydantic>=2.13.5` while HA 2026.9 pinned 2.13.4, and failed to install. If a requirement ever becomes unavoidable, Renovate's built-in `homeassistant-manifest` manager tracks it, and it must be resolved against Home Assistant's constraints before release.
- Pre-commit hook versions in `.pre-commit-config.yaml` are managed by Renovate's pre-commit manager. The YAML `prettier` hook is a `local` hook on `frontend/node_modules/.bin/prettier` (the archived `pre-commit/mirrors-prettier` was dropped), so its version follows the `prettier` devDependency in `frontend/package.json`.
- ruff, mypy and bandit are each pinned twice — in `pyproject.toml`/`uv.lock` (what CI runs) and as a pre-commit hook `rev` — and both pins must show the same version. Their `renovate.json` groups set `minimumReleaseAge: 3 days` because the shared preset (`security:minimumReleaseAgePypi`) delays only the PyPI half; without it the hook half of a group was raised alone and the pins drifted for a week. When they do drift, bump the lagging pin by hand (`uv lock` after a `pyproject.toml` change).
- The Helm CLI version pinned in `.github/workflows/{helm,release,k8s-compat}.yaml` (the `version:` input of `azure/setup-helm`) is extracted by Renovate's built-in github-actions manager as `helm` and grouped as `helm`. Keep all three workflows on the same version — the `manifests/` drift check depends on it.
- The kind CLI version `KIND_VERSION` in `.github/workflows/k8s-compat.yaml` is tracked via a custom regex manager (`kubernetes-sigs/kind`, github-releases). It is an env var rather than a literal `with: version:` because the matrix job also needs it to pick the node images.
- The Python version is pinned in three places — `PYTHON_VERSION` in `.github/workflows/tests.yaml` and `.github/workflows/breakage-radar.yaml`, and `default_language_version` in `.pre-commit-config.yaml` — all tracked by one custom regex manager (docker `python`) and grouped as `python` together with the github-actions `python-version:` inputs (`k8s-compat.yaml`, `mkdocs.yaml`). Keep them in step with the Python version Home Assistant runs.
- `.github/workflows/{hacs,hassfest}.yaml` reference upstream actions that publish no usable releases, so they are pinned to a commit digest with the branch in a trailing comment (`@<sha> # main`); Renovate updates the digest.
- The latest stable Kubernetes version `K8S_LATEST` in `.github/workflows/k8s-compat.yaml` is tracked via a custom regex manager (`kubernetes/kubernetes`, github-releases) and grouped as `kubernetes-latest` so its patch bumps stay out of the generic `patch updates` group. `postUpgradeTasks` runs `scripts/update-k8s-support-range.sh` to keep the supported-version range in README.md and docs/SETUP.md in sync.
- `chart/Chart.yaml` `version`/`appVersion` are bumped by hand (see [Releasing the chart](#releasing-the-chart)), not by release-please or Renovate.
- When the same package appears in multiple files, add a `groupName` rule in `renovate.json` so updates are batched into a single PR.

## Frontend Development

The sidebar panel is built with [Lit](https://lit.dev/) 3 (TypeScript) and bundled with [Vite](https://vite.dev/) (rolldown) into a single ES module. The bundle is minified via `build.rolldownOptions.output.minify` (`compress` + `mangle` + `codegen.removeWhitespace`) — property/class names used by Lit's tagged template literals and the custom-element contract are not mangled, so this is safe. The committed `custom_components/kubernetes/frontend/kubernetes-panel.js` (~160 kB) is diffed byte-for-byte against a fresh build in CI (see below), so always rebuild after editing `.ts` source.

### Setup

```bash
cd frontend
npm ci
```

### Build

```bash
npm run build    # One-time build → custom_components/kubernetes/frontend/kubernetes-panel.js
npm run dev      # Watch mode for development
```

The built `kubernetes-panel.js` is committed to the repository so Marketplace and HACS users get a working panel without needing Node.js.

### Lint & Format

```bash
npm run lint          # ESLint check
npm run lint:fix      # ESLint auto-fix
npm run format:check  # Prettier check
npm run format        # Prettier auto-fix
npm run typecheck     # tsc --noEmit
```

`npm run typecheck` is enforced by CI (`.github/workflows/frontend.yaml`) and by the `frontend-typecheck` pre-commit hook. ESLint, Prettier and tsc cover `frontend/e2e/` as well as `frontend/src/`.

### Panel Tests (Playwright)

`frontend/e2e/` holds browser tests for the sidebar panel. They need neither Home Assistant nor a cluster: `e2e/harness.html` mounts the real `<kubernetes-panel>` against a fake `hass` object (`e2e/harness.ts`) whose `callWS` answers from the canned responses in `e2e/fixtures.ts`, and whose `callService` only records the call. Every WebSocket message and service call is kept on `window.__k8s` so a spec can assert the exact payload a view sent. `?fail=<ws type>` in the harness URL makes that call reject until the spec clears `window.__k8s.fail` (`window.__k8s.failCodes` sets an error code), `?clusters=2` serves a second cluster, and `window.__k8s.push()` fires a `kubernetes/subscribe_updates` push. The harness has no Home Assistant router: it derives the panel's `route` from the page path and follows `location-changed`/`popstate`, so deep links like `/e2e/harness.html/pods?phase=problems` work in specs.

```bash
npx playwright install --with-deps chromium   # once; downloads the browser
npm run test:e2e                              # starts Vite's dev server itself
npx playwright test --ui                      # interactive runner
```

`playwright.config.ts` runs Chromium only and keeps a trace for failed tests under `frontend/test-results/`; CI uploads that directory as the `playwright-traces` artifact when the job fails. Fixture shapes mirror what `websocket_api.py` sends — update `fixtures.ts` when a command's payload changes. When you change how a view is operated (a dialog, a filter, a navigation), add or adjust a flow in `e2e/panel.spec.ts`; keep the specs to user-visible behaviour rather than per-component unit tests.

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run tests with verbose output
pytest -v

# Run specific test file
pytest tests/test_switch.py

# Run tests with coverage
pytest --cov=custom_components/kubernetes
```

### Test suite internals

- The pytest coverage gate is `--cov-fail-under=95` in `pyproject.toml`; keep new code tested so overall coverage stays above 95%.
- `asyncio_mode = "auto"` in pytest — test functions are automatically treated as async. `asyncio_default_fixture_loop_scope = "function"` is set for compatibility with `pytest-homeassistant`.
- Tests use `pytest-homeassistant` (Home Assistant Core's own test-helper package, versioned like Home Assistant; it replaced the unmaintained `pytest-homeassistant-custom-component`) for real HA test fixtures. It does not pull in `pytest-cov`, so that stays a direct dev dependency. Most test files (`test_init.py`, `test_device.py`, `test_config_flow.py`, `test_coordinator.py`, `test_services.py`, `test_binary_sensor.py`, `test_switch.py`, `test_sensors.py`) use the real `hass` fixture and `MockConfigEntry`. Config flow tests register the handler via `HANDLERS` + `DATA_COMPONENTS` fixture (see `register_config_flow` in `test_config_flow.py`). Only `test_websocket_api.py` has a `mock_hass` fixture (a `MagicMock(spec=HomeAssistant)` with a stubbed `config_entries`) for its sync unit tests; that fixture and its local `_make_coordinator()`/`_make_entry()`/`_load_entries()` helpers build mock entries with `runtime_data` and stub `hass.config_entries.async_loaded_entries` — the end-to-end WebSocket tests in the same file use the real `hass`/`hass_ws_client` fixtures instead. `conftest.py` provides three factory fixtures for the common real-`hass` setup, used across most test files instead of each file redefining its own: `make_config_entry(**overrides)` builds a `MockConfigEntry` with the common cluster data shape (host/port/verify_ssl/cluster_name), merges in `data`/`options` overrides, and calls `add_to_hass()`; `mock_config_entry` is the zero-argument common case built on it (and is inherited unchanged by test files whose fixture body was identical, rather than being redefined per-file); `add_loaded_entry(entry_id="entry_1", *, config=None, options=None, client=None, coordinator=None)` adds a `ConfigEntryState.LOADED` entry with raw (non-merged) `data`/`options` and attaches `entry.runtime_data = KubernetesEntryData(...)` (used by `test_init.py`, `test_services.py`, `test_system_health.py`, and — via a local `add_loaded_client_entry` wrapper — `test_websocket_api.py`'s end-to-end WebSocket tests); `make_coordinator(data=None, last_update_success=True, **attrs)` returns a static `MagicMock` coordinator with `.data`/`.last_update_success` set and any extra attrs applied via `setattr` (used by `test_init.py`, `test_services.py`, `test_diagnostics.py`, `test_system_health.py`; `test_coordinator.py` builds real coordinators and uses `make_config_entry` instead). `entry_runtime_data` attaches a `KubernetesEntryData` built from `mock_config_entry`, `mock_coordinator` and the requesting module's `mock_client` (sensor and binary-sensor platform setup tests). The K8s-specific `mock_coordinator` fixture remains in `conftest.py`; every test file that needs a `mock_client` defines its own, shaped for the calls under test.

#### Reload guard

`tests/test_reload.py` is the one test that loads the real integration through HA (an `Integration` built from the component dir seeded into `loader.DATA_CUSTOM_COMPONENTS` — HA's own `custom_components` scan crashes on the editable install's path hook in CI, so never use `enable_custom_integrations`, and `tests/conftest.py` overrides pytest-homeassistant's `custom_integrations_enabled` fixture to `False` because the plugin turns that scan on by default — plus `KubernetesConfigFlow` put into `config_entries.HANDLERS`, `http`/`frontend` pre-marked in `hass.config.components`, mocked `KubernetesClient`, panel sync patched), reloads the entry, and asserts every registered entity of the entry has a live, non-`restored` state again. It catches any platform that deduplicates its setup against the entity registry (the 1.14.1 replica-number bug). When adding a platform or a resource type, extend its client mock so the new entities exist and are covered.

#### Plugin load order

`addopts` starts with `-p pytest_homeassistant`, which loads Home Assistant's pytest plugin before every other entry-point plugin. pytest loads the others in filesystem order, which differs between CI runners: when `respx`'s plugin (installed with `pytest-homeassistant`) came first, it imported `httpx` before Home Assistant's `httpx2.alias_httpx()` ran, and pytest died at startup with "httpx was already imported" on some runs only. Keep that option first. The k8s-compat job passes `-o "addopts="`, so it never needs the plugin.

#### HA deprecation guard

The autouse `fail_on_ha_deprecations` fixture in `conftest.py` monitors the `homeassistant.helpers.frame` logger and fails any test that triggers an HA deprecation warning. This catches deprecated API usage (e.g. `via_device`, `async_get_device`) at CI time rather than in production logs. Tests that exercise code through real HA fixtures (platform setup, device creation, `async_add_entities`) will trigger these warnings — mock-only unit tests won't, since they bypass HA internals.

#### Test directory structure

Pure unit tests (no HA dependency) live in `tests/unit/`. `test_kubernetes_client.py` (the K8s API wrapper in isolation) and `test_metrics_parser.py` live there. All other test files in `tests/` use HA fixtures via `pytest-homeassistant`. `tests/k8s_compat/` contains API compatibility tests that run against a real kind cluster (marked `k8s_compat`); they auto-skip when `K8S_SERVER`/`K8S_TOKEN` env vars are not set, so the regular CI test suite collects but skips them. pytest discovers all directories recursively via `testpaths = ["tests"]`. The frontend panel's browser tests are separate: `frontend/e2e/` (Playwright, see the [`frontend/` section](https://github.com/tibuntu/homeassistant-kubernetes/blob/main/docs/ARCHITECTURE.md#frontend) of the architecture notes), run by the frontend CI workflow rather than pytest.

### Kubernetes API Compatibility Tests

CI runs the `tests/k8s_compat/` suite against real kind clusters (Kubernetes N, N-1, N-2 — see `.github/workflows/k8s-compat.yaml`). These tests exercise every `KubernetesClient` method against a live API server with the chart's actual RBAC deployed. They are marked `k8s_compat` and auto-skip locally when `K8S_SERVER`/`K8S_TOKEN` are not set.

The latest supported Kubernetes version is pinned as `K8S_LATEST` in the workflow and tracked by Renovate (`kubernetes/kubernetes` github-releases). When a new release is tagged, Renovate opens a PR that bumps the pin and auto-updates the supported-version range in README.md and docs/SETUP.md via `scripts/update-k8s-support-range.sh`. If kind has no image for the new minor yet, the compat job fails on that PR: wait for a kind release and bump `KIND_VERSION` in the same PR.

### Python Requirements

`manifest.json` lists no `requirements`: the client talks to the API server with `aiohttp`, which Home Assistant ships. Keep it that way — Home Assistant installs manifest requirements under its own `package_constraints.txt`, and a pinned package that conflicts with those pins makes the integration uninstallable (v1.13.1 shipped `kubernetes==37.0.0`, which needed a newer pydantic than Home Assistant allowed).

### Setting Up a Test Kubernetes Cluster

#### Using minikube

```bash
# Install minikube
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# Start minikube
minikube start

# Create test resources
kubectl create namespace test-namespace
kubectl run nginx --image=nginx -n test-namespace
kubectl expose pod nginx --port=80 -n test-namespace
```

#### Using kind

```bash
# Install kind: https://kind.sigs.k8s.io/docs/user/quick-start/#installation

# Create cluster
kind create cluster

# Create test resources
kubectl create namespace test-namespace
kubectl run nginx --image=nginx -n test-namespace
```

### Creating Test ServiceAccount

Install the chart, which creates the ServiceAccount, the `full` ClusterRole and the token Secret:

```bash
helm install ha-k8s ./chart --namespace default --set mode=full
```

Get the token:

```bash
kubectl get secret homeassistant-kubernetes-integration-token -n default \
  -o jsonpath='{.data.token}' | base64 -d
```

## Continuous Integration

GitHub Actions runs: pytest + ruff + mypy + bandit (Python 3.15, installed with `uv sync --locked --extra dev` from the committed `uv.lock`, so a `pyproject.toml` change without a matching `uv lock` fails CI; `tests.yaml` caches `~/.cache/uv` via `actions/cache` keyed on the **minor** Python version plus the `uv.lock` hash, with a prefix restore-key — not setup-uv's own cache, which only restores on an exact key and would recompile the source-only wheels such as numpy on every lock change; the final `uv cache prune --ci` must call `steps.setup-uv.outputs.uv-path`, because homeassistant pins an older `uv` into `.venv/bin` that would delete the newer uv's cache buckets as stale), HACS validation, hassfest (HA manifest validation), Breakage Radar (`.github/workflows/breakage-radar.yaml`: a static scan for Home Assistant APIs scheduled for removal, `fail-on: imminent` — fails on removals already due or due within 90 days and only annotates later ones; `require-complete` stays off because the scanner always skips the minified `kubernetes-panel.js` bundle and offers no exclude input, so the workflow pins the scanner's Python to CI's via its own `PYTHON_VERSION` env (tracked by the Python regex manager) — a file the action's default 3.13 could not parse would otherwise be skipped silently; it complements the runtime `fail_on_ha_deprecations` test fixture, and its rule set is the one shipped with the pinned action version, so Renovate's digest bumps bring new rules), the Zensical docs build (`mkdocs.yaml`: built on pull requests that touch the docs (decided by its `changes` job), deployed to GitHub Pages by a separate push-only `deploy` job on `main`), frontend lint + typecheck + build + Playwright panel tests (ESLint, Prettier, tsc, Vite, `frontend/e2e/`), Helm chart lint + `manifests/` drift check (`.github/workflows/helm.yaml`), Kubernetes API compatibility tests (`.github/workflows/k8s-compat.yaml`), and CodeQL (`.github/workflows/codeql.yml`). The frontend workflow also verifies the committed `kubernetes-panel.js` bundle matches a fresh build — if a developer edits `.ts` source without rebuilding, CI will fail. Releases are automated via release-please, which reads the **commits** that land on `main`, never PR titles. PRs are rebase-merged, so every commit of a PR lands as-is: keep one conventional commit per logical change (`feat:`, `fix:`, …) inside a single PR rather than splitting PRs to get separate changelog entries, and make sure each commit subject is release-worthy on its own. The Helm chart is not released by release-please (see the RBAC section). Forcing a version (`Release-As` footer on a non-empty commit — rebase-merge drops empty ones) and humanizing the changelog are described in `docs/DEVELOPMENT.md` → Releases.

The **k8s-compat workflow** spins up real kind clusters (Kubernetes N, N-1, N-2, derived from `K8S_LATEST`) and runs the `tests/k8s_compat/` suite against each. It deploys the chart in `full` mode for real RBAC, creates test workloads, and exercises every `get_*`/`get_*_count` fetch method, `watch_stream` (a pods watch from resourceVersion `0`, which must replay the existing pods as `ADDED` events, plus an events watch from resourceVersion `1`, which the real server answers with the HTTP 200 + `ERROR`/410 event shape of issue #431 and which must raise `ResourceVersionExpired` — the mocked unit tests cannot prove that response shape, so keep this one in the kind suite; it depends on the workflow's "Compact etcd" step, because the apiserver only compacts every 5 minutes and an uncompacted etcd just replays history for an old revision), `list_resource_with_version`, `is_cluster_healthy`, `get_server_version`, the node cordon/uncordon and rollout-restart mutations, CronJob suspend/resume and trigger (`trigger_cronjob` followed by cleanup via `delete_job`, whose result is asserted — the only `delete_job` call, so the manifest's `test-job` stays for `get_jobs`), workload scaling (`scale_deployment`/`scale_statefulset`, `start_deployment`/`stop_deployment`), `delete_pod` (deletes a `test-nginx` pod and waits for the Deployment to recreate it), `get_pods_on_node` + `evict_pod` (evicts a `test-nginx` pod the same way — proves the Eviction body against a real API server), `get_warning_events` (proves the `type=Warning` field selector), `get_workload_detail` + `get_events` for the `test-nginx` Deployment (proves the name field selector and the label-selector pod list against a real API server), `get_pod_logs` (non-empty nginx output, and `previous=True` on an unrestarted pod must raise `KubernetesApiError` with status 400 — the test takes the exception class from the client's module because conftest loads it standalone and hands it a plain `aiohttp.ClientSession` it closes at teardown), `get_httproutes` and `get_certificates` (kind ships neither the Gateway API CRDs nor cert-manager, so the tests assert the `KubernetesApiError` with status 404 that `_fetch_optional` relies on), `get_pvcs`/`get_pvcs_count` (the `test-pvc` claim in `workloads.yaml`, mounted by no pod, so it stays Pending under kind's WaitForFirstConsumer default class) and `get_storage_classes` (finds kind's default class), `get_hpas` (the `test-hpa` HPA in `tests/k8s_compat/manifests/workloads.yaml` targets the `test-hpa-target` Deployment, parked at 0 replicas so the HPA controller ignores it and it never interferes with the scaling tests), and `get_pod_metrics` (asserted as a dict only — metrics-server is absent in kind, so it's expected to be empty). Every mutating test restores the cluster state it changed (original replica counts, deleted the Job it triggered) so the suite stays order-independent. After the suite, a workflow step upgrades the release to `rbac.writeNamespaces={ha-write-test}` and asserts with `kubectl auth can-i --as=<sa>` that the write verbs (including the `--subresource=` forms) are allowed in that namespace and denied elsewhere (its `cannot` helper requires the output to be exactly `no`, so a failing kubectl does not pass) while list/watch/`list namespaces` stay cluster-wide and `patch nodes` stays allowed; it runs after the suite because the suite needs the cluster-wide `full` role and the upgrade would take that away. The latest stable k8s version is pinned as `K8S_LATEST` in the workflow's `env:` block, tracked by Renovate via a custom regex manager (`kubernetes/kubernetes` github-releases datasource). The kind CLI is pinned as `KIND_VERSION` in the same block, and the matrix job reads the `kindest/node` images from **that** kind release's notes (not `releases/latest`), so a new kind release can't hand the pinned CLI images built for a newer kind. A missing kind image for the newest minor fails the matrix job (older minors only warn). When a new k8s stable release is tagged, Renovate opens a PR that bumps the pin; `postUpgradeTasks` runs `scripts/update-k8s-support-range.sh` to update the version range in README.md and docs/SETUP.md automatically. Triggers: every PR, weekly Monday schedule, and manual dispatch. On a PR the `changes` job skips the kind clusters unless integration code, the compat tests, chart, pyproject.toml, uv.lock or the workflow changed, and an `if:` on `build-matrix` skips the release-please PR, since it changes only version strings in those files. The required check is the final `Kubernetes compatibility` job, because the matrix job names change with every Kubernetes minor.

**Required checks:** Renovate PRs merge through GitHub's auto-merge, which waits only for the checks the `main` ruleset requires, so a new PR check protects `main` only once it is added there. Never put `paths:` on the `pull_request` trigger of a workflow with a required check: if it does not start, the check stays pending and blocks the PR. Filter in a `changes` job instead (`helm.yaml`, `mkdocs.yaml`, `k8s-compat.yaml`). A skipped job counts as passed, also when it was skipped because a job it `needs` failed; hence the `!cancelled() && … != 'false'` conditions, which run the job in that case.

CodeQL uses **advanced setup** (a committed workflow) rather than GitHub's default setup, because default setup does not run on pull requests from forks — its required status checks could never be satisfied by an external contributor's PR. The matrix job name must stay `Analyze (<language>)` for `actions`, `javascript-typescript`, and `python`: branch protection on `main` requires those exact context names. The separate `CodeQL` context is posted by the code-scanning service (the `github-advanced-security` app) on SARIF upload, not by this workflow. `.github/codeql/codeql-config.yml` excludes the generated `custom_components/kubernetes/frontend/` bundle from analysis — it inlines Lit, whose HTML-comment regex trips `js/bad-tag-filter`; the TypeScript sources under `frontend/src/` are what gets scanned.

## Code Quality

### Code Formatting

```bash
# Lint and auto-fix
ruff check --fix .

# Format code
ruff format .
```

### Type Checking

```bash
# Run mypy type checking
mypy custom_components/kubernetes/
```

### Pre-commit Hooks

Install pre-commit hooks (the Python hooks run on `python3.15`, set by `default_language_version` in `.pre-commit-config.yaml`). The YAML and frontend hooks call the tools in `frontend/node_modules`, so install those first:

```bash
pip install pre-commit
(cd frontend && npm ci)
pre-commit install
```

## Integration Testing

### Manual Testing

1. Start Home Assistant with your development configuration:

```bash
hass --config config
```

2. Open Home Assistant in your browser (usually <http://localhost:8123>)

3. Go to **Settings** → **Devices & Services** → **Add Integration**

4. Search for "Kubernetes" and add it

5. Configure the integration with your test cluster details

6. Verify that sensors are created and updating

### Automated Testing

Create integration tests in `tests/` directory:

```python
import pytest
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.kubernetes.const import DOMAIN


async def test_load_unload_config_entry(hass: HomeAssistant) -> None:
    """Test loading and unloading the config entry."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_CLUSTER_NAME: "test-cluster",
            CONF_HOST: "test-cluster.example.com",
            # ... other config
        },
    )
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
```

## Debugging

### Enable Debug Logging

Add to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.kubernetes: debug
```

### Common Issues

1. **Connection refused**: Check if the Kubernetes API server is accessible
2. **Authentication failed**: Verify the API token is correct
3. **SSL certificate errors**: Check CA certificate configuration
4. **Permission denied**: Ensure the ServiceAccount has proper RBAC permissions

## Contributing

### Pull Request Process

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass: `pytest`
6. Format your code: `ruff check --fix . && ruff format .`
7. Commit your changes: `git commit -m 'Add amazing feature'`
8. Push to the branch: `git push origin feature/amazing-feature`
9. Open a Pull Request

`.github/workflows/request-review.yaml` requests a review from the maintainer on every non-draft pull request someone else opens, except Renovate's: Renovate requests one itself when a PR does not auto-merge or its checks fail. The review is not a merge requirement. It is a workflow rather than `CODEOWNERS` because `CODEOWNERS` cannot filter by author; it runs on `pull_request_target`, so it must never check out or run code from the PR.

### Code Review Checklist

- [ ] Code follows Home Assistant integration patterns
- [ ] All tests pass
- [ ] Code is properly formatted
- [ ] Type hints are included
- [ ] Documentation is updated
- [ ] No sensitive information is exposed

## Resources

- [Home Assistant Developer Documentation](https://developers.home-assistant.io/)
- [Kubernetes API reference](https://kubernetes.io/docs/reference/kubernetes-api/)
- [Home Assistant Integration Guidelines](https://developers.home-assistant.io/docs/creating_integration_manifest/)
- [Home Assistant Architecture](https://developers.home-assistant.io/docs/architecture_index/)
