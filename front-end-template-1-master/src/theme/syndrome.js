// 证型固定配色：全站同一证型永远同一种颜色（颜色跟着证型走，不跟排名走）。
// 七个证型即预测模型的七类（data/syndrome_top7）。配色顺序经 dataviz 校验器验证。
// 寒热错杂=紫（寒热相兼）、肝郁腑实=青（肝色青）、少阳=橙（相火）、水湿内停=蓝（水）、
// 痰气互结=绿、血瘀=玫红（血）、中焦虚寒=金（脾土）。其余证型用中性色。
export const SYNDROME_SLOT = {
  寒热错杂证: 1,
  肝郁腑实证: 2,
  少阳证: 3,
  水湿内停证: 4,
  痰气互结证: 5,
  血瘀证: 6,
  中焦虚寒证: 7,
};

export function syndromeSlot(name) {
  return SYNDROME_SLOT[name] || 0;
}

// 七类以外的证型不再统一置灰：按名称散列到六种低饱和传统色（--e1…--e6），
// 同名证型在全站仍是同一颜色，且饱和度低于七类，视觉上不会与七类混淆。
const EXTRA_TONES = 6;
function extraTone(name) {
  let h = 0;
  for (const ch of String(name || "")) h = (h * 31 + ch.codePointAt(0)) >>> 0;
  return (h % EXTRA_TONES) + 1;
}

// 颜色变量名（不含 --）：七类为 pN，其余为 eN；空名称为中性色 n2。
export function syndromeToken(name) {
  const slot = syndromeSlot(name);
  if (slot) return "p" + slot;
  return name ? "e" + extraTone(name) : "n2";
}

// CSS 用：var(--pN) / var(--eN)；空名称返回中性色。
export function syndromeVar(name, variant = "") {
  const token = syndromeToken(name);
  if (token === "n2") return `var(--n2${variant === "a" || variant === "b" ? variant : ""})`;
  return `var(--${token}${variant})`;
}

// 采用桑基图中关联最强的证型作为方剂颜色。
export function formulaSyndromes(links) {
  const best = new Map();
  links.forEach(([stage, syndrome, formula, value]) => {
    if (stage !== 0) return;
    const current = best.get(formula);
    if (!current || value > current.value) best.set(formula, { syndrome, value });
  });
  return new Map([...best].map(([formula, item]) => [formula, item.syndrome]));
}
