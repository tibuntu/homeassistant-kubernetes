/**
 * Pieces shared by the pod and workload detail dialogs: the describe
 * response's events part, its rendering and the dialog styles.
 */
import { html, css } from "lit";
import { formatAge } from "../utils/format";

export const RBAC_DOCS_URL =
  "https://github.com/tibuntu/homeassistant-kubernetes/blob/main/docs/RBAC.md";

export interface K8sEvent {
  type: string | null;
  reason: string | null;
  message: string | null;
  count: number;
  timestamp: string | null;
}

export interface Condition {
  type: string;
  status: string;
  reason: string | null;
  message: string | null;
}

/** The events part of both describe responses (pods and workloads). */
export interface DescribeEvents {
  events: K8sEvent[];
  events_error: "forbidden" | "events_failed" | null;
}

export function renderConditions(conditions: Condition[]) {
  return conditions.map(
    (c) =>
      html`<div>${c.type}: ${c.status}${c.reason ? html` (${c.reason})` : ""}</div>`,
  );
}

/** Events table, or the forbidden/failed/empty notice; `noun` names the object. */
export function renderEvents(detail: DescribeEvents, noun: string) {
  if (detail.events_error === "forbidden") {
    return html`<div class="inline-error events-forbidden">
      The integration's ServiceAccount needs <code>get</code> and <code>list</code> on
      <code>events</code> — see the
      <a href=${RBAC_DOCS_URL} target="_blank" rel="noreferrer">RBAC docs</a>.
    </div>`;
  }
  if (detail.events_error) {
    return html`<div class="inline-error">Failed to load events.</div>`;
  }
  if (!detail.events.length) {
    return html`<div class="detail-note">No events recorded for this ${noun}.</div>`;
  }
  return html`
    <table class="detail-table events-table">
      <thead>
        <tr>
          <th>Type</th>
          <th>Reason</th>
          <th>Age</th>
          <th>Count</th>
          <th>Message</th>
        </tr>
      </thead>
      <tbody>
        ${detail.events.map(
          (e) => html`
            <tr>
              <td class=${e.type === "Warning" ? "event-warning" : ""}>
                ${e.type ?? "-"}
              </td>
              <td>${e.reason ?? "-"}</td>
              <td>${e.timestamp ? formatAge(e.timestamp) : "-"}</td>
              <td>${e.count}</td>
              <td class="detail-message">${e.message ?? ""}</td>
            </tr>
          `,
        )}
      </tbody>
    </table>
  `;
}

export const detailStyles = css`
  .confirm-dialog.detail-dialog {
    max-width: 860px;
    max-height: 85vh;
    overflow-y: auto;
  }

  .detail-section {
    margin-bottom: 16px;
  }

  .detail-section h4 {
    margin: 0 0 8px;
    font-size: 14px;
  }

  .detail-summary {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 4px 16px;
    font-size: 13px;
    margin: 0;
  }

  .detail-summary dt {
    color: var(--secondary-text-color);
  }

  .detail-summary dd {
    margin: 0;
    word-break: break-all;
  }

  .detail-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  .detail-table th,
  .detail-table td {
    text-align: left;
    padding: 4px 8px;
    vertical-align: top;
    border-bottom: 1px solid var(--divider-color);
  }

  .detail-table .detail-message {
    color: var(--secondary-text-color);
    word-break: break-word;
  }

  .detail-table .event-warning {
    color: var(--warning-color, #ff9800);
    font-weight: 500;
  }

  .detail-note {
    font-size: 12px;
    color: var(--secondary-text-color);
    margin-bottom: 8px;
  }

  .inline-error {
    padding: 10px 16px;
    margin-bottom: 12px;
    border-radius: 8px;
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
    color: var(--error-color, #f44336);
    font-size: 14px;
  }

  .inline-error a {
    color: inherit;
  }
`;
