import { api } from "../lib/http.js";
import { state } from "./store.js";
import { loadRequirements } from "./requirements.js";
import { loadThread } from "./comments.js";
import { loadList } from "./attachments.js";
import { loadMembers } from "./members.js";

const POLL_INTERVAL_MS = 10000; 

let cursor = null;
let activeProjectId = null;
let inFlight = false;
let timer = null;

function onVisibilityChange() {
  if (!document.hidden) poll();
}

export function startRealtime(projectId) {
  stopRealtime();
  activeProjectId = projectId;
  cursor = null;
  poll(); 
  timer = setInterval(poll, POLL_INTERVAL_MS);
  document.addEventListener("visibilitychange", onVisibilityChange);
}

export function stopRealtime() {
  if (timer !== null) {
    clearInterval(timer);
    timer = null;
  }
  document.removeEventListener("visibilitychange", onVisibilityChange);
  activeProjectId = null;
  cursor = null;
  inFlight = false;
}

async function poll() {
  if (inFlight) return;
  if (document.hidden) return;
  if (!activeProjectId) return;
  if (state.currentProject?.id !== activeProjectId) return;

  inFlight = true;
  try {
    const query = cursor ? `?since=${encodeURIComponent(cursor)}` : "";
    const res = await api(`/api/projects/${activeProjectId}/events${query}`);
    if (!res.ok) return;
    const batch = await res.json();
    if (state.currentProject?.id !== activeProjectId) return;
    cursor = batch.cursor ?? cursor;
    if (batch.events?.length) {
      applyEvents(batch.events, activeProjectId);
    }
  } catch {
    // swallow network errors
  } finally {
    inFlight = false;
  }
}

function applyEvents(events, projectId) {
  const types = new Set(events.map((e) => e.entity_type));

  if (types.has("requirement")) {
    loadRequirements(projectId);
  }
  if (types.has("comment")) {
    document.querySelectorAll("[data-comments-for]").forEach((panel) => {
      loadThread(panel, panel.getAttribute("data-comments-for"));
    });
  }
  if (types.has("attachment")) {
    document.querySelectorAll("[data-attachments-for]").forEach((panel) => {
      loadList(panel, panel.getAttribute("data-attachments-for"));
    });
  }
  if (types.has("member") || types.has("membership")) {
    loadMembers(projectId);
  }
}
