import { API_BASE } from "./config.js";
import { showFormError, clearFormError } from "./js/lib/forms.js";

const form = document.getElementById("login-form");
const errorEl = document.getElementById("error");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(errorEl);

  const email = document.getElementById("email").value;
  const password = document.getElementById("password").value;

  try {
    const response = await fetch(API_BASE + "/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ email, password }),
    });

    if (response.ok) {
      window.location.replace("dashboard.html");
      return;
    }

    showFormError(errorEl, "Invalid email or password.");
  } catch {
    showFormError(errorEl, "Invalid email or password.");
  }
});
