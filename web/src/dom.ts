type Child = Node | string | false | undefined;
type Props = Record<string, string | number | boolean | ((e: Event) => void)>;

/** Text always goes in as text nodes, never as HTML: names come from the data. */
function build<T extends Element>(node: T, props: Props, children: Child[]): T {
  for (const [key, value] of Object.entries(props)) {
    if (typeof value === "function") node.addEventListener(key.replace(/^on/, ""), value);
    else if (value === true) node.setAttribute(key, "");
    else if (value !== false) node.setAttribute(key, String(value));
  }
  node.append(...children.filter((c) => c !== false && c !== undefined));
  return node;
}

export const h = (tag: string, props: Props = {}, ...children: Child[]): HTMLElement =>
  build(document.createElement(tag), props, children);
/** A site letter drawn like a gate number. */
export const gate = (site: string) => h("b", { class: "site" }, site);
export const s = (tag: string, props: Props = {}, ...children: Child[]): SVGElement =>
  build(document.createElementNS("http://www.w3.org/2000/svg", tag) as SVGElement, props, children);
