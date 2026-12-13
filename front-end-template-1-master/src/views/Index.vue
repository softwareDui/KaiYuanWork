<template>
  <main ref="board" :class="['tcm-home', { 'is-screen': fullscreen, 'theme-night': fullscreen }]" aria-label="中医医案数据观测台">
    <!-- 全屏展示：自动切到夜间配色，一屏四列不滚动 -->
    <header v-if="fullscreen" class="ui-card scr-head">
      <svg width="30" height="30" viewBox="0 0 34 34" aria-hidden="true">
        <defs><linearGradient id="screen-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color: var(--accent-hi)" /><stop offset="1" style="stop-color: var(--p1)" /></linearGradient></defs>
        <path d="M17 2.5l12.5 7.2v14.6L17 31.5 4.5 24.3V9.7z" fill="none" stroke="url(#screen-grad)" stroke-width="1.6" />
        <path d="M17 7.5l8.2 4.7v9.6L17 26.5l-8.2-4.7v-9.6z" style="fill: var(--accent-soft)" />
        <path d="M9 18h4l2-5 3.2 9 2.2-5H25" fill="none" style="stroke: var(--accent-hi)" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" />
      </svg>
      <b class="scr-title">中医医案数据观测台</b><span class="ui-sub">首页总览 · 全屏展示</span>
      <div class="ui-seg" role="group" aria-label="性别筛选">
        <button v-for="item in sexes" :key="item[0]" type="button" :aria-pressed="String(sex === item[0])" @click="setSex(item[0])">{{ item[1] }}</button>
      </div>
      <button v-if="active" type="button" class="ui-chip on" title="清除筛选" @click="choose(null)">{{ activeLabel }}<span class="x" aria-hidden="true">✕</span></button>
      <span v-if="progress" class="ui-sub total">累计收录 <b class="ui-mono">{{ format(progress.total) }}</b> 条医案</span>
      <span v-if="progress" class="ui-pill"><i :class="['ui-dot', { off: !collecting }]"></i>{{ collecting ? "自动采集中" : "采集已暂停" }} · <span class="ui-mono">V{{ progress.versionId }}</span></span>
      <span class="clock">{{ clock[0] }}<b>{{ clock[1] }}</b></span>
      <button type="button" class="ui-btn" @click="toggleFullscreen">退出全屏 <span class="ui-kbd">Esc</span></button>
    </header>

    <template v-else>
      <div class="ui-ph">
        <div><div class="ui-crumb"><b>01</b> / OVERVIEW</div><h1>首页总览</h1></div>
        <div class="ui-act">
          <span v-if="progress" class="ui-sub total">累计收录 <b class="ui-mono">{{ format(progress.total) }}</b> 条医案<template v-if="data && (sex || active)"> · 当前筛选 <b class="ui-mono">{{ format(data.count) }}</b> 条</template></span>
          <button type="button" class="ui-btn" :disabled="!data || loading" @click="openList">查看明细</button>
          <button type="button" class="ui-btn" @click="$router.push('/tableData')">采集管理</button>
          <button type="button" class="ui-btn pri" title="全屏时自动切换为夜间配色" @click="toggleFullscreen">全屏展示 <span class="ui-kbd">夜间</span></button>
        </div>
      </div>
      <div class="filter-row">
        <div class="ui-seg" role="group" aria-label="性别筛选">
          <button v-for="item in sexes" :key="item[0]" type="button" :aria-pressed="String(sex === item[0])" @click="setSex(item[0])">{{ item[1] }}</button>
        </div>
        <button v-if="active" type="button" class="ui-chip on" title="清除筛选" @click="choose(null)">{{ activeLabel }}<span class="x" aria-hidden="true">✕</span></button>
        <span class="ui-sub">点击图表中的条目可筛选，全部图表联动</span>
      </div>
    </template>

    <div v-if="error" role="alert" class="ui-card notice">{{ error }} <button type="button" class="ui-btn sm" @click="refresh">重试</button></div>
    <p v-if="loading && !data" class="ui-card notice" role="status">正在读取医案…</p>

    <div v-if="data" :class="['board', 'ui-eq', fullscreen ? 'cols-4' : 'cols-3']" :aria-busy="String(loading)">
      <div v-for="(col, c) in columns" :key="layoutKey + c" class="ui-col">
        <template v-for="key in col">
          <section v-if="key === 'symptoms'" :key="key" class="ui-card symptoms-panel">
            <header class="ui-ch"><h2>主诉热点</h2><span class="r ui-sub">前 {{ symptomRanks.length }} 位</span></header>
            <BoardRanks type="symptom" :items="symptomRanks" :ceiling="maxRank(symptomRanks)" :active="activeValue('symptom')"
              label-width="3.4em" value-width="5.6em" @choose="choose" />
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
            <header class="ui-ch"><h2>证型频次</h2><span class="r ui-sub">医案数</span></header>
            <BoardRanks type="syndrome" :items="syndromeRanks" :ceiling="maxRank(syndromeRanks)" :active="activeValue('syndrome')"
              label-width="5.6em" value-width="4em" @choose="choose" />
          </section>

          <section v-else-if="key === 'ages'" :key="key" class="ui-card ages-panel">
            <header class="ui-ch"><h2>年龄段 × 性别</h2><span class="r ui-sub">医案数</span></header>
            <div class="ui-bars age-bars" style="--lw: 3.4em; --vw: 3.8em">
              <button v-for="row in ageRows" :key="row.i" type="button" class="ui-bar" :disabled="!row.total"
                :aria-pressed="String(isActive('age', [row.i]))" @click="select('age', [row.i], ages[row.i] + ' 岁')">
                <span class="ui-mono age-label">{{ ages[row.i] }}</span>
                <span class="stack">
                  <i v-for="seg in row.segs" v-show="seg.n" :key="seg.name" :title="ages[row.i] + ' 岁 · ' + seg.name + ' ' + format(seg.n) + ' 条'"
                    :style="{ width: `calc(${(100 * seg.n) / ageMax}% - 2px)`, background: `var(--${seg.c})` }"></i>
                </span>
                <span class="ui-v">{{ format(row.total) }}</span>
              </button>
            </div>
            <div class="ui-push">
              <div class="ui-legend legend-gap">
                <span><i class="ui-sw" style="--c: var(--ga)"></i>女性</span>
                <span><i class="ui-sw" style="--c: var(--gb)"></i>男性</span>
                <span v-if="hasUnknownSex"><i class="ui-sw" style="--c: var(--n2)"></i>性别未记录</span>
              </div>
              <footer v-if="data.ageMissing != null" class="ui-foot foot-gap">年龄未记录 {{ format(data.ageMissing) }} 条，未计入</footer>
            </div>
          </section>

          <div v-else-if="key === 'kpis'" :key="key" class="kpis">
            <section v-if="ageKpi" class="ui-card kpi-card">
              <header class="ui-ch"><h3>年龄分布 · 高峰段</h3></header>
              <div class="ui-big">{{ ageKpi.rate }}<small>%</small></div>
              <div class="kpi-line">{{ ages[ageKpi.i] }} 岁医案最多</div>
              <div class="age-cols" aria-hidden="true">
                <div v-for="(n, i) in ageKpi.bands" :key="i" :class="{ hot: i === ageKpi.i }">
                  <span class="col-bar"><i :style="{ height: (100 * n) / ageKpi.peak + '%' }"></i></span><em>{{ ages[i] }}</em>
                </div>
              </div>
              <footer class="ui-foot">已知年龄 {{ format(ageKpi.total) }} 条
                <button type="button" class="ui-link" @click="select('age', [ageKpi.i], ages[ageKpi.i] + ' 岁')">{{ isActive("age", [ageKpi.i]) ? "取消筛选" : format(ageKpi.peak) + " 条 →" }}</button>
              </footer>
            </section>

            <section v-if="gapKpi" class="ui-card kpi-card">
              <header class="ui-ch"><h3>{{ gapKpi.title }}</h3></header>
              <template v-if="gapKpi.mode === 'gap'">
                <div class="ui-big accent-big">+{{ gapKpi.gap }}<small>个百分点</small></div>
                <div class="kpi-line">{{ ages[gapKpi.k] }} 岁更常提到「{{ gapKpi.word }}」</div>
                <div class="cmp">
                  <div class="ui-bar"><span>{{ ages[gapKpi.k] }} 岁</span>
                    <span class="ui-rail"><em class="ui-fill" :style="{ width: (100 * gapKpi.self) / gapKpi.scale + '%', '--c': 'var(--accent)', '--c2': 'var(--accent-ring)' }"></em></span>
                    <span class="ui-v">{{ gapKpi.self.toFixed(1) }}<small>%</small></span></div>
                  <div class="ui-bar"><span>其他年龄</span>
                    <span class="ui-rail"><em class="ui-fill" :style="{ width: (100 * gapKpi.other) / gapKpi.scale + '%', '--c': 'var(--n2)', '--c2': 'var(--n2a)' }"></em></span>
                    <span class="ui-v">{{ gapKpi.other.toFixed(1) }}<small>%</small></span></div>
                </div>
                <footer class="ui-foot">提及「{{ gapKpi.word }}」的比例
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

            <section v-if="pairs.length" class="ui-card kpi-card">
              <header class="ui-ch"><h3>药对共现 · 最高</h3></header>
              <div class="pair-top">
                <div><div class="ui-big">{{ pairs[0].value }}<small>%</small></div><div class="kpi-line">{{ pairs[0].label }} 最常同见</div></div>
                <UiDonut :value="Number(pairs[0].value)" color="var(--q)" :size="62" :width="6" label="#1" />
              </div>
              <div class="ui-chips"><span v-for="p in pairs.slice(1, 3)" :key="p.key" class="ui-badge">{{ p.label }} {{ p.value }}%</span></div>
              <footer class="ui-foot">前五味高频药两两组合
                <button type="button" class="ui-link" @click="select('herbs', JSON.parse(pairs[0].key), pairs[0].label)">{{ isActive("herbs", JSON.parse(pairs[0].key)) ? "取消筛选" : format(pairs[0].count) + " 条 →" }}</button>
              </footer>
            </section>
          </div>

          <section v-else-if="key === 'flow'" :key="key" class="ui-card key flow-panel">
            <header class="ui-ch"><h2>证型 — 方剂 — 药味 <span class="ui-badge acc flow-badge">{{ format(data.flow.cases) }} 条医案</span></h2>
              <span class="r ui-sub">悬停流向查看关联 · 点击可联动筛选</span></header>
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
            <header class="ui-ch"><h2>医案明细</h2><span class="r"><i class="ui-dot"></i><span class="ui-sub">最新在前</span></span></header>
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

          <section v-else-if="key === 'pairs'" :key="key" class="ui-card pairs-panel">
            <header class="ui-ch"><h2>常见药对</h2><span class="r ui-sub">占所选医案</span></header>
            <BoardRanks type="herbs" :items="pairs" :ceiling="maxRank(pairs)" :active="pairActive"
              label-width="5em" value-width="3.8em" @choose="select('herbs', JSON.parse($event.values[0]), $event.label)" />
          </section>

          <section v-else-if="key === 'coverage'" :key="key" class="ui-card coverage-panel">
            <header class="ui-ch"><h2>数据覆盖</h2><span class="r ui-sub">字段完整率 %</span></header>
            <p v-if="!coverageItems.length" class="ui-note">当前数据未提供字段覆盖统计</p>
            <div v-else class="cov-grid">
              <button v-for="item in coverageItems" :key="item.key" type="button" class="cov" :disabled="!item.count"
                :title="item.name + ' · ' + format(item.count) + ' / ' + format(data.count) + ' 条 · 点击查看有该字段的医案'"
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
import { syndromeSlot, syndromeVar, formulaSyndromes } from "@/theme/syndrome";

// 普通页面三列；全屏一屏四列。每列最后一张卡片撑满，保证各列底部齐平。
const LAYOUT = {
  page: [["symptoms", "radar", "syndromes", "ages"], ["kpis", "flow", "herbs"], ["details", "formulas", "pairs", "coverage"]],
  screen: [["symptoms", "radar", "ages"], ["kpis", "flow"], ["syndromes", "formulas", "herbs"], ["pairs", "coverage", "details"]],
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
      sexes: [["", "全部"], ["女", "女性"], ["男", "男性"]],
      sex: "", active: null, data: null, progress: null, loading: true,
      fullscreen: false, error: "", theme, tk: null, now: new Date(),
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
    pairs() {
      const { counts, words } = this.data.herbs;
      return counts.flatMap((row, i) => row.slice(0, i).map((count, j) => ({
        key: JSON.stringify([words[i], words[j]]), label: words[i] + "·" + words[j], count,
        value: (100 * count / this.data.count).toFixed(1), unit: "%",
      }))).filter((x) => x.count).sort((a, b) => b.count - a.count).slice(0, 6);
    },
    pairActive() { return this.active && this.active.type === "herbs" ? JSON.stringify(this.active.values) : ""; },
    symptomRanks() {
      return this.data.symptoms.map(([label, count]) => ({ key: label, label, count, value: this.format(count), unit: "条" }));
    },
    syndromeRanks() {
      return this.data.syndromes.map(([label, count]) => {
        const slot = syndromeSlot(label);
        return { key: label, label, count, value: this.format(count), color: slot ? "p" + slot : "n2" };
      });
    },
    formulaSyn() { return formulaSyndromes(this.data.flow.links); },
    flowRows() {
      const { links, support } = this.data.flow;
      return links.map((link, i) => ({ link, support: support ? support[i] : 0 })).filter((row) => row.link[0] === 0).slice(0, 4);
    },
    ageBands() { return this.data.ages.map(sum); },
    ageMax() { return Math.max(1, ...this.ageBands); },
    ageRows() {
      return this.data.ages.map((row, i) => ({
        i, total: sum(row),
        segs: [{ n: row[0] || 0, c: "ga", name: "女性" }, { n: row[1] || 0, c: "gb", name: "男性" }, { n: row[2] || 0, c: "n2", name: "性别未记录" }],
      }));
    },
    hasUnknownSex() { return this.data.ages.some((row) => row[2] > 0); },
    ageKpi() {
      const bands = this.ageBands, total = sum(bands), peak = Math.max(...bands);
      if (!peak) return null;
      return { bands, total, peak, i: bands.indexOf(peak), rate: (100 * peak / total).toFixed(1) };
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
          if (gap > 0.01 && (!best || gap > best.gap)) best = { gap, k, word, h, n, self: 100 * h / n, other: 100 * (all - h) / rest };
        });
      });
      if (best) {
        return { ...best, mode: "gap", title: "主诉差异 · 年龄段", gap: (100 * best.gap).toFixed(1), scale: Math.max(best.self, best.other) * 1.15 };
      }
      if (d.count && this.active && this.active.type === "ageSymptom") {
        return { mode: "other", title: "正在查看", stat: this.format(d.count) + " 条", line: this.active.label, note: "当前筛选",
          type: "ageSymptom", values: this.active.values, name: this.active.label, count: d.count };
      }
      if (d.symptoms.length) {
        const [word, n] = d.symptoms[0];
        return { mode: "other", title: "主诉 · 最常见", stat: (100 * n / d.count).toFixed(1) + "%", line: "最常见的主诉关键词「" + word + "」",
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
  },
  beforeDestroy() {
    this.sequence++;
    this.stopObserving();
    clearInterval(this.statusTimer);
    clearInterval(this.clockTimer);
    document.removeEventListener("fullscreenchange", this.syncFullscreen);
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
      if (this.fullscreen) await document.exitFullscreen();
      try { await startChartAnalysis(context, "分析「" + chart.label + "」"); }
      catch (error) { this.$message.error(this.errorMessage(error, "助手暂不可用，请重试")); }
    },
    flowChoice,
    format(value) { return Number(value).toLocaleString("zh-CN"); },
    maxRank(rows) { return rows.length ? Math.max(1, ...rows.map((r) => r.count)) : 1; },
    activeValue(type) { return this.active && this.active.type === type ? this.active.values[0] : ""; },
    isActive(type, values) {
      return !!this.active && this.active.type === type && values.map(String).every((value, i) => value === this.active.values[i]);
    },
    async openList() {
      const filters = this.sex ? { sex: this.sex } : {};
      if (this.active) filters.chart = { kind: this.active.type, parts: this.active.values.map(String), label: this.active.label };
      this.selection = { versionId: this.data.progress.versionId, filters };
      if (this.fullscreen) await document.exitFullscreen();
      this.showList = true;
    },
    choose(item) {
      this.active = !item || this.isActive(item.type, item.values) ? null : item;
      this.refresh();
    },
    select(type, values, label) { this.choose({ type, values: values.map(String), label }); },
    setSex(sex) {
      if (sex === this.sex) return;
      this.sex = sex;
      this.refresh();
    },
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
      const params = new URLSearchParams({ sex: this.sex });
      params.set("scroll", "1");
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
      this.fullscreen = document.fullscreenElement === this.$refs.board;
      clearInterval(this.clockTimer);
      if (this.fullscreen) {
        this.now = new Date();
        this.clockTimer = setInterval(() => (this.now = new Date()), 1000);
      }
      this.$nextTick(this.readTk);
    },
    async toggleFullscreen() {
      try {
        if (this.fullscreen) await document.exitFullscreen();
        else await this.$refs.board.requestFullscreen();
      } catch (error) { this.error = "当前浏览器无法进入全屏。"; }
    },
  },
};
</script>

<style scoped>
.tcm-home { display: flex; flex-direction: column; gap: 14px; min-width: 0; font-variant-numeric: tabular-nums; }
.total b { color: var(--text); font-size: 15px; font-weight: 600; }
.filter-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.filter-row > .ui-sub { margin-left: 6px; }
.notice { display: flex; align-items: center; gap: 10px; margin: 0; color: var(--text2); }

.board { display: grid; gap: 14px; min-width: 0; }
.board.cols-3 { grid-template-columns: minmax(260px, 1fr) minmax(0, 2.35fr) minmax(260px, 1fr); }
.board.cols-4 { grid-template-columns: minmax(0, 1fr) minmax(0, 2.1fr) minmax(0, 1fr) minmax(0, 1fr); flex: 1; min-height: 0; }

/* 指标卡 */
.kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.kpi-card { display: flex; flex-direction: column; gap: 6px; }
.kpi-card .ui-ch { margin-bottom: 4px; }
.kpi-line { font-size: 13px; color: var(--text); }
.accent-big { color: var(--accent-text); }
.age-cols { display: flex; gap: 5px; margin-top: 4px; }
.age-cols > div { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 0; }
.col-bar { width: 100%; height: 46px; display: flex; align-items: flex-end; }
.col-bar i { display: block; width: 100%; border-radius: 3px 3px 1px 1px; background: var(--qa); border-top: 2px solid var(--q); }
.age-cols .hot i { background: linear-gradient(180deg, var(--accent-hi), var(--accent)); border-top: 0; box-shadow: 0 0 calc(12px * var(--glowk)) var(--accent-glow); }
.age-cols em { font: 500 9.5px var(--mono); font-style: normal; color: var(--muted); white-space: nowrap; }
.age-cols .hot em { color: var(--accent-text); }
.cmp { display: flex; flex-direction: column; gap: 7px; margin-top: 4px; --lw: 4em; --vw: 4.2em; }
.pair-top { display: flex; align-items: center; gap: 14px; }
.pair-top > :last-child { margin-left: auto; }
.kpi-card .ui-chips { margin-top: 6px; }

/* 桑基图 */
.flow-badge { margin-left: 8px; vertical-align: 2px; }
.flow-head { display: grid; grid-template-columns: 20% 1fr 18%; font-size: 11.5px; color: var(--muted); }
.flow-head span:first-child { text-align: right; }
.flow-head span:nth-child(2) { text-align: center; }
.flow-chart { height: 300px; }
.link-table { margin-top: 12px; }
.link-table tbody tr { cursor: pointer; }
.link-table tbody tr.on td { background: var(--accent-soft); }
.link-table td:first-child { color: var(--text); display: flex; align-items: center; gap: 7px; }

/* 雷达 / 年龄 */
.radar-chart { height: 236px; }
.radar-legend { margin-top: 6px; }
.stack { display: flex; gap: 2px; height: 10px; }
.stack i { display: block; flex: none; border-radius: 2px; }
.age-label { font-size: 12px; }
.legend-gap { padding-top: 12px; font-size: 11.5px; }
.foot-gap { margin-top: 10px; }

/* 明细 */
.record-scroll { max-height: 232px; overflow: auto; overscroll-behavior: contain; margin: 0 -8px; padding: 0 8px; }
.record { display: flex; flex-direction: column; gap: 5px; padding: 9px 8px; margin: 0 -8px; border-bottom: 1px solid var(--line); }
.record:first-child { background: var(--row-h); box-shadow: inset 2px 0 0 var(--accent); border-radius: 10px; border-bottom-color: transparent; }
.r1 { display: flex; align-items: center; gap: 8px; min-width: 0; }
.r1 b { font-size: 12.5px; font-weight: 500; color: var(--accent-text); }
.r1 .formula { min-width: 0; font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.r1 .ui-badge { margin-left: auto; }
.r2 { font-size: 12.5px; color: var(--text2); }
.more { margin-top: 10px; }
/* 普通页面：右列由医案明细吸收多余高度（多显示几条），数据覆盖保持自然高度。
   contain: size 让列表不参与撑高，只填满剩余空间。 */
.board.cols-3 > .ui-col > .details-panel { display: flex; flex-direction: column; flex: 1 1 auto; }
.cols-3 .details-panel .record-scroll { flex: 1; max-height: none; min-height: 232px; contain: size; }
.board.cols-3 > .ui-col > .coverage-panel { flex: none; }

/* 覆盖 */
.cov-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; }
.cov {
  display: flex; flex-direction: column; align-items: center; gap: 6px; margin: 0; padding: 4px 0; border: 0; border-radius: 10px;
  background: transparent; color: var(--text2); font: inherit; font-size: 11.5px; cursor: pointer;
}
.cov:hover:not(:disabled) { background: var(--row-h); }
.cov[aria-pressed="true"] { background: var(--accent-soft); color: var(--text); }
.status-legend { padding-top: 12px; font-size: 11px; gap: 4px 9px; }

/* 全屏展示 */
.tcm-home.is-screen { height: 100vh; padding: 16px 22px 18px; overflow: auto; color: var(--text); background: var(--bgl); background-attachment: fixed; }
.scr-head { display: flex; align-items: center; gap: 14px; min-height: 50px; padding: 0 16px; flex: none; }
.scr-head .ui-seg { margin-left: 18px; }
.scr-title { font-size: 18px; letter-spacing: .06em; }
.scr-head .total { margin-left: auto; }
.scr-head .total b { font-size: 16px; }
.clock { font: 500 12px var(--mono); color: var(--muted); white-space: nowrap; }
.clock b { color: var(--text); font-weight: 600; margin-left: 6px; }
.is-screen .ui-card { padding: 14px 16px; }
.is-screen .ui-ch { margin-bottom: 10px; }
.is-screen .ui-col { min-height: 0; }
.is-screen .ages-panel .age-bars { flex: 1; justify-content: space-around; }
.is-screen .ages-panel .stack { height: 14px; }
.is-screen .flow-panel .flow-chart { flex: 1; height: auto; min-height: 240px; }
.is-screen .radar-chart { height: clamp(170px, 23vh, 260px); }
.is-screen .formula-panel { --treemap-h: clamp(140px, 20vh, 230px); }
.is-screen ::v-deep .heat { flex: 1; grid-template-rows: auto; grid-auto-rows: minmax(32px, 1fr); }
.is-screen ::v-deep .hc { min-height: 0; }
.is-screen .details-panel .record-scroll { flex: 1; min-height: 0; max-height: none; contain: size; }
@media (max-width: 1280px) {
  .board.cols-3 { grid-template-columns: minmax(240px, 1fr) minmax(0, 2fr) minmax(240px, 1fr); }
  .kpis { grid-template-columns: 1fr; }
}
</style>
