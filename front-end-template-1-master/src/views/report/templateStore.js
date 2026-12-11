/**
 * 报告模板：模块目录、内置模板、浏览器本地存储、JSON 导入导出。
 *
 * 存储说明（交接时注意）：
 *   - 内置模板写在本文件，只读，可"复制为我的模板"后修改。
 *   - 自建 / 导入的模板保存在当前浏览器 localStorage（键 STORAGE_KEY），换浏览器或清缓存会丢失，
 *     需要通过"导出 JSON"备份或发给组员，再"导入模板"使用。
 *   - 如组内决定改为后端存储，只需替换本文件的 loadUserTemplates / saveUserTemplates。
 */
import { labels } from "../../api/tcm";

export const STORAGE_KEY = "tcmReport.templates.v1";
export const FILE_FORMAT = "tcm-report-template";
export const SCHEMA_VERSION = 1;
const MAX_HISTORY = 10;

export const TEMPLATE_TYPES = ["综合", "专题", "监测", "对比", "自定义"];
export const STATUS = {
  draft: { label: "草稿", tone: "muted" },
  published: { label: "已发布", tone: "ok" },
  offline: { label: "已下架", tone: "warn" },
};

/** 字段覆盖可选项（与后端 tcm_query.COVERAGE 一致） */
export const COVERAGE_FIELDS = {
  sex: "性别",
  age: "年龄",
  height: "身高",
  weight: "体重",
  syndrome: "证型",
  formula: "方剂",
  western: "西医诊断",
  chief: "主诉",
  symptom: "主诉关键词",
  herb: "药味",
  tcmDiagnosis: "中医诊断",
};

export const DIMENSIONS = labels;

/** 文字段落中可用的变量，生成时替换为实际数值 */
export const VARIABLES = [
  ["报告名称", "本次报告标题"],
  ["版本", "数据版本号，如 V3"],
  ["版本时间", "该版本采集完成时间"],
  ["生成时间", "报告生成时间"],
  ["范围", "医案筛选范围"],
  ["总数", "所选医案条数"],
  ["首位证型", "出现最多的证型"],
  ["首位方剂", "出现最多的方剂"],
  ["首位药味", "出现最多的药味"],
  ["首位主诉", "出现最多的主诉关键词"],
  ["证型覆盖率", "有证型记录的比例"],
  ["方剂覆盖率", "有方剂记录的比例"],
];

/** 模块目录：名称、说明、默认配置 */
export const BLOCKS = {
  text: {
    name: "文字段落",
    icon: "文",
    desc: "说明文字，可插入 {{变量}}",
    defaults: () => ({ title: "报告说明", content: "" }),
  },
  kpi: {
    name: "核心指标",
    icon: "数",
    desc: "医案总数与字段有效条数",
    defaults: () => ({ title: "核心指标", fields: ["age", "syndrome", "formula", "herb"] }),
  },
  ranking: {
    name: "维度排行",
    icon: "排",
    desc: "证型、方剂、药味等前 N 项",
    defaults: () => ({ title: "证型分布", dimension: "syndrome", limit: 10, chart: "bar", showTable: true }),
  },
  compare: {
    name: "两组对比",
    icon: "比",
    desc: "两组人群在同一维度的占比差异",
    defaults: () => ({
      title: "男女证型差异",
      dimension: "syndrome",
      limit: 10,
      groupA: { name: "女性", filters: { sex: "女" } },
      groupB: { name: "男性", filters: { sex: "男" } },
    }),
  },
  change: {
    name: "跨版本变化",
    icon: "变",
    desc: "两个采集版本之间的占比变化",
    defaults: () => ({ title: "采集前后变化", dimension: "syndrome", limit: 10, base: "previous" }),
  },
  trend: {
    name: "采集趋势",
    icon: "势",
    desc: "各采集批次新增与累计医案数",
    defaults: () => ({ title: "医案采集趋势" }),
  },
  coverage: {
    name: "字段覆盖",
    icon: "质",
    desc: "各字段有效条数与覆盖率",
    defaults: () => ({ title: "数据质量与字段覆盖", chart: "bar" }),
  },
  note: {
    name: "说明 / 免责",
    icon: "注",
    desc: "报告末尾的口径说明",
    defaults: () => ({
      title: "",
      content: "本报告为基于医案资料的描述性统计分析，仅供教学与学术交流参考，不构成临床诊断或用药建议。",
    }),
  },
};

export const CHART_TYPES = { bar: "条形图", pie: "环形图", none: "仅表格" };

let seq = 0;
export function uid(prefix = "b") {
  seq += 1;
  return `${prefix}${Date.now().toString(36)}${seq.toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

export function makeBlock(type, overrides = {}) {
  return { id: uid("b"), type, ...BLOCKS[type].defaults(), ...overrides };
}

export const clone = (x) => JSON.parse(JSON.stringify(x));

const nowText = () => {
  const d = new Date();
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
};

/* ------------------------------------------------------------------ 内置模板 */

const builtinDate = "2026-12-07 00:00";
function builtin(id, name, type, scene, blocks) {
  const withIds = blocks.map(([t, o], i) => ({ ...makeBlock(t, o), id: `${id}-${i}` }));
  return {
    id,
    name,
    type,
    scene,
    status: "published",
    version: 1,
    builtin: true,
    updatedAt: builtinDate,
    blocks: withIds,
    history: [{ version: 1, time: builtinDate, note: "系统内置", blocks: clone(withIds) }],
  };
}

export const BUILTIN_TEMPLATES = [
  builtin("builtin-overview", "中医医案人群特征与证型方药分布的描述性分析", "综合", "汇报所选医案的规模、人群构成、证型与方药概况，适合周报或课程汇报。", [
    [
      "text",
      {
        title: "研究背景",
        content: "本报告重点关注所纳入医案的人群构成、证型与方剂分布及主要变量的记录质量，以期为后续专题研究提供基础资料。",
      },
    ],
    ["kpi", { title: "主要变量记录情况", fields: ["age", "syndrome", "formula", "herb"] }],
    ["ranking", { title: "性别构成", dimension: "sex", chart: "pie", showTable: true }],
    ["ranking", { title: "年龄分布", dimension: "ageBand", chart: "bar", showTable: true }],
    ["ranking", { title: "证型分布", dimension: "syndrome", limit: 10, chart: "bar", showTable: true }],
    ["ranking", { title: "方剂分布", dimension: "formula", limit: 10, chart: "bar", showTable: true }],
    ["coverage", { title: "变量记录完整性", chart: "bar" }],
    ["note", {}],
  ]),
  builtin("builtin-syndrome", "中医医案证型、方剂与用药规律分析", "专题", "聚焦证型、方剂与药味的分布，并比较男女证型差异。", [
    [
      "text",
      {
        title: "研究背景",
        content: "本专题聚焦证型、方剂与药物的分布规律，并比较男女两性的证型构成差异，为证候与用药规律研究提供描述性依据。",
      },
    ],
    ["kpi", { title: "主要变量记录情况", fields: ["syndrome", "formula", "herb", "tcmDiagnosis"] }],
    ["ranking", { title: "证型分布", dimension: "syndrome", limit: 15, chart: "bar", showTable: true }],
    ["ranking", { title: "方剂分布", dimension: "formula", limit: 15, chart: "bar", showTable: true }],
    ["ranking", { title: "用药频次", dimension: "herb", limit: 20, chart: "bar", showTable: true }],
    ["compare", { title: "不同性别证型构成比较", dimension: "syndrome", limit: 10 }],
    [
      "note",
      { content: "药物按医案去重计数，一份医案含多味药物时分别计入；同案共现不代表疗效，亦不构成用药建议。" },
    ],
  ]),
  builtin("builtin-monitor", "前期与新增中医医案构成差异分析", "监测", "跟踪各采集批次的进度，比较新版本与旧版本的证型、药味构成变化。", [
    [
      "text",
      {
        title: "研究背景",
        content: "本报告比较前期医案与新增医案的证型及用药构成，评估新增资料对整体构成的影响。",
      },
    ],
    ["trend", { title: "分批收集情况" }],
    ["kpi", { title: "主要变量记录情况", fields: ["age", "syndrome", "formula", "western"] }],
    ["change", { title: "前期与新增医案证型构成比较", dimension: "syndrome", limit: 10, base: "previous" }],
    ["change", { title: "前期与新增医案用药构成比较", dimension: "herb", limit: 10, base: "previous" }],
    ["coverage", { title: "变量记录完整性", chart: "bar" }],
    ["note", {}],
  ]),
  builtin("builtin-population", "不同性别与年龄人群中医医案证治特征比较", "对比", "比较不同性别、年龄段人群的证型、方剂和主诉差异。", [
    [
      "text",
      {
        title: "研究背景",
        content: "本报告在纳入医案中按性别与年龄分组，比较不同人群的证型、方剂与主诉构成差异，组内构成比以各组医案数为分母。",
      },
    ],
    ["compare", { title: "不同性别证型构成比较", dimension: "syndrome", limit: 10 }],
    [
      "compare",
      {
        title: "中年与老年人群方剂构成比较",
        dimension: "formula",
        limit: 10,
        groupA: { name: "45～59 岁组", filters: { ageBand: 3 } },
        groupB: { name: "60～74 岁组", filters: { ageBand: 4 } },
      },
    ],
    [
      "compare",
      {
        title: "青年与老年人群主诉构成比较",
        dimension: "symptom",
        limit: 10,
        groupA: { name: "18～29 岁组", filters: { ageBand: 1 } },
        groupB: { name: "60～74 岁组", filters: { ageBand: 4 } },
      },
    ],
    ["ranking", { title: "年龄分布", dimension: "ageBand", chart: "bar", showTable: true }],
    ["note", {}],
  ]),
];

/* ------------------------------------------------------------------ 本地存储 */

export function loadUserTemplates() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const list = JSON.parse(raw);
    return Array.isArray(list) ? list.map((t) => normalizeTemplate(t, { keepId: true })) : [];
  } catch (e) {
    return [];
  }
}

export function saveUserTemplates(list) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list.filter((t) => !t.builtin)));
    return true;
  } catch (e) {
    return false;
  }
}

export function allTemplates(userTemplates) {
  return [...BUILTIN_TEMPLATES, ...userTemplates];
}

export function newTemplate(name = "未命名模板") {
  return {
    id: uid("t"),
    name,
    type: "自定义",
    scene: "",
    status: "draft",
    version: 0,
    builtin: false,
    updatedAt: nowText(),
    blocks: [makeBlock("text", { title: "报告概述", content: "本报告共统计 {{总数}} 条医案，范围为「{{范围}}」。" }), makeBlock("kpi")],
    history: [],
  };
}

export function duplicateTemplate(tpl) {
  const copy = clone(tpl);
  copy.id = uid("t");
  copy.name = `${tpl.name}（副本）`;
  copy.builtin = false;
  copy.status = "draft";
  copy.version = 0;
  copy.history = [];
  copy.updatedAt = nowText();
  copy.blocks = copy.blocks.map((b) => ({ ...b, id: uid("b") }));
  return copy;
}

/** 保存为新版本：版本号 +1，记录快照（最多保留 MAX_HISTORY 条） */
export function commitVersion(tpl, note) {
  const next = clone(tpl);
  next.version = (tpl.version || 0) + 1;
  next.updatedAt = nowText();
  next.history = [
    { version: next.version, time: next.updatedAt, note: note || "保存修改", blocks: clone(tpl.blocks), meta: { name: tpl.name, type: tpl.type, scene: tpl.scene } },
    ...(tpl.history || []),
  ].slice(0, MAX_HISTORY);
  return next;
}

/* ------------------------------------------------------------------ 校验 / 导入导出 */

const isObj = (x) => x && typeof x === "object" && !Array.isArray(x);
const str = (x, max, fallback = "") => (typeof x === "string" ? x.slice(0, max) : fallback);

function normalizeFilters(f) {
  if (!isObj(f)) return {};
  const out = {};
  if (f.sex === "男" || f.sex === "女") out.sex = f.sex;
  if (Number.isInteger(f.ageBand) && f.ageBand >= 0 && f.ageBand <= 5) out.ageBand = f.ageBand;
  for (const k of ["syndrome", "formula", "western", "symptom", "herb", "keyword"]) {
    if (typeof f[k] === "string" && f[k].trim()) out[k] = f[k].trim().slice(0, 100);
  }
  return out;
}

function normalizeBlock(b) {
  if (!isObj(b) || !BLOCKS[b.type]) throw new Error(`不支持的模块类型：${b && b.type}`);
  const base = BLOCKS[b.type].defaults();
  const block = { id: uid("b"), type: b.type, title: str(b.title, 60, base.title) };
  if (b.type === "text" || b.type === "note") block.content = str(b.content, 5000, base.content);
  if (b.type === "kpi") {
    const fields = Array.isArray(b.fields) ? b.fields.filter((k) => COVERAGE_FIELDS[k]) : base.fields;
    block.fields = fields.length ? Array.from(new Set(fields)) : base.fields;
  }
  if (["ranking", "compare", "change"].includes(b.type)) {
    block.dimension = DIMENSIONS[b.dimension] ? b.dimension : base.dimension;
    const limit = Number(b.limit);
    block.limit = Number.isInteger(limit) && limit >= 1 && limit <= 30 ? limit : base.limit;
  }
  if (b.type === "ranking") {
    block.chart = CHART_TYPES[b.chart] ? b.chart : base.chart;
    block.showTable = b.showTable !== false;
  }
  if (b.type === "coverage") block.chart = b.chart === "none" ? "none" : "bar";
  if (b.type === "compare") {
    for (const side of ["groupA", "groupB"]) {
      const g = isObj(b[side]) ? b[side] : base[side];
      block[side] = { name: str(g.name, 30, base[side].name) || base[side].name, filters: normalizeFilters(g.filters) };
    }
  }
  if (b.type === "change") block.base = b.base === "first" ? "first" : "previous";
  return block;
}

export function normalizeTemplate(t, { keepId = false } = {}) {
  if (!isObj(t)) throw new Error("模板格式不正确");
  if (!Array.isArray(t.blocks) || !t.blocks.length) throw new Error(`模板「${str(t.name, 40, "未命名")}」没有任何模块`);
  if (t.blocks.length > 30) throw new Error(`模板「${str(t.name, 40)}」模块超过 30 个`);
  const blocks = t.blocks.map(normalizeBlock);
  if (keepId && Array.isArray(t.blocks)) {
    blocks.forEach((b, i) => {
      if (typeof t.blocks[i].id === "string") b.id = t.blocks[i].id.slice(0, 64);
    });
  }
  return {
    id: keepId && typeof t.id === "string" ? t.id : uid("t"),
    name: str(t.name, 40, "未命名模板").trim() || "未命名模板",
    type: TEMPLATE_TYPES.includes(t.type) ? t.type : "自定义",
    scene: str(t.scene, 200),
    status: STATUS[t.status] ? t.status : "draft",
    version: Number.isInteger(t.version) && t.version >= 0 ? t.version : 0,
    builtin: false,
    updatedAt: str(t.updatedAt, 20, nowText()),
    blocks,
    history: keepId && Array.isArray(t.history) ? t.history.slice(0, MAX_HISTORY) : [],
  };
}

/** 导出为 JSON 文件内容 */
export function exportPayload(templates) {
  return {
    format: FILE_FORMAT,
    schemaVersion: SCHEMA_VERSION,
    exportedAt: nowText(),
    templates: templates.map((t) => {
      const { history, builtin, ...rest } = clone(t); // eslint-disable-line no-unused-vars
      return rest;
    }),
  };
}

/** 解析导入的 JSON 文本，返回规范化后的模板数组（全部生成新 ID，状态保留，版本号重置为导入时的值） */
export function parseImport(text, existingNames = []) {
  let data;
  try {
    data = JSON.parse(text);
  } catch (e) {
    throw new Error("文件不是有效的 JSON");
  }
  let list;
  if (isObj(data) && data.format === FILE_FORMAT && Array.isArray(data.templates)) list = data.templates;
  else if (Array.isArray(data)) list = data;
  else if (isObj(data) && Array.isArray(data.blocks)) list = [data];
  else throw new Error("文件中没有找到报告模板（需要本系统导出的模板文件）");
  if (!list.length) throw new Error("文件中没有模板");
  if (list.length > 50) throw new Error("一次最多导入 50 个模板");
  const names = new Set(existingNames);
  return list.map((t) => {
    const tpl = normalizeTemplate(t);
    let name = tpl.name;
    let i = 2;
    while (names.has(name)) name = `${tpl.name}（${i++}）`;
    names.add(name);
    tpl.name = name;
    tpl.updatedAt = nowText();
    tpl.history = [{ version: tpl.version || 1, time: tpl.updatedAt, note: "从文件导入", blocks: clone(tpl.blocks) }];
    if (!tpl.version) tpl.version = 1;
    return tpl;
  });
}

export function downloadJson(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ------------------------------------------------------------------ 变量替换 */

const pctText = (x) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);

export function variableValues(report, title) {
  if (!report) return {};
  const cov = Object.fromEntries((report.coverage || []).map((r) => [r.key, r.share]));
  return {
    报告名称: title || "",
    版本: `V${report.versionId}`,
    版本时间: (report.versionTime || "").replace("T", " ").slice(0, 16),
    生成时间: report.generatedAt,
    范围: report.scope,
    总数: Number(report.total || 0).toLocaleString(),
    首位证型: report.top?.syndrome || "—",
    首位方剂: report.top?.formula || "—",
    首位药味: report.top?.herb || "—",
    首位主诉: report.top?.symptom || "—",
    证型覆盖率: pctText(cov.syndrome),
    方剂覆盖率: pctText(cov.formula),
  };
}

export function fillVariables(text, values) {
  return String(text || "").replace(/\{\{\s*([^{}\s]+)\s*\}\}/g, (m, k) => (k in values ? values[k] : m));
}
