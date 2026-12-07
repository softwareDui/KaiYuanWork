export const ALL_FIELD_META = [
  { key: "chief", label: "主诉", desc: "患者本次就诊主诉原文", tone: "teal" },
  { key: "herb", label: "药味", desc: "方剂拆解提取的去重药名", tone: "teal" },
  { key: "age", label: "年龄", desc: "0–125 岁有效年龄记录", tone: "blue" },
  { key: "sex", label: "性别", desc: "已识别男/女性别记录", tone: "blue" },
  { key: "formula", label: "方剂", desc: "原始方剂名称记录", tone: "cyan" },
  { key: "syndrome", label: "证型", desc: "中医辨证分型记录", tone: "cyan" },
  { key: "symptom", label: "主诉关键词", desc: "命中中医症状词表记录", tone: "indigo" },
  { key: "weight", label: "体重", desc: "1–350 kg 有效体重值", tone: "amber" },
  { key: "height", label: "身高", desc: "30–250 cm 有效身高值", tone: "amber" },
  { key: "western", label: "西医诊断", desc: "原始西医疾病名称", tone: "violet" },
  { key: "tcmDiagnosis", label: "中医诊断", desc: "原始中医病名诊断", tone: "violet" },
];

export const FIELD_LABEL_MAP = Object.fromEntries(ALL_FIELD_META.map((f) => [f.key, f.label]));

export const AGES = ["0–17岁", "18–29岁", "30–44岁", "45–59岁", "60–74岁", "75岁及以上"];

export const COMBINABLE_LABELS = {
  sex: "性别",
  ageBand: "年龄段",
  keyword: "主诉/现病史含",
  syndrome: "证型",
  formula: "方剂",
  western: "西医诊断",
  symptom: "主诉关键词",
  herb: "药味",
};

export function describeScope(filters = {}, afterVersionId = null) {
  const parts = [];
  if (afterVersionId != null) {
    parts.push(`仅看 V${afterVersionId} 之后新增`);
  }
  Object.entries(filters).forEach(([k, v]) => {
    if (v === undefined || v === null || v === "") return;
    if (k === "missingField") {
      parts.push(`未记录${FIELD_LABEL_MAP[v] || v}`);
    } else if (k === "ageBand") {
      parts.push(`年龄段：${AGES[v] || v}`);
    } else if (k === "chart" && v.label) {
      parts.push(v.label);
    } else {
      parts.push(`${COMBINABLE_LABELS[k] || k}：${v}`);
    }
  });
  return parts.length ? parts.join(" · ") : "全部医案";
}

export function formatTime(iso) {
  if (!iso) return "—";
  return String(iso).replace("T", " ").slice(0, 19);
}

export function methodLabel(method) {
  if (method === "initial") return "初始底库";
  if (method === "manual") return "手动采集";
  if (method === "auto") return "自动调度";
  return "批次入库";
}
