import { alpha, tooltipStyle } from "@/theme/chart";

export const ages = ["0–17", "18–29", "30–44", "45–59", "60–74", "75+"];

export function percent(count, total) {
  if (!total) return "—";
  const rounded = Math.round(100 * count / total);
  return count && !rounded ? "<1%" : rounded + "%";
}

const pick = (type, values, label) => ({ type, values: values.map(String), label });

// 女性 = 蓝（--ga），男性 = 橙（--gb），与分组对比页一致。
function radarChart({ radar }, t) {
  const labels = ["女性", "男性"];
  const colors = [t.p4, t.p3];
  const rates = radar.series.map((row, index) => row.map(n =>
    radar.totals[index] ? +(n * 100 / radar.totals[index]).toFixed(1) : null));
  if (radar.words.length < 3) return null;
  const maximum = Math.max(10, Math.ceil(Math.max(...rates.flat()) / 10) * 10);
  return {
    tooltip: { ...tooltipStyle(t), formatter: ({ name, value }) =>
      [name, ...radar.words.map((word, index) => word + "  " +
        (value[index] == null ? "无样本" : value[index] + "%"))].join("\n") },
    color: colors,
    radar: {
      center: ["50%", "52%"], nameGap: 8, radius: "70%", splitNumber: 4,
      indicator: radar.words.map(name => ({ name, max: maximum })),
      axisName: { color: t.text2, fontSize: 12, fontFamily: t.sans },
      axisLine: { lineStyle: { color: alpha(t.line2) } },
      splitLine: { lineStyle: { color: alpha(t.line2) } },
      splitArea: { areaStyle: { color: [alpha(t.inset), "transparent"] } },
    },
    series: [{
      type: "radar", symbolSize: 6, symbol: "circle",
      lineStyle: { width: 1.6 },
      itemStyle: { borderColor: t.popover, borderWidth: 1.5 },
      areaStyle: { opacity: 0.18 },
      emphasis: { lineStyle: { width: 2.4 }, areaStyle: { opacity: 0.3 } },
      data: rates.map((value, i) => ({ name: labels[i], value })).filter((_, i) => radar.totals[i]),
    }],
  };
}

// 桑基图保持 GitHub 原版配置（节点色、渐变连线、中间列深底标签）；只有两侧标签色随主题，
// 否则日间浅色底上会看不清。
function flowChart({ flow }, t) {
  const nodes = new Map();
  const colors = ["#62e8ff", "#9693ff", "#c4a8ff"];
  const ink = t["sk-ink"];
  const node = (depth, label) => {
    const name = depth + ":" + label;
    // 中间列标签沿用原版的深底浅字，不能被主题色覆盖。
    const color = depth === 1 ? "#eaf7ff" : ink;
    if (!nodes.has(name)) nodes.set(name, { name, label: { formatter: label, color },
      depth, itemStyle: { color: colors[depth] } });
    return name;
  };
  const links = flow.links.map(([stage, source, target, value], index) => ({
    support: flow.support && flow.support[index],
    source: node(stage, source), target: node(stage + 1, target), value,
    choice: flowChoice(stage, source, target),
  }));
  if (!links.length) return null;
  return {
    tooltip: { ...tooltipStyle(t), formatter: ({ data }) =>
      data.choice ? data.choice.label + ("\n当前范围内 " + data.support + " 条医案\n") + data.value + " 次药味关联" : data.label.formatter },
    series: [{ type: "sankey", data: [...nodes.values()], links, nodeWidth: 5, nodeGap: 8,
      left: "20%", right: "18%", top: 5, bottom: 6,
      draggable: false, emphasis: { focus: "adjacency" },
      label: { fontSize: 12, distance: 5, width: 65, overflow: "truncate", fontFamily: t.sans },
      levels: [
        { depth: 0, label: { position: "left" } },
        { depth: 1, label: { position: "inside", color: "#eaf7ff", backgroundColor: "#14244d", padding: 3 } },
        { depth: 2, label: { position: "right" } },
      ],
      lineStyle: { color: "gradient", opacity: 0.62, curveness: 0.56 },
    }],
  };
}

export const flowChoice = (stage, source, target) =>
  pick(stage === 0 ? "syndromeFormula" : "formulaHerb", [source, target], source + " / " + target);

export function chartOptions(data, tokens) {
  return { radar: radarChart(data, tokens), flow: flowChart(data, tokens) };
}
