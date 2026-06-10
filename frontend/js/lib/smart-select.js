const SMART_CHEVRON =
  '<svg class="smart-select__chevron" viewBox="0 0 12 8" fill="none" aria-hidden="true">' +
  '<path d="M1 1.5 6 6.5l5-5" stroke="currentColor" stroke-width="1.6" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';

const smartMenu = { el: null, ctx: null, activeIndex: -1 };

function smartLabelFor(select) {
  if (select.id) {
    const label = document.querySelector(`label[for="${select.id}"]`);
    if (label) return label.textContent.replace(/\*/g, "").trim();
  }
  return select.getAttribute("aria-label") || "";
}

function smartEnsureMenu() {
  if (smartMenu.el) return smartMenu.el;
  const menu = document.createElement("ul");
  menu.className = "smart-select__menu";
  menu.setAttribute("role", "listbox");
  menu.hidden = true;
  document.body.appendChild(menu);
  smartMenu.el = menu;
  return menu;
}

function smartIsOpenFor(ctx) {
  return smartMenu.ctx === ctx && smartMenu.el && !smartMenu.el.hidden;
}

function smartSetActive(index) {
  const items = smartMenu.el.children;
  if (!items.length) return;
  smartMenu.activeIndex = Math.max(0, Math.min(index, items.length - 1));
  for (let i = 0; i < items.length; i++) {
    items[i].classList.toggle("is-active", i === smartMenu.activeIndex);
  }
  items[smartMenu.activeIndex].scrollIntoView({ block: "nearest" });
}

function smartPlace(trigger) {
  const menu = smartMenu.el;
  const rect = trigger.getBoundingClientRect();
  const gap = 6;
  menu.style.width = rect.width + "px";
  menu.style.left = rect.left + "px";
  menu.style.top = "0px";
  menu.style.visibility = "hidden";
  menu.hidden = false;
  const menuHeight = menu.offsetHeight;
  const spaceBelow = window.innerHeight - rect.bottom;
  if (spaceBelow < menuHeight + gap && rect.top > spaceBelow) {
    menu.style.top = Math.max(gap, rect.top - menuHeight - gap) + "px";
  } else {
    menu.style.top = rect.bottom + gap + "px";
  }
  menu.style.visibility = "";
}

function smartOpen(ctx) {
  const menu = smartEnsureMenu();
  if (smartIsOpenFor(ctx)) return;
  smartClose();
  smartMenu.ctx = ctx;
  menu.classList.toggle("smart-select__menu--compact", !!ctx.compact);
  menu.innerHTML = "";
  Array.from(ctx.select.options).forEach((option, i) => {
    const li = document.createElement("li");
    li.className = "smart-select__option";
    li.setAttribute("role", "option");
    li.dataset.index = String(i);
    li.textContent = option.textContent;
    const selected = i === ctx.select.selectedIndex;
    li.setAttribute("aria-selected", selected ? "true" : "false");
    if (selected) li.classList.add("is-selected");
    li.addEventListener("mousemove", () => smartSetActive(i));
    li.addEventListener("click", () => smartChoose(i));
    menu.appendChild(li);
  });
  smartPlace(ctx.trigger);
  ctx.wrap.classList.add("is-open");
  ctx.trigger.setAttribute("aria-expanded", "true");
  smartSetActive(ctx.select.selectedIndex >= 0 ? ctx.select.selectedIndex : 0);
  document.addEventListener("pointerdown", smartOnOutside, true);
  window.addEventListener("scroll", smartOnScroll, true);
  window.addEventListener("resize", smartClose);
}

export function smartClose() {
  if (!smartMenu.el || smartMenu.el.hidden) return;
  smartMenu.el.hidden = true;
  if (smartMenu.ctx) {
    smartMenu.ctx.wrap.classList.remove("is-open");
    smartMenu.ctx.trigger.setAttribute("aria-expanded", "false");
  }
  smartMenu.ctx = null;
  document.removeEventListener("pointerdown", smartOnOutside, true);
  window.removeEventListener("scroll", smartOnScroll, true);
  window.removeEventListener("resize", smartClose);
}

function smartChoose(index) {
  const ctx = smartMenu.ctx;
  if (!ctx) return;
  const select = ctx.select;
  if (index >= 0 && index < select.options.length && select.selectedIndex !== index) {
    select.selectedIndex = index;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }
  ctx.syncLabel();
  const trigger = ctx.trigger;
  smartClose();
  trigger.focus();
}

function smartOnOutside(event) {
  if (!smartMenu.ctx) return;
  if (smartMenu.ctx.wrap.contains(event.target)) return;
  if (smartMenu.el.contains(event.target)) return;
  smartClose();
}

function smartOnScroll(event) {
  if (smartMenu.el && smartMenu.el.contains(event.target)) return;
  smartClose();
}

export function enhanceSelect(select, opts) {
  if (!select || select.dataset.smart === "1") return;
  select.dataset.smart = "1";
  const compact =
    (opts && opts.compact) || select.classList.contains("member-row__select");

  const wrap = document.createElement("div");
  wrap.className = "smart-select" + (compact ? " smart-select--compact" : "");
  select.parentNode.insertBefore(wrap, select);
  wrap.appendChild(select);
  select.classList.add("smart-select__native");
  select.setAttribute("tabindex", "-1");
  select.setAttribute("aria-hidden", "true");

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "smart-select__trigger";
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  const label = smartLabelFor(select);
  if (label) trigger.setAttribute("aria-label", label);
  const valueEl = document.createElement("span");
  valueEl.className = "smart-select__value";
  trigger.appendChild(valueEl);
  trigger.insertAdjacentHTML("beforeend", SMART_CHEVRON);
  wrap.appendChild(trigger);

  function syncLabel() {
    const option = select.options[select.selectedIndex];
    valueEl.textContent = option && option.textContent ? option.textContent : "Selecione";
    valueEl.classList.toggle("is-placeholder", !option || option.value === "");
  }

  const ctx = { select, wrap, trigger, valueEl, compact, syncLabel };

  trigger.addEventListener("click", () => {
    if (smartIsOpenFor(ctx)) smartClose();
    else smartOpen(ctx);
  });

  trigger.addEventListener("keydown", (event) => {
    if (!smartIsOpenFor(ctx)) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        smartOpen(ctx);
      }
      return;
    }
    switch (event.key) {
      case "ArrowDown": event.preventDefault(); smartSetActive(smartMenu.activeIndex + 1); break;
      case "ArrowUp": event.preventDefault(); smartSetActive(smartMenu.activeIndex - 1); break;
      case "Home": event.preventDefault(); smartSetActive(0); break;
      case "End": event.preventDefault(); smartSetActive(smartMenu.el.children.length - 1); break;
      case "Enter":
      case " ": event.preventDefault(); smartChoose(smartMenu.activeIndex); break;
      case "Escape":
        event.preventDefault();
        event.stopPropagation();
        smartClose();
        trigger.focus();
        break;
      case "Tab": smartClose(); break;
    }
  });

  select.addEventListener("change", syncLabel);
  select._smartSync = syncLabel;
  syncLabel();
}

export function enhanceSelects(root) {
  (root || document).querySelectorAll("select:not([data-smart])").forEach((select) => {
    enhanceSelect(select);
  });
}
