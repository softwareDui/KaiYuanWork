import * as echarts from "echarts";

export const ages = ["0–17", "18–29", "30–44", "45–59", "60–74", "75+"];
export const diagnoses = ["仅证型", "证型与西医诊断", "仅西医诊断", "两项均缺"];
export const diagnosisColors = ["#35d9ed", "#a895f0", "#5894ff", "#43ceb6"];
export const coverage = [
  ["chief", "有主诉"], ["weight", "有体重"], ["height", "有身高"],
  ["syndrome", "有中医证型"], ["western", "有西医诊断"],
];
const ink = "#e3f2ff";

const palettes = [
  ["#a0fbeb", "#178c89", "#12374f"], ["#baccff", "#546ddd", "#22395f"],
  ["#e6c7ff", "#7258a0", "#362b5a"], ["#8defed", "#3176a4", "#113251"],
];
const tooltip = {
  renderMode: "richText", confine: true, backgroundColor: "#0b2441", borderColor: "#4ba9d2",
  textStyle: { color: "#effaff", fontSize: 12 },
};

export function percent(count, total) {
  if (!total) return "—";
  const rounded = Math.round(100 * count / total);
  return count && !rounded ? "<1%" : rounded + "%";
}

const gradient = (top, bottom) => new echarts.graphic.LinearGradient(0, 0, 0, 1, [
  { offset: 0, color: top }, { offset: 1, color: bottom },
]);
const legend = (data, extra) => ({
  data, bottom: 0, left: 5, itemWidth: 11, itemHeight: 6, textStyle: { color: ink, fontSize: 10 }, ...extra,
});
const pick = (type, values, label) => ({ type, values: values.map(String), label });

function radarChart({ radar }) {
  const labels = ["女性", "男性"];
  const rates = radar.series.map((row, index) => row.map(n =>
    radar.totals[index] ? +(n * 100 / radar.totals[index]).toFixed(1) : null));
  if (radar.words.length < 3) return null;
  const maximum = Math.max(10, Math.ceil(Math.max(...rates.flat()) / 10) * 10);
  return {
    tooltip: { ...tooltip, formatter: ({ name, value }) =>
      [name, ...radar.words.map((word, index) => word + "  " +
        (value[index] == null ? "无样本" : value[index] + "%"))].join("\n") },
    legend: legend(labels, { orient: "vertical", padding: 0, itemGap: 4 }), color: ["#53e7f4", "#a398ff"],
    radar: {
      center: ["50%", "45%"], nameGap: 6, radius: "63%", splitNumber: 4,
      indicator: radar.words.map(name => ({ name, max: maximum })),
      axisName: { color: ink, fontSize: 11 }, axisLine: { lineStyle: { color: "#4575a2" } },
      splitLine: { lineStyle: { color: "#4575a2" } },
      splitArea: { areaStyle: { color: ["#1b487826", "#3673bb22"] } },
    },
    series: [{ type: "radar", symbolSize: 4, areaStyle: { opacity: 0.24 },
      data: rates.map((value, i) => ({ name: labels[i], value })).filter((_, i) => radar.totals[i]) }],
  };
}

function flowChart({ flow }) {
  const nodes = new Map();
  const colors = ["#62e8ff", "#9693ff", "#c4a8ff"];
  const node = (depth, label) => {
    const name = depth + ":" + label;
    if (!nodes.has(name)) nodes.set(name, { name, label: { formatter: label, color: ink },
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
    tooltip: { ...tooltip, formatter: ({ data }) =>
      data.choice ? data.choice.label + ("\n当前范围内 " + data.support + " 条医案\n") + data.value + " 次药味关联" : data.label.formatter },
    series: [{ type: "sankey", data: [...nodes.values()], links, nodeWidth: 5, nodeGap: 8,
      left: "20%", right: "18%", top: 5, bottom: 6,
      draggable: false, emphasis: { focus: "adjacency" },
      label: { fontSize: 10, distance: 5, width: 58, overflow: "truncate" },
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

function formulasChart(data) {
  if (!data.formulas.length) return null;
  return {
    tooltip,
    series: [{ type: "treemap", width: "100%", height: "100%", roam: false, breadcrumb: { show: false },
      nodeClick: false, label: { show: true, color: "#f4faff", fontSize: 10,
        formatter: ({ name, value }) => name + "\n" + value },
      itemStyle: { gapWidth: 4, borderRadius: 3, borderColor: "#28496c", borderWidth: 1,
        shadowColor: "#6ed8ff", shadowBlur: 2 },
      data: data.formulas.map(([name, value], i) => ({
        name, value, choice: pick("formula", [name], name),
        itemStyle: { color: gradient(palettes[i % palettes.length][1], palettes[i % palettes.length][2]) },
      })),
    }],
  };
}

export function chartOptions(data) {
  const options = {
    radar: radarChart(data), flow: flowChart(data), formulas: formulasChart(data),
  };
  if (options.radar) {
    options.radar.legend.textStyle.fontSize = 12;
    options.radar.radar.axisName.fontSize = 12;
  }
  if (options.formulas) Object.assign(options.formulas.series[0].label, {fontSize:12,lineHeight:16});
  if (options.flow) Object.assign(options.flow.series[0].label, {fontSize:12,width:65});
  return options;
}
