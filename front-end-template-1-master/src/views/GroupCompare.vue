<template>
  <main class="gc">
    <header class="topbar">
      <h1>分组对比</h1>
      <div class="modes" role="tablist" aria-label="对比模式">
        <button :aria-pressed="mode === 'groups'" @click="switchMode('groups')">群体</button>
        <button :aria-pressed="mode === 'batches'" @click="switchMode('batches')">批次</button>
      </div>
      <label class="field">
        维度
        <select v-model="dimension">
          <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
        </select>
      </label>
      <label v-if="mode === 'groups'" class="field">
        版本
        <select v-model="versionId">
          <option v-for="v in versions" :key="v.versionId" :value="v.versionId">{{ caption(v) }}</option>
        </select>
      </label>
      <template v-else>
        <label class="field">
          性别
          <select v-model="batchSex">
            <option value="">全部</option>
            <option>女</option>
            <option>男</option>
          </select>
        </label>
        <label class="field">
          年龄
          <select v-model="batchAge">
            <option value="">全部</option>
            <option v-for="(age, i) in ages" :key="age" :value="i">{{ age }}</option>
          </select>
        </label>
      </template>
      <span class="spacer"></span>
      <span class="count">{{ mode === "groups" ? enabledGroups.length : enabledBatches.length }}/5 组</span>
      <button class="btn" :disabled="busy" @click="loadVersions">刷新</button>
      <button class="btn" :disabled="busy" @click="reset">重置</button>
      <button class="btn primary" :disabled="busy || !canAnalyze" @click="analyze">
        {{ busy ? "统计中" : "开始对比" }}
      </button>
    </header>

    <section class="setup" v-show="mode === 'groups'">
      <article
        v-for="(g, i) in groups"
        :key="g.id"
        :class="['gcard', { off: !g.enabled }]"
      >
        <div class="ghead">
          <button class="toggle" :aria-pressed="g.enabled" @click="g.enabled = !g.enabled"><i></i></button>
          <span class="badge" :style="{ background: colorOf(i) }">{{ letter(i) }}</span>
          <span class="gname">{{ groupName(g) }}</span>
          <span class="gstat" v-if="statOf(g.id)">{{ statOf(g.id).total.toLocaleString() }} 条</span>
          <button v-if="groups.length > 2" class="x" @click="removeGroup(g.id)">×</button>
        </div>
        <Filters v-model="g.filters" :version="versionId" class="gfilters" />
      </article>
      <button v-if="groups.length < 5" class="gcard add" @click="addGroup">＋ 对比组</button>
    </section>

    <section class="setup" v-show="mode === 'batches'">
      <article
        v-for="(b, i) in batches"
        :key="b.id"
        :class="['gcard', { off: !b.enabled }]"
      >
        <div class="ghead">
          <button class="toggle" :aria-pressed="b.enabled" @click="b.enabled = !b.enabled"><i></i></button>
          <span class="badge" :style="{ background: colorOf(i) }">{{ letter(i) }}</span>
          <select v-model="b.versionId" class="bselect" aria-label="选择批次">
            <option v-for="v in versions" :key="v.versionId" :value="v.versionId">
              批次 {{ v.versionId }} · 新增 {{ v.inserted }}
            </option>
          </select>
          <span class="gstat" v-if="statOf(b.id)">{{ statOf(b.id).total.toLocaleString() }} 条</span>
          <button v-if="batches.length > 2" class="x" @click="removeBatch(b.id)">×</button>
        </div>
      </article>
      <button v-if="batches.length < 5" class="gcard add" @click="addBatch">＋ 批次</button>
    </section>

    <section class="main" v-if="result">
      <article class="panel c-main">
        <div class="phead">
          <h2>{{ labels[applied.dimension] }}构成</h2>
          <div class="pactions">
            <div class="seg" role="group" aria-label="图表类型">
              <button
                v-for="t in chartTypes"
                :key="t.key"
                :disabled="t.key === 'radar' && appliedUnits.length > 4"
                :aria-pressed="chartType === t.key"
                @click="setChartType(t.key)"
              >
                {{ t.label }}
              </button>
            </div>
            <div class="seg" role="group" aria-label="排序方式">
              <button
                v-for="s in sorts"
                :key="s.key"
                :aria-pressed="sortKey === s.key"
                @click="setSort(s.key)"
              >
                {{ s.label }}
              </button>
            </div>
          </div>
        </div>
        <div class="c-main-body">
          <div ref="main" class="chart"></div>
          <ul v-if="chartType === 'radar'" class="radar-list">
            <li class="rh"><span>条目</span><span>极差</span></li>
            <li v-for="r in bars.slice(0, 6)" :key="r.value">
              <span class="rn">{{ r.name }}</span>
              <span class="rv">{{ r.range.toFixed(2) }}</span>
            </li>
          </ul>
        </div>
      </article>

      <article class="panel c-age">
        <div class="phead"><h2>{{ secondaryTitle }}</h2></div>
        <div ref="secondary" class="chart"></div>
      </article>

      <article class="panel c-table">
        <div class="phead"><h2>对比明细</h2></div>
        <div class="table-wrap">
          <table class="gc-table">
            <thead>
              <tr>
                <th class="name-col">{{ labels[applied.dimension] }}</th>
                <th v-for="(u, i) in appliedUnits" :key="u.key">
                  <span class="th-dot" :style="{ background: u.color }"></span>{{ u.label }}
                  <small>{{ result.groups[i].total.toLocaleString() }}</small>
                </th>
                <th>极差</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.value">
                <td class="name-cell">{{ r.name }}</td>
                <td v-for="(u, i) in appliedUnits" :key="u.key">
                  <button class="link" :style="{ color: u.color }" @click="drill(i, r)">
                    {{ r.counts[i].toLocaleString() }}
                  </button>
                  <span class="share">{{ pct(r.counts[i], result.groups[i].total) }}</span>
                </td>
                <td><span class="range">{{ r.range.toFixed(2) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <article class="panel c-cov">
        <div class="phead"><h2>字段覆盖</h2></div>
        <div ref="coverage" class="chart"></div>
      </article>
    </section>

    <section class="main empty-main" v-else>
      <div class="empty-box">
        <p>选择至少 2 组后开始对比</p>
        <button class="btn primary" :disabled="busy || !canAnalyze" @click="analyze">
          {{ busy ? "统计中" : "开始对比" }}
        </button>
      </div>
    </section>

    <el-dialog
      :title="dialog.title"
      :visible.sync="dialog.open"
      custom-class="course-dialog"
      append-to-body
    >
      <CaseList v-if="dialog.open" :scope="dialog.selection" />
    </el-dialog>
  </main>
</template>

<script>
import * as echarts from "echarts";
import Filters from "../components/Filters.vue";
import CaseList from "../components/CaseList.vue";
import { get, post, pct, scopeName, labels, ages, errorText } from "../api/tcm";

const COLORS = ["#22d3ee", "#a78bfa", "#fbbf24", "#f472b6", "#34d399"];
const LETTERS = ["A", "B", "C", "D", "E"];
const INK = "#c9def5";
const GRID = "#244468";

const COVERAGE_FIELDS = [
  ["syndrome", "证型"],
  ["formula", "方剂"],
  ["western", "西医诊断"],
  ["age", "年龄"],
  ["height", "身高"],
  ["weight", "体重"],
  ["symptom", "主诉关键词"],
];

export default {
  components: { Filters, CaseList },
  data() {
    return {
      labels,
      ages,
      mode: "groups",
      versions: [],
      versionId: null,
      dimension: "syndrome",
      groups: [],
      batches: [],
      batchSex: "",
      batchAge: "",
      nextId: 3,
      panelOpen: true,
      busy: false,
      error: "",
      result: null,
      ageResult: null,
      applied: null,
      appliedUnits: [],
      appliedTitle: "",
      sortKey: "range",
      sorts: [
        { key: "range", label: "按极差" },
        { key: "total", label: "按合计" },
      ],
      chartType: "bars",
      chartTypes: [
        { key: "bars", label: "条形图" },
        { key: "radar", label: "雷达图" },
      ],
      dialog: { open: false, title: "", selection: null },
      charts: { main: null, secondary: null, coverage: null },
      resizeHandler: null,
    };
  },
  computed: {
    coverageKey() {
      return this.applied && this.applied.dimension === "ageBand"
        ? "age"
        : this.applied
        ? this.applied.dimension
        : "syndrome";
    },
    enabledGroups() {
      return this.groups
        .map((g, i) => ({ ...g, index: i }))
        .filter((g) => g.enabled);
    },
    enabledBatches() {
      return this.batches
        .map((b, i) => ({ ...b, index: i }))
        .filter((b) => b.enabled);
    },
    canAnalyze() {
      if (this.mode === "groups") return this.enabledGroups.length >= 2;
      return this.enabledBatches.length >= 2 && !!this.versions.length;
    },
    bars() {
      return this.rows.slice(0, 8);
    },
    rows() {
      if (!this.result) return [];
      const totals = this.result.groups.map((g) => g.total);
      const list = (this.result.items || []).map((it) => {
        const counts = it.counts || [];
        const shares = counts.map((c, i) => (totals[i] ? (c / totals[i]) * 100 : 0));
        const range = shares.length ? Math.max(...shares) - Math.min(...shares) : 0;
        return {
          ...it,
          counts,
          shares,
          range,
          total: counts.reduce((s, c) => s + c, 0),
        };
      });
      const key = this.sortKey;
      list.sort((x, y) => (key === "total" ? y.total - x.total : y.range - x.range));
      return list;
    },
    topRange() {
      if (!this.rows.length) return null;
      return this.rows.reduce((best, r) => (r.range > best.range ? r : best));
    },
    tableWidth() {
      return 220 + this.appliedUnits.length * 170 + 90 + "px";
    },
    secondaryTitle() {
      if (this.mode === "batches") return "批次规模与累计";
      if (this.applied && this.applied.dimension === "ageBand") return "Top5 集中度";
      return "年龄分布";
    },
    secondaryHint() {
      if (this.mode === "batches") return "各批次新增条数与累计规模，标出当前参与对比的批次。";
      if (this.applied && this.applied.dimension === "ageBand") {
        return "主维度已是年龄段，这里改为各组 Top5 占比，避免重复展示同一组条目。";
      }
      return "各组年龄构成曲线（面积按组上色）；年龄缺失记录不进入分母。";
    },
    chartHint() {
      if (this.chartType === "radar") return "取前 6 项，各组多边形叠看形状差异";
      return "各组同向并排，长度可直接比较";
    },
  },
  watch: {
    enabledGroups() {
      this.ensureChartType();
    },
    enabledBatches() {
      this.ensureChartType();
    },
  },
  created() {
    this.resetGroups();
    this.resetBatches();
    this.loadVersions();
  },
  mounted() {
    this.resizeHandler = () => {
      Object.values(this.charts).forEach((c) => c && c.resize());
    };
    window.addEventListener("resize", this.resizeHandler);
  },
  beforeDestroy() {
    window.removeEventListener("resize", this.resizeHandler);
    Object.keys(this.charts).forEach((k) => {
      if (this.charts[k]) {
        this.charts[k].dispose();
        this.charts[k] = null;
      }
    });
  },
  methods: {
    pct,
    shareWidth(count, total) {
      if (!total) return "0%";
      return Math.min(100, (count / total) * 100) + "%";
    },
    letter(i) {
      return LETTERS[i] || String(i + 1);
    },
    colorOf(i) {
      return COLORS[i % COLORS.length];
    },
    groupName(g) {
      const f = g.filters || {};
      if (f.sex === "女") return "女性";
      if (f.sex === "男") return "男性";
      if (f.ageBand !== undefined && f.ageBand !== null && f.ageBand !== "") {
        return this.ages[f.ageBand];
      }
      return "全部医案";
    },
    statOf(id) {
      if (!this.result) return null;
      const key = (this.mode === "groups" ? "g" : "b") + id;
      const i = this.appliedUnits.findIndex((u) => u.key === key);
      return i >= 0 ? this.result.groups[i] : null;
    },
    shortTime(v) {
      return v.completedAt.replace("T", " ").slice(5, 16);
    },
    caption(v) {
      return v ? v.versionId + " · " + v.completedAt.replace("T", " ").slice(5, 16) : "未选择";
    },
    batchMeta(versionId) {
      const v = this.versions.find((x) => x.versionId === versionId);
      return v ? "新增 " + v.inserted + " · 累计 " + v.total.toLocaleString() : "";
    },
    resetGroups() {
      this.groups = [
        { id: 1, enabled: true, filters: { sex: "女" } },
        { id: 2, enabled: true, filters: { sex: "男" } },
      ];
      this.nextId = 3;
    },
    resetBatches() {
      const list = this.versions.slice(0, 2);
      this.batches = list.map((v, i) => ({
        id: i + 1,
        enabled: true,
        versionId: v.versionId,
      }));
      this.nextId = list.length + 1;
    },
    addGroup() {
      if (this.groups.length >= 5) return;
      this.groups.push({ id: this.nextId++, enabled: true, filters: {} });
    },
    removeGroup(id) {
      if (this.groups.length <= 2) return;
      this.groups = this.groups.filter((g) => g.id !== id);
    },
    addBatch() {
      if (this.batches.length >= 5) return;
      const used = new Set(this.batches.map((b) => b.versionId));
      const candidate = this.versions.find((v) => !used.has(v.versionId));
      if (!candidate) return;
      this.batches.push({ id: this.nextId++, enabled: true, versionId: candidate.versionId });
    },
    removeBatch(id) {
      if (this.batches.length <= 2) return;
      this.batches = this.batches.filter((b) => b.id !== id);
    },
    prevOf(versionId) {
      const i = this.versions.findIndex((v) => v.versionId === versionId);
      return i >= 0 && this.versions[i + 1] ? this.versions[i + 1].versionId : null;
    },
    batchFilters() {
      const filters = {};
      if (this.batchSex) filters.sex = this.batchSex;
      if (this.batchAge !== "" && this.batchAge != null) filters.ageBand = Number(this.batchAge);
      return filters;
    },
    units() {
      if (this.mode === "groups") {
        return this.enabledGroups.map((g) => ({
          key: "g" + g.id,
          label: this.letter(g.index),
          short: this.letter(g.index),
          color: this.colorOf(g.index),
          filters: g.filters || {},
          scope: scopeName(g.filters || {}),
        }));
      }
      return this.enabledBatches.map((b) => ({
        key: "b" + b.id,
        label: "批次 " + b.versionId,
        short: this.letter(b.index),
        color: this.colorOf(b.index),
        filters: this.batchFilters(),
        versionId: b.versionId,
        afterVersionId: this.prevOf(b.versionId),
        scope: this.batchMeta(b.versionId),
      }));
    },
    spec() {
      const units = this.units();
      return {
        versionId: this.mode === "groups" ? this.versionId : this.versions[0].versionId,
        dimension: this.dimension,
        groups: units.map((u) => ({
          filters: u.filters,
          ...(this.mode === "batches"
            ? {
                versionId: u.versionId,
                ...(u.afterVersionId ? { afterVersionId: u.afterVersionId } : {}),
              }
            : {}),
        })),
      };
    },
    ensureChartType() {
      const count = this.mode === "groups" ? this.enabledGroups.length : this.enabledBatches.length;
      if (count > 4 && this.chartType === "radar") this.chartType = "bars";
    },
    switchMode(mode) {
      if (this.mode === mode) return;
      this.mode = mode;
      this.result = null;
      this.applied = null;
      this.appliedUnits = [];
      this.ageResult = null;
      this.error = "";
      this.clearCharts();
      this.ensureChartType();
      if (this.canAnalyze) this.analyze();
    },
    reset() {
      this.dimension = "syndrome";
      this.batchSex = "";
      this.batchAge = "";
      if (this.mode === "groups") this.resetGroups();
      else this.resetBatches();
      this.result = null;
      this.applied = null;
      this.appliedUnits = [];
      this.error = "";
    },
    setSort(key) {
      this.sortKey = key;
      if (this.result) this.$nextTick(this.renderCharts);
    },
    setChartType(key) {
      if (key === "radar" && this.appliedUnits.length > 4) return;
      this.chartType = key;
      if (this.result) this.$nextTick(this.renderMain);
    },
    async loadVersions() {
      try {
        this.versions = await get("/tcm/versions");
        if (!this.versions.length) return;
        this.versionId = this.versions[0].versionId;
        if (!this.batches.length) this.resetBatches();
        else {
          this.batches = this.batches.map((b) => ({
            ...b,
            versionId: this.versions.some((v) => v.versionId === b.versionId)
              ? b.versionId
              : this.versions[0].versionId,
          }));
        }
        await this.analyze();
      } catch (e) {
        this.error = errorText(e);
      }
    },
    async analyze() {
      if (!this.canAnalyze) {
        this.error = "请至少勾选 2 组";
        return;
      }
      this.busy = true;
      this.error = "";
      const spec = this.spec();
      try {
        this.result = await post("/tcm/compare", spec);
        this.applied = spec;
        this.appliedUnits = this.units();
        this.ageResult = null;
        if (this.mode === "groups" && spec.dimension !== "ageBand") {
          try {
            this.ageResult = await post("/tcm/compare", { ...spec, dimension: "ageBand" });
          } catch (e) {
            this.ageResult = null;
          }
        }
        this.appliedTitle =
          this.mode === "groups"
            ? "版本 " + this.versionId
            : this.appliedUnits.map((u) => u.label).join(" / ");
        await this.$nextTick();
        this.renderCharts();
      } catch (e) {
        this.error = errorText(e);
        this.result = null;
      } finally {
        this.busy = false;
      }
    },
    clearCharts() {
      Object.keys(this.charts).forEach((k) => {
        if (this.charts[k]) {
          this.charts[k].dispose();
          this.charts[k] = null;
        }
      });
    },
    initChart(ref) {
      const el = this.$refs[ref];
      if (!el) return null;
      if (this.charts[ref]) this.charts[ref].dispose();
      const chart = echarts.init(el);
      this.charts[ref] = chart;
      return chart;
    },
    renderCharts() {
      this.renderMain();
      this.renderSecondary();
      this.renderCoverage();
    },
    renderMain() {
      if (this.chartType === "radar") return this.renderRadar();
      return this.renderBars();
    },
    baseTooltip() {
      return {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "#0b2441",
        borderColor: "#2e5a86",
        textStyle: { color: "#eaf6ff", fontSize: 12 },
      };
    },
    tipLines(row) {
      return this.appliedUnits
        .map((u, i) => {
          const total = this.result.groups[i].total;
          return (
            u.label +
            "：" +
            row.counts[i].toLocaleString() +
            " 条 · " +
            (total ? ((row.counts[i] / total) * 100).toFixed(2) : "0.00") +
            "%"
          );
        })
        .join("<br/>");
    },
    renderBars() {
      const chart = this.initChart("main");
      const rows = this.bars;
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const top = Math.max(
        1,
        Math.ceil(
          Math.max(
            ...rows.map((r) =>
              Math.max(...r.shares)
            ),
            0.1
          ) * 1.2 * 10
        ) / 10
      );
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip(),
            formatter: (p) => {
              const r = rows[p[0].dataIndex];
              return "<b>" + r.name + "</b><br/>" + this.tipLines(r);
            },
          },
          legend: {
            data: units.map((u) => u.label),
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          grid: { left: 170, right: 44, top: 16, bottom: 42, containLabel: false },
          xAxis: {
            type: "value",
            min: 0,
            max: top,
            axisLabel: { color: INK, fontSize: 10, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID, opacity: 0.65 } },
            axisLine: { lineStyle: { color: GRID } },
          },
          yAxis: {
            type: "category",
            data: rows.map((r) => (r.name.length > 16 ? r.name.slice(0, 16) + "…" : r.name)),
            inverse: true,
            axisTick: { show: false },
            axisLine: { show: false },
            axisLabel: { color: INK, fontSize: 11, width: 155, overflow: "truncate" },
          },
          series: units.map((u, i) => ({
            name: u.label,
            type: "bar",
            barWidth: units.length > 3 ? 5 : 8,
            barGap: "12%",
            data: rows.map((r) => Number(r.shares[i].toFixed(2))),
            itemStyle: { color: u.color, borderRadius: [0, 3, 3, 0] },
            label: {
              show: units.length <= 2,
              position: "right",
              color: u.color,
              fontSize: 9,
              formatter: (p) => p.value.toFixed(1) + "%",
            },
          })),
        },
        true
      );
    },
    renderRadar() {
      const chart = this.initChart("main");
      const rows = this.bars.slice(0, 6);
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const peak = Math.max(...rows.map((r) => Math.max(...r.shares)), 0.1);
      const top = Math.ceil(peak * 1.15 * 10) / 10;
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            trigger: "item",
            backgroundColor: "#0b2441",
            borderColor: "#2e5a86",
            textStyle: { color: "#eaf6ff", fontSize: 12 },
            formatter: (p) => {
              const idx = units.findIndex((u) => u.label === p.name);
              if (idx < 0) return "";
              return (
                "<b>" + p.name + "</b><br/>" +
                rows
                  .map((r) => r.name + "：" + r.shares[idx].toFixed(2) + "%")
                  .join("<br/>")
              );
            },
          },
          legend: {
            data: units.map((u) => u.label),
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          radar: {
            center: ["50%", "48%"],
            radius: "82%",
            splitNumber: 4,
            indicator: rows.map((r) => ({ name: r.name, max: top })),
            axisName: { color: INK, fontSize: 10 },
            splitLine: { lineStyle: { color: GRID } },
            splitArea: { areaStyle: { color: ["#102945", "#0c2038"] } },
            axisLine: { lineStyle: { color: GRID } },
          },
          series: [
            {
              type: "radar",
              symbolSize: 4,
              data: units.map((u, i) => ({
                name: u.label,
                value: rows.map((r) => Number(r.shares[i].toFixed(2))),
                itemStyle: { color: u.color },
                lineStyle: { color: u.color, width: 2 },
                areaStyle: { color: u.color, opacity: 0.12 },
              })),
            },
          ],
        },
        true
      );
    },
    renderSecondary() {
      if (this.mode === "batches") return this.renderBatchScale();
      if (this.ageResult) return this.renderAge();
      return this.renderConcentration();
    },
    renderAge() {
      const chart = this.initChart("secondary");
      if (!chart || !this.ageResult) return;
      const items = (this.ageResult.items || []).slice().sort((x, y) => x.value - y.value);
      const totals = this.ageResult.groups.map((g) => g.total);
      const units = this.appliedUnits;
      const rows = items.map((it) => ({
        name: it.name,
        counts: it.counts || [],
        shares: (it.counts || []).map((c, i) => (totals[i] ? (c / totals[i]) * 100 : 0)),
      }));
      const top = Math.max(
        5,
        Math.ceil(Math.max(...rows.map((r) => Math.max(...r.shares)), 1) / 5) * 5
      );
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip(),
            formatter: (p) => {
              const r = rows[p[0].dataIndex];
              return (
                "<b>" + r.name + "</b><br/>" +
                units
                  .map((u, i) => u.label + "：" + r.shares[i].toFixed(1) + "%（" + r.counts[i] + " 条）")
                  .join("<br/>")
              );
            },
          },
          legend: {
            data: units.map((u) => u.label),
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          grid: { left: 42, right: 20, top: 16, bottom: 42, containLabel: true },
          xAxis: {
            type: "category",
            data: rows.map((r) => r.name),
            boundaryGap: false,
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 10 },
          },
          yAxis: {
            type: "value",
            min: 0,
            max: top,
            axisLabel: { color: INK, fontSize: 10, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID, opacity: 0.6 } },
          },
          series: units.map((u, i) => ({
            name: u.label,
            type: "line",
            smooth: true,
            symbol: "circle",
            symbolSize: 4,
            data: rows.map((r) => Number(r.shares[i].toFixed(1))),
            lineStyle: { color: u.color, width: 2 },
            itemStyle: { color: u.color },
            areaStyle: { color: u.color, opacity: units.length <= 2 ? 0.16 : 0.05 },
          })),
        },
        true
      );
    },
    renderConcentration() {
      const chart = this.initChart("secondary");
      if (!chart || !this.result) return;
      const units = this.appliedUnits;
      const items = this.result.items || [];
      const top5 = items.slice(0, 5);
      const values = this.result.groups.map((g, i) => {
        const sum = top5.reduce((s, it) => s + (it.counts[i] || 0), 0);
        return g.total ? Number(((sum / g.total) * 100).toFixed(1)) : 0;
      });
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip(),
            formatter: (p) => units[p[0].dataIndex].label + "：Top5 占 " + p[0].value + "%",
          },
          grid: { left: 54, right: 30, top: 26, bottom: 30, containLabel: true },
          xAxis: {
            type: "category",
            data: units.map((u) => u.label),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 10 },
          },
          yAxis: {
            type: "value",
            min: 0,
            max: 100,
            axisLabel: { color: INK, fontSize: 10, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID, opacity: 0.6 } },
          },
          series: [
            {
              type: "bar",
              barWidth: 30,
              data: values.map((v, i) => ({ value: v, itemStyle: { color: units[i].color } })),
              label: {
                show: true,
                position: "top",
                color: INK,
                fontSize: 10,
                formatter: (p) => p.value + "%",
              },
            },
          ],
        },
        true
      );
    },
    renderBatchScale() {
      const chart = this.initChart("secondary");
      if (!chart) return;
      const list = this.versions.slice().reverse();
      if (!list.length) return;
      const selected = {};
      this.appliedUnits.forEach((u) => {
        selected[u.versionId] = u.color;
      });
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            trigger: "axis",
            axisPointer: { type: "shadow" },
            backgroundColor: "#0b2441",
            borderColor: "#2e5a86",
            textStyle: { color: "#eaf6ff", fontSize: 12 },
            formatter: (p) => {
              const v = list[p[0].dataIndex];
              return (
                "<b>批次 " + v.versionId + "</b><br/>" +
                "完成时间：" + v.completedAt.replace("T", " ").slice(0, 16) + "<br/>" +
                "本批新增：" + v.inserted.toLocaleString() + " 条<br/>" +
                "累计：" + v.total.toLocaleString() + " 条"
              );
            },
          },
          legend: {
            data: ["本批新增", "累计"],
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          grid: { left: 48, right: 52, top: 18, bottom: 40, containLabel: true },
          xAxis: {
            type: "category",
            data: list.map((v) => "批次 " + v.versionId),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 10 },
          },
          yAxis: [
            {
              type: "value",
              name: "本批新增",
              nameTextStyle: { color: INK, fontSize: 10 },
              axisLabel: { color: INK, fontSize: 9 },
              splitLine: { lineStyle: { color: GRID, opacity: 0.6 } },
            },
            {
              type: "value",
              name: "累计",
              nameTextStyle: { color: INK, fontSize: 10 },
              axisLabel: { color: INK, fontSize: 9 },
              splitLine: { show: false },
            },
          ],
          series: [
            {
              name: "本批新增",
              type: "bar",
              barWidth: 18,
              data: list.map((v) => ({
                value: v.inserted,
                itemStyle: { color: selected[v.versionId] || "#35597d" },
              })),
              label: {
                show: true,
                position: "top",
                color: INK,
                fontSize: 9,
                formatter: (p) => p.value,
              },
            },
            {
              name: "累计",
              type: "line",
              yAxisIndex: 1,
              data: list.map((v) => v.total),
              symbolSize: 5,
              lineStyle: { color: "#fbbf24", width: 2 },
              itemStyle: { color: "#fbbf24" },
            },
          ],
        },
        true
      );
    },
    renderCoverage() {
      const chart = this.initChart("coverage");
      if (!chart) return;
      const rows = this.result.groups.map((g, i) => ({
        label: this.appliedUnits[i].label,
        color: this.appliedUnits[i].color,
        total: g.total,
        items: COVERAGE_FIELDS.map(([key, label]) => ({
          key,
          label,
          count: g.coverage[key] || 0,
          pct: g.total ? ((g.coverage[key] || 0) / g.total) * 100 : 0,
        })),
      }));
      if (rows.length <= 3) return this.renderCoverageRadar(rows);
      return this.renderCoverageBars(rows);
    },
    renderCoverageRadar(rows) {
      const chart = this.charts.coverage;
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            trigger: "item",
            backgroundColor: "#0b2441",
            borderColor: "#2e5a86",
            textStyle: { color: "#eaf6ff", fontSize: 12 },
            formatter: (p) => {
              const row = rows.find((r) => r.label === p.name);
              if (!row) return "";
              return (
                "<b>" + p.name + "</b><br/>" +
                row.items.map((it) => it.label + "：" + it.pct.toFixed(1) + "%").join("<br/>")
              );
            },
          },
          legend: {
            data: rows.map((r) => r.label),
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          radar: {
            center: ["50%", "45%"],
            radius: "62%",
            splitNumber: 4,
            indicator: COVERAGE_FIELDS.map(([, label]) => ({ name: label, max: 100 })),
            axisName: { color: INK, fontSize: 10 },
            splitLine: { lineStyle: { color: GRID } },
            splitArea: { areaStyle: { color: ["#102945", "#0c2038"] } },
            axisLine: { lineStyle: { color: GRID } },
          },
          series: [
            {
              type: "radar",
              symbolSize: 4,
              data: rows.map((r) => ({
                name: r.label,
                value: r.items.map((it) => Number(it.pct.toFixed(1))),
                itemStyle: { color: r.color },
                lineStyle: { color: r.color, width: 2 },
                areaStyle: { color: r.color, opacity: 0.1 },
              })),
            },
          ],
        },
        true
      );
    },
    renderCoverageBars(rows) {
      const chart = this.charts.coverage;
      const fields = COVERAGE_FIELDS.map(([, label]) => label);
      chart.setOption(
        {
          animationDuration: 500,
          textStyle: { color: INK },
          tooltip: {
            trigger: "axis",
            axisPointer: { type: "shadow" },
            backgroundColor: "#0b2441",
            borderColor: "#2e5a86",
            textStyle: { color: "#eaf6ff", fontSize: 12 },
            formatter: (p) => {
              const idx = p[0].dataIndex;
              return (
                "<b>" + fields[idx] + "</b><br/>" +
                rows.map((r) => r.label + "：" + r.items[idx].pct.toFixed(1) + "%").join("<br/>")
              );
            },
          },
          legend: {
            data: rows.map((r) => r.label),
            bottom: 0,
            left: 4,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11 },
          },
          grid: { left: 92, right: 30, top: 14, bottom: 40, containLabel: false },
          xAxis: {
            type: "value",
            min: 0,
            max: 100,
            axisLabel: { color: INK, fontSize: 10, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID, opacity: 0.6 } },
          },
          yAxis: {
            type: "category",
            data: fields,
            inverse: true,
            axisTick: { show: false },
            axisLine: { show: false },
            axisLabel: { color: INK, fontSize: 10 },
          },
          series: rows.map((r) => ({
            name: r.label,
            type: "bar",
            barWidth: 5,
            data: r.items.map((it) => Number(it.pct.toFixed(1))),
            itemStyle: { color: r.color },
          })),
        },
        true
      );
    },
    drill(unitIndex, row) {
      const u = this.appliedUnits[unitIndex];
      const filters = u.filters;
      const selection = {
        filters,
        item: { dimension: this.applied.dimension, value: row.value },
        ...(this.mode === "groups"
          ? { versionId: this.applied.versionId }
          : {
              versionId: u.versionId,
              ...(u.afterVersionId ? { afterVersionId: u.afterVersionId } : {}),
            }),
      };
      this.dialog.selection = selection;
      this.dialog.title = u.label + " · " + row.name;
      this.dialog.open = true;
    },
  },
};
</script>

<style scoped>
.gc {
  --ink: #dbeafe;
  --muted: #8fa9c6;
  --line: rgba(96, 165, 250, 0.18);
  --panel: linear-gradient(165deg, rgba(11, 30, 54, 0.9), rgba(7, 18, 34, 0.94));
  height: calc(100vh - 92px);
  min-height: 540px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: hidden;
  color: var(--ink);
  font: 13px/1.45 system-ui, "Microsoft YaHei", sans-serif;
}
.gc *,
.gc *::before,
.gc *::after {
  box-sizing: border-box;
}

/* ---------- topbar ---------- */
.topbar {
  flex: none;
  height: 42px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.topbar h1 {
  font-size: 20px;
  font-weight: 750;
  letter-spacing: 0.08em;
  color: #f0f9ff;
  text-shadow: 0 0 20px rgba(34, 211, 238, 0.55);
  white-space: nowrap;
}
.modes {
  display: inline-flex;
  padding: 3px;
  gap: 2px;
  border-radius: 10px;
  background: rgba(13, 35, 62, 0.8);
  border: 1px solid var(--line);
}
.modes button {
  border: 0;
  background: transparent;
  color: #9db8d6;
  padding: 6px 13px;
  border-radius: 8px;
  font: inherit;
  font-size: 12px;
  font-weight: 650;
  cursor: pointer;
  transition: 0.18s;
}
.modes button[aria-pressed="true"] {
  background: linear-gradient(135deg, #0891b2, #7c3aed);
  color: #fff;
  box-shadow: 0 4px 14px rgba(8, 145, 178, 0.35);
}
.field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--muted);
  font-weight: 600;
  white-space: nowrap;
}
.field select {
  border: 1px solid #21456b;
  background: #0b2340;
  color: #dbeafe;
  border-radius: 8px;
  padding: 5px 8px;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.spacer {
  flex: 1;
}
.count {
  font-size: 12px;
  color: #7dd3fc;
  font-weight: 650;
  white-space: nowrap;
}
.btn {
  border: 1px solid #21456b;
  background: rgba(13, 35, 62, 0.8);
  color: #cfe6ff;
  border-radius: 9px;
  padding: 6px 14px;
  font: inherit;
  font-size: 12px;
  font-weight: 650;
  cursor: pointer;
  white-space: nowrap;
  transition: 0.18s;
}
.btn:hover:not(:disabled) {
  border-color: #38bdf8;
  color: #fff;
}
.btn:disabled {
  opacity: 0.45;
  cursor: default;
}
.btn.primary {
  border: 0;
  color: #fff;
  background: linear-gradient(135deg, #06b6d4, #7c3aed 60%, #ec4899);
  box-shadow: 0 6px 18px rgba(124, 58, 237, 0.35);
}
.btn.primary:hover:not(:disabled) {
  filter: brightness(1.08);
}

/* ---------- group cards ---------- */
.setup {
  flex: none;
  display: flex;
  gap: 8px;
  align-items: stretch;
}
.gcard {
  flex: 1 1 240px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 7px 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
  transition: 0.18s;
}
.gcard:hover {
  border-color: rgba(56, 189, 248, 0.45);
}
.gcard.off {
  opacity: 0.45;
}
.ghead {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}
.toggle {
  flex: none;
  width: 34px;
  height: 18px;
  border: 0;
  border-radius: 999px;
  background: #28527a;
  position: relative;
  cursor: pointer;
  transition: 0.2s;
}
.toggle i {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #cfe6ff;
  transition: 0.2s;
}
.toggle[aria-pressed="true"] {
  background: linear-gradient(90deg, #06b6d4, #7c3aed);
}
.toggle[aria-pressed="true"] i {
  left: 18px;
  background: #fff;
}
.badge {
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  color: #fff;
  font-size: 11px;
  font-weight: 800;
}
.gname {
  font-size: 12px;
  font-weight: 650;
  color: #d6eaff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.gstat {
  margin-left: auto;
  font-size: 11px;
  font-weight: 650;
  color: #7dd3fc;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.x {
  flex: none;
  border: 0;
  background: transparent;
  color: #6f8fb0;
  font-size: 17px;
  line-height: 1;
  padding: 0 3px;
  cursor: pointer;
}
.x:hover {
  color: #f87171;
}
.bselect {
  flex: 1;
  min-width: 0;
  border: 1px solid #21456b;
  background: #0b2340;
  color: #dbeafe;
  border-radius: 8px;
  padding: 5px 8px;
  font: inherit;
  font-size: 11.5px;
}
.gfilters {
  min-width: 0;
}
.gfilters ::v-deep .row {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.gfilters ::v-deep select,
.gfilters ::v-deep input {
  border: 1px solid #21456b;
  background: #0b2340;
  color: #dbeafe;
  border-radius: 7px;
  padding: 5px 7px;
  font: inherit;
  font-size: 11.5px;
  min-width: 0;
}
.gfilters ::v-deep select {
  flex: 1 1 78px;
}
.gfilters ::v-deep input {
  flex: 1 1 110px;
}
.gcard.add {
  flex: 0 0 108px;
  align-items: center;
  justify-content: center;
  border-style: dashed;
  border-color: rgba(96, 165, 250, 0.4);
  background: rgba(13, 35, 62, 0.45);
  color: #7dd3fc;
  font: inherit;
  font-size: 12px;
  font-weight: 650;
  cursor: pointer;
  min-height: 62px;
}
.gcard.add:hover {
  border-color: #38bdf8;
  color: #fff;
  background: rgba(13, 35, 62, 0.8);
}

/* ---------- main grid ---------- */
.main {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 1.8fr 1fr;
  grid-template-rows: 1fr 1fr;
  gap: 10px;
}
.c-main {
  grid-column: 1;
  grid-row: 1;
}
.c-age {
  grid-column: 2;
  grid-row: 1;
}
.c-table {
  grid-column: 1;
  grid-row: 2;
}
.c-cov {
  grid-column: 2;
  grid-row: 2;
}
.panel {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 9px 12px 10px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--panel);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.04);
  position: relative;
}
.panel::after {
  content: "";
  position: absolute;
  top: 0;
  left: 14px;
  right: 14px;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(56, 189, 248, 0.55), transparent);
  pointer-events: none;
}
.phead {
  flex: none;
  height: 26px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.phead h2 {
  font-size: 13.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: #e0f2fe;
}
.pactions {
  display: flex;
  gap: 6px;
}
.seg {
  display: inline-flex;
  padding: 2px;
  gap: 1px;
  border-radius: 8px;
  background: rgba(9, 26, 47, 0.9);
  border: 1px solid rgba(96, 165, 250, 0.16);
}
.seg button {
  border: 0;
  background: transparent;
  color: #8fa9c6;
  padding: 3px 9px;
  border-radius: 6px;
  font: inherit;
  font-size: 11px;
  font-weight: 650;
  cursor: pointer;
  transition: 0.16s;
}
.seg button[aria-pressed="true"] {
  background: rgba(56, 189, 248, 0.18);
  color: #bae6fd;
}
.seg button:disabled {
  opacity: 0.3;
  cursor: default;
}
.chart {
  flex: 1;
  min-height: 0;
  width: 100%;
  margin-top: 2px;
}
.c-main-body {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 10px;
}
.c-main-body .chart {
  flex: 1;
  min-width: 0;
}
.radar-list {
  width: 208px;
  flex: none;
  display: flex;
  flex-direction: column;
  list-style: none;
  margin: 6px 0 0;
  padding: 0;
  overflow: auto;
  border-left: 1px solid rgba(96, 165, 250, 0.16);
}
.radar-list li {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px 6px 12px;
  border-bottom: 1px solid rgba(96, 165, 250, 0.08);
  font-size: 12px;
  color: #c7dcf2;
}
.radar-list .rn {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.radar-list .rv {
  color: #fbbf24;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.radar-list .rh {
  flex: 0 0 22px;
  color: #6f8fb0;
  font-size: 10.5px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

/* ---------- table ---------- */
.table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
  margin-top: 4px;
  border-top: 1px solid rgba(96, 165, 250, 0.12);
}
.gc-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.gc-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: #0d2542;
  color: #93b4d4;
  text-align: left;
  padding: 6px 9px;
  border-bottom: 1px solid rgba(96, 165, 250, 0.2);
  font-weight: 650;
  white-space: nowrap;
}
.gc-table th small {
  display: block;
  color: #5f83a6;
  font-size: 10px;
  font-weight: 500;
}
.th-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: 5px;
  vertical-align: middle;
}
.gc-table td {
  padding: 5px 9px;
  border-bottom: 1px solid rgba(96, 165, 250, 0.08);
  color: #c7dcf2;
  white-space: nowrap;
}
.gc-table tbody tr:hover td {
  background: rgba(56, 189, 248, 0.07);
}
.name-col {
  width: 24%;
}
.name-cell {
  font-weight: 600;
  color: #e2f1ff;
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.link {
  border: 0;
  background: none;
  padding: 0;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.link:hover {
  text-decoration: underline;
}
.share {
  margin-left: 4px;
  color: #6f8fb0;
  font-size: 10.5px;
}
.range {
  color: #fbbf24;
  font-weight: 700;
  font-size: 11px;
}

/* ---------- empty ---------- */
.empty-main {
  display: grid;
  grid-template-columns: 1fr;
  grid-template-rows: 1fr;
}
.empty-box {
  place-self: center;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: center;
  color: #8fa9c6;
}
.empty-box p {
  margin: 0;
  font-size: 13px;
}

/* ---------- narrow ---------- */
@media (max-width: 1100px) {
  .gc {
    height: auto;
    min-height: 0;
    overflow: visible;
  }
  .main {
    grid-template-columns: 1fr;
    grid-template-rows: 340px 300px 340px 300px;
  }
  .c-main,
  .c-age,
  .c-table,
  .c-cov {
    grid-column: 1;
    grid-row: auto;
  }
}
</style>
