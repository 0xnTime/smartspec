import { api, readError } from "../lib/http.js";

function ersFilename(projectName) {
  const slug =
    String(projectName || "")
      .replace(/[^A-Za-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 60) || "projeto";
  return `ERS-${slug}.pdf`;
}

export async function downloadErs(projectId, projectName, button) {
  if (button) button.disabled = true;
  try {
    const response = await api(`/api/projects/${projectId}/ers`);
    if (!response.ok) {
      alert(await readError(response));
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = ersFilename(projectName);
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();

    URL.revokeObjectURL(url);
  } catch (err) {
    if (err.message !== "unauthorized") {
      alert("Não foi possível gerar a ERS. Tente novamente.");
    }
  } finally {
    if (button) button.disabled = false;
  }
}
