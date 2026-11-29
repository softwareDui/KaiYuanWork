/**
 * 全站共用的 ECharts 视觉配置：深色高对比提示框、统一配色、坐标轴样式。
 * 目的：鼠标悬停时数据清晰可读；不同页面图表风格一致。
 */

// 主色板（深色背景下区分度较高）
export const PALETTE = [
  '#26fffd', '#5b8ff9', '#f6bd16', '#ff6b81',
  '#a78bfa', '#36cfc9', '#ff9f43', '#7dd3fc',
  '#5ad8a6', '#e8684a'
]

// 提示框：不透明深底 + 亮色文字；confine 保证提示框不跑出图表/屏幕
export const TOOLTIP = {
  backgroundColor: 'rgba(8, 22, 52, 0.96)',
  borderColor: 'rgba(82, 162, 228, 0.75)',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: '#e8f3ff', fontSize: 13, lineHeight: 20 },
  extraCssText: 'box-shadow: 0 4px 16px rgba(0,0,0,0.45); border-radius: 6px;',
  confine: true
}

export const AXIS_LABEL = { color: '#a9c4e4', fontSize: 12 }
export const AXIS_LINE = { lineStyle: { color: 'rgba(130, 170, 220, 0.45)' } }
export const SPLIT_LINE = { lineStyle: { color: 'rgba(90, 140, 200, 0.15)', type: 'dashed' } }
export const LEGEND_TEXT = { color: '#c9dcf2', fontSize: 12 }

/** 长标签按每行 n 个字折行，避免 x 轴文字互相重叠 */
export function wrapLabel (name, n = 4) {
  const s = String(name == null ? '' : name)
  if (s.length <= n) return s
  const parts = []
  for (let i = 0; i < s.length; i += n) parts.push(s.slice(i, i + n))
  return parts.slice(0, 2).join('\n') + (parts.length > 2 ? '…' : '')
}

/** 超长文字截断 */
export function truncate (name, n = 6) {
  const s = String(name == null ? '' : name)
  return s.length > n ? s.slice(0, n) + '…' : s
}

/** 生成提示框中的一行：彩色圆点 + 名称 + 数值 */
export function tipRow (marker, label, value) {
  return `<div style="display:flex;justify-content:space-between;gap:16px;">` +
    `<span>${marker || ''}${label}</span><b style="color:#fff">${value}</b></div>`
}
