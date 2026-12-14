// ECharts 画在 canvas 上，不认识 CSS 变量：在绘制前从元素所在的主题作用域里读出实际颜色。
const NAMES = [
  "text", "text2", "muted", "line", "line2", "rail", "accent", "accent-text", "accent-soft",
  "q", "qa", "qc", "n2", "popover", "glowk", "ok", "warn", "bad", "info",
  "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "sans", "mono", "sk-ink", "sk-formula", "sk-herb", "inset",
  "h1", "h2", "h3", "h4", "h-ink", "h4-ink", "line2",
  "e1", "e2", "e3", "e4", "e5", "e6", "sym", "sym-lo",
];

export function readTokens(element) {
  const style = getComputedStyle(element || document.documentElement);
  const out = {};
  NAMES.forEach((name) => {
    out[name] = style.getPropertyValue("--" + name).trim();
  });
  out.night = Number(out.glowk) > 0;
  return out;
}

// #RRGGBB / #RRGGBBAA → rgba()。ECharts 对 8 位十六进制的支持不稳定，透明色统一走这里；
// 不传 opacity 时用颜色自带的透明度。
export function alpha(hex, opacity) {
  const value = (hex || "").replace("#", "");
  if (value.length !== 6 && value.length !== 8) return hex;
  const n = parseInt(value.slice(0, 6), 16);
  const a = opacity != null ? opacity : value.length === 8 ? +(parseInt(value.slice(6), 16) / 255).toFixed(3) : 1;
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export function tooltipStyle(t) {
  return {
    renderMode: "richText",
    confine: true,
    backgroundColor: t.popover,
    borderColor: alpha(t.line2),
    borderWidth: 1,
    padding: [8, 10],
    textStyle: { color: t.text, fontSize: 12, fontFamily: t.sans },
    extraCssText: "border-radius:9px",
  };
}
