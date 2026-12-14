/** Our own 24x24 line icons, one per ability function. */
import { s } from "./dom";

const ICONS: Record<string, { label: string; path: string }> = {
  trap: { label: "Trap", path: "M12 4 21 19.5H3ZM12 10v4.5M12 16.8v.4" },
  recon: { label: "Recon", path: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12ZM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z" },
  smoke: { label: "Smoke", path: "M7 18.5a4.2 4.2 0 0 1-.6-8.4 6 6 0 0 1 11.5-.5 4.5 4.5 0 0 1-.4 8.9Z" },
  stall: { label: "Stall", path: "M6 3.5h12M6 20.5h12M7.5 3.5c0 5.5 9 7.5 9 17M16.5 3.5c0 5.5-9 7.5-9 17" },
  flash: { label: "Flash", path: "M12 2.5v5M12 16.5v5M2.5 12h5M16.5 12h5M5.3 5.3l3.5 3.5M15.2 15.2l3.5 3.5M18.7 5.3l-3.5 3.5M8.8 15.2l-3.5 3.5" },
  other: { label: "Other", path: "M12 4l8 8-8 8-8-8Z" },
};

export const iconKey = (fn: string | null) => (fn !== null && fn in ICONS ? fn : "other");
export const iconLabel = (key: string) => ICONS[key]!.label;
/** To be placed inside an <svg>; centred on 0,0. */
export const iconPath = (key: string, size: number) =>
  s("path", { d: ICONS[key]!.path, class: "icon", transform: `scale(${size / 24}) translate(-12 -12)` });
export const iconSvg = (key: string, size = 18) =>
  s("svg", { width: size, height: size, viewBox: "-12 -12 24 24", "aria-hidden": "true", class: "icon-box" }, iconPath(key, 24));
