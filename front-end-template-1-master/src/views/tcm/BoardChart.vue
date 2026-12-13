<template>
  <div class="chart-root" :aria-label="label">
    <div ref="chart" class="chart-surface"></div>
    <p v-if="!options" class="empty">当前筛选下暂无可绘制的数据</p>
  </div>
</template>

<script>
import * as echarts from "echarts";

export default {
  props: { options: { type: Object, default: null }, label: { type: String, required: true } },
  watch: { options: "draw" },
  mounted() {
    this.chart = echarts.init(this.$refs.chart, null, { renderer: "canvas" });
    this.chart.on("click", ({ data }) => {
      if (data && data.choice) this.$emit("choose", data.choice);
    });
    this.sizeObserver = new ResizeObserver(() => this.chart.resize());
    this.sizeObserver.observe(this.$refs.chart);
    this.draw();
  },
  beforeDestroy() {
    this.sizeObserver.disconnect();
    this.chart.dispose();
  },
  methods: {
    draw() {
      if (!this.chart) return;
      if (this.options) this.chart.setOption(this.options, { notMerge: true });
      else this.chart.clear();
    },
  },
};
</script>

<style scoped>
.chart-root { position: relative; height: 220px; min-width: 0; width: 100%; }
.chart-surface { position: absolute; inset: 0; }
.empty { position: absolute; inset: 0; display: grid; place-items: center; margin: 0; color: var(--muted); font-size: 12px; }
</style>
