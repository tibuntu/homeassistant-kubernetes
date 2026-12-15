import { LitElement, html, css, PropertyValues } from "lit";
import { customElement, property } from "lit/decorators.js";
import type { HomeAssistant } from "./types/homeassistant";
import { loadHaElements } from "./utils/load-ha-elements";
import "./views/k8s-overview";
import "./views/k8s-nodes-table";
import "./views/k8s-pods-table";
import "./views/k8s-network";
import "./views/k8s-storage";
import "./views/k8s-events";
import "./views/k8s-workloads";
import "./views/k8s-settings";
import { navigate } from "./utils/nav";

type Tab =
  | "overview"
  | "nodes"
  | "workloads"
  | "pods"
  | "network"
  | "storage"
  | "events"
  | "settings";

const TABS = [
  { id: "overview", label: "Overview", icon: "mdi:view-dashboard" },
  { id: "nodes", label: "Nodes", icon: "mdi:server" },
  { id: "workloads", label: "Workloads", icon: "mdi:application-cog" },
  { id: "pods", label: "Pods", icon: "mdi:cube-outline" },
  { id: "network", label: "Network", icon: "mdi:lan" },
  { id: "storage", label: "Storage", icon: "mdi:harddisk" },
  { id: "events", label: "Events", icon: "mdi:alert-outline" },
  { id: "settings", label: "Settings", icon: "mdi:cog" },
] as const satisfies { id: Tab; label: string; icon: string }[];

@customElement("kubernetes-panel")
export class KubernetesPanel extends LitElement {
  @property({ attribute: false }) public hass!: HomeAssistant;
  @property({ type: Boolean, reflect: true }) public narrow = false;
  /** `{prefix, path}` from HA's router; `path` (`/pods`) selects the tab. */
  @property({ attribute: false }) public route!: { prefix: string; path: string };
  @property({ attribute: false }) public panel!: Record<string, unknown>;

  private get _tab(): Tab {
    const id = this.route?.path.split("/")[1];
    return TABS.find((t) => t.id === id)?.id ?? "overview";
  }

  protected firstUpdated(_changedProps: PropertyValues): void {
    loadHaElements();
  }

  private _handleTabChange(tab: Tab): void {
    navigate(`${this.route.prefix}${tab === "overview" ? "" : `/${tab}`}`);
  }

  private _toggleSidebar(): void {
    this.dispatchEvent(
      new Event("hass-toggle-menu", { bubbles: true, composed: true }),
    );
  }

  static styles = css`
    :host {
      display: flex;
      flex-direction: column;
      height: 100%;
      /* Theme-wide panel background (HA 2026.11+); older versions fall back. */
      background: var(--ha-panel-background, var(--primary-background-color));
      color: var(--primary-text-color);
    }

    .toolbar {
      display: flex;
      align-items: center;
      height: 56px;
      padding: 0 16px;
      background: var(--app-header-background-color, var(--primary-color));
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
      font-size: 20px;
      box-sizing: border-box;
    }

    .toolbar h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 400;
      flex: 1;
    }

    .menu-btn {
      display: none;
      cursor: pointer;
      margin-right: 8px;
      --mdc-icon-size: 24px;
    }

    :host([narrow]) .menu-btn {
      display: block;
    }

    .tab-bar {
      display: flex;
      border-bottom: 1px solid var(--divider-color);
      overflow-x: auto;
      scrollbar-width: none;
    }

    .tab-bar::-webkit-scrollbar {
      display: none;
    }

    .tab {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 12px 20px;
      cursor: pointer;
      font-size: 14px;
      color: var(--secondary-text-color);
      border-bottom: 2px solid transparent;
      white-space: nowrap;
      transition:
        color 0.2s,
        border-color 0.2s;
      user-select: none;
      --mdc-icon-size: 20px;
    }

    .tab:hover {
      color: var(--primary-text-color);
    }

    .tab[active] {
      color: var(--primary-color);
      border-bottom-color: var(--primary-color);
    }

    .content {
      padding: 16px;
      overflow-y: auto;
      flex: 1;
      box-sizing: border-box;
    }
  `;

  protected render() {
    return html`
      <div class="toolbar">
        <div
          class="menu-btn"
          role="button"
          tabindex="0"
          @click=${this._toggleSidebar}
          @keydown=${(e: KeyboardEvent) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              this._toggleSidebar();
            }
          }}
        >
          <ha-icon icon="mdi:menu"></ha-icon>
        </div>
        <h1>Kubernetes</h1>
      </div>
      <div class="tab-bar">
        ${TABS.map(
          (tab) => html`
            <div
              class="tab"
              role="button"
              tabindex="0"
              ?active=${this._tab === tab.id}
              @click=${() => this._handleTabChange(tab.id)}
              @keydown=${(e: KeyboardEvent) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  this._handleTabChange(tab.id);
                }
              }}
            >
              <ha-icon icon=${tab.icon}></ha-icon>
              <span>${tab.label}</span>
            </div>
          `,
        )}
      </div>
      <div class="content">${this._renderActiveTab()}</div>
    `;
  }

  private _renderActiveTab() {
    switch (this._tab) {
      case "overview":
        return html`<k8s-overview
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-overview>`;
      case "nodes":
        return html`<k8s-nodes-table
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-nodes-table>`;
      case "pods":
        return html`<k8s-pods-table
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-pods-table>`;
      case "workloads":
        return html`<k8s-workloads
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-workloads>`;
      case "network":
        return html`<k8s-network
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-network>`;
      case "storage":
        return html`<k8s-storage
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-storage>`;
      case "events":
        return html`<k8s-events
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-events>`;
      case "settings":
        return html`<k8s-settings
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-settings>`;
    }
  }
}
