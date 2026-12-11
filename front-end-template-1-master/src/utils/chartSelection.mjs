// 选择覆盖比例最高的图表，避免大图仅擦边时抢占较小图表。
export function pickChart(selection, targets) {
  if (selection.width < 8 && selection.height < 8)
    return (
      targets.find(
        ({ rect: r }) =>
          selection.left >= r.left &&
          selection.left <= r.left + r.width &&
          selection.top >= r.top &&
          selection.top <= r.top + r.height
      ) || null
    );
  let best = null,
    score = 0;
  for (const target of targets) {
    const r = target.rect;
    const area =
      Math.max(
        0,
        Math.min(selection.left + selection.width, r.left + r.width) -
          Math.max(selection.left, r.left)
      ) *
      Math.max(
        0,
        Math.min(selection.top + selection.height, r.top + r.height) -
          Math.max(selection.top, r.top)
      );
    const ratio = area / (r.width * r.height);
    if (ratio > score) {
      best = target;
      score = ratio;
    }
  }
  return score >= 0.08 ? best : null;
}
