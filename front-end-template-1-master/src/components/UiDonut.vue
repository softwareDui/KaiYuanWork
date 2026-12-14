<template>
  <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true" class="ui-donut">
    <defs>
      <!-- 弧线自起点（顶部）的满色向末端略微变浅，与图表的玻璃渐变呼应；状态色本身保持实色以便辨认。 -->
      <linearGradient :id="gid" gradientUnits="userSpaceOnUse" :x1="c" y1="0" :x2="c" :y2="size">
        <stop offset="0" :style="{ stopColor: color }" />
        <stop offset="1" :style="{ stopColor: `color-mix(in oklab, ${color} 62%, var(--hi))` }" />
      </linearGradient>
    </defs>
    <circle :cx="c" :cy="c" :r="r" fill="none" :stroke-width="width" :style="{ stroke: `color-mix(in oklab, ${color} 14%, var(--rail))` }" />
    <circle :cx="c" :cy="c" :r="r" fill="none" :stroke-width="width" stroke-linecap="round"
      :stroke-dasharray="`${arc} ${length}`" :transform="`rotate(-90 ${c} ${c})`"
      :style="{ stroke: `url(#${gid})`, filter: `drop-shadow(0 0 calc(4px * var(--glowk)) ${color})` }" />
    <text :x="c" :y="c + 4 - (sub ? 6 : 0)" text-anchor="middle" :style="{ fontSize: (size < 70 ? 12 : 15) + 'px' }">{{ label }}<tspan v-if="sub" :x="c" dy="14" class="sub">{{ sub }}</tspan></text>
  </svg>
</template>

<script>
export default {
  props: {
    value: { type: Number, required: true }, // 0–100
    color: { type: String, default: "var(--accent)" },
    size: { type: Number, default: 64 },
    width: { type: Number, default: 6 },
    label: { type: String, default: "" },
    sub: { type: String, default: "" },
  },
  computed: {
    gid() { return "ui-donut-g" + this._uid; },
    c() { return this.size / 2; },
    r() { return (this.size - this.width) / 2; },
    length() { return 2 * Math.PI * this.r; },
    arc() { return (this.length * Math.max(0, Math.min(100, this.value))) / 100; },
  },
};
</script>

<style scoped>
.ui-donut { flex: none; }
text { font-family: var(--mono); font-weight: 600; fill: var(--text); }
.sub { font-family: var(--sans); font-size: 9px; font-weight: 400; fill: var(--muted); }
</style>
