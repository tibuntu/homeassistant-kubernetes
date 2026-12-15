import { html, css, nothing, PropertyValues } from "lit";
import { customElement, state } from "lit/decorators.js";
import { navigate, queryParam, searchTarget } from "../utils/nav";
import { K8sDataView } from "./base-view";
import {
  stateStyles,
  filterStyles,
  tableStyles,
  clusterStyles,
} from "../styles/shared";
import { formatAge } from "../utils/format";
import { detailStyles, RBAC_DOCS_URL, type K8sEvent } from "./detail";

interface ClusterEvent extends K8sEvent {
  namespace: string | null;
  kind: string | null;
  name: string | null;
}

interface ClusterEvents {
  entry_id: string;
  cluster_name: string;
  events: ClusterEvent[];
  events_error: "forbidden" | "events_failed" | null;
}

interface EventsResponse {
  clusters: ClusterEvents[];
}

/** Tab that lists each kind of involved object, searched for its name. */
const OBJECT_TABS: Record<string, string> = {
  Pod: "/pods",
  Deployment: "/workloads",
  StatefulSet: "/workloads",
  DaemonSet: "/workloads",
  CronJob: "/workloads",
  Job: "/workloads",
  Node: "/nodes",
};

/**
 * Recent Warning events of every cluster, fetched live on each load and never
 * stored. No push subscription: every coordinator update would cost a list
 * call per monitored namespace, so the tab only polls.
 */
@customElement("k8s-events")
export class K8sEvents extends K8sDataView<EventsResponse> {
  @state() private _searchQuery = "";
  @state() private _namespaceFilter = "all";
  protected tab = "events";
  protected subscribe = false;
  protected loadErrorFallback = "Failed to load events";

  protected readQuery(): void {
    this._searchQuery = queryParam("search") ?? "";
    this._namespaceFilter = queryParam("namespace") || "all";
  }

  protected willUpdate(changed: PropertyValues): void {
    super.willUpdate(changed);
    // A namespace without warnings falls back to "all" once data is loaded,
    // unless no namespace is known at all (no events, or all forbidden).
    if (this._data && this._namespaceFilter !== "all") {
      const known = this._namespaces();
      if (known.length && !known.includes(this._namespaceFilter)) {
        this._namespaceFilter = "all";
      }
    }
    if (changed.has("_searchQuery") || changed.has("_namespaceFilter")) {
      this._syncQuery({
        search: this._searchQuery,
        namespace: this._namespaceFilter === "all" ? "" : this._namespaceFilter,
      });
    }
  }

  protected async fetchData(): Promise<void> {
    this._data = await this.hass.callWS<EventsResponse>({
      type: "kubernetes/events/list",
    });
  }

  private _namespaces(): string[] {
    const all = this.shownClusters(this._data!.clusters).flatMap((c) =>
      c.events.map((e) => e.namespace),
    );
    return [...new Set(all.filter((ns): ns is string => !!ns))].sort();
  }

  private _filtered(events: ClusterEvent[]): ClusterEvent[] {
    const q = this._searchQuery.toLowerCase();
    return events.filter(
      (e) =>
        (this._namespaceFilter === "all" || e.namespace === this._namespaceFilter) &&
        (!q ||
          [e.namespace, e.kind, e.name, e.reason, e.message].some((v) =>
            (v ?? "").toLowerCase().includes(q),
          )),
    );
  }

  private _renderObject(entryId: string, e: ClusterEvent) {
    const label = `${e.kind ?? "?"}/${e.name ?? "?"}`;
    const tab = e.kind ? OBJECT_TABS[e.kind] : undefined;
    if (!tab || !e.name) return label;
    const open = () =>
      navigate(
        `${this.prefix}${this.clusterTarget(searchTarget(tab, e.name!), entryId)}`,
      );
    return html`<span
      class="object-link"
      role="button"
      tabindex="0"
      @click=${open}
      @keydown=${(ev: KeyboardEvent) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          open();
        }
      }}
      >${label}</span
    >`;
  }

  private _renderCluster(cluster: ClusterEvents, showName: boolean) {
    const events = this._filtered(cluster.events);
    let body;
    if (cluster.events_error === "forbidden") {
      body = html`<div class="inline-error events-forbidden">
        The integration's ServiceAccount needs <code>list</code> on
        <code>events</code> — see the
        <a href=${RBAC_DOCS_URL} target="_blank" rel="noreferrer">RBAC docs</a>.
      </div>`;
    } else if (cluster.events_error) {
      body = html`<div class="inline-error">Failed to load events.</div>`;
    } else if (!events.length) {
      body = html`<div class="detail-note">
        ${
          cluster.events.length
            ? "No warning events match the filters."
            : "No warning events."
        }
      </div>`;
    } else {
      body = html`<ha-card>
        <div class="table-wrapper">
          <table class="detail-table events-table">
            <thead>
              <tr>
                <th>Namespace</th>
                <th>Object</th>
                <th>Reason</th>
                <th>Age</th>
                <th>Count</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              ${events.map(
                (e) => html`
                  <tr>
                    <td>${e.namespace ?? "-"}</td>
                    <td>${this._renderObject(cluster.entry_id, e)}</td>
                    <td class="event-warning">${e.reason ?? "-"}</td>
                    <td>${e.timestamp ? formatAge(e.timestamp) : "-"}</td>
                    <td>${e.count}</td>
                    <td class="detail-message">${e.message ?? ""}</td>
                  </tr>
                `,
              )}
            </tbody>
          </table>
        </div>
      </ha-card>`;
    }
    return html`<div class="cluster-section">
      ${showName ? html`<div class="cluster-name">${cluster.cluster_name}</div>` : nothing}
      ${body}
    </div>`;
  }

  static styles = [
    stateStyles,
    filterStyles,
    tableStyles,
    clusterStyles,
    detailStyles,
    css`
      .events-table td {
        padding: 8px 12px;
      }

      .object-link {
        cursor: pointer;
        color: var(--primary-color);
      }

      .object-link:hover,
      .object-link:focus-visible {
        text-decoration: underline;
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
          placeholder="Search events…"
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
      </div>
      ${this.shownClusters(clusters).map((c) => this._renderCluster(c, clusters.length > 1))}
    `;
  }
}
