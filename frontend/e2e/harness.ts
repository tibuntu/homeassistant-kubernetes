/**
 * Mounts the real panel against a fake `hass` so Playwright can drive it
 * without Home Assistant. Responses come from `fixtures.ts`; every WebSocket
 * message and service call is recorded on `window.__k8s` for assertions.
 * A service called with `returnResponse` answers from `SERVICE_RESPONSES`.
 *
 * Query string: `?fail=<ws type>` (repeatable) makes those WebSocket calls
 * reject until the spec clears `window.__k8s.fail`. `?admin=0` mounts the
 * panel as a non-admin user. The panel's `route` follows the page path.
 * `?empty=<ws type>` (repeatable) answers those list calls with no clusters.
 * `?metrics=0` reports `metrics_available: false` on every cluster (no
 * metrics-server). `?events_error=<code>` makes `kubernetes/pods/describe`
 * and every cluster of `kubernetes/events/list` report that `events_error`
 * with no events. `?clusters=2` appends a copy of
 * the first cluster (`entry_2`, `second-cluster`) to every `clusters` response,
 * with its `default` namespace renamed to `staging` so the shared namespace
 * filter must list the union of both clusters.
 *
 * Hooks on `window.__k8s`: `failCodes` maps a failing type to an error code
 * (a spec sets it via `page.evaluate`); that type then rejects with a plain
 * `{ code, message }` object like HA's WebSocket errors, else with an `Error`.
 * `subscribers` is the live list of `kubernetes/subscribe_updates` callbacks;
 * unsubscribing removes one, so specs can count leaked subscriptions.
 * `serviceResponses` overrides `SERVICE_RESPONSES` per service name.
 */
import { KubernetesPanel } from "../src/kubernetes-panel";
import type { HomeAssistant } from "../src/types/homeassistant";
import { RESPONSES, SERVICE_RESPONSES } from "./fixtures";

interface ServiceCall {
  domain: string;
  service: string;
  data?: Record<string, unknown>;
}

declare global {
  interface Window {
    __k8s: {
      /** Every `callWS` message, in order. */
      calls: Record<string, unknown>[];
      /** Every `callService` call, in order. */
      services: ServiceCall[];
      /** WebSocket types that reject. */
      fail: Set<string>;
      /** Error code per failing WebSocket type; rejects with `{ code, message }`. */
      failCodes: Record<string, string>;
      /** When set, `kubernetes/pods/logs` answers with this text. */
      logs?: string;
      /** Per-service override of `SERVICE_RESPONSES`. */
      serviceResponses?: Record<string, unknown>;
      /** Fire a `kubernetes/subscribe_updates` push to every subscriber. */
      push: () => void;
      /** Live `kubernetes/subscribe_updates` callbacks. */
      subscribers: (() => void)[];
    };
  }
}

const calls: Record<string, unknown>[] = [];
const services: ServiceCall[] = [];
const fail = new Set(new URLSearchParams(location.search).getAll("fail"));
const empty = new Set(new URLSearchParams(location.search).getAll("empty"));
const noMetrics = new URLSearchParams(location.search).get("metrics") === "0";
const twoClusters = new URLSearchParams(location.search).get("clusters") === "2";
// Read at load: switching tabs drops the query string from the URL.
const eventsError = new URLSearchParams(location.search).get("events_error");
const subscribers: (() => void)[] = [];
const failCodes: Record<string, string> = {};
window.__k8s = {
  calls,
  services,
  fail,
  failCodes,
  subscribers,
  push: () => [...subscribers].forEach((cb) => cb()),
};

// Stand-ins for HA's own elements: an undefined custom element would render
// its children anyway, but defining `ha-card` makes `loadHaElements()` return
// early instead of waiting ten seconds for HA's panel resolver.
for (const tag of ["ha-card", "ha-icon", "ha-spinner"]) {
  customElements.define(tag, class extends HTMLElement {});
}

const hass: HomeAssistant = {
  user: {
    id: "harness",
    name: "Harness",
    is_admin: new URLSearchParams(location.search).get("admin") !== "0",
  },
  async callWS<T>(msg: Record<string, unknown>): Promise<T> {
    calls.push(msg);
    const type = String(msg.type);
    if (fail.has(type)) {
      const message = `harness: ${type} failed`;
      if (type in failCodes) throw { code: failCodes[type], message };
      throw new Error(message);
    }
    if (type === "kubernetes/pods/logs" && window.__k8s.logs !== undefined) {
      return { logs: window.__k8s.logs, truncated: false } as T;
    }
    if (empty.has(type)) return { clusters: [] } as T;
    if (!(type in RESPONSES)) throw new Error(`harness: no fixture for ${type}`);
    const response = structuredClone(RESPONSES[type]) as {
      clusters?: {
        metrics_available?: boolean;
        entry_id?: string;
        cluster_name?: string;
      }[];
      events?: unknown[];
      events_error?: string | null;
    };
    // `?events_error=forbidden` degrades pods/describe to detail-only and
    // reports that error for every cluster of events/list.
    if (eventsError && type === "kubernetes/pods/describe") {
      response.events = [];
      response.events_error = eventsError;
    }
    if (eventsError && type === "kubernetes/events/list") {
      for (const c of response.clusters as {
        events: unknown[];
        events_error: string;
      }[]) {
        c.events = [];
        c.events_error = eventsError;
      }
    }
    if (noMetrics) {
      response.clusters?.forEach((c) => {
        if (c.metrics_available !== undefined) c.metrics_available = false;
      });
    }
    if (twoClusters && response.clusters?.length) {
      const second = {
        ...structuredClone(response.clusters[0]),
        entry_id: "entry_2",
        cluster_name: "second-cluster",
      };
      for (const value of Object.values(second)) {
        if (!Array.isArray(value)) continue;
        for (const item of value) {
          if (item?.namespace === "default") item.namespace = "staging";
        }
      }
      response.clusters.push(second);
    }
    return response as T;
  },
  async callService(domain, service, data, _target, _notifyOnError, returnResponse) {
    services.push({ domain, service, data });
    const response =
      window.__k8s.serviceResponses?.[service] ?? SERVICE_RESPONSES[service];
    return { response: returnResponse ? response : undefined };
  },
  connection: {
    async subscribeMessage<T>(callback: (msg: T) => void, msg: { type: string }) {
      if (msg.type === "kubernetes/subscribe_updates") {
        const cb = () => callback({} as T);
        subscribers.push(cb);
        return async () => {
          const i = subscribers.indexOf(cb);
          if (i >= 0) subscribers.splice(i, 1);
        };
      }
      return async () => {};
    },
  },
};

// No HA router here: the panel lives at /e2e/harness.html[/<tab>][?filters]
// and `route` is derived from the URL, like HA derives it from /kubernetes.
// Specs serve the harness page for the sub-paths (see panel.spec.ts).
const PREFIX = "/e2e/harness.html";
const routeFromLocation = () => ({
  prefix: PREFIX,
  path: location.pathname.slice(PREFIX.length),
});

const panel = new KubernetesPanel();
panel.hass = hass;
panel.route = routeFromLocation();
const syncRoute = () => {
  panel.route = routeFromLocation();
};
window.addEventListener("location-changed", syncRoute);
window.addEventListener("popstate", syncRoute);
document.body.append(panel);
