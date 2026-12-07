<template>
  <section class="tm-card tm-quality" aria-label="入库统计与字段质量诊断">
    <!-- 顶部 5 张 KPI 核心指标卡片 -->
    <div class="kpi-grid">
      <article class="kpi-card kpi-primary">
        <div class="kpi-top">
          <span class="kpi-label">累计入库医案</span>
          <span class="kpi-badge" v-if="activeVersionLabel">{{ activeVersionLabel }}</span>
        </div>
        <div class="kpi-value">{{ formatNum(viewTotal) }}</div>
        <div class="kpi-sub" v-if="state && state.poolTotal">
          <div class="mini-progress">
            <span class="mini-progress-bar" :style="{ width: poolPct + '%' }"></span>
          </div>
          <span>采集池进度 {{ poolPctText }} · 总额 {{ formatNum(state.poolTotal) }}</span>
        </div>
        <div class="kpi-sub" v-else>已提交不可变版本统计</div>
      </article>

      <article class="kpi-card kpi-emerald">
        <div class="kpi-top">
          <span class="kpi-label">最近批次新增</span>
          <span class="kpi-badge badge-emerald" v-if="state">V{{ state.versionId }}</span>
        </div>
        <div class="kpi-value accent-teal">+{{ formatNum(state ? state.inserted : 0) }}</div>
        <div class="kpi-sub">完成于 {{ formatTime(state && state.completedAt) }}</div>
      </article>

      <article class="kpi-card kpi-sky">
        <div class="kpi-top">
          <span class="kpi-label">证型完整率</span>
          <span class="kpi-badge badge-cyan">辨证</span>
        </div>
        <div class="kpi-value accent-sky">{{ rateText(coverage && coverage.syndrome) }}</div>
        <div class="kpi-sub">
          有效 {{ formatNum(coverage ? coverage.syndrome : 0) }} 条 · 缺失
          {{ formatNum(missingCount("syndrome")) }} 条
        </div>
      </article>

      <article class="kpi-card kpi-indigo">
        <div class="kpi-top">
          <span class="kpi-label">方剂完整率</span>
          <span class="kpi-badge badge-indigo">处方</span>
        </div>
        <div class="kpi-value accent-indigo">{{ rateText(coverage && coverage.formula) }}</div>
        <div class="kpi-sub">
          有效 {{ formatNum(coverage ? coverage.formula : 0) }} 条 · 缺失
          {{ formatNum(missingCount("formula")) }} 条
        </div>
      </article>

      <article class="kpi-card kpi-amber">
        <div class="kpi-top">
          <span class="kpi-label">中西医诊断记录</span>
          <span class="kpi-badge badge-amber">诊断</span>
        </div>
        <div class="kpi-value accent-amber">{{ formatNum(coverage ? coverage.western : 0) }}</div>
        <div class="kpi-sub">
          西医 {{ rateText(coverage && coverage.western) }} · 中医
          {{ formatNum(coverage ? coverage.tcmDiagnosis : 0) }} 条
        </div>
      </article>
    </div>

    <!-- 11 维字段完整性与缺失率诊断 -->
    <div class="diag-panel">
      <div class="diag-head">
        <div>
          <h3 class="panel-title">数据质量与字段缺失诊断</h3>
          <p class="panel-sub">
            基于当前查看版本（V{{ viewVersionId }} · 共 {{ formatNum(viewTotal) }} 条）统计 11 个核心字段有效率，点击「筛缺失」可立即定位未记录医案
          </p>
        </div>
        <div class="diag-actions">
          <button
            type="button"
            class="tm-btn tm-btn-ghost tm-btn-sm"
            @click="expanded = !expanded"
          >
            {{ expanded ? "收起明细" : "展开全部 11 项" }}
          </button>
        </div>
      </div>

      <div v-if="loading && !coverage" class="diag-loading">正在统计当前版本字段覆盖率…</div>
      <div v-else-if="coverage" class="diag-grid">
        <div
          v-for="field in visibleFields"
          :key="field.key"
          :class="['diag-item', { 'is-active': activeMissingField === field.key }]"
        >
          <div class="diag-item-top">
            <div class="diag-item-title">
              <span class="diag-name">{{ field.label }}</span>
              <span class="diag-pct" :class="pctTone(field.key)">{{ rateText(coverage[field.key]) }}</span>
            </div>
            <button
              type="button"
              class="diag-filter-btn"
              :disabled="!missingCount(field.key)"
              :aria-pressed="activeMissingField === field.key"
              @click="$emit('filter-missing', field.key)"
              :title="
                missingCount(field.key)
                  ? '筛选出未记录「' + field.label + '」的医案'
                  : '该字段在当前版本全部完整'
              "
            >
              {{ activeMissingField === field.key ? "已筛选缺失" : "筛缺失" }}
            </button>
          </div>
          <div class="diag-bar">
            <span
              class="diag-bar-fill"
              :class="'tone-' + field.tone"
              :style="{ width: ratioPct(coverage[field.key]) + '%' }"
            ></span>
          </div>
          <div class="diag-item-foot">
            <span>有效 {{ formatNum(coverage[field.key]) }}</span>
            <span>缺失 {{ formatNum(missingCount(field.key)) }}</span>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script>
import { ALL_FIELD_META, formatTime } from "./meta";

export default {
  name: "QualityOverview",
  props: {
    state: { type: Object, default: null },
    overview: { type: Object, default: null },
    loading: { type: Boolean, default: false },
    activeMissingField: { type: String, default: "" },
    activeVersionLabel: { type: String, default: "" },
  },
  data() {
    return {
      expanded: true,
    };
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
    visibleFields() {
      return this.expanded ? ALL_FIELD_META : ALL_FIELD_META.slice(0, 6);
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
    pctTone(key) {
      const r = this.ratioPct(this.coverage ? this.coverage[key] : 0);
      if (r >= 80) return "tone-good";
      if (r >= 40) return "tone-mid";
      return "tone-low";
    },
  },
};
</script>

<style scoped>
.tm-quality {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
}

.kpi-card {
  position: relative;
  overflow: hidden;
  background: linear-gradient(155deg, rgba(25, 67, 118, 0.92), rgba(15, 44, 84, 0.95));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 13px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  box-shadow: 0 8px 20px rgba(4, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
  transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
}

.kpi-card::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, #38bdf8, #5eead4);
}

.kpi-card:hover {
  border-color: rgba(126, 247, 230, 0.65);
  transform: translateY(-2px);
  box-shadow: 0 12px 26px rgba(6, 26, 58, 0.4), inset 0 1px 0 rgba(207, 250, 254, 0.35);
}

.kpi-primary {
  background: radial-gradient(circle at 90% 15%, rgba(94, 234, 212, 0.2), transparent 55%),
    linear-gradient(150deg, rgba(28, 82, 134, 0.95), rgba(16, 52, 94, 0.96));
  border-color: rgba(110, 247, 224, 0.55);
}

.kpi-emerald::before {
  background: linear-gradient(90deg, #34d399, #6ee7b7);
}
.kpi-sky::before {
  background: linear-gradient(90deg, #38bdf8, #93c5fd);
}
.kpi-indigo::before {
  background: linear-gradient(90deg, #818cf8, #c4b5fd);
}
.kpi-amber::before {
  background: linear-gradient(90deg, #fbbf24, #fde68a);
}

.kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kpi-label {
  font-size: 13px;
  color: #cfe5fc;
  font-weight: 600;
}

.kpi-badge {
  font-size: 11px;
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(94, 234, 212, 0.2);
  color: #99f6e4;
  border: 1px solid rgba(110, 247, 224, 0.45);
  white-space: nowrap;
}

.badge-emerald {
  background: rgba(52, 211, 153, 0.2);
  color: #a7f3d0;
  border-color: rgba(110, 231, 183, 0.45);
}

.badge-cyan {
  background: rgba(56, 189, 248, 0.2);
  color: #bae6fd;
  border-color: rgba(125, 211, 252, 0.45);
}

.badge-indigo {
  background: rgba(129, 140, 248, 0.24);
  color: #ddd6fe;
  border-color: rgba(167, 139, 250, 0.48);
}

.badge-amber {
  background: rgba(251, 191, 36, 0.2);
  color: #fde68a;
  border-color: rgba(252, 211, 77, 0.48);
}

.kpi-value {
  font-size: clamp(23px, 1.95vw, 31px);
  font-weight: 750;
  color: #ffffff;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

.accent-teal {
  color: #7ef7e6;
}
.accent-sky {
  color: #bae6fd;
}
.accent-indigo {
  color: #ddd6fe;
}
.accent-amber {
  color: #fde68a;
}

.kpi-sub {
  font-size: 12px;
  color: #b5d2ef;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-variant-numeric: tabular-nums;
}

.mini-progress {
  height: 6px;
  border-radius: 999px;
  background: rgba(46, 86, 132, 0.9);
  overflow: hidden;
}

.mini-progress-bar {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #60a5fa, #5eead4);
  transition: width 0.35s ease;
}

.diag-panel {
  background: linear-gradient(155deg, rgba(23, 62, 110, 0.92), rgba(14, 41, 78, 0.95));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: 0 10px 24px rgba(5, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
}

.diag-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(110, 188, 255, 0.26);
}

.panel-title {
  margin: 0;
  font-size: 17.5px;
  font-weight: 700;
  color: #ffffff;
}

.panel-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #bdd7f2;
}

.diag-loading {
  padding: 20px 0;
  text-align: center;
  color: #bdd7f2;
  font-size: 14px;
}

.diag-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
}

.diag-item {
  background: linear-gradient(160deg, rgba(30, 77, 134, 0.82), rgba(20, 56, 102, 0.88));
  border: 1px solid rgba(104, 178, 246, 0.38);
  border-radius: 11px;
  padding: 12px 13px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.2s ease, background 0.2s ease, transform 0.16s ease;
}

.diag-item:hover {
  border-color: rgba(126, 247, 230, 0.65);
  background: linear-gradient(160deg, rgba(36, 90, 152, 0.9), rgba(24, 65, 118, 0.94));
  transform: translateY(-1px);
}

.diag-item.is-active {
  border-color: #67f3dc;
  background: linear-gradient(160deg, rgba(28, 94, 128, 0.92), rgba(20, 68, 106, 0.95));
  box-shadow: 0 0 0 1px rgba(103, 243, 220, 0.45), 0 6px 16px rgba(94, 234, 212, 0.18);
}

.diag-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.diag-item-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.diag-name {
  font-size: 13.5px;
  font-weight: 650;
  color: #f4f9ff;
  white-space: nowrap;
}

.diag-pct {
  font-size: 13px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.tone-good {
  color: #7ef7e6;
}
.tone-mid {
  color: #bae6fd;
}
.tone-low {
  color: #fde047;
}

.diag-filter-btn {
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(36, 86, 144, 0.92);
  border: 1px solid rgba(125, 211, 252, 0.55);
  color: #e2f2ff;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.18s ease;
}

.diag-filter-btn:hover:not(:disabled),
.diag-filter-btn[aria-pressed="true"] {
  background: linear-gradient(120deg, #67f3dc, #4cc9ff);
  border-color: transparent;
  color: #06253b;
  font-weight: 700;
}

.diag-filter-btn:disabled {
  opacity: 0.42;
  cursor: default;
}

.diag-bar {
  height: 7px;
  background: rgba(40, 80, 128, 0.9);
  border-radius: 999px;
  overflow: hidden;
}

.diag-bar-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  transition: width 0.35s ease;
}

.tone-teal {
  background: linear-gradient(90deg, #2dd4bf, #67f3dc);
}
.tone-blue {
  background: linear-gradient(90deg, #38bdf8, #93c5fd);
}
.tone-cyan {
  background: linear-gradient(90deg, #22d3ee, #7dd3fc);
}
.tone-indigo {
  background: linear-gradient(90deg, #818cf8, #a5b4fc);
}
.tone-amber {
  background: linear-gradient(90deg, #f59e0b, #fde047);
}
.tone-violet {
  background: linear-gradient(90deg, #a78bfa, #ddd6fe);
}

.diag-item-foot {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: #b5d2ef;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1200px) {
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 480px) {
  .kpi-grid {
    grid-template-columns: 1fr;
  }
}
</style>
