<template>
  <p v-if="!items.length" class="ui-note">当前筛选下暂无可展示的记录</p>
  <div v-else class="rank-chart" :style="{ '--rank-axis-width': axisWidth }">
    <div class="rank-grid" aria-hidden="true">
      <span v-for="tick in ticks" :key="tick" class="rank-tick"><span class="ui-mono">{{ format(tick) }}</span></span>
    </div>
    <ul class="ranks" :style="{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }">
      <li v-for="[label, count] in items" :key="label">
        <button type="button" class="rank-column" :disabled="!count" :aria-pressed="String(active === label)"
          :aria-label="`${label}，${format(count)} 条医案`" :title="`${label} · ${format(count)} 条医案`"
          @click="$emit('choose', { type, values: [label], label })">
          <span class="rank-plot" :style="{ '--rank-value': (100 * count / axisLimit) + '%' }" aria-hidden="true">
            <span class="rank-bar"></span>
            <span class="rank-count ui-mono">{{ format(count) }}</span>
          </span>
          <span class="rank-label">{{ label }}</span>
        </button>
      </li>
    </ul>
  </div>
</template>

<script>
const numberFormat = new Intl.NumberFormat("zh-CN");
const AXIS_INTERVALS = 3;

export default {
  props: {
    type: { type: String, required: true },
    items: { type: Array, required: true },
    active: { type: String, default: "" },
  },
  computed: {
    axisStep() {
      const highest = Math.max(1, ...this.items.map(([, count]) => count));
      // 留出柱顶数字的空间，并把刻度取整到常用数值。
      const target = Math.max(1, highest * 1.09 / AXIS_INTERVALS);
      const magnitude = 10 ** Math.floor(Math.log10(target));
      const step = [1, 2, 2.5, 5, 10].find((factor) => factor * magnitude >= target);
      return Math.ceil(step * magnitude);
    },
    axisLimit() { return this.axisStep * AXIS_INTERVALS; },
    axisWidth() { return `${Math.max(3, this.format(this.axisLimit).length) + 1}ch`; },
    ticks() {
      return Array.from({ length: AXIS_INTERVALS + 1 }, (_, index) => (AXIS_INTERVALS - index) * this.axisStep);
    },
  },
  methods: {
    format: (count) => numberFormat.format(count),
  },
};
</script>

<style scoped>
.rank-chart { position: relative; margin: 14px 0 0 var(--rank-axis-width); }
.rank-grid {
  position: absolute; inset: 0 0 auto;
  display: flex; flex-direction: column; justify-content: space-between;
  height: var(--rank-plot-height, 112px); border-left: 1px solid var(--line2); pointer-events: none;
}
.rank-tick { position: relative; height: 0; border-top: 1px solid var(--line); }
.rank-tick:last-child { border-color: var(--line2); }
.rank-tick > span {
  position: absolute; right: calc(100% + 5px); top: 0; transform: translateY(-55%);
  color: var(--muted); font-size: 11px; white-space: nowrap;
}
.ranks { position: relative; display: grid; list-style: none; margin: 0; padding: 0; }
.ranks li { min-width: 0; }
.rank-column {
  display: grid; grid-template-rows: var(--rank-plot-height, 112px) auto; align-content: start;
  width: 100%; height: 100%; padding: 0; border: 0; border-radius: 4px;
  background: transparent; color: var(--text2); font: inherit; text-align: center; cursor: pointer;
}
.rank-column:hover:not(:disabled) { background: var(--row-h); }
.rank-column[aria-pressed="true"] { background: var(--accent-soft); color: var(--accent-text); }
.rank-column:disabled { cursor: default; }
.rank-plot { position: relative; }
.rank-bar {
  position: absolute; bottom: 0; left: 50%; transform: translateX(-50%);
  height: var(--rank-value); width: 60%; max-width: 28px; border-radius: 3px 3px 0 0;
  background: var(--h4);
}
.rank-column[aria-pressed="true"] .rank-bar { background: var(--accent); }
.rank-count {
  position: absolute; bottom: calc(var(--rank-value) + 2px); left: 50%; transform: translateX(-50%);
  color: var(--text); font-size: 11px; font-weight: 600; white-space: nowrap;
}
.rank-label { padding: 5px 1px 0; font-size: 11.5px; line-height: 1.25; overflow-wrap: anywhere; }
</style>
