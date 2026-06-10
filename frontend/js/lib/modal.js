import { smartClose } from "./smart-select.js";

const wiredModals = new Set();

export function openModal(modal) {
  modal.classList.add("modal--open");
  modal.setAttribute("aria-hidden", "false");
  const firstInput = modal.querySelector(
    "input, textarea, .smart-select__trigger"
  );
  if (firstInput) firstInput.focus();
}

export function closeModal(modal) {
  smartClose(); 
  modal.classList.remove("modal--open");
  modal.setAttribute("aria-hidden", "true");
}

export function wireModal(modal) {
  wiredModals.add(modal);
  modal.addEventListener("click", (event) => {
    if (event.target.hasAttribute("data-close")) closeModal(modal);
  });
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    wiredModals.forEach(closeModal);
  }
});
