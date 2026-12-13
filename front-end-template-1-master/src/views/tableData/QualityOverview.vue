<template>
  <section class="tm-quality" aria-label="入库统计与字段质量诊断">
    <!-- 顶部 5 张 KPI -->
    <div class="kpi-grid">
      <article class="ui-card kpi">
        <header class="ui-ch"><h3>累计入库医案</h3></header>
        <div class="ui-big">{{ formatNum(viewTotal) }}</div>
        <template v-if="state && state.poolTotal">
          <i class="ui-rail meter"><em class="ui-fill" :style="{ width: poolPct + '%', '--c': 'var(--accent)' }"></em></i>
          <div class="ui-sub">采集池 {{ poolPctText }} · 总额 <span class="ui-mono">{{ formatNum(state.poolTotal) }}</span></div>
        </template>
        <div v-else class="ui-sub">已提交的不可变版本统计</div>
      </article>

      <article class="ui-card kpi">
        <header class="ui-ch"><h3>最近批次新增</h3><div class="r"><span v-if="state" class="ui-badge">V{{ state.versionId }}</span></div></header>
        <div class="ui-big acc">+{{ formatNum(state ? state.inserted : 0) }}</div>
        <div class="ui-sub">完成于 <span class="ui-mono">{{ formatTime(state && state.completedAt) }}</span></div>
      </article>

      <article v-for="k in rateKpis" :key="k.key" class="ui-card kpi">
        <header class="ui-ch"><h3>{{ k.label }}完整率</h3></header>
        <div class="kpi-row">
          <div>
            <div class="ui-big">{{ k.rate == null ? "—" : k.rate.toFixed(1) }}<small v-if="k.rate != null">%</small></div>
            <div class="ui-sub">缺失 <span class="ui-mono">{{ formatNum(missingCount(k.key)) }}</span> 条 · {{ level(k.rate).label }}</div>
          </div>
          <UiDonut :value="k.rate || 0" :color="'var(--' + level(k.rate).tone + ')'" :size="56" :width="5" :label="k.rate == null ? '—' : Math.round(k.rate) + ''" />
        </div>
      </article>

      <article class="ui-card kpi">
        <header class="ui-ch"><h3>诊断记录完整率</h3></header>
        <div class="ui-bars dx">
          <div v-for="d in diagnosisRates" :key="d.key" class="ui-bar" :title="d.label + '诊断 ' + formatNum(coverage ? coverage[d.key] : 0) + ' 条'">
            <span>{{ d.label }}</span>
            <i class="ui-rail"><em class="ui-fill" :style="{ width: (d.rate || 0) + '%', '--c': 'var(--' + level(d.rate).tone + ')' }"></em></i>
            <span class="ui-v">{{ d.rate == null ? "—" : d.rate.toFixed(1) }}<small>%</small></span>
          </div>
        </div>
        <div class="ui-sub">{{ diagnosisNote }}</div>
      </article>
    </div>

    <slot />

    <div class="tm-pair">
      <slot name="side" />

      <!-- 字段完整性与缺失诊断 -->
      <section class="ui-card diag-panel">
        <header class="ui-ch">
          <h2>数据质量与字段缺失诊断 <span class="ui-badge">V{{ viewVersionId }} · {{ formatNum(viewTotal) }} 条</span></h2>
          <div class="r"><span class="ui-sub">点击字段筛出缺失记录</span></div>
        </header>

        <div v-if="loading && !coverage" class="ui-sub diag-loading">正在统计当前版本字段覆盖率…</div>
        <div v-else-if="coverage" class="diag-grid">
          <button
            v-for="field in ALL_FIELD_META"
            :key="field.key"
            type="button"
            class="diag-item"
            :disabled="!missingCount(field.key)"
            :aria-pressed="String(activeMissingField === field.key)"
            :title="missingCount(field.key) ? '筛选出未记录「' + field.label + '」的医案（缺失 ' + formatNum(missingCount(field.key)) + ' 条）' : '该字段在当前版本全部完整'"
            @click="$emit('filter-missing', field.key)"
          >
            <span class="diag-top">{{ field.label }}<b class="ui-mono">{{ rateShort(coverage[field.key]) }}</b></span>
            <i class="ui-rail"><em class="ui-fill" :style="{ width: ratioPct(coverage[field.key]) + '%', '--c': 'var(--' + level(ratioPct(coverage[field.key])).tone + ')' }"></em></i>
            <span class="diag-desc">{{ field.desc }}</span>
            <span class="diag-foot">{{ activeMissingField === field.key ? "已筛选缺失 ✕" : "缺失 " + formatNum(missingCount(field.key)) + " 条" }}</span>
          </button>
        </div>

        <div class="ui-legend ui-push">
          <span v-for="s in LEVELS" :key="s.tone"><span class="ui-badge" :class="s.tone">{{ s.text }}</span></span>
        </div>
      </section>
    </div>
  </section>
</template>

<script>
import { ALL_FIELD_META, formatTime } from "./meta";
import UiDonut from "@/components/UiDonut.vue";

// 与首页一致的完整度分级：≥90 完整 / ≥70 良好 / ≥40 偏低 / <40 缺失严重
const LEVELS = [
  { min: 90, tone: "ok", label: "完整", text: "≥90 完整" },
  { min: 70, tone: "info", label: "良好", text: "≥70 良好" },
  { min: 40, tone: "warn", label: "偏低", text: "≥40 偏低" },
  { min: -1, tone: "bad", label: "缺失严重", text: "<40 缺失" },
];

export default {
  name: "QualityOverview",
  components: { UiDonut },
  props: {
    state: { type: Object, default: null },
    overview: { type: Object, default: null },
    loading: { type: Boolean, default: false },
    activeMissingField: { type: String, default: "" },
    activeVersionLabel: { type: String, default: "" },
  },
  data() {
    return { ALL_FIELD_META, LEVELS };
  },
  computed: {
    viewVersionId() {
      if (this.overview && this.overview.versionId) return this.overview.versionId;
      return this.state ? this.state.versionId : "—";
    },
    viewTotal() {
      if (this.overview && typeof this.overview.total === "number") return this.overview.total;
      return this.state ? this.state.total : 0;
    },
    coverage() {
      return this.overview ? this.overview.coverage : null;
    },
    poolPct() {
      if (!this.state || !this.state.poolTotal) return 0;
      return Math.min(100, (100 * this.state.total) / this.state.poolTotal);
    },
    poolPctText() {
      if (!this.state || !this.state.poolTotal) return "—";
      return this.poolPct.toFixed(2) + "%";
    },
    rateKpis() {
      return [
        { key: "syndrome", label: "证型" },
        { key: "formula", label: "方剂" },
      ].map((k) => ({ ...k, rate: this.rate(k.key) }));
    },
    diagnosisRates() {
      return [
        { key: "tcmDiagnosis", label: "中医" },
        { key: "western", label: "西医" },
      ].map((k) => ({ ...k, rate: this.rate(k.key) }));
    },
    diagnosisNote() {
      const low = this.diagnosisRates.filter((d) => d.rate != null && d.rate < 70);
      if (!this.coverage) return "等待统计";
      return low.length ? low.map((d) => d.label).join("、") + "诊断偏低 · 建议补录" : "中西医诊断记录良好";
    },
  },
  methods: {
    formatTime,
    formatNum(n) {
      if (n === null || n === undefined) return "—";
      return Number(n).toLocaleString("zh-CN");
    },
    ratioPct(val) {
      if (!this.viewTotal || val == null) return 0;
      return Math.min(100, Math.max(0, (100 * val) / this.viewTotal));
    },
    rateText(val) {
      if (!this.viewTotal || val == null) return "—";
      return ((100 * val) / this.viewTotal).toFixed(2) + "%";
    },
    missingCount(key) {
      if (!this.coverage || this.coverage[key] == null) return 0;
      return Math.max(0, this.viewTotal - this.coverage[key]);
    },
    rate(key) {
      if (!this.viewTotal || !this.coverage || this.coverage[key] == null) return null;
      return Math.min(100, (100 * this.coverage[key]) / this.viewTotal);
    },
    rateShort(val) {
      if (!this.viewTotal || val == null) return "—";
      return Number(((100 * val) / this.viewTotal).toFixed(1)) + "%";
    },
    level(r) {
      return r == null ? { tone: "n2", label: "—" } : LEVELS.find((s) => r >= s.min);
    },
  },
};
</script>

<style scoped>
.tm-quality {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.kpi {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kpi .ui-ch {
  margin-bottom: 0;
}

.kpi .ui-big.acc {
  color: var(--accent-text);
}

.kpi > .ui-sub:last-child {
  margin-top: auto;
}

.kpi-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
}

.kpi-row > div {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.kpi-row > svg {
  margin-left: auto;
}

.dx {
  --lw: 2.6em;
  --vw: 3.8em;
  gap: 8px;
  font-size: 12px;
}

.tm-pair {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}

.diag-panel {
  display: flex;
  flex-direction: column;
}

.diag-panel .ui-ch h2 .ui-badge {
  margin-left: 6px;
  vertical-align: 1px;
}

/* 三列；网格吃掉卡片剩余高度，让左右两张卡底部对齐 */
.diag-grid {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  grid-auto-rows: minmax(min-content, 1fr);
  gap: 8px;
}

.diag-item {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  padding: 10px 11px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--inset);
  color: var(--text2);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.18s, background-color 0.18s;
}

.diag-item:hover:not(:disabled) {
  border-color: var(--accent-line);
  background: var(--row-h);
}

.diag-item[aria-pressed="true"] {
  border-color: var(--accent);
  background: var(--accent-soft);
  box-shadow: 0 0 0 1px var(--accent-ring);
}

.diag-item:disabled {
  cursor: default;
}

.diag-top {
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: 12.5px;
}

.diag-top b {
  margin-left: auto;
  color: var(--text);
  font-weight: 600;
}

.diag-item .ui-rail {
  height: 4px;
}

.diag-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.35;
}

.diag-foot {
  font: 11px var(--mono);
  color: var(--muted);
}

.diag-item[aria-pressed="true"] .diag-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.35;
}

.diag-foot {
  color: var(--accent-text);
}

.diag-panel .ui-legend {
  padding-top: 12px;
}

@media (max-width: 1280px) {
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .tm-pair {
    grid-template-columns: 1fr;
  }
}
</style>
