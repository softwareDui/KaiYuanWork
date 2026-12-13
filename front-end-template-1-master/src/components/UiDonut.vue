<template>
  <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true" class="ui-donut">
    <circle :cx="c" :cy="c" :r="r" fill="none" :stroke-width="width" style="stroke: var(--rail)" />
    <circle :cx="c" :cy="c" :r="r" fill="none" :stroke-width="width" stroke-linecap="round"
      :stroke-dasharray="`${arc} ${length}`" :transform="`rotate(-90 ${c} ${c})`"
      :style="{ stroke: color, filter: `drop-shadow(0 0 calc(4px * var(--glowk)) ${color})` }" />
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
