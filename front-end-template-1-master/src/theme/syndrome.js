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

// CSS 用：var(--pN)；未知证型返回中性色。
export function syndromeVar(name, variant = "") {
  const slot = syndromeSlot(name);
  return slot ? `var(--p${slot}${variant})` : `var(--n2${variant === "a" || variant === "b" ? variant : ""})`;
}

// 方剂的颜色取它在当前数据里最常对应的证型（来自桑基图第一段的连线），没有就用中性色。
export function formulaSyndromes(links) {
  const best = new Map();
  (links || []).forEach(([stage, syndrome, formula, value]) => {
    if (stage !== 0) return;
    const current = best.get(formula);
    if (!current || value > current.value) best.set(formula, { syndrome, value });
  });
  return new Map([...best].map(([formula, item]) => [formula, item.syndrome]));
}
