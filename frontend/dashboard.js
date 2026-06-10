import { API_BASE } from "./config.js";
import { api } from "./js/lib/http.js";
import { enhanceSelects } from "./js/lib/smart-select.js";
import { state } from "./js/features/store.js";
import { initProjects, loadProjects } from "./js/features/projects.js";
import { initRequirements } from "./js/features/requirements.js";
import { initMembers } from "./js/features/members.js";

const greetingEl = document.getElementById("greeting");

enhanceSelects(document);

initProjects();
initRequirements();
initMembers();

async function logout() {
  try {
    await fetch(API_BASE + "/api/logout", {
      method: "POST",
      credentials: "same-origin",
    });
  } catch {
    // even if the request fails, send the user back to login.
  }
  window.location.replace("index.html");
}

document.getElementById("logout").addEventListener("click", logout);

(async () => {
  const mePromise = api("/api/me");
  const projectsPromise = loadProjects();

  try {
    const response = await mePromise;
    if (response.ok) {
      const user = await response.json();
      state.currentUserId = user.id;
      greetingEl.textContent = "Olá, " + user.name;
    } else {
      greetingEl.textContent = "Olá";
    }
  } catch (err) {
    if (err.message !== "unauthorized") greetingEl.textContent = "Olá";
  }

  try {
    await projectsPromise;
  } catch (err) {
    // A 401 already redirected 
  }
})();
