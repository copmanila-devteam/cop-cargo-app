// Features that Android 5 and 6 browsers lack. The build (vite.config.ts) adds the JavaScript language ones; these are browser ones.
import 'abortcontroller-polyfill/dist/polyfill-patch-fetch';

const prototypes = [Element.prototype, Document.prototype, DocumentFragment.prototype] as any[];
const toNode = (item: Node | string) => typeof item === 'string' ? document.createTextNode(item) : item;

for (const prototype of prototypes) {
  if (!prototype.append) prototype.append = function (this: Node, ...items: (Node | string)[]) {
    items.forEach(item => this.appendChild(toNode(item)));
  };
  if (!prototype.replaceChildren) prototype.replaceChildren = function (this: Node & ParentNode, ...items: (Node | string)[]) {
    while (this.firstChild) this.removeChild(this.firstChild);
    this.append(...items);
  };
}

/** True when `gap` spaces out a flex column; false on Chrome 83 and older. */
const supportsFlexGap = () => {
  const column = document.createElement('div');
  column.style.cssText = 'display:flex;flex-direction:column;row-gap:1px;position:absolute;visibility:hidden';
  column.appendChild(document.createElement('div'));
  column.appendChild(document.createElement('div'));
  document.body.appendChild(column);
  const hasGap = column.scrollHeight === 1;
  document.body.removeChild(column);
  return hasGap;
};

if (document.body && !supportsFlexGap()) document.documentElement.classList.add('no-flex-gap');
