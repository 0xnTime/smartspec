import { api, readError } from "../lib/http.js";
import { html } from "../lib/html.js";
import { openModal, closeModal, wireModal } from "../lib/modal.js";
import { collectPayload, clearFormError, wireSubmit } from "../lib/forms.js";
import {
  requirementTypeLabel,
  requirementPriorityLabel,
  requirementStatusLabel,
} from "../domain/labels.js";
import { state } from "./store.js";
import { commentSection, wireComments } from "./comments.js";
import { attachmentSection, wireAttachments } from "./attachments.js";
import { historySection, wireHistory } from "./history.js";

const requirementModal = document.getElementById("requirement-modal");
const requirementForm = document.getElementById("requirement-form");
const requirementError = document.getElementById("requirement-error");

const editModal = document.getElementById("requirement-edit-modal");
const editForm = document.getElementById("requirement-edit-form");
const editError = document.getElementById("requirement-edit-error");

const REQUIREMENT_FIELDS = {
  title: { required: true },
  description: { required: true },
  type: { required: true },
  priority: { required: true },
  actor: { required: true },
  acceptance_criteria: { required: true },
  business_rules: {},
  dependencies: {},
};

const EDIT_FIELDS = [
  "title",
  "description",
  "priority",
  "actor",
  "acceptance_criteria",
  "business_rules",
  "dependencies",
];

let editingId = null;
let currentRequirements = [];

const STATUS_ACTIONS = {
  draft: [
    { to: "in_review", label: "Enviar para revisão", intent: "primary", roles: ["admin", "analyst"] },
  ],
  in_review: [
    { to: "approved", label: "Aprovar", intent: "primary", roles: ["admin", "client"] },
    { to: "changes_requested", label: "Solicitar mudanças", intent: "ghost", roles: ["admin", "client"] },
    { to: "rejected", label: "Rejeitar", intent: "danger", roles: ["admin", "client"] },
  ],
  changes_requested: [
    { to: "in_review", label: "Reenviar para revisão", intent: "primary", roles: ["admin", "analyst"] },
  ],
  rejected: [
    { to: "draft", label: "Reabrir", intent: "ghost", roles: ["admin"] },
  ],
  approved: [
    { to: "draft", label: "Reabrir", intent: "ghost", roles: ["admin"] },
  ],
};

function statusActionsFor(status, role) {
  return (STATUS_ACTIONS[status] || []).filter((action) =>
    action.roles.includes(role)
  );
}

export async function loadRequirements(projectId) {
  const listEl = document.getElementById("requirement-list");
  if (!listEl) return;
  const response = await api(`/api/projects/${projectId}/requirements`);
  if (!response.ok) {
    listEl.innerHTML =
      '<p class="empty-state">Não foi possível carregar os requisitos.</p>';
    return;
  }
  renderRequirements(listEl, await response.json());
}

function renderRequirements(listEl, requirements) {
  currentRequirements = requirements;
  if (!requirements.length) {
    listEl.innerHTML =
      '<p class="empty-state">Nenhum requisito ainda. Adicione o primeiro requisito deste projeto.</p>';
    return;
  }
  const canWrite =
    state.currentProject &&
    (state.currentProject.my_role === "admin" ||
      state.currentProject.my_role === "analyst");
  const role = state.currentProject ? state.currentProject.my_role : null;

  listEl.innerHTML = requirements
    .map((req) => {
      const actions = statusActionsFor(req.status, role);
      const actionsRow = actions.length
        ? html`
          <div class="req-card__actions">
            ${actions.map(
              (action) => html`
                <button
                  type="button"
                  class="btn btn--${action.intent} btn--sm"
                  data-status-to="${action.to}"
                  data-req-id="${req.id}"
                >${action.label}</button>`
            )}
          </div>`
        : "";
      return html`
        <article class="req-card">
          <div class="req-card__top">
            <span class="badge badge--code">${req.code}</span>
            <span class="req-card__title">${req.title}</span>
            ${
              canWrite
                ? html`<button type="button" class="btn btn--ghost btn--auto req-card__edit" data-edit="${req.id}">Editar</button>`
                : ""
            }
          </div>
          <div class="req-card__tags">
            <span class="badge badge--type">${requirementTypeLabel(req.type)}</span>
            <span class="badge badge--prio badge--prio-${req.priority}"><span class="dot"></span>${requirementPriorityLabel(req.priority)}</span>
            <span class="badge badge--status badge--status-${req.status}">${requirementStatusLabel(req.status)}</span>
          </div>
          ${actionsRow}
          ${commentSection(req.id)}
          ${attachmentSection(req.id)}
          ${historySection(req.id)}
        </article>`;
    })
    .join("");

  listEl.querySelectorAll("[data-edit]").forEach((button) => {
    button.addEventListener("click", () =>
      openRequirementEditModal(button.dataset.edit)
    );
  });

  listEl.querySelectorAll("[data-status-to]").forEach((button) => {
    button.addEventListener("click", () =>
      changeStatus(button.dataset.reqId, button.dataset.statusTo)
    );
  });

  wireComments(listEl);
  wireAttachments(listEl);
  wireHistory(listEl);
}

async function changeStatus(requirementId, targetStatus) {
  if (!state.currentProject) return;
  try {
    const response = await api(
      `/api/projects/${state.currentProject.id}/requirements/${requirementId}/status`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: targetStatus }),
      }
    );
    if (!response.ok) {
      alert(await readError(response));
    }
    await loadRequirements(state.currentProject.id);
  } catch (err) {
    if (err.message !== "unauthorized") {
      await loadRequirements(state.currentProject.id);
    }
  }
}

export function openRequirementModal() {
  if (!state.currentProject) return;
  requirementForm.reset();
  requirementForm.elements.type._smartSync?.();
  requirementForm.elements.priority._smartSync?.();
  clearFormError(requirementError);
  openModal(requirementModal);
}

function openRequirementEditModal(requirementId) {
  if (!state.currentProject) return;
  const req = currentRequirements.find((r) => r.id === requirementId);
  if (!req) return;
  editingId = requirementId;
  clearFormError(editError);
  for (const field of EDIT_FIELDS) {
    editForm.elements[field].value = req[field] ?? "";
  }
  editForm.elements.priority._smartSync?.();
  openModal(editModal);
}

export function initRequirements() {
  wireModal(requirementModal);
  wireSubmit(requirementForm, {
    errorEl: requirementError,
    url: () => `/api/projects/${state.currentProject.id}/requirements`,
    getPayload: () => {
      if (!state.currentProject) return null;
      return collectPayload(requirementForm, REQUIREMENT_FIELDS);
    },
    onSuccess: async () => {
      closeModal(requirementModal);
      requirementForm.reset();
      await loadRequirements(state.currentProject.id);
    },
  });

  wireModal(editModal);
  wireSubmit(editForm, {
    errorEl: editError,
    method: "PATCH",
    url: () =>
      `/api/projects/${state.currentProject.id}/requirements/${editingId}`,
    getPayload: () => {
      if (!state.currentProject || !editingId) return null;
      const payload = {};
      for (const field of EDIT_FIELDS) {
        payload[field] = editForm.elements[field].value.trim();
      }
      return payload;
    },
    onSuccess: async () => {
      closeModal(editModal);
      editingId = null;
      await loadRequirements(state.currentProject.id);
    },
  });
}
