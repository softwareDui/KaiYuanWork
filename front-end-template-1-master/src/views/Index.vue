<template>
  <main ref="board" :class="['tcm-home', { 'is-screen': fullscreen, 'screen-overlay': screenOverlay }]" aria-label="中医医案数据观测台">
    <header v-if="fullscreen" class="ui-card scr-head">
      <svg width="30" height="30" viewBox="0 0 34 34" aria-hidden="true">
        <defs><linearGradient id="screen-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color: var(--accent-hi)" /><stop offset="1" style="stop-color: var(--p1)" /></linearGradient></defs>
        <path d="M17 2.5l12.5 7.2v14.6L17 31.5 4.5 24.3V9.7z" fill="none" stroke="url(#screen-grad)" stroke-width="1.6" />
        <path d="M17 7.5l8.2 4.7v9.6L17 26.5l-8.2-4.7v-9.6z" style="fill: var(--accent-soft)" />
        <path d="M9 18h4l2-5 3.2 9 2.2-5H25" fill="none" style="stroke: var(--accent-hi)" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" />
      </svg>
      <b class="scr-title">中医医案数据观测台</b>
      <button v-if="active" type="button" class="ui-chip on" title="清除筛选" @click="choose(null)">{{ activeLabel }}<span class="x" aria-hidden="true">✕</span></button>
      <span v-if="progress" class="ui-sub total">累计收录 <b class="ui-mono">{{ format(progress.total) }}</b> 条医案</span>
      <span v-if="progress" class="ui-pill"><i :class="['ui-dot', { off: !collecting }]"></i>{{ collecting ? "自动采集中" : "采集已暂停" }} · <span class="ui-mono">V{{ progress.versionId }}</span></span>
      <span class="clock">{{ clock[0] }}<b>{{ clock[1] }}</b></span>
      <button ref="exitFullscreen" type="button" class="ui-btn" @click="toggleFullscreen">退出全屏 <span class="ui-kbd">Esc</span></button>
    </header>

    <div v-if="error" role="alert" class="ui-card notice">
      {{ error }}
      <button type="button" class="ui-btn sm" @click="refresh">重试</button>
      <button v-if="active && !fullscreen" type="button" class="ui-btn sm" @click="choose(null)">清除筛选</button>
    </div>
    <p v-if="loading && !data" class="ui-card notice" role="status">正在读取医案…</p>

    <div v-if="data" :class="['board', 'ui-eq', fullscreen ? 'cols-4' : 'cols-3']" :aria-busy="String(loading)">
      <div v-for="(col, c) in columns" :key="layoutKey + c" class="ui-col">
        <template v-for="key in col">
          <section v-if="key === 'symptoms'" :key="key" class="ui-card symptoms-panel">
            <header class="ui-ch"><h2>主诉热点</h2><span class="r ui-sub">医案数（条）</span></header>
            <BoardRanks type="symptom" :items="data.symptoms" :active="activeValue('symptom')" @choose="choose" />
          </section>

          <section v-else-if="key === 'radar'" :key="key" class="ui-card radar-panel">
            <header class="ui-ch"><h2>主诉对比雷达</h2><span class="r ui-sub">组内占比 %</span></header>
            <BoardChart class="radar-chart" :options="charts.radar" label="主诉关键词分性别命中率雷达图" />
            <div class="ui-legend radar-legend">
              <span><i class="ui-sw round" style="--c: var(--ga)"></i>女性 <span class="ui-mono ui-muted">n={{ format(data.radar.totals[0]) }}</span></span>
              <span><i class="ui-sw round" style="--c: var(--gb)"></i>男性 <span class="ui-mono ui-muted">n={{ format(data.radar.totals[1]) }}</span></span>
            </div>
          </section>

          <section v-else-if="key === 'syndromes'" :key="key" class="ui-card syndrome-panel">
            <header class="ui-ch"><h2>证型频次</h2><span class="r ui-sub">医案数（条）</span></header>
            <BoardRanks type="syndrome" :items="data.syndromes" :active="activeValue('syndrome')" :color-of="synVar" @choose="choose" />
          </section>

          <div v-else-if="key === 'kpis'" :key="key" class="kpis">
            <section v-if="ageKpi" class="ui-card kpi-card" style="--kc: var(--kpi-age)">
              <header class="ui-ch"><h3>年龄分布 · 高峰段</h3></header>
              <div class="ui-big">{{ ageKpi.rate }}<small>%</small></div>
              <div class="kpi-line">{{ ages[ageKpi.i] }} 岁</div>
              <footer class="ui-foot">已知年龄 {{ format(ageKpi.total) }} 条
                <button type="button" class="ui-link" @click="select('age', [ageKpi.i], ages[ageKpi.i] + ' 岁')">{{ isActive("age", [ageKpi.i]) ? "取消筛选" : format(ageKpi.peak) + " 条 →" }}</button>
              </footer>
            </section>

            <section v-if="gapKpi" class="ui-card kpi-card" style="--kc: var(--accent)">
              <header class="ui-ch"><h3>{{ gapKpi.title }}</h3></header>
              <template v-if="gapKpi.mode === 'gap'">
                <div class="ui-big accent-big">+{{ gapKpi.gap }}<small>个百分点</small></div>
                <div class="kpi-line">{{ ages[gapKpi.k] }} 岁 · {{ gapKpi.word }}</div>
                <footer class="ui-foot">
                  <button type="button" class="ui-link" @click="select('ageSymptom', [gapKpi.k, gapKpi.word], ages[gapKpi.k] + ' 岁 · ' + gapKpi.word)">{{ isActive("ageSymptom", [gapKpi.k, gapKpi.word]) ? "取消筛选" : format(gapKpi.h) + " 条 →" }}</button>
                </footer>
              </template>
              <template v-else>
                <div class="ui-big">{{ gapKpi.stat }}</div>
                <div class="kpi-line">{{ gapKpi.line }}</div>
                <footer class="ui-foot">{{ gapKpi.note }}
                  <button type="button" class="ui-link" @click="select(gapKpi.type, gapKpi.values, gapKpi.name)">{{ isActive(gapKpi.type, gapKpi.values) ? "取消筛选" : format(gapKpi.count) + " 条 →" }}</button>
                </footer>
              </template>
            </section>

            <section v-if="topPair" class="ui-card kpi-card" style="--kc: var(--kpi-herb)">
              <header class="ui-ch"><h3>药对共现 · 最高</h3></header>
              <div class="ui-big">{{ topPair.rate }}<small>%</small></div>
              <div class="kpi-line">{{ topPair.label }}</div>
              <footer class="ui-foot">
                <button type="button" class="ui-link" @click="select('herbs', topPair.values, topPair.label)">{{ isActive("herbs", topPair.values) ? "取消筛选" : format(topPair.count) + " 条 →" }}</button>
              </footer>
            </section>
          </div>

          <section v-else-if="key === 'flow'" :key="key" class="ui-card key flow-panel">
            <header class="ui-ch"><h2>证型 — 方剂 — 药味 <span class="ui-badge acc flow-badge">{{ format(data.flow.cases) }} 条医案</span></h2></header>
            <div class="flow-head" aria-hidden="true"><span>证型</span><span>方剂</span><span>药味</span></div>
            <BoardChart class="flow-chart" :options="charts.flow" label="证型方剂药味桑基图" @choose="choose" />
            <table v-if="flowRows.length" class="ui-tbl link-table" aria-label="主要证型—方剂关联，点击可筛选">
              <thead><tr><th scope="col">证型</th><th scope="col">方剂</th><th scope="col" class="r">图中医案</th><th scope="col" class="r">药味关联</th></tr></thead>
              <tbody>
                <tr v-for="row in flowRows" :key="row.link[1] + row.link[2]" tabindex="0"
                  :class="{ on: isActive('syndromeFormula', [row.link[1], row.link[2]]) }"
                  @click="choose(flowChoice(0, row.link[1], row.link[2]))" @keydown.enter="choose(flowChoice(0, row.link[1], row.link[2]))">
                  <td><i class="ui-sw" :style="{ '--c': synVar(row.link[1]) }"></i>{{ row.link[1] }}</td><td>{{ row.link[2] }}</td>
                  <td class="r ui-mono">{{ format(row.support) }} <span class="ui-muted">条</span></td>
                  <td class="r ui-mono">{{ format(row.link[3]) }} <span class="ui-muted">次</span></td>
                </tr>
              </tbody>
            </table>
          </section>

          <section v-else-if="key === 'herbs'" :key="key" class="ui-card herb-panel">
            <header class="ui-ch"><h2>中药共现 <span class="ui-sub">同案共现次数</span></h2></header>
            <BoardMatrix :herbs="data.herbs" :is-active="isActive" @select="select" />
          </section>

          <section v-else-if="key === 'details'" :key="key" class="ui-card details-panel">
            <header class="ui-ch">
              <h2>医案明细</h2>
              <button v-if="!fullscreen" type="button" class="r ui-link" :disabled="loading" @click="openList">查看明细</button>
            </header>
            <button v-if="active && !fullscreen" type="button" class="ui-chip on case-filter" :title="activeLabel + ' · 清除筛选'" @click="choose(null)">
              <span>{{ activeLabel }}</span><span class="x" aria-hidden="true">✕</span>
            </button>
            <p v-if="!data.details.length" class="ui-note">当前筛选没有匹配医案</p>
            <div v-else ref="records" class="record-scroll" tabindex="0" aria-label="当前筛选的医案明细" @scroll="onScroll">
              <div v-for="r in data.details" :key="r.id" class="record">
                <span class="r1"><b class="ui-mono" :title="r.id">#{{ shortId(r.id) }}</b><span v-if="r.formula" class="formula">{{ r.formula }}</span>
                  <span v-if="r.syndrome" class="ui-badge syn"><i class="ui-sw" :style="{ '--c': synVar(r.syndrome) }"></i>{{ r.syndrome }}</span></span>
                <span class="r2">{{ r.age === null ? "年龄未记录" : r.age + " 岁" }} · {{ r.sex || "性别未记录" }} · 主诉：{{ r.symptoms.join("、") || "—" }}</span>
              </div>
            </div>
            <button v-if="data.before && data.details.length < data.count" type="button" class="ui-btn sm blk more"
              :disabled="paging || loading" @click="moreRecords">{{ paging ? "正在加载…" : pageError ? "加载失败，点击重试" : "加载更多" }}
              <span class="ui-muted ui-mono">{{ format(data.details.length) }} / {{ format(data.count) }}</span></button>
          </section>

          <section v-else-if="key === 'formulas'" :key="key" class="ui-card formula-panel">
            <header class="ui-ch"><h2>方剂构成</h2><span class="r ui-sub">按医案数</span></header>
            <BoardTreemap :items="data.formulas" :syndromes="formulaSyn" :active="activeValue('formula')" @choose="choose" />
          </section>

          <section v-else-if="key === 'coverage'" :key="key" class="ui-card coverage-panel">
            <header class="ui-ch"><h2>数据覆盖</h2><span class="r ui-sub">字段完整率 %</span></header>
            <p v-if="!coverageItems.length" class="ui-note">当前数据未提供字段覆盖统计</p>
            <div v-else class="cov-grid">
              <button v-for="item in coverageItems" :key="item.key" type="button" class="cov" :disabled="!item.count"
                :title="item.name + ' · ' + format(item.count) + ' / ' + format(data.count) + ' 条'"
                :aria-pressed="String(isActive('coverage', [item.key]))" @click="select('coverage', [item.key], '有' + item.name)">
                <UiDonut :value="item.pct" :color="`var(--${item.status})`" :size="50" :width="5" :label="item.pct.toFixed(0)" />
                <span>{{ item.name }}</span>
              </button>
            </div>
            <div class="ui-push ui-legend status-legend">
              <span><i class="ui-sw round" style="--c: var(--ok)"></i>≥90 完整</span>
              <span><i class="ui-sw round" style="--c: var(--info)"></i>≥70 良好</span>
              <span><i class="ui-sw round" style="--c: var(--warn)"></i>≥40 偏低</span>
              <span><i class="ui-sw round" style="--c: var(--bad)"></i>&lt;40 缺失</span>
            </div>
          </section>
        </template>
      </div>
    </div>

    <ChartSelectionAssistant :loading="loading || !data" :get-targets="assistantTargets" @analyze="analyzeChart" />
    <el-dialog :visible.sync="showList" title="当前医案明细" custom-class="course-dialog" append-to-body>
      <CaseList v-if="showList" :scope="selection" />
    </el-dialog>
  </main>
</template>

<script>
import CaseList from "../components/CaseList.vue";
import ChartSelectionAssistant from "../components/assistant/ChartSelectionAssistant.vue";
import UiDonut from "@/components/UiDonut.vue";
import { startChartAnalysis } from "../api/assistant";
import { freezeDashboardScope, dashboardCharts } from "../utils/tcmAssistantScope.mjs";
import http from "@/api/axios";
import { observeCases } from "@/api/caseUpdates";
import BoardChart from "./tcm/BoardChart.vue";
import BoardMatrix from "./tcm/BoardMatrix.vue";
import BoardRanks from "./tcm/BoardRanks.vue";
import BoardTreemap from "./tcm/BoardTreemap.vue";
import { ages, chartOptions, flowChoice } from "./tcm/charts";
import { theme } from "@/theme";
import { readTokens } from "@/theme/chart";
import { formulaSyndromes, syndromeVar } from "@/theme/syndrome";

// 普通页面三列；全屏一屏四列。每列最后一张卡片撑满，保证各列底部齐平。
const LAYOUT = {
  page: [["symptoms", "radar", "syndromes"], ["kpis", "flow", "herbs"], ["details", "formulas", "coverage"]],
  screen: [["symptoms", "radar"], ["kpis", "flow"], ["syndromes", "formulas", "herbs"], ["coverage", "details"]],
};
// 后端 coverage 数组顺序为 chief, weight, height, syndrome, western；展示按重要性重排。
const COVERAGE = [["chief", "主诉", 0], ["syndrome", "中医证型", 3], ["western", "西医诊断", 4], ["weight", "体重", 1], ["height", "身高", 2]];
const KIND = {
  age: "年龄段", ageSymptom: "年龄段 · 主诉", symptom: "主诉", herbs: "药对", syndromeFormula: "证型 · 方剂",
  formulaHerb: "方剂 · 药味", syndrome: "证型", formula: "方剂", coverage: "字段", diagnosis: "诊断记录",
};
const sum = (a) => a.reduce((x, y) => x + y, 0);
const status = (v) => (v >= 90 ? "ok" : v >= 70 ? "info" : v >= 40 ? "warn" : "bad");
const pad = (n) => String(n).padStart(2, "0");

export default {
  components: { ChartSelectionAssistant, CaseList, UiDonut, BoardChart, BoardRanks, BoardMatrix, BoardTreemap },
  data() {
    return {
      showList: false, selection: null, paging: false, pageError: false, ages,
      active: null, data: null, progress: null, loading: true,
      fullscreen: false, screenOverlay: false, error: "", theme, tk: null, now: new Date(),
    };
  },
  computed: {
    layoutKey() { return this.fullscreen ? "screen" : "page"; },
    columns() { return LAYOUT[this.layoutKey]; },
    charts() { return this.data && this.tk ? chartOptions(this.data, this.tk) : {}; },
    clock() {
      const d = this.now;
      return [`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`, `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`];
    },
    collecting() { return !!(this.progress && this.progress.online && this.progress.enabled); },
    activeLabel() {
      if (!this.active) return "";
      const count = this.data && !this.loading ? " · " + this.format(this.data.count) + " 条" : "";
      return (KIND[this.active.type] || "筛选") + "：" + this.active.label + count;
    },
    topPair() {
      const { counts, words } = this.data.herbs;
      let best = null;
      counts.forEach((row, i) => row.slice(0, i).forEach((count, j) => {
        if (count <= (best?.count || 0)) return;
        const values = [words[i], words[j]];
        best = { values, count, label: values.join("·"), rate: (100 * count / this.data.count).toFixed(1) };
      }));
      return best;
    },
    formulaSyn() { return formulaSyndromes(this.data.flow.links); },
    flowRows() {
      const { links, support } = this.data.flow;
      return links.map((link, i) => ({ link, support: support ? support[i] : 0 })).filter((row) => row.link[0] === 0).slice(0, 4);
    },
    ageBands() { return this.data.ages.map(sum); },
    ageKpi() {
      const bands = this.ageBands, total = sum(bands), peak = Math.max(...bands);
      if (!peak) return null;
      return { total, peak, i: bands.indexOf(peak), rate: (100 * peak / total).toFixed(1) };
    },
    // 与原版 findings 相同的规则：找出某年龄段明显更常提到的主诉；找不到时退回“最常见主诉”。
    gapKpi() {
      const d = this.data, bands = this.ageBands, total = sum(bands);
      let best = null;
      d.heat.words.forEach((word, j) => {
        const hits = d.heat.counts.map((row) => row[j]), all = sum(hits);
        bands.forEach((n, k) => {
          const h = hits[k], rest = total - n;
          if (n < 30 || rest < 30 || h < 10) return;
          const gap = h / n - (all - h) / rest;
          if (gap > 0.01 && (!best || gap > best.gap)) best = { gap, k, word, h };
        });
      });
      if (best) {
        return { ...best, mode: "gap", title: "主诉差异 · 年龄段", gap: (100 * best.gap).toFixed(1) };
      }
      if (d.count && this.active && this.active.type === "ageSymptom") {
        return { mode: "other", title: "正在查看", stat: this.format(d.count) + " 条", line: this.active.label, note: "当前筛选",
          type: "ageSymptom", values: this.active.values, name: this.active.label, count: d.count };
      }
      if (d.symptoms.length) {
        const [word, n] = d.symptoms[0];
        return { mode: "other", title: "主诉 · 最常见", stat: (100 * n / d.count).toFixed(1) + "%", line: word,
          note: "占所选医案", type: "symptom", values: [word], name: word, count: n };
      }
      return null;
    },
    coverageItems() {
      if (!Array.isArray(this.data.coverage)) return [];
      return COVERAGE.map(([key, name, index]) => {
        const count = this.data.coverage[index] || 0;
        const pct = this.data.count ? (100 * count) / this.data.count : 0;
        return { key, name, count, pct, status: status(pct) };
      });
    },
  },
  watch: {
    "theme.mode"() { this.$nextTick(this.readTk); },
  },
  mounted() {
    this.sequence = 0;
    this.readTk();
    this.refresh();
    this.stopObserving = observeCases(() => this.refresh());
    this.statusTimer = setInterval(this.refreshStatus, 15000);
    document.addEventListener("fullscreenchange", this.syncFullscreen);
    document.addEventListener("keydown", this.exitOverlayOnEscape);
  },
  beforeDestroy() {
    this.sequence++;
    this.stopObserving();
    clearInterval(this.statusTimer);
    clearInterval(this.clockTimer);
    document.removeEventListener("fullscreenchange", this.syncFullscreen);
    document.removeEventListener("keydown", this.exitOverlayOnEscape);
  },
  methods: {
    readTk() { if (this.$refs.board) this.tk = readTokens(this.$refs.board); },
    synVar: (name) => syndromeVar(name),
    shortId: (id) => String(id).split("-").pop(),
    assistantTargets() {
      return dashboardCharts.map(({ selector, chartId, label }) => ({ element: this.$el.querySelector(selector), topic: chartId, label }));
    },
    async analyzeChart(chartId) {
      if (this.loading || !this.data || !this.assistantScope) return;
      const chart = dashboardCharts.find((item) => item.chartId === chartId);
      if (!chart) return;
      const context = JSON.parse(JSON.stringify({ ...this.assistantScope, chartId, dimension: chart.dimension }));
      if (this.fullscreen) await this.toggleFullscreen();
      try { await startChartAnalysis(context, "分析「" + chart.label + "」"); }
      catch (error) { this.$message.error(this.errorMessage(error, "助手暂不可用，请重试")); }
    },
    flowChoice,
    format(value) { return Number(value).toLocaleString("zh-CN"); },
    activeValue(type) { return this.active && this.active.type === type ? this.active.values[0] : ""; },
    isActive(type, values) {
      return !!this.active && this.active.type === type && values.map(String).every((value, i) => value === this.active.values[i]);
    },
    openList() {
      const filters = {};
      if (this.active) filters.chart = { kind: this.active.type, parts: this.active.values.map(String), label: this.active.label };
      this.selection = { versionId: this.data.progress.versionId, filters };
      this.showList = true;
    },
    choose(item) {
      this.active = !item || this.isActive(item.type, item.values) ? null : item;
      this.refresh();
    },
    select(type, values, label) { this.choose({ type, values: values.map(String), label }); },
    onScroll({ target }) {
      if (!this.pageError && target.scrollHeight - target.scrollTop - target.clientHeight < 140) this.moreRecords();
    },
    async moreRecords() {
      const current = this.data, sequence = this.sequence;
      if (this.loading || this.paging || !current || !current.before || current.details.length >= current.count) return;
      this.paging = true;
      this.pageError = false;
      const params = new URLSearchParams(this.recordParams);
      params.set("before", current.before.join(","));
      try {
        const { data } = await http.get("/tcm/dashboard", { params, timeout: 45000 });
        if (sequence !== this.sequence) return;
        current.details.push(...data.details);
        current.before = data.before;
      } catch {
        if (sequence === this.sequence) this.pageError = true;
      } finally {
        if (sequence === this.sequence) this.paging = false;
      }
    },
    async refresh() {
      this.paging = this.pageError = false;
      const sequence = ++this.sequence;
      this.loading = true;
      const params = new URLSearchParams({ scroll: "1" });
      if (this.active) {
        params.set("filter", this.active.type);
        this.active.values.forEach((value) => params.append("value", value));
      }
      try {
        const { data } = await http.get("/tcm/dashboard", { params, timeout: 45000 });
        if (sequence !== this.sequence) return;
        this.recordParams = params;
        this.assistantScope = freezeDashboardScope(data, params);
        const records = this.$refs.records;
        (Array.isArray(records) ? records : [records]).forEach((el) => { if (el) el.scrollTop = 0; });
        this.data = data;
        this.progress = data.progress;
        this.error = "";
      } catch (error) {
        if (sequence === this.sequence) {
          this.data = null;
          this.error = this.errorMessage(error, "暂时无法读取医案数据。");
        }
      } finally {
        if (sequence === this.sequence) this.loading = false;
      }
    },
    async refreshStatus() {
      try {
        const { data } = await http.get("/tcm/collection");
        if (this._isDestroyed) return;
        if (!this.progress || data.versionId !== this.progress.versionId) {
          if (!this.loading) this.refresh();
        } else this.progress = data;
      } catch (error) { /* 完整看板请求会给出可操作的错误提示。 */ }
    },
    errorMessage(error, fallback) {
      return (error.response && error.response.data && error.response.data.message) || fallback;
    },
    syncFullscreen() {
      this.fullscreen = this.screenOverlay || document.fullscreenElement === this.$refs.board;
      clearInterval(this.clockTimer);
      if (this.fullscreen) {
        this.now = new Date();
        this.clockTimer = setInterval(() => (this.now = new Date()), 1000);
      }
      this.$nextTick(() => {
        this.readTk();
        if (this.fullscreen) this.$refs.exitFullscreen?.focus();
      });
    },
    exitOverlayOnEscape(event) {
      if (this.screenOverlay && event.key === "Escape" && !event.defaultPrevented) this.toggleFullscreen();
    },
    async toggleFullscreen() {
      if (this.screenOverlay) {
        this.screenOverlay = false;
        this.syncFullscreen();
        return;
      }
      if (this.fullscreen) {
        await document.exitFullscreen();
        return;
      }
      try {
        await this.$refs.board.requestFullscreen();
      } catch (error) {
        this.screenOverlay = true;
        this.syncFullscreen();
      }
    },
  },
};
</script>

<style scoped>
.tcm-home { display: flex; flex-direction: column; gap: 10px; min-width: 0; font-variant-numeric: tabular-nums; }
.notice { display: flex; align-items: center; gap: 10px; margin: 0; color: var(--text2); }

.board { display: grid; gap: 10px; min-width: 0; }
.board.cols-3 { grid-template-columns: minmax(260px, 1fr) minmax(0, 2.35fr) minmax(260px, 1fr); }
.board.cols-4 { grid-template-columns: minmax(0, 1fr) minmax(0, 2.1fr) minmax(0, 1fr) minmax(0, 1fr); flex: 1; min-height: 0; }
.board .ui-col { gap: 10px; }
.board .ui-card { padding: 10px 14px; }
.board .ui-ch { margin-bottom: 8px; }

/* 指标卡 */
.kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.kpi-card { position: relative; display: flex; flex-direction: column; gap: 4px; overflow: hidden; }
.kpi-card::before {
  content: ""; position: absolute; inset: 0 0 auto; height: 3px;
  background: linear-gradient(90deg, var(--kc), color-mix(in oklab, var(--kc) 20%, transparent));
}
.kpi-card::after {
  content: ""; position: absolute; right: -28px; top: -28px; width: 96px; height: 96px; border-radius: 50%;
  background: radial-gradient(circle, color-mix(in oklab, var(--kc) 14%, transparent), transparent 70%); pointer-events: none;
}
.kpi-card .ui-big { color: var(--kc); }
.board .kpi-card .ui-ch { margin-bottom: 1px; }
.kpi-line { font-size: 13px; color: var(--text); }
.kpi-card .accent-big { color: var(--accent-text); }
.kpi-card .ui-foot { margin-top: auto; }

/* 桑基图 */
.flow-badge { margin-left: 8px; vertical-align: 2px; }
.flow-head { display: grid; grid-template-columns: 20% 1fr 18%; font-size: 11.5px; color: var(--muted); }
.flow-head span:first-child { text-align: right; }
.flow-head span:nth-child(2) { text-align: center; }
.flow-chart { height: clamp(150px, 22vh, 280px); }
.link-table { margin-top: 6px; }
.link-table th, .link-table td { padding-block: 4px; }
.link-table tbody tr { cursor: pointer; }
.link-table tbody tr.on td { background: var(--accent-soft); }
.link-table td:first-child { color: var(--text); display: flex; align-items: center; gap: 7px; }

/* 雷达 */
.radar-chart { height: clamp(146px, 23vh, 236px); }
.radar-legend { margin-top: 6px; }

/* 明细 */
.case-filter { align-self: flex-start; max-width: 100%; margin-bottom: 8px; }
.case-filter > span:first-child { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.record-scroll { overflow: auto; overscroll-behavior: contain; margin: 0 -8px; padding: 0 8px; }
.record { display: flex; flex-direction: column; gap: 3px; padding: 6px 8px; margin: 0 -8px; border-bottom: 1px solid var(--line); }
.record:first-child { background: var(--row-h); box-shadow: inset 2px 0 0 var(--accent); border-radius: 10px; border-bottom-color: transparent; }
.r1 { display: flex; align-items: center; gap: 8px; min-width: 0; }
.r1 b { font-size: 12.5px; font-weight: 500; color: var(--accent-text); }
.r1 .formula { min-width: 0; font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.r1 .ui-badge { margin-left: auto; }
.r2 { font-size: 12.5px; color: var(--text2); }
.more { margin-top: 6px; }
.board .details-panel { display: flex; flex-direction: column; flex: 1 1 auto; }
.details-panel .record-scroll { flex: 1; min-height: 142px; contain: size; }
.board .ui-col > .coverage-panel { flex: none; }
.formula-panel { --treemap-h: clamp(150px, 22vh, 220px); }

/* 覆盖 */
.cov-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; }
.cov {
  display: flex; flex-direction: column; align-items: center; gap: 6px; margin: 0; padding: 4px 0; border: 0; border-radius: 10px;
  background: transparent; color: var(--text2); font: inherit; font-size: 11.5px; cursor: pointer;
}
.cov:hover:not(:disabled) { background: var(--row-h); }
.cov[aria-pressed="true"] { background: var(--accent-soft); color: var(--text); }
.status-legend { padding-top: 8px; font-size: 11px; gap: 4px 8px; white-space: nowrap; }
.status-legend > span { gap: 4px; }

/* 全屏展示 */
.tcm-home.is-screen { height: 100vh; padding: 12px 22px; overflow: auto; color: var(--text); background: var(--bgl); background-attachment: fixed; }
.tcm-home.screen-overlay { position: fixed; inset: 0; z-index: 100; overscroll-behavior: contain; }
.scr-head { display: flex; align-items: center; gap: 14px; min-height: 50px; padding: 0 16px; flex: none; }
.scr-title { font-size: 18px; letter-spacing: .06em; }
.scr-head .total { margin-left: auto; }
.scr-head .total b { color: var(--text); font-size: 16px; font-weight: 600; }
.clock { font: 500 12px var(--mono); color: var(--muted); white-space: nowrap; }
.clock b { color: var(--text); font-weight: 600; margin-left: 6px; }
.is-screen .flow-panel .flow-chart { flex: 1; min-height: 180px; }
.is-screen .formula-panel { --treemap-h: clamp(140px, 18vh, 195px); }
@media (min-width: 1051px) and (max-height: 850px) {
  .board .ui-card { padding-block: 8px; }
  .board .ui-ch { margin-bottom: 6px; }
  .board { --rank-plot-height: 90px; }
  .kpi-card .ui-big { font-size: 26px; }
  .kpi-card .ui-foot { padding-top: 4px; }
  .flow-chart { height: 142px; }
  .is-screen .flow-panel .flow-chart { min-height: 142px; }
  .link-table th, .link-table td { padding-block: 2px; }
  .radar-chart { height: 148px; }
  .herb-panel { --matrix-row: 23px; }
  .formula-panel { --treemap-h: 200px; }
}
@media (max-width: 1280px) {
  .board.cols-3 { grid-template-columns: minmax(240px, 1fr) minmax(0, 2fr) minmax(240px, 1fr); }
}
@media (max-width: 1050px) {
  .board.cols-3, .board.cols-4 { grid-template-columns: minmax(0, 1fr); }
  .scr-head { flex-wrap: wrap; padding-block: 8px; }
}
@media (max-width: 520px) {
  .kpis { grid-template-columns: 1fr; }
}
</style>
