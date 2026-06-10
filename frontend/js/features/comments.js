import { api, readError } from "../lib/http.js";
import { html } from "../lib/html.js";
import { formatDateTime } from "../lib/format.js";
import { state } from "./store.js";

function commentsUrl(requirementId) {
  return `/api/projects/${state.currentProject.id}/requirements/${requirementId}/comments`;
}

function canDelete(comment) {
  return (
    comment.author_id === state.currentUserId ||
    (state.currentProject && state.currentProject.my_role === "admin")
  );
}

function renderThread(panel, comments) {
  const listEl = panel.querySelector("[data-comment-list]");
  if (!comments.length) {
    listEl.innerHTML =
      '<p class="comments__empty">Nenhum comentário ainda. Inicie a conversa.</p>';
    return;
  }
  listEl.innerHTML = comments
    .map(
      (comment) => html`
        <div class="comment">
          <div class="comment__head">
            <span class="comment__author">${comment.author_name}</span>
            <span class="comment__time">${formatDateTime(comment.created_at)}</span>
            ${
              canDelete(comment)
                ? html`<button type="button" class="comment__delete" data-delete-comment="${comment.id}" aria-label="Excluir comentário">&times;</button>`
                : ""
            }
          </div>
          <div class="comment__body">${comment.body}</div>
        </div>`
    )
    .join("");

  listEl.querySelectorAll("[data-delete-comment]").forEach((button) => {
    button.addEventListener("click", () =>
      deleteComment(panel, button.dataset.deleteComment)
    );
  });
}

export async function loadThread(panel, requirementId) {
  const listEl = panel.querySelector("[data-comment-list]");
  const response = await api(commentsUrl(requirementId));
  if (!response.ok) {
    listEl.innerHTML =
      '<p class="comments__empty">Não foi possível carregar os comentários.</p>';
    return;
  }
  renderThread(panel, await response.json());
}

async function postComment(panel, requirementId, textarea) {
  const body = textarea.value.trim();
  if (!body) return;
  const response = await api(commentsUrl(requirementId), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body }),
  });
  if (!response.ok) {
    alert(await readError(response));
    return;
  }
  textarea.value = "";
  await loadThread(panel, requirementId);
}

async function deleteComment(panel, commentId) {
  const requirementId = panel.dataset.commentsFor;
  const response = await api(`${commentsUrl(requirementId)}/${commentId}`, {
    method: "DELETE",
  });
  if (!response.ok && response.status !== 204) {
    alert(await readError(response));
  }
  await loadThread(panel, requirementId);
}

export function commentSection(requirementId) {
  return html`
    <div class="comments" data-comments-for="${requirementId}">
      <button type="button" class="comments__toggle" data-comments-toggle>
        Comentários
      </button>
      <div class="comments__panel" hidden>
        <div class="comments__list" data-comment-list aria-live="polite"></div>
        <div class="comments__compose">
          <textarea
            class="comments__input"
            data-comment-input
            rows="2"
            maxlength="5000"
            placeholder="Escreva um comentário…"
          ></textarea>
          <button type="button" class="btn btn--primary btn--sm" data-comment-submit>
            Comentar
          </button>
        </div>
      </div>
    </div>`;
}

export function wireComments(listEl) {
  listEl.querySelectorAll("[data-comments-for]").forEach((panel) => {
    const requirementId = panel.dataset.commentsFor;
    const toggle = panel.querySelector("[data-comments-toggle]");
    const body = panel.querySelector(".comments__panel");
    let loaded = false;

    toggle.addEventListener("click", async () => {
      const opening = body.hidden;
      body.hidden = !opening;
      toggle.classList.toggle("comments__toggle--open", opening);
      if (opening && !loaded) {
        loaded = true;
        await loadThread(panel, requirementId);
      }
    });

    const submit = panel.querySelector("[data-comment-submit]");
    const input = panel.querySelector("[data-comment-input]");
    submit.addEventListener("click", () =>
      postComment(panel, requirementId, input)
    );
  });
}
