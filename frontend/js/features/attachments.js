import { API_BASE } from "../../config.js";
import { api, readError } from "../lib/http.js";
import { html } from "../lib/html.js";
import { formatDateTime, formatBytes } from "../lib/format.js";
import { state } from "./store.js";

function attachmentsUrl(requirementId) {
  return `/api/projects/${state.currentProject.id}/requirements/${requirementId}/attachments`;
}

function downloadHref(requirementId, attachmentId) {
  return `${API_BASE}${attachmentsUrl(requirementId)}/${attachmentId}`;
}

function canDelete(attachment) {
  return (
    attachment.uploaded_by_id === state.currentUserId ||
    (state.currentProject && state.currentProject.my_role === "admin")
  );
}

function renderList(panel, attachments) {
  const requirementId = panel.dataset.attachmentsFor;
  const listEl = panel.querySelector("[data-attachment-list]");
  if (!attachments.length) {
    listEl.innerHTML =
      '<p class="attachments__empty">Nenhum anexo ainda. Adicione evidências.</p>';
    return;
  }
  listEl.innerHTML = attachments
    .map(
      (att) => html`
        <div class="attachment">
          <a
            class="attachment__name"
            href="${downloadHref(requirementId, att.id)}"
            target="_blank"
            rel="noopener"
          >${att.filename}</a>
          <span class="attachment__meta">
            ${formatBytes(att.size_bytes)} · ${att.uploaded_by_name} ·
            ${formatDateTime(att.created_at)}
          </span>
          ${
            canDelete(att)
              ? html`<button type="button" class="attachment__delete" data-delete-attachment="${att.id}" aria-label="Excluir anexo">&times;</button>`
              : ""
          }
        </div>`
    )
    .join("");

  listEl.querySelectorAll("[data-delete-attachment]").forEach((button) => {
    button.addEventListener("click", () =>
      deleteAttachment(panel, button.dataset.deleteAttachment)
    );
  });
}

export async function loadList(panel, requirementId) {
  const listEl = panel.querySelector("[data-attachment-list]");
  const response = await api(attachmentsUrl(requirementId));
  if (!response.ok) {
    listEl.innerHTML =
      '<p class="attachments__empty">Não foi possível carregar os anexos.</p>';
    return;
  }
  renderList(panel, await response.json());
}

async function uploadAttachment(panel, requirementId, input) {
  const file = input.files && input.files[0];
  if (!file) return;
  const body = new FormData();
  body.append("file", file);
  const response = await api(attachmentsUrl(requirementId), {
    method: "POST",
    body,
  });
  input.value = "";
  if (!response.ok) {
    alert(await readError(response));
    return;
  }
  await loadList(panel, requirementId);
}

async function deleteAttachment(panel, attachmentId) {
  const requirementId = panel.dataset.attachmentsFor;
  const response = await api(`${attachmentsUrl(requirementId)}/${attachmentId}`, {
    method: "DELETE",
  });
  if (!response.ok && response.status !== 204) {
    alert(await readError(response));
  }
  await loadList(panel, requirementId);
}

export function attachmentSection(requirementId) {
  return html`
    <div class="attachments" data-attachments-for="${requirementId}">
      <button type="button" class="attachments__toggle" data-attachments-toggle>
        Anexos
      </button>
      <div class="attachments__panel" hidden>
        <div class="attachments__list" data-attachment-list aria-live="polite"></div>
        <div class="attachments__compose">
          <input
            type="file"
            class="attachments__input"
            data-attachment-input
          />
          <button type="button" class="btn btn--primary btn--sm" data-attachment-submit>
            Enviar
          </button>
        </div>
      </div>
    </div>`;
}

export function wireAttachments(listEl) {
  listEl.querySelectorAll("[data-attachments-for]").forEach((panel) => {
    const requirementId = panel.dataset.attachmentsFor;
    const toggle = panel.querySelector("[data-attachments-toggle]");
    const body = panel.querySelector(".attachments__panel");
    let loaded = false;

    toggle.addEventListener("click", async () => {
      const opening = body.hidden;
      body.hidden = !opening;
      toggle.classList.toggle("attachments__toggle--open", opening);
      if (opening && !loaded) {
        loaded = true;
        await loadList(panel, requirementId);
      }
    });

    const submit = panel.querySelector("[data-attachment-submit]");
    const input = panel.querySelector("[data-attachment-input]");
    submit.addEventListener("click", () =>
      uploadAttachment(panel, requirementId, input)
    );
  });
}
