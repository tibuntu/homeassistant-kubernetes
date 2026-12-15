import { html, css, nothing, PropertyValues } from "lit";
import { customElement, state } from "lit/decorators.js";
import { oneOf, queryParam } from "../utils/nav";
import { K8sDataView } from "./base-view";
import {
  stateStyles,
  filterStyles,
  badgeStyles,
  tableStyles,
  clusterStyles,
} from "../styles/shared";
import { formatAge } from "../utils/format";
import { detailStyles } from "./detail";

interface Pvc {
  name: string;
  namespace: string;
  phase: string;
  storage_class: string | null;
  requested: string | null;
  capacity: string | null;
  access_modes: string[];
  volume_name: string | null;
  creation_timestamp: string;
  /** `Lost`/`Pending` when the PVC Problems sensor counts it, else null. */
  problem: string | null;
}

interface StorageClass {
  name: string;
  provisioner: string;
  volume_binding_mode: string;
  reclaim_policy: string;
  allow_volume_expansion: boolean;
  is_default: boolean;
}

interface ClusterStorage {
  entry_id: string;
  cluster_name: string;
  pvcs: Pvc[];
  storageclasses: StorageClass[];
}

interface StorageResponse {
  clusters: ClusterStorage[];
}

const STATUS_FILTERS = ["all", "Bound", "Pending", "Lost", "problems"] as const;

const ACCESS_MODES: Record<string, string> = {
  ReadWriteOnce: "RWO",
  ReadOnlyMany: "ROX",
  ReadWriteMany: "RWX",
  ReadWriteOncePod: "RWOP",
};

/** PersistentVolumeClaims and StorageClasses of every cluster. */
@customElement("k8s-storage")
export class K8sStorage extends K8sDataView<StorageResponse> {
  @state() private _searchQuery = "";
  @state() private _namespaceFilter = "all";
  @state() private _statusFilter: (typeof STATUS_FILTERS)[number] = "all";
  protected tab = "storage";
  protected loadErrorFallback = "Failed to load storage";

  protected readQuery(): void {
    this._searchQuery = queryParam("search") ?? "";
    this._namespaceFilter = queryParam("namespace") || "all";
    this._statusFilter = oneOf(queryParam("status"), STATUS_FILTERS, "all");
  }

  protected willUpdate(changed: PropertyValues): void {
    super.willUpdate(changed);
    if (this._data && this._namespaceFilter !== "all") {
      const known = this._namespaces();
      if (known.length && !known.includes(this._namespaceFilter)) {
        this._namespaceFilter = "all";
      }
    }
    if (
      changed.has("_searchQuery") ||
      changed.has("_namespaceFilter") ||
      changed.has("_statusFilter")
    ) {
      this._syncQuery({
        search: this._searchQuery,
        namespace: this._namespaceFilter === "all" ? "" : this._namespaceFilter,
        status: this._statusFilter === "all" ? "" : this._statusFilter,
      });
    }
  }

  protected async fetchData(): Promise<void> {
    this._data = await this.hass.callWS<StorageResponse>({
      type: "kubernetes/storage/list",
    });
  }

  private _namespaces(): string[] {
    const all = this.shownClusters(this._data!.clusters).flatMap((c) =>
      c.pvcs.map((p) => p.namespace),
    );
    return [...new Set(all)].sort();
  }

  private _filtered(pvcs: Pvc[]): Pvc[] {
    const q = this._searchQuery.toLowerCase();
    const status = this._statusFilter;
    return pvcs.filter(
      (p) =>
        (this._namespaceFilter === "all" || p.namespace === this._namespaceFilter) &&
        (status === "all" ||
          (status === "problems" ? !!p.problem : p.phase === status)) &&
        (!q ||
          [p.namespace, p.name, p.storage_class, p.volume_name].some((v) =>
            (v ?? "").toLowerCase().includes(q),
          )),
    );
  }

  private _renderPvcs(cluster: ClusterStorage) {
    const pvcs = this._filtered(cluster.pvcs);
    if (!pvcs.length) {
      return html`<div class="detail-note">
        ${
          cluster.pvcs.length
            ? "No PersistentVolumeClaims match the filters."
            : "No PersistentVolumeClaims."
        }
      </div>`;
    }
    return html`<ha-card>
      <div class="table-wrapper">
        <table class="detail-table pvc-table">
          <thead>
            <tr>
              <th>Namespace</th>
              <th>Name</th>
              <th>Status</th>
              <th>Capacity</th>
              <th>Storage class</th>
              <th>Access</th>
              <th>Volume</th>
              <th>Age</th>
            </tr>
          </thead>
          <tbody>
            ${pvcs.map(
              (p) => html`
                <tr>
                  <td>${p.namespace}</td>
                  <td>${p.name}</td>
                  <td>
                    <span
                      class="badge ${
                        p.problem
                          ? "badge-failed"
                          : p.phase === "Bound"
                            ? "badge-healthy"
                            : "badge-pending"
                      }"
                      title=${
                        p.problem === "Pending"
                          ? "Pending for more than 15 minutes"
                          : nothing
                      }
                      >${p.phase}</span
                    >
                  </td>
                  <td>${p.capacity ?? p.requested ?? "-"}</td>
                  <td>${p.storage_class ?? "(default)"}</td>
                  <td>
                    ${p.access_modes.map((m) => ACCESS_MODES[m] ?? m).join(", ") || "-"}
                  </td>
                  <td class="volume">${p.volume_name ?? "-"}</td>
                  <td>
                    ${p.creation_timestamp ? formatAge(p.creation_timestamp) : "-"}
                  </td>
                </tr>
              `,
            )}
          </tbody>
        </table>
      </div>
    </ha-card>`;
  }

  private _renderClasses(cluster: ClusterStorage) {
    if (!cluster.storageclasses.length) return nothing;
    return html`<h3 class="section-title">StorageClasses</h3>
      <ha-card>
        <div class="table-wrapper">
          <table class="detail-table sc-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Provisioner</th>
                <th>Binding mode</th>
                <th>Reclaim policy</th>
                <th>Expansion</th>
              </tr>
            </thead>
            <tbody>
              ${cluster.storageclasses.map(
                (sc) => html`
                  <tr>
                    <td>
                      ${sc.name}
                      ${
                        sc.is_default
                          ? html`<span class="badge badge-plain">default</span>`
                          : nothing
                      }
                    </td>
                    <td>${sc.provisioner}</td>
                    <td>${sc.volume_binding_mode}</td>
                    <td>${sc.reclaim_policy}</td>
                    <td>${sc.allow_volume_expansion ? "Yes" : "No"}</td>
                  </tr>
                `,
              )}
            </tbody>
          </table>
        </div>
      </ha-card>`;
  }

  static styles = [
    stateStyles,
    filterStyles,
    badgeStyles,
    tableStyles,
    clusterStyles,
    detailStyles,
    css`
      .pvc-table td,
      .sc-table td {
        padding: 8px 12px;
      }

      .volume {
        font-family: var(--code-font-family, monospace);
        font-size: 12px;
      }

      .section-title {
        margin: 16px 0 8px;
        font-size: 16px;
        font-weight: 500;
      }
    `,
  ];

  protected render() {
    const state = this.renderState(!this._data?.clusters.length);
    if (state !== nothing) return state;
    const clusters = this._data!.clusters;

    return html`
      ${this.renderStaleHint()}
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search PVCs…"
          .value=${this._searchQuery}
          @input=${(e: InputEvent) =>
            (this._searchQuery = (e.target as HTMLInputElement).value)}
        />
        <select
          class="filter-select"
          .value=${this._namespaceFilter}
          @change=${(e: Event) => {
            this._namespaceFilter = (e.target as HTMLSelectElement).value;
          }}
        >
          <option value="all">All namespaces</option>
          ${this._namespaces().map(
            (ns) =>
              html`<option value=${ns} ?selected=${ns === this._namespaceFilter}>
                ${ns}
              </option>`,
          )}
        </select>
        ${STATUS_FILTERS.map(
          (f) => html`
            <button
              class="filter-chip"
              ?active=${this._statusFilter === f}
              @click=${() => {
                this._statusFilter = f;
              }}
            >
              ${f === "all" ? "All" : f === "problems" ? "Problems" : f}
            </button>
          `,
        )}
      </div>
      ${this.shownClusters(clusters).map(
        (c) =>
          html`<div class="cluster-section">
            ${
              clusters.length > 1
                ? html`<div class="cluster-name">${c.cluster_name}</div>`
                : nothing
            }
            ${this._renderPvcs(c)} ${this._renderClasses(c)}
          </div>`,
      )}
    `;
  }
}
