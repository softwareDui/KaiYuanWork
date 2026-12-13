<template>
  <section class="ui-card tm-versions-card" aria-label="入库版本与批次时间轴">
    <header class="ui-ch">
      <h2>采集批次与版本管理</h2>
      <div class="r">
        <button v-if="isPinned" type="button" class="ui-btn sm" @click="$emit('reset-latest')">回到最新版本</button>
        <router-link :to="{ name: 'GroupCompare', query: { mode: 'batches' } }" class="ui-btn sm">对比采集批次 ↗</router-link>
      </div>
    </header>

    <div v-if="!versions.length" class="ui-sub ver-empty">暂无已提交的采集批次记录</div>

    <template v-else>
      <!-- 累计入库趋势（单轴） -->
      <div class="ver-chart-title">
        <span class="ui-lbl">累计入库 · 共 {{ versions.length }} 个版本</span>
        <span class="ui-sub">悬停查看每批新增</span>
      </div>
      <div ref="chart" class="ver-chart-canvas" role="img" :aria-label="chartLabel"></div>

      <!-- 版本列表：默认三行，展开后分页 -->
      <div class="ver-list">
        <article v-for="v in shownVersions" :key="v.versionId" :class="['ver-row', { on: isViewing(v) }]">
          <b class="ui-mono ver-id">V{{ v.versionId }}</b>
          <span v-if="v.versionId === latestVersionId" class="ui-badge acc">最新</span>
          <span class="ui-badge">{{ methodLabel(v.method) }}</span>
          <span class="ui-sub ui-mono ver-num">+{{ formatNum(v.inserted) }} · 累计 {{ formatNum(v.total) }}</span>
          <span class="ui-sub ui-mono ver-time" :title="formatTime(v.completedAt)">{{ shortTime(v.completedAt) }}</span>
          <span class="ver-acts">
            <button
              v-if="previousVersionId(v)"
              type="button"
              class="ui-btn sm ghost"
              :aria-pressed="String(activeVersionId === v.versionId && isBatchDiffActive(v))"
              :title="'只看 V' + v.versionId + ' 这一批新增的医案'"
              @click="$emit('view-batch-added', { version: v, prevVersionId: previousVersionId(v) })"
            >本批新增</button>
            <button type="button" :class="['ui-btn', 'sm', { pri: isViewing(v) }]" @click="$emit('select-version', v)">
              {{ isViewing(v) ? "当前查看" : "切换" }}
            </button>
          </span>
        </article>
      </div>

      <div class="ver-foot ui-push">
        <button v-if="versions.length > COLLAPSED" type="button" class="ui-btn ghost sm" @click="toggleExpanded">
          {{ expanded ? "收起" : "展开全部 " + versions.length + " 个版本 ↓" }}
        </button>
        <span v-if="expanded && totalPages > 1" class="ver-pages">
          <button type="button" class="ui-btn sm" :disabled="page <= 1" @click="page--">‹</button>
          <span class="ui-sub ui-mono">{{ page }} / {{ totalPages }}</span>
          <button type="button" class="ui-btn sm" :disabled="page >= totalPages" @click="page++">›</button>
        </span>
      </div>
    </template>
  </section>
</template>

<script>
import * as echarts from "echarts";
import { formatTime, methodLabel } from "./meta";
import { theme } from "@/theme";
import { readTokens, alpha, tooltipStyle } from "@/theme/chart";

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
      expanded: false,
      COLLAPSED: 3,
      theme,
    };
  },
  computed: {
    totalPages() {
      return Math.max(1, Math.ceil(this.versions.length / this.pageSize));
    },
    shownVersions() {
      if (this.expanded) return this.pagedVersions;
      const head = this.versions.slice(0, this.COLLAPSED);
      const viewing = this.versions.find((v) => v.versionId === this.activeVersionId);
      // 正在查看的旧版本不在前三行时，替换最后一行，保证它始终可见
      if (viewing && !head.includes(viewing)) return [...head.slice(0, this.COLLAPSED - 1), viewing];
      return head;
    },
    chartLabel() {
      const first = this.versions[this.versions.length - 1];
      const last = this.versions[0];
      if (!first || !last) return "累计入库趋势";
      return `累计入库从 V${first.versionId} 的 ${this.formatNum(first.total)} 条增长到 V${last.versionId} 的 ${this.formatNum(last.total)} 条`;
    },
    pagedVersions() {
      const start = (this.page - 1) * this.pageSize;
      return this.versions.slice(start, start + this.pageSize);
    },
  },
  watch: {
    "theme.mode"() {
      this.$nextTick(this.drawChart);
    },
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
    isViewing(v) {
      return this.activeVersionId === v.versionId && !this.activeAfterVersionId;
    },
    shortTime(iso) {
      return iso ? String(iso).slice(5, 16).replace("T", " ") : "—";
    },
    toggleExpanded() {
      this.expanded = !this.expanded;
      this.page = 1;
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
      const t = readTokens(this.$el);
      const last = chronological.length - 1;
      // 只用一条纵轴：累计总量（从 0 起）；每批新增放在提示框和下方版本列表里，避免双轴误读。
      this.chart.setOption(
        {
          backgroundColor: "transparent",
          tooltip: {
            ...tooltipStyle(t),
            trigger: "axis",
            formatter: ([p]) => {
              const v = chronological[p.dataIndex];
              return `${p.name}\n累计 ${this.formatNum(v.total)} 条\n本批新增 +${this.formatNum(v.inserted)} 条`;
            },
          },
          grid: { left: 52, right: 18, top: 16, bottom: 26 },
          xAxis: {
            type: "category",
            data: xLabels,
            boundaryGap: false,
            axisLine: { lineStyle: { color: alpha(t.line2) } },
            axisTick: { show: false },
            axisLabel: { color: t.muted, fontSize: 11, fontFamily: t.mono },
          },
          yAxis: {
            type: "value",
            min: 0,
            splitNumber: 3,
            splitLine: { lineStyle: { color: alpha(t.line), type: "dashed" } },
            axisLabel: { color: t.muted, fontSize: 10.5, fontFamily: t.mono,
              formatter: (n) => (n >= 1000 ? n / 1000 + "k" : n) },
          },
          series: [
            {
              name: "累计总量",
              type: "line",
              data: chronological.map((v, i) => ({
                value: v.total,
                symbolSize: i === last ? 9 : 6,
                itemStyle: i === last ? { color: t.accent, borderColor: t.popover, borderWidth: 2 } : undefined,
              })),
              symbol: "circle",
              lineStyle: { width: 2, color: t.q },
              itemStyle: { color: t.popover, borderColor: t.q, borderWidth: 2 },
              areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: alpha(t.q, 0.28) },
                  { offset: 1, color: alpha(t.q, 0) },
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
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tm-versions-card .ui-ch {
  margin-bottom: 0;
}

.ver-chart-title {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.ver-chart-title .ui-lbl {
  margin: 0;
}

.ver-chart-canvas {
  width: 100%;
  height: 190px;
}

.ver-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ver-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 46px;
  padding: 6px 8px 6px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--inset);
}

.ver-row.on {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.ver-id {
  font-size: 14px;
  min-width: 2.6em;
}

.ver-row.on .ver-id {
  color: var(--accent-text);
}

.ver-num {
  white-space: nowrap;
}

.ver-time {
  white-space: nowrap;
}

.ver-acts {
  margin-left: auto;
  display: flex;
  gap: 4px;
}

.ver-acts .ui-btn[aria-pressed="true"] {
  background: var(--accent-soft);
  color: var(--accent-text);
}

.ver-foot {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 30px;
}

.ver-pages {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 6px;
}

.ver-empty {
  padding: 24px 0;
  text-align: center;
}

@media (max-width: 1500px) {
  .ver-time {
    display: none;
  }
}
</style>
