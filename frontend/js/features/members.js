import { api, readError } from "../lib/http.js";
import { html } from "../lib/html.js";
import { openModal, closeModal, wireModal } from "../lib/modal.js";
import { showFormError, clearFormError, wireSubmit } from "../lib/forms.js";
import { enhanceSelects } from "../lib/smart-select.js";
import { memberRoleLabel } from "../domain/labels.js";
import { state } from "./store.js";

const memberModal = document.getElementById("member-modal");
const memberForm = document.getElementById("member-form");
const memberError = document.getElementById("member-error");
const memberUserSelect = document.getElementById("m-user_id");

const ROLES = ["admin", "analyst", "developer", "client"];

export async function loadMembers(projectId) {
  const listEl = document.getElementById("member-list");
  if (!listEl) return;
  const response = await api(`/api/projects/${projectId}/members`);
  if (!response.ok) {
    state.currentMembers = [];
    listEl.innerHTML =
      '<p class="empty-state">Não foi possível carregar os membros.</p>';
    return;
  }
  state.currentMembers = await response.json();
  renderMembers(listEl, state.currentMembers);
}

function renderMembers(listEl, members) {
  if (!members.length) {
    listEl.innerHTML = '<p class="empty-state">Nenhum membro ainda.</p>';
    return;
  }
  const canManage = state.currentProject && state.currentProject.my_role === "admin";

  listEl.innerHTML = members
    .map((member) => {
      const isSelf = member.user_id === state.currentUserId;
      const showControls = canManage && !isSelf;
      const controls = showControls
        ? html`
          <div class="member-row__controls">
            <select class="member-row__select" data-role-for="${member.user_id}" aria-label="Alterar papel">
              ${ROLES.map(
                (role) =>
                  html`<option value="${role}"${role === member.role ? " selected" : ""}>${memberRoleLabel(role)}</option>`
              )}
            </select>
            <button type="button" class="btn btn--danger" data-remove="${member.user_id}">Remover</button>
          </div>`
        : html`
          <div class="member-row__controls">
            <span class="badge badge--role-${member.role}">${memberRoleLabel(member.role)}</span>
          </div>`;
      return html`
        <div class="member-row">
          <div class="member-row__info">
            <div class="member-row__name">${member.name}</div>
            <div class="member-row__email">${member.email}</div>
          </div>
          ${controls}
        </div>`;
    })
    .join("");

  listEl.querySelectorAll("[data-role-for]").forEach((select) => {
    select.addEventListener("change", () =>
      changeMemberRole(select.dataset.roleFor, select.value)
    );
  });
  listEl.querySelectorAll("[data-remove]").forEach((button) => {
    button.addEventListener("click", () => removeMember(button.dataset.remove));
  });
  enhanceSelects(listEl);
}

async function changeMemberRole(userId, role) {
  if (!state.currentProject) return;
  try {
    const response = await api(
      `/api/projects/${state.currentProject.id}/members/${userId}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role }),
      }
    );
    if (response.ok) {
      await loadMembers(state.currentProject.id);
      return;
    }
    alert(await readError(response));
    await loadMembers(state.currentProject.id);
  } catch (err) {
    if (err.message !== "unauthorized") {
      await loadMembers(state.currentProject.id);
    }
  }
}

async function removeMember(userId) {
  if (!state.currentProject) return;
  try {
    const response = await api(
      `/api/projects/${state.currentProject.id}/members/${userId}`,
      { method: "DELETE" }
    );
    if (response.status === 204 || response.ok) {
      await loadMembers(state.currentProject.id);
      return;
    }
    alert(await readError(response));
  } catch (err) {
    if (err.message !== "unauthorized") {
      await loadMembers(state.currentProject.id);
    }
  }
}

export async function openMemberModal() {
  if (!state.currentProject) return;
  memberForm.reset();
  clearFormError(memberError);
  memberUserSelect.innerHTML = "";

  const response = await api("/api/company/users");
  if (!response.ok) {
    showFormError(memberError, "Não foi possível carregar os usuários da empresa.");
    openModal(memberModal);
    return;
  }
  const users = await response.json();
  const existing = new Set(state.currentMembers.map((m) => m.user_id));
  const available = users.filter((user) => !existing.has(user.id));

  if (!available.length) {
    memberUserSelect.innerHTML = '<option value="">Nenhum usuário disponível</option>';
  } else {
    memberUserSelect.innerHTML = available
      .map(
        (user) =>
          html`<option value="${user.id}">${user.name} (${user.email})</option>`
      )
      .join("");
  }

  memberUserSelect._smartSync?.();
  memberForm.elements.role._smartSync?.();

  openModal(memberModal);
}

export function initMembers() {
  wireModal(memberModal);
  wireSubmit(memberForm, {
    errorEl: memberError,
    url: () => `/api/projects/${state.currentProject.id}/members`,
    getPayload: () => {
      if (!state.currentProject) return null;
      const userId = memberUserSelect.value;
      if (!userId) {
        showFormError(memberError, "Selecione um usuário para adicionar.");
        return null;
      }
      return { user_id: userId, role: memberForm.elements.role.value };
    },
    onSuccess: async () => {
      closeModal(memberModal);
      memberForm.reset();
      await loadMembers(state.currentProject.id);
    },
  });
}
