import { API_BASE } from "../../config.js";

export async function api(path, options) {
  const response = await fetch(API_BASE + path, {
    credentials: "same-origin",
    ...options,
  });
  if (response.status === 401) {
    window.location.replace("index.html");
    throw new Error("unauthorized");
  }
  return response;
}

export async function readError(response) {
  if (response.status === 409) {
    return "Já existe um registro em conflito. Verifique os dados.";
  }
  try {
    const data = await response.json();
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) => {
          const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
          return field ? `${field}: ${item.msg}` : item.msg;
        })
        .join(" · ");
    }
    if (typeof data.detail === "string") return data.detail;
  } catch {
  }
  return "Não foi possível concluir a operação. Verifique os dados e tente novamente.";
}
