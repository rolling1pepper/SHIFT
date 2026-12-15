/** A drop-down list drawn like a departures board, in place of the browser's own select list. */
import { h } from "./dom";

export interface Choice { value: string; text: string; note?: string; icon?: () => Node }
export interface Group { label?: string; choices: Choice[] }

const SEARCH_FROM = 12; // longer lists get a search line

let count = 0;
let closeOpen: (() => void) | null = null;

export function pick(label: string, value: string, groups: Group[], onPick: (value: string) => void): HTMLElement {
  const id = `pick-${++count}`;
  const all = groups.flatMap((g) => g.choices);
  const current = all.find((c) => c.value === value) ?? all[0];
  const button = h("button", {
    type: "button", class: "pick-button", id: `${id}-button`, "data-key": label, "data-value": value, "aria-haspopup": "listbox",
    "aria-expanded": "false", "aria-labelledby": `${id}-label ${id}-button`,
    onclick: () => (closeOpen && button.getAttribute("aria-expanded") === "true" ? closeOpen() : open()),
    onkeydown: (e) => {
      if (["ArrowDown", "ArrowUp"].includes((e as KeyboardEvent).key)) { e.preventDefault(); open(); }
    },
  }, h("span", {}, current?.text ?? ""), current?.note ? h("small", {}, current.note) : false);
  const field = h("div", { class: "field pick" }, h("span", { id: `${id}-label` }, label), button);

  function open() {
    closeOpen?.();
    const options: HTMLElement[] = [];
    let active = Math.max(0, all.findIndex((c) => c.value === value));
    const list = h("div", { class: "pick-list", role: "listbox", id: `${id}-list`, tabindex: -1, "aria-labelledby": `${id}-label` });
    const search = all.length >= SEARCH_FROM ? h("input", {
      type: "search", class: "pick-search", placeholder: `Find ${label.toLowerCase()}`, "aria-label": `Find ${label.toLowerCase()}`,
      "aria-controls": list.id, autocomplete: "off", spellcheck: "false", oninput: () => fill(),
    }) as HTMLInputElement : null;

    function fill() {
      const query = search?.value.trim().toLowerCase() ?? "";
      options.length = 0;
      list.replaceChildren();
      for (const g of groups) {
        const shown = g.choices.filter((c) => c.text.toLowerCase().includes(query));
        if (!shown.length) continue;
        if (g.label) list.append(h("div", { class: "pick-group", role: "presentation" }, g.label));
        for (const c of shown) {
          const option = h("div", {
            role: "option", id: `${id}-${all.indexOf(c)}`, class: "pick-option", "aria-selected": String(c.value === value),
            "data-value": c.value, onpointerdown: (e) => e.preventDefault(), onclick: () => choose(c.value),
            onpointermove: () => mark(options.indexOf(option)),
          }, h("span", { class: "pick-text" }, c.icon ? c.icon() : false, h("span", {}, c.text)), c.note ? h("small", {}, c.note) : false);
          options.push(option);
          list.append(option);
        }
      }
      if (!options.length) list.append(h("div", { class: "pick-none" }, "Nothing found"));
      mark(query ? 0 : Math.max(0, options.findIndex((o) => o.getAttribute("aria-selected") === "true")));
    }

    function mark(i: number) {
      active = Math.min(Math.max(i, 0), options.length - 1);
      options.forEach((o, k) => o.classList.toggle("active", k === active));
      const on = options[active];
      if (!on) return;
      (search ?? list).setAttribute("aria-activedescendant", on.id);
      const top = on.offsetTop, bottom = top + on.offsetHeight;
      if (top < list.scrollTop + 30) list.scrollTop = top - 30;
      else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
    }

    function choose(next: string) {
      close();
      button.focus();
      if (next !== value) onPick(next);
    }

    function keys(e: KeyboardEvent) {
      const step = { ArrowDown: 1, ArrowUp: -1, PageDown: 8, PageUp: -8 }[e.key];
      if (step) { e.preventDefault(); mark(active + step); }
      else if (e.key === "Home" && !search) { e.preventDefault(); mark(0); }
      else if (e.key === "End" && !search) { e.preventDefault(); mark(options.length - 1); }
      else if (e.key === "Enter") { e.preventDefault(); const v = options[active]?.dataset.value; if (v !== undefined) choose(v); }
      else if (e.key === "Escape") { e.preventDefault(); close(); button.focus(); }
      else if (e.key === "Tab") close();
      else if (!search && e.key.length === 1) { // jump to the next choice that starts with the letter
        const k = options.findIndex((o, i) => i > active && o.textContent!.toLowerCase().startsWith(e.key.toLowerCase()));
        const first = options.findIndex((o) => o.textContent!.toLowerCase().startsWith(e.key.toLowerCase()));
        if (k >= 0 || first >= 0) mark(k >= 0 ? k : first);
      }
    }

    const panel = h("div", { class: "pick-panel" }, ...(search ? [search] : []), list);
    panel.addEventListener("keydown", keys);
    const outside = (e: PointerEvent) => { if (!field.contains(e.target as Node)) close(); };
    function close() {
      if (closeOpen !== close) return;
      closeOpen = null;
      panel.remove();
      button.setAttribute("aria-expanded", "false");
      button.removeAttribute("aria-controls");
      removeEventListener("pointerdown", outside, true);
    }
    closeOpen = close;
    fill();
    field.append(panel);
    button.setAttribute("aria-expanded", "true");
    button.setAttribute("aria-controls", list.id);
    addEventListener("pointerdown", outside, true);
    (search ?? list).focus({ preventScroll: true });
    mark(active);
    // A panel that would run off the screen moves back inside it.
    const box = panel.getBoundingClientRect(), right = document.documentElement.clientWidth - 8;
    const shift = Math.max(8 - box.left, Math.min(0, right - box.right));
    if (shift) panel.style.translate = `${shift}px 0`;
  }
  return field;
}
