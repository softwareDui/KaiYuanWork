import * as echarts from "echarts";

export const ages = ["0–17", "18–29", "30–44", "45–59", "60–74", "75+"];
export const diagnoses = ["仅证型", "证型与西医诊断", "仅西医诊断", "两项均缺"];
export const diagnosisColors = ["#35d9ed", "#a895f0", "#5894ff", "#43ceb6"];
export const coverage = [
  ["chief", "有主诉"], ["weight", "有体重"], ["height", "有身高"],
  ["syndrome", "有中医证型"], ["western", "有西医诊断"],
];
const ink = "#d6e8fb";
const grid = "#27456b";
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
const xAxis = data => ({
  type: "category", data, axisTick: { show: false }, axisLine: { lineStyle: { color: grid } },
  axisLabel: { color: ink, fontSize: 10, hideOverlap: true },
});
const yAxis = extras => ({
  type: "value", minInterval: 1, nameTextStyle: { color: ink },
  axisLabel: { color: ink, fontSize: 10 }, splitLine: { lineStyle: { color: grid, opacity: 0.78 } },
  ...extras,
});
const legend = (data, extra) => ({
  data, bottom: 0, left: 5, itemWidth: 11, itemHeight: 6, textStyle: { color: ink, fontSize: 10 }, ...extra,
});
const cartesian = (data, series, labels, extra = {}) => ({
  textStyle: { color: ink }, tooltip: { ...tooltip, trigger: "axis" },
  legend: legend(labels), grid: { top: 20, left: 10, right: 16, bottom: 29, containLabel: true },
  xAxis: xAxis(data), yAxis: yAxis(), series, ...extra,
});
const pick = (type, values, label) => ({ type, values: values.map(String), label });

function ageChart(data) {
  const names = ["女性","男性", ...(data.ages.some(a=>a[2]) ? ["其他记录"] : [])];
  const colors = [["#80f8dc", "#166864"], ["#a5b8ff", "#3b53c7"], ["#9baab8", "#3c4d67"]];
  return cartesian(ages, names.map((name, index) => ({
    name, type: "bar", stack: "cases", barMaxWidth: 33,
    data: data.ages.map((band, j) => ({
      value: band[index], choice: pick("age", [j], ages[j] + " 岁"),
    })),
    itemStyle: { color: gradient(...colors[index]), borderRadius: [4, 4, 0, 0] },
  })), names);
}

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
    legend: legend(labels), color: ["#53e7f4", "#a398ff"],
    radar: {
      center: ["50%", "46%"], radius: "64%", splitNumber: 4,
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
    series: [{ type: "sankey", data: [...nodes.values()], links, nodeWidth: 5, nodeGap: 12,
      left: "20%", right: "18%", top: 12, bottom: 18,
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

function diagnosisChart(data) {
  if (!data.count) return null;
  const total = data.count-data.diagnosis[3];
  if (!total) return null;
  const series = (front) => ({
    type: "pie", center: ["50%", front ? "44%" : "51%"], radius: ["37%", "68%"],
    silent: !front, label: { show: false }, labelLine: { show: false },
    itemStyle: { borderColor: "#102541", borderWidth: front ? 1 : 0 },
    data: diagnoses.slice(0,3).map((name, i) => ({
      name, value: data.diagnosis[i], choice: pick("diagnosis", [i], name),
      itemStyle: { color: front ? gradient(diagnosisColors[i], ["#1ba4c4", "#655cb2", "#3058ae", "#257d78"][i])
        : ["#115773", "#46396e", "#203e8f", "#21504e"][i] },
    })),
  });
  return {
    tooltip: tooltip,
    graphic: { type: "text", left: "center", top: "39%", z: 100, silent: true,
      style: { text: total.toLocaleString("zh-CN"), fill: "#f2fbff", font: "bold 22px sans-serif" } },
    series: [series(false), series(true)],
  };
}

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

function bodyChart(data) {
  const names = ["平均体重", "平均身高"];
  const unit = ["kg", "cm"];
  const series = names.map((name, i) => ({
    name, type: i ? "line" : "bar", yAxisIndex: i, barMaxWidth: 44, symbolSize: 7,
    connectNulls: false, itemStyle: { color: i ? "#c6b5ff" : gradient("#6af5f5", "#22578c"),
      borderRadius: i ? 0 : [5, 5, 0, 0] },
    label: { show: true, position: i ? "top" : "inside", textBorderColor: "#122849", textBorderWidth: 3, distance: i ? 7 : 5, color: "#eaf7ff", fontSize: 11,
      formatter: ({ value }) => value == null ? "" : String(value) },
    data: data.body.map((band, j) => ({
      ...band[i], choice: pick("age", [j], ages[j] + " 岁"),
    })),
  }));
  const result = cartesian(ages, series, names, {
    grid: { top: 44, left: 12, right: 12, bottom: 27, containLabel: true },
    legend: { ...legend(names), top: 0, bottom: null, left: "center" },
    yAxis: [yAxis({ name: "体重 kg" }), yAxis({ name: "身高 cm", scale: true, splitLine: { show: false } })],
  });
  result.tooltip.formatter = items => [items[0].name + " 岁", ...items.map(item => {
    const { n, value } = item.data;
    return item.seriesName + "  " + (n ? value + " " + unit[item.seriesIndex] + "（" + n + " 条）" : "无有效值");
  })].join("\n");
  return result;
}

export function chartOptions(data) {
  const options = {
    age: ageChart(data), radar: radarChart(data), flow: flowChart(data),
    diagnosis: diagnosisChart(data), formulas: formulasChart(data),
    body: bodyChart(data),
  };
  for (const chart of [options.age, options.radar, options.body]) {
    if (!chart) continue;
    chart.legend.textStyle.fontSize = 12;
    for (const axis of [chart.xAxis, chart.yAxis].flat()) {
      if (axis && axis.axisLabel) axis.axisLabel.fontSize = 12;
    }
  }
  if (options.radar) options.radar.radar.axisName.fontSize = 13;
  if (options.diagnosis) options.diagnosis.series.forEach(s => { s.radius = ["48%", "83%"]; });
  if (options.formulas) Object.assign(options.formulas.series[0].label, {fontSize:12,lineHeight:16});
  if (options.flow) Object.assign(options.flow.series[0].label, {fontSize:12,width:65});
  return options;
}
