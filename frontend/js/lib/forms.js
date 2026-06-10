import { api, readError } from "./http.js";

export function showFormError(el, message) {
  el.textContent = message;
  el.hidden = false;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

export function clearFormError(el) {
  el.textContent = "";
  el.hidden = true;
}

export function collectPayload(form, fields) {
  const payload = {};
  for (const [name, opts] of Object.entries(fields)) {
    const field = form.elements[name];
    const raw = field ? field.value.trim() : "";
    if (opts.required || raw !== "") {
      payload[name] = opts.number ? Number(raw) : raw;
    }
  }
  return payload;
}

export function wireSubmit(
  form,
  {
    errorEl,
    url,
    method = "POST",
    getPayload,
    onSuccess,
    connectionError = "Erro de conexão. Tente novamente.",
  }
) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFormError(errorEl);

    const payload = getPayload();
    if (payload == null) return;

    try {
      const response = await api(typeof url === "function" ? url() : url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (response.status === 201 || response.ok) {
        await onSuccess(response);
        return;
      }
      showFormError(errorEl, await readError(response));
    } catch (err) {
      if (err.message !== "unauthorized") {
        showFormError(errorEl, connectionError);
      }
    }
  });
}
