// Browsers older than Chrome 84 ignore `gap` on flex rows and columns, so controls touch each other.
// At build time this PostCSS step repeats each flex gap as a margin under `.no-flex-gap`, a class that
// src/polyfills.ts adds only on those browsers. Newer browsers never match these rules.
import type { Plugin, Rule } from 'postcss';

const lastPart = (selector: string) => selector.trim().split(/\s*[ >]\s*/).pop()!;
const valueOf = (rule: Rule, property: string) => {
  let found: string | undefined;
  rule.each(node => { if (node.type === 'decl' && node.prop === property) found = node.value; });
  return found;
};

export function flexGapFallback(): Plugin {
  return {
    postcssPlugin: 'flex-gap-fallback',
    OnceExit(root) {
      const flexSelectors = new Set<string>();
      const columnSelectors = new Set<string>();
      const wrapSelectors = new Set<string>();
      const gapRules: Rule[] = [];
      root.walkRules(rule => {
        const isFlex = /flex/.test(valueOf(rule, 'display') ?? '');
        const isColumn = /column/.test(valueOf(rule, 'flex-direction') ?? valueOf(rule, 'flex-flow') ?? '');
        const isWrap = valueOf(rule, 'flex-wrap') === 'wrap';
        for (const selector of rule.selectors) {
          if (isFlex) flexSelectors.add(lastPart(selector));
          if (isColumn) columnSelectors.add(selector.trim());
          if (isWrap) wrapSelectors.add(selector.trim());
        }
        if (valueOf(rule, 'gap')) {
          gapRules.push(rule);
          // Chrome 57 to 65 know grid spacing only by its first name, `grid-gap`.
          rule.walkDecls('gap', gap => { gap.cloneBefore({ prop: 'grid-gap' }); });
        }
      });
      for (const rule of gapRules) {
        if (/grid/.test(valueOf(rule, 'display') ?? '')) continue; // grids use grid-gap above
        const [rowGap, columnGap = rowGap] = valueOf(rule, 'gap')!.split(/\s+(?![^(]*\))/);
        let previous: Rule = rule;
        for (const selector of rule.selectors.filter(one => flexSelectors.has(lastPart(one)))) {
          const isColumn = columnSelectors.has(selector.trim());
          // Wrapping rows space every child to the right and below, so a new line starts flush with the first.
          const wraps = !isColumn && wrapSelectors.has(selector.trim());
          const fallback = rule.clone({ selector: `.no-flex-gap ${selector.trim()}>${wraps ? '*' : '*+*'}`, nodes: [] });
          if (wraps) fallback.append({ prop: 'margin-right', value: columnGap }, { prop: 'margin-bottom', value: rowGap });
          else fallback.append(isColumn ? { prop: 'margin-top', value: rowGap } : { prop: 'margin-left', value: columnGap });
          previous.after(fallback);
          previous = fallback;
        }
      }
    },
  };
}
