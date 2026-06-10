import { API_BASE } from "./config.js";
import { readError } from "./js/lib/http.js";
import { showFormError, clearFormError } from "./js/lib/forms.js";

const form = document.getElementById("register-form");
const errorEl = document.getElementById("error");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(errorEl);

  const payload = {
    name: document.getElementById("name").value,
    email: document.getElementById("email").value,
    password: document.getElementById("password").value,
    company: document.getElementById("company").value,
    role: document.getElementById("role").value,
  };

  try {
    const response = await fetch(API_BASE + "/api/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });

    if (response.ok) {
      window.location.replace("dashboard.html");
      return;
    }

    if (response.status === 409) {
      showFormError(errorEl, "Já existe uma conta com este email.");
    } else {
      showFormError(errorEl, await readError(response));
    }
  } catch {
    showFormError(errorEl, "Não foi possível criar sua conta. Verifique os dados e tente novamente.");
  }
});
