import { api } from "../lib/http.js";
import { html } from "../lib/html.js";
import { formatDateTime } from "../lib/format.js";
import { requirementPriorityLabel, requirementStatusLabel } from "../domain/labels.js";
import { state } from "./store.js";

function historyUrl(requirementId) {
  return `/api/projects/${state.currentProject.id}/requirements/${requirementId}/history`;
}

const FIELD_LABELS = {
  title: "Título",
  description: "Descrição",
  priority: "Prioridade",
  actor: "Ator",
  acceptance_criteria: "Critérios de aceitação",
  business_rules: "Regras de negócio",
  dependencies: "Dependências",
  status: "Status",
};

function fieldLabel(field) {
  return FIELD_LABELS[field] || field;
}

function formatValue(field, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (field === "priority") return requirementPriorityLabel(value);
  if (field === "status") return requirementStatusLabel(value);
  const text = String(value);
  const truncated = text.length > 80 ? `${text.slice(0, 80)}…` : text;
  return `"${truncated}"`;
}

function renderTimeline(panel, entries) {
  const listEl = panel.querySelector("[data-history-list]");
  if (!entries.length) {
    listEl.innerHTML =
      '<p class="history__empty">Nenhuma alteração registrada ainda.</p>';
    return;
  }
  listEl.innerHTML = entries
    .map((entry) => {
      const changesRow =
        entry.action === "updated" && entry.changes
          ? html`
            <ul class="history__changes">
              ${Object.entries(entry.changes).map(
                ([field, diff]) => html`
                  <li class="history__change">
                    <span class="history__field">${fieldLabel(field)}:</span>
                    ${formatValue(field, diff.old)} → ${formatValue(field, diff.new)}
                  </li>`
              )}
            </ul>`
          : "";
      return html`
        <div class="history-entry">
          <div class="history-entry__head">
            <span class="history-entry__actor">${entry.actor_name}</span>
            <span class="history-entry__time">${formatDateTime(entry.created_at)}</span>
          </div>
          <div class="history-entry__summary">${entry.summary}</div>
          ${changesRow}
        </div>`;
    })
    .join("");
}

export async function loadHistory(panel, requirementId) {
  const listEl = panel.querySelector("[data-history-list]");
  const response = await api(historyUrl(requirementId));
  if (!response.ok) {
    listEl.innerHTML =
      '<p class="history__empty">Não foi possível carregar o histórico.</p>';
    return;
  }
  renderTimeline(panel, await response.json());
}

export function historySection(requirementId) {
  return html`
    <div class="history" data-history-for="${requirementId}">
      <button type="button" class="history__toggle" data-history-toggle>
        Histórico
      </button>
      <div class="history__panel" hidden>
        <div class="history__list" data-history-list aria-live="polite"></div>
      </div>
    </div>`;
}

export function wireHistory(listEl) {
  listEl.querySelectorAll("[data-history-for]").forEach((panel) => {
    const requirementId = panel.dataset.historyFor;
    const toggle = panel.querySelector("[data-history-toggle]");
    const body = panel.querySelector(".history__panel");
    let loaded = false;

    toggle.addEventListener("click", async () => {
      const opening = body.hidden;
      body.hidden = !opening;
      toggle.classList.toggle("history__toggle--open", opening);
      if (opening && !loaded) {
        loaded = true;
        await loadHistory(panel, requirementId);
      }
    });
  });
}
