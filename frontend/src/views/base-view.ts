import { LitElement, html, nothing, PropertyValues, TemplateResult } from "lit";
import { property, state } from "lit/decorators.js";
import { ref } from "lit/directives/ref.js";
import type { HomeAssistant } from "../types/homeassistant";
import { errorMessage } from "../utils/format";
import { queryParam, replaceQuery } from "../utils/nav";

/** What every view's per-cluster data shares. */
export interface ClusterRef {
  entry_id: string;
  cluster_name: string;
}

/**
 * Base class for the panel's data views.
 *
 * Owns the load/refresh lifecycle every view shares: initial load, 60 s
 * polling (paused while the tab is hidden), the `kubernetes/subscribe_updates`
 * push subscription with a 1 s debounce, an in-flight guard, and the
 * loading / error / empty preamble. Subclasses implement `fetchData()` (call
 * the WebSocket API and assign `this._data`) and start `render()` with
 * `renderState()`.
 *
 * `T` is the WebSocket response type stored in `_data`.
 */
export abstract class K8sDataView<T> extends LitElement {
  @property({ attribute: false }) public hass!: HomeAssistant;

  @state() protected _data: T | null = null;
  @state() protected _loading = true;
  @state() protected _error: string | null = null;

  /** Poll interval in ms; `0` disables polling and the visibility handling. */
  protected pollMs = 60_000;
  /** Subscribe to coordinator push updates. */
  protected subscribe = true;
  /** Error shown when `fetchData()` throws something without a message. */
  protected loadErrorFallback = "Failed to load data";
  /** Text of the empty state. */
  protected emptyMessage = "No Kubernetes clusters configured.";

  private _refreshInterval?: ReturnType<typeof setInterval>;
  private _loadingInFlight = false;
  private _boundVisibilityHandler = this._handleVisibilityChange.bind(this);
  private _unsubUpdates?: () => Promise<void>;
  /** Bumped on every subscribe and on disconnect, so a late result can tell it is stale. */
  private _subscribeGen = 0;
  private _updateDebounce?: ReturnType<typeof setTimeout>;
  private _reloadTimer?: ReturnType<typeof setTimeout>;

  /** Panel URL prefix (`route.prefix`), set by the panel. */
  @property({ attribute: false }) public prefix = "";
  /** Path segment of the view's tab (`pods`); empty for views without filters. */
  protected tab = "";

  /** Entry id of the `cluster` URL parameter; empty shows every cluster. */
  @state() protected _cluster = "";

  /** Set the filter state from `location.search`; the default is "no filters". */
  protected readQuery(): void {}

  private _readQuery(): void {
    this._cluster = queryParam("cluster") ?? "";
    this.readQuery();
  }

  /** The view's clusters; override when `_data` has no `clusters` list. */
  protected clusterList(): ClusterRef[] {
    return (this._data as { clusters?: ClusterRef[] } | null)?.clusters ?? [];
  }

  /** `clusters` narrowed to the cluster filter. */
  protected shownClusters<C extends ClusterRef>(clusters: C[]): C[] {
    return this._cluster
      ? clusters.filter((c) => c.entry_id === this._cluster)
      : clusters;
  }

  /** `target` pinned to `entryId`'s cluster when the panel shows several. */
  protected clusterTarget(target: string, entryId: string): string {
    if (this.clusterList().length < 2) return target;
    return `${target}${target.includes("?") ? "&" : "?"}cluster=${encodeURIComponent(entryId)}`;
  }

  protected willUpdate(changed: PropertyValues): void {
    super.willUpdate(changed);
    // A cluster that is no longer configured falls back to "all".
    const known = this.clusterList();
    if (
      this._cluster &&
      known.length &&
      !known.some((c) => c.entry_id === this._cluster)
    ) {
      this._cluster = "";
    }
    if (changed.has("_cluster")) this._syncQuery({ cluster: this._cluster });
  }

  /** Cluster `<select>` for a view's `.filters` bar; hidden with one cluster. */
  protected renderClusterFilter(): TemplateResult | typeof nothing {
    const clusters = this.clusterList();
    if (clusters.length < 2) return nothing;
    return html`<select
      class="filter-select cluster-filter"
      aria-label="Cluster"
      .value=${this._cluster}
      @change=${(e: Event) => {
        this._cluster = (e.target as HTMLSelectElement).value;
      }}
    >
      <option value="">All clusters</option>
      ${clusters.map(
        (c) =>
          html`<option value=${c.entry_id} ?selected=${c.entry_id === this._cluster}>
            ${c.cluster_name}
          </option>`,
      )}
    </select>`;
  }

  /** Whether the URL currently shows this view's tab inside this panel. */
  private _inTab(): boolean {
    return (
      this.tab !== "" &&
      location.pathname.replace(/\/$/, "") === `${this.prefix}/${this.tab}`
    );
  }

  /**
   * Mirror filter state into the URL. A view that was just replaced by another
   * tab may still run one last update; it must not write onto the new tab's URL
   * or onto another HA page.
   */
  protected _syncQuery(params: Record<string, string>): void {
    if (this.isConnected && this._inTab()) replaceQuery(params);
  }

  // Our own `replaceQuery` fires neither event, so these only see outside
  // navigation: a notification link, a tab click on the current tab, back/forward.
  private _onLocationChange = () => {
    if (this._inTab()) this._readQuery();
  };

  connectedCallback(): void {
    super.connectedCallback();
    this._readQuery();
    window.addEventListener("location-changed", this._onLocationChange);
    window.addEventListener("popstate", this._onLocationChange);
    // A re-attach (the first attach starts in firstUpdated): teardown stopped everything.
    if (this.hasUpdated) this._startLifecycle();
  }

  /** Fetch from the backend and assign `this._data`. Throw to show the error card. */
  protected abstract fetchData(): Promise<void>;

  /**
   * Whether a previous load produced data. While `false`, `_loadData()` shows
   * the spinner; afterwards refreshes keep the stale view visible.
   */
  protected hasData(): boolean {
    return this._data !== null;
  }

  protected firstUpdated(_changedProps: PropertyValues): void {
    this._startLifecycle();
  }

  /** Initial load, polling, visibility handling and the push subscription. */
  private _startLifecycle(): void {
    this._loadData();
    if (this.pollMs > 0) {
      this._startPolling();
      document.addEventListener("visibilitychange", this._boundVisibilityHandler);
    }
    if (this.subscribe) void this._subscribeUpdates();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.removeEventListener("location-changed", this._onLocationChange);
    window.removeEventListener("popstate", this._onLocationChange);
    this._subscribeGen++;
    this._stopPolling();
    document.removeEventListener("visibilitychange", this._boundVisibilityHandler);
    void this._unsubUpdates?.().catch(() => {});
    this._unsubUpdates = undefined;
    if (this._updateDebounce) {
      clearTimeout(this._updateDebounce);
      this._updateDebounce = undefined;
    }
    if (this._reloadTimer) {
      clearTimeout(this._reloadTimer);
      this._reloadTimer = undefined;
    }
  }

  private _handleVisibilityChange(): void {
    if (document.hidden) {
      this._stopPolling();
    } else {
      this._loadData();
      this._startPolling();
    }
  }

  private _startPolling(): void {
    if (!this._refreshInterval) {
      this._refreshInterval = setInterval(() => this._loadData(), this.pollMs);
    }
  }

  private _stopPolling(): void {
    if (this._refreshInterval) {
      clearInterval(this._refreshInterval);
      this._refreshInterval = undefined;
    }
  }

  private async _subscribeUpdates(): Promise<void> {
    const gen = ++this._subscribeGen;
    try {
      const unsub = await this.hass.connection.subscribeMessage(
        () => this._scheduleLoad(),
        { type: "kubernetes/subscribe_updates" },
      );
      if (!this.isConnected || gen !== this._subscribeGen) {
        void unsub().catch(() => {});
        return;
      }
      this._unsubUpdates = unsub;
    } catch {
      // Backend without subscription support — interval polling covers it.
    }
  }

  private _scheduleLoad(): void {
    if (document.hidden) return;
    if (this._updateDebounce) return;
    this._updateDebounce = setTimeout(() => {
      this._updateDebounce = undefined;
      this._loadData();
    }, 1000);
  }

  /** Reload after `delayMs`, replacing any pending reload. */
  protected _scheduleReload(delayMs: number): void {
    if (this._reloadTimer) clearTimeout(this._reloadTimer);
    this._reloadTimer = setTimeout(() => {
      this._reloadTimer = undefined;
      this._loadData();
    }, delayMs);
  }

  /** Guarded load: one request at a time, spinner only before the first data. */
  protected async _loadData(): Promise<void> {
    // A reload scheduled after an awaited action can fire once the tab is gone.
    if (!this.isConnected || this._loadingInFlight) return;
    this._loadingInFlight = true;
    if (!this.hasData()) {
      this._loading = true;
    }
    try {
      await this.fetchData();
      this._error = null;
    } catch (err: unknown) {
      this._error = errorMessage(err, this.loadErrorFallback);
    } finally {
      this._loading = false;
      this._loadingInFlight = false;
    }
  }

  /**
   * Escape-to-close handler for a `.confirm-overlay`. Pass the same
   * `onClose`-or-`nothing` value the overlay's `@click` ternary already
   * uses to gate click-to-cancel while an action is in flight. Pair with
   * `_autofocusOverlay()` below so the overlay actually holds focus and
   * receives the keydown.
   *
   * `onClose` is invoked with the view as `this`, the way Lit invokes
   * `@click=${this._cancelX}` listeners, so the same unbound method
   * reference works for both; calling it bare left `this` undefined inside
   * the method (caught by the Playwright Escape flow).
   */
  protected _onOverlayKeydown(onClose: (() => void) | typeof nothing) {
    return (e: KeyboardEvent): void => {
      if (e.key === "Escape" && onClose !== nothing) onClose.call(this);
    };
  }

  /**
   * `ref()` directive for a `.confirm-overlay`: focuses the element as soon
   * as it's rendered. A plain `autofocus` attribute is dropped by the
   * browser here — the overlay is inserted after the user already clicked
   * a trigger button, well past the document's one-shot autofocus window —
   * so focus (and therefore the Escape keydown) needs to be requested
   * explicitly. Pair with `tabindex="-1"` on the same element.
   *
   * The focus call is deferred to a microtask: on the render that creates
   * the overlay, Lit commits directive values (and so invokes this callback)
   * *before* it inserts the cloned template into the DOM, and `focus()` on a
   * disconnected element is a no-op. Without the deferral the overlay only
   * gained focus on the next re-render, so Escape did nothing right after
   * opening a dialog (caught by the Playwright Escape flow).
   *
   * The `:focus-within` guard matters: `ref()` re-invokes its callback on
   * every render (each call to this method returns a fresh closure), and
   * these overlays re-render on every keystroke in their form fields, every
   * 1 s subscription push, and every 60 s poll. Without the guard, focus
   * would be yanked back to the overlay from whatever's focused inside the
   * dialog (e.g. the scale input) after each of those.
   */
  protected _autofocusOverlay() {
    return ref((el?: Element) => {
      const host = el as HTMLElement | undefined;
      if (!host) return;
      queueMicrotask(() => {
        if (host.isConnected && !host.matches(":focus-within")) {
          host.focus({ preventScroll: true });
        }
      });
    });
  }

  /** Banner for a failed refresh while earlier data is still shown. */
  protected renderStaleHint(): TemplateResult | typeof nothing {
    if (!this._error || !this.hasData()) return nothing;
    return html`<div class="stale-hint" role="status">
      Last refresh failed: ${this._error}. Showing earlier data.
    </div>`;
  }

  /**
   * Loading spinner, error card or empty message, or `nothing` when the view
   * should render its data. `empty` is the view's own "no items" test.
   */
  protected renderState(empty: boolean): TemplateResult | typeof nothing {
    if (this._loading) {
      return html`
        <div class="loading">
          <ha-spinner></ha-spinner>
        </div>
      `;
    }

    // A failed refresh keeps the loaded view (and any open dialog): the error
    // card would otherwise replace both until the next poll succeeds.
    if (this._error && !this.hasData()) {
      return html`
        <ha-card>
          <div class="error-card">
            <ha-icon icon="mdi:alert-circle"></ha-icon>
            <p>${this._error}</p>
            <button class="retry-btn" @click=${this._loadData}>Retry</button>
          </div>
        </ha-card>
      `;
    }

    if (empty) {
      return html`<div class="empty">${this.emptyMessage}</div>`;
    }

    return nothing;
  }
}
