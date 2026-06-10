import { api } from "../lib/http.js";
import { html } from "../lib/html.js";
import { orDash, formatDate, formatMoney } from "../lib/format.js";
import { openModal, closeModal, wireModal } from "../lib/modal.js";
import { collectPayload, clearFormError, wireSubmit } from "../lib/forms.js";
import { projectStatusLabel } from "../domain/labels.js";
import { state } from "./store.js";
import { loadRequirements, openRequirementModal } from "./requirements.js";
import { loadMembers, openMemberModal } from "./members.js";
import { downloadErs } from "./ers.js";
import { startRealtime, stopRealtime } from "./realtime.js";

const listView = document.getElementById("list-view");
const projectListEl = document.getElementById("project-list");
const detailEl = document.getElementById("project-detail");
const projectModal = document.getElementById("project-modal");
const projectForm = document.getElementById("project-form");
const projectError = document.getElementById("project-error");

const PROJECT_FIELDS = {
  name: { required: true },
  description: {},
  manager: { required: true },
  sponsor: { required: true },
  contact_email: { required: true },
  contact_phone: {},
  expected_start_date: {},
  expected_end_date: {},
  expected_savings: { number: true },
  estimated_costs: { number: true },
  problem: { required: true },
  objective: { required: true },
  goals_metrics: {},
  expected_deliverables: {},
};

export async function loadProjects() {
  const response = await api("/api/projects");
  if (!response.ok) {
    projectListEl.innerHTML =
      '<p class="empty-state">Não foi possível carregar os projetos.</p>';
    return;
  }
  renderProjects(await response.json());
}

function renderProjects(projects) {
  if (!projects.length) {
    projectListEl.innerHTML =
      '<p class="empty-state">Nenhum projeto ainda. Clique em “Cadastrar projeto” para começar.</p>';
    return;
  }
  projectListEl.innerHTML = projects
    .map(
      (project) => html`
        <button type="button" class="project-card" data-id="${project.id}">
          <div class="project-card__head">
            <span class="project-card__name">${project.name}</span>
            <span class="badge badge--pstatus-${project.status}">${projectStatusLabel(project.status)}</span>
          </div>
          <dl class="project-card__meta">
            <div><dt>Gerente</dt><dd>${orDash(project.manager)}</dd></div>
            <div><dt>Contato</dt><dd>${orDash(project.contact_email)}</dd></div>
          </dl>
        </button>`
    )
    .join("");

  projectListEl.querySelectorAll(".project-card").forEach((card) => {
    card.addEventListener("click", () => openProjectDetail(card.dataset.id));
  });
}

function showListView() {
  stopRealtime();
  state.currentProject = null;
  detailEl.hidden = true;
  detailEl.innerHTML = "";
  listView.hidden = false;
}

export async function openProjectDetail(projectId, preloaded) {
  let project = preloaded;
  if (!project) {
    const response = await api(`/api/projects/${projectId}`);
    if (!response.ok) {
      return;
    }
    project = await response.json();
  }
  state.currentProject = project;
  listView.hidden = true;
  detailEl.hidden = false;
  renderProjectDetail(project);
  loadRequirements(project.id);
  loadMembers(project.id);
  startRealtime(project.id);
}

function charterRow(label, value) {
  return html`<div><dt>${label}</dt><dd>${value}</dd></div>`;
}

function renderProjectDetail(project) {
  const canWriteRequirements =
    project.my_role === "admin" || project.my_role === "analyst";
  const canManageMembers = project.my_role === "admin";

  const addRequirementBtn = canWriteRequirements
    ? html`<button type="button" id="add-requirement" class="btn btn--primary btn--auto">Adicionar requisito</button>`
    : "";
  const addMemberBtn = canManageMembers
    ? html`<button type="button" id="add-member" class="btn btn--primary btn--auto">Adicionar membro</button>`
    : "";

  detailEl.innerHTML = html`
    <button type="button" class="back-link" id="back-to-list">&larr; Voltar</button>

    <div class="detail__head">
      <div>
        <h1 class="detail__title">${project.name}</h1>
        <span class="badge badge--pstatus-${project.status}">${projectStatusLabel(project.status)}</span>
      </div>
      <button type="button" id="download-ers" class="btn btn--ghost btn--auto">Baixar ERS (PDF)</button>
    </div>

    <section class="panel">
      <h2 class="panel__title">Project Charter</h2>
      <dl class="charter">
        ${charterRow("Gerente do Projeto", orDash(project.manager))}
        ${charterRow("Patrocinador do Projeto", orDash(project.sponsor))}
        ${charterRow("E-mail", orDash(project.contact_email))}
        ${charterRow("Telefone", orDash(project.contact_phone))}
        ${charterRow("Descrição", orDash(project.description))}
        ${charterRow("Data de início esperada", formatDate(project.expected_start_date))}
        ${charterRow("Data de término esperada", formatDate(project.expected_end_date))}
        ${charterRow("Economia esperada", formatMoney(project.expected_savings))}
        ${charterRow("Custos estimados", formatMoney(project.estimated_costs))}
        ${charterRow("Problema ou questão", orDash(project.problem))}
        ${charterRow("Objetivo do projeto", orDash(project.objective))}
        ${charterRow("Metas/métricas", orDash(project.goals_metrics))}
        ${charterRow("Produtos esperados", orDash(project.expected_deliverables))}
      </dl>
    </section>

    <section class="panel">
      <div class="panel__head">
        <h2 class="panel__title">Requisitos</h2>
        ${addRequirementBtn}
      </div>
      <div id="requirement-list" aria-live="polite"></div>
    </section>

    <section class="panel">
      <div class="panel__head">
        <h2 class="panel__title">Membros</h2>
        ${addMemberBtn}
      </div>
      <div id="member-list" aria-live="polite"></div>
    </section>
  `;

  detailEl.querySelector("#back-to-list").addEventListener("click", showListView);
  const downloadButton = detailEl.querySelector("#download-ers");
  if (downloadButton) {
    downloadButton.addEventListener("click", () =>
      downloadErs(project.id, project.name, downloadButton)
    );
  }
  const addRequirement = detailEl.querySelector("#add-requirement");
  if (addRequirement) {
    addRequirement.addEventListener("click", openRequirementModal);
  }
  const addMember = detailEl.querySelector("#add-member");
  if (addMember) {
    addMember.addEventListener("click", openMemberModal);
  }
}

export function initProjects() {
  wireModal(projectModal);
  document.getElementById("new-project").addEventListener("click", () => {
    projectForm.reset();
    clearFormError(projectError);
    openModal(projectModal);
  });
  wireSubmit(projectForm, {
    errorEl: projectError,
    url: "/api/projects",
    getPayload: () => collectPayload(projectForm, PROJECT_FIELDS),
    onSuccess: async (response) => {
      const project = await response.json();
      closeModal(projectModal);
      projectForm.reset();
      await loadProjects();
      openProjectDetail(project.id, project);
    },
  });
}
