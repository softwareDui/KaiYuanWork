<template>
  <section class="tm-card tm-versions-card" aria-label="入库版本与批次时间轴">
    <div class="ver-head">
      <div>
        <span class="eyebrow-tag">VERSION TIMELINE</span>
        <h3 class="panel-title">采集批次与版本管理</h3>
        <p class="panel-sub">
          每次采集生成不可变版本，支持一键切换历史版本快照、单独检视该批次新增医案或进入变化追踪对比
        </p>
      </div>
      <div class="ver-head-actions">
        <button
          v-if="isPinned"
          type="button"
          class="tm-btn tm-btn-outline tm-btn-sm"
          @click="$emit('reset-latest')"
        >
          回到最新版本
        </button>
        <router-link to="/change-trace" class="tm-btn tm-btn-ghost tm-btn-sm">
          前往变化追踪 ↗
        </router-link>
      </div>
    </div>

    <!-- ECharts 批次增长趋势图 -->
    <div v-if="versions.length" class="ver-chart-wrap">
      <div class="ver-chart-title">
        <span>批次入库趋势（共 {{ versions.length }} 个版本）</span>
        <small>柱状：单批新增条数 · 折线：累计医案总量</small>
      </div>
      <div ref="chart" class="ver-chart-canvas" aria-label="批次入库增长趋势图"></div>
    </div>

    <div v-if="!versions.length" class="ver-empty">暂无已提交的采集批次记录</div>

    <!-- 版本时间轴列表 -->
    <div v-else class="timeline-list">
      <article
        v-for="(v, idx) in pagedVersions"
        :key="v.versionId"
        :class="['timeline-item', { 'is-active': activeVersionId === v.versionId }]"
      >
        <div class="timeline-rail">
          <span class="timeline-dot"></span>
          <span v-if="idx < pagedVersions.length - 1" class="timeline-line"></span>
        </div>

        <div class="timeline-card">
          <div class="timeline-card-top">
            <div class="timeline-title-row">
              <span class="ver-badge">V{{ v.versionId }}</span>
              <span class="method-tag" :class="'method-' + (v.method || 'manual')">
                {{ methodLabel(v.method) }}
              </span>
              <span v-if="v.versionId === latestVersionId" class="latest-tag">最新</span>
              <span class="ver-time">{{ formatTime(v.completedAt) }}</span>
            </div>

            <div class="timeline-actions">
              <button
                type="button"
                class="tm-btn tm-btn-xs"
                :class="
                  activeVersionId === v.versionId && !activeAfterVersionId
                    ? 'tm-btn-primary'
                    : 'tm-btn-outline'
                "
                @click="$emit('select-version', v)"
              >
                {{
                  activeVersionId === v.versionId && !activeAfterVersionId
                    ? "当前正查看"
                    : "切换到此版本"
                }}
              </button>
              <button
                v-if="previousVersionId(v)"
                type="button"
                class="tm-btn tm-btn-xs"
                :class="
                  activeVersionId === v.versionId && isBatchDiffActive(v)
                    ? 'tm-btn-primary'
                    : 'tm-btn-ghost'
                "
                @click="$emit('view-batch-added', { version: v, prevVersionId: previousVersionId(v) })"
              >
                查看本批新增
              </button>
            </div>
          </div>

          <div class="timeline-metrics">
            <span>
              本批新增 <b class="accent-teal">+{{ formatNum(v.inserted) }}</b> 条
            </span>
            <span>
              累计总量 <b>{{ formatNum(v.total) }}</b> 条
            </span>
            <span>数据来源：{{ v.sourceCode || "tcm_struct_general_v2" }}</span>
          </div>
        </div>
      </article>
    </div>

    <div v-if="totalPages > 1" class="ver-pagination">
      <button
        type="button"
        class="tm-btn tm-btn-xs tm-btn-ghost"
        :disabled="page <= 1"
        @click="page--"
      >
        上一页
      </button>
      <span class="page-label">{{ page }} / {{ totalPages }} 页（共 {{ versions.length }} 个版本）</span>
      <button
        type="button"
        class="tm-btn tm-btn-xs tm-btn-ghost"
        :disabled="page >= totalPages"
        @click="page++"
      >
        下一页
      </button>
    </div>
  </section>
</template>

<script>
import * as echarts from "echarts";
import { formatTime, methodLabel } from "./meta";

export default {
  name: "VersionTimeline",
  props: {
    versions: { type: Array, default: () => [] },
    activeVersionId: { type: Number, default: null },
    activeAfterVersionId: { type: Number, default: null },
    latestVersionId: { type: Number, default: null },
    isPinned: { type: Boolean, default: false },
  },
  data() {
    return {
      page: 1,
      pageSize: 6,
    };
  },
  computed: {
    totalPages() {
      return Math.max(1, Math.ceil(this.versions.length / this.pageSize));
    },
    pagedVersions() {
      const start = (this.page - 1) * this.pageSize;
      return this.versions.slice(start, start + this.pageSize);
    },
  },
  watch: {
    versions: {
      handler() {
        if (this.page > this.totalPages) this.page = this.totalPages;
        this.$nextTick(this.drawChart);
      },
      deep: false,
    },
  },
  mounted() {
    this.$nextTick(this.initChart);
  },
  beforeDestroy() {
    if (this.resizeObserver) this.resizeObserver.disconnect();
    if (this.chart) this.chart.dispose();
  },
  methods: {
    formatTime,
    methodLabel,
    formatNum(n) {
      if (n === null || n === undefined) return "—";
      return Number(n).toLocaleString("zh-CN");
    },
    previousVersionId(v) {
      const idx = this.versions.findIndex((item) => item.versionId === v.versionId);
      if (idx === -1 || idx + 1 >= this.versions.length) return null;
      return this.versions[idx + 1].versionId;
    },
    isBatchDiffActive(v) {
      const prev = this.previousVersionId(v);
      return prev ? this.activeAfterVersionId === prev : this.activeVersionId === v.versionId && v.versionId === 1;
    },
    initChart() {
      if (!this.$refs.chart) return;
      this.chart = echarts.init(this.$refs.chart, null, { renderer: "canvas" });
      this.resizeObserver = new ResizeObserver(() => {
        if (this.chart) this.chart.resize();
      });
      this.resizeObserver.observe(this.$refs.chart);
      this.drawChart();
    },
    drawChart() {
      if (!this.$refs.chart) return;
      if (!this.chart) {
        this.initChart();
        return;
      }
      if (!this.versions.length) {
        this.chart.clear();
        return;
      }
      const chronological = [...this.versions].reverse().slice(-24);
      const xLabels = chronological.map((v) => "V" + v.versionId);
      const addedData = chronological.map((v) => v.inserted);
      const totalData = chronological.map((v) => v.total);

      this.chart.setOption(
        {
          backgroundColor: "transparent",
          tooltip: {
            trigger: "axis",
            backgroundColor: "rgba(18, 48, 88, 0.96)",
            borderColor: "rgba(110, 247, 224, 0.55)",
            textStyle: { color: "#f0f7ff", fontSize: 12 },
          },
          legend: {
            top: 0,
            left: "center",
            itemGap: 20,
            textStyle: { color: "#d6ebff", fontSize: 12 },
            data: ["本批新增", "累计总量"],
          },
          grid: { left: 56, right: 56, top: 44, bottom: 26 },
          xAxis: {
            type: "category",
            data: xLabels,
            axisLine: { lineStyle: { color: "#4e86c2" } },
            axisLabel: { color: "#cfe6ff", fontSize: 11.5 },
          },
          yAxis: [
            {
              type: "value",
              name: "新增",
              nameTextStyle: { color: "#bae6fd", fontSize: 11.5 },
              splitLine: { lineStyle: { color: "rgba(104, 178, 246, 0.25)", type: "dashed" } },
              axisLabel: { color: "#cfe6ff", fontSize: 11 },
            },
            {
              type: "value",
              name: "累计",
              nameTextStyle: { color: "#ddd6fe", fontSize: 11.5 },
              splitLine: { show: false },
              axisLabel: { color: "#cfe6ff", fontSize: 11 },
            },
          ],
          series: [
            {
              name: "本批新增",
              type: "bar",
              barMaxWidth: 28,
              data: addedData,
              itemStyle: {
                borderRadius: [5, 5, 0, 0],
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: "#67f3dc" },
                  { offset: 1, color: "#38bdf8" },
                ]),
              },
            },
            {
              name: "累计总量",
              type: "line",
              yAxisIndex: 1,
              smooth: true,
              symbolSize: 8,
              data: totalData,
              lineStyle: { width: 2.5, color: "#a5b4fc" },
              itemStyle: { color: "#c4b5fd" },
              areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: "rgba(165, 180, 252, 0.3)" },
                  { offset: 1, color: "rgba(165, 180, 252, 0)" },
                ]),
              },
            },
          ],
        },
        { notMerge: true }
      );
    },
  },
};
</script>

<style scoped>
.tm-versions-card {
  background: linear-gradient(155deg, rgba(23, 62, 110, 0.92), rgba(14, 41, 78, 0.96));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 14px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-shadow: 0 10px 24px rgba(5, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
}

.ver-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.eyebrow-tag {
  display: inline-block;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #7ef7e6;
  font-weight: 700;
  margin-bottom: 5px;
}

.panel-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #ffffff;
}

.panel-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #bdd7f2;
}

.ver-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ver-chart-wrap {
  background: rgba(19, 53, 96, 0.86);
  border: 1px solid rgba(104, 182, 250, 0.36);
  border-radius: 10px;
  padding: 12px 14px 8px;
}

.ver-chart-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13px;
  color: #eef6ff;
  margin-bottom: 6px;
}

.ver-chart-title small {
  color: #b5d2ef;
  font-size: 12px;
}

.ver-chart-canvas {
  width: 100%;
  height: 200px;
}

.timeline-list {
  display: flex;
  flex-direction: column;
}

.timeline-item {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  gap: 10px;
}

.timeline-rail {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 16px;
}

.timeline-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #60a5fa;
  border: 2px solid #163b69;
  box-shadow: 0 0 0 2px rgba(96, 165, 250, 0.45);
  flex: none;
}

.timeline-item.is-active .timeline-dot {
  background: #67f3dc;
  box-shadow: 0 0 12px rgba(103, 243, 220, 0.85);
}

.timeline-line {
  width: 2px;
  flex: 1;
  margin-top: 4px;
  background: linear-gradient(180deg, rgba(110, 200, 255, 0.55), rgba(110, 200, 255, 0.16));
}

.timeline-card {
  margin-bottom: 10px;
  padding: 12px 15px;
  border-radius: 10px;
  background: rgba(24, 64, 114, 0.8);
  border: 1px solid rgba(104, 178, 246, 0.38);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.2s ease, background 0.2s ease;
}

.timeline-item.is-active .timeline-card {
  border-color: rgba(103, 243, 220, 0.72);
  background: linear-gradient(155deg, rgba(28, 86, 130, 0.9), rgba(20, 62, 102, 0.94));
}

.timeline-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.timeline-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ver-badge {
  font-size: 14px;
  font-weight: 700;
  color: #ffffff;
  font-variant-numeric: tabular-nums;
}

.method-tag,
.latest-tag {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  font-weight: 600;
}

.method-initial {
  background: rgba(148, 163, 184, 0.24);
  color: #e2e8f0;
}
.method-manual {
  background: rgba(96, 165, 250, 0.26);
  color: #dbeafe;
}
.method-auto {
  background: rgba(94, 234, 212, 0.24);
  color: #99f6e4;
}

.latest-tag {
  background: rgba(16, 185, 129, 0.26);
  color: #a7f3d0;
  border: 1px solid rgba(110, 231, 183, 0.55);
}

.ver-time {
  font-size: 12.5px;
  color: #b5d2ef;
  font-variant-numeric: tabular-nums;
}

.timeline-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.timeline-metrics {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  font-size: 13px;
  color: #cbe3fa;
  font-variant-numeric: tabular-nums;
}

.timeline-metrics b {
  color: #ffffff;
}

.accent-teal {
  color: #7ef7e6 !important;
}

.ver-empty {
  padding: 24px 0;
  text-align: center;
  color: #b5d2ef;
}

.ver-pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.page-label {
  font-size: 12.5px;
  color: #cbe3fa;
  font-variant-numeric: tabular-nums;
}
</style>
