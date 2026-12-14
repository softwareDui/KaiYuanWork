<template>
  <div>
    <p v-if="!items.length" class="ui-note">当前筛选下暂无可展示的记录</p>
    <div ref="plot" v-show="items.length" class="treemap" :class="{ 'label-grid': useLabelGrid }">
      <button v-for="tile in tiles" :key="tile.name" type="button" class="tile"
        :style="useLabelGrid ? tile.colors : { ...tile.bounds, ...tile.colors }"
        :title="tile.description" :aria-label="tile.description" :aria-pressed="String(active === tile.name)"
        @click="$emit('choose', { type: 'formula', values: [tile.name], label: tile.name })">
        <span class="tile-name">{{ tile.name }}</span>
        <span v-if="useLabelGrid || tile.hasCountSpace" class="tile-count">{{ format(tile.count) }}</span>
      </button>
    </div>
  </div>
</template>

<script>
import { syndromeToken } from "@/theme/syndrome";

const formatNumber = new Intl.NumberFormat("zh-CN");
const RAMP_STOPS = 6;

// t ∈ [0,1]，在相邻两个 --fN 色标之间做 oklab 插值。
function rampColor(t) {
  const x = t * (RAMP_STOPS - 1);
  const i = Math.min(RAMP_STOPS - 2, Math.floor(x));
  const share = Math.round((1 - (x - i)) * 100);
  return `color-mix(in oklab, var(--f${i + 1}) ${share}%, var(--f${i + 2}))`;
}

// 返回每个方剂的矩形位置和尺寸，占绘图区的百分比。
function squarify(values, x, y, w, h) {
  const total = values.reduce((a, b) => a + b, 0) || 1;
  let rest = values.map((value) => (value / total) * w * h);
  const out = [];
  const worst = (row, side) => {
    const sum = row.reduce((a, b) => a + b, 0);
    return Math.max(...row.map((value) => Math.max((side * side * value) / (sum * sum), (sum * sum) / (side * side * value))));
  };
  while (rest.length) {
    const side = Math.min(w, h);
    const row = [rest[0]];
    let i = 1;
    while (i < rest.length && worst([...row, rest[i]], side) <= worst(row, side)) row.push(rest[i++]);
    const sum = row.reduce((a, b) => a + b, 0);
    if (w >= h) {
      const columnWidth = sum / h;
      let top = y;
      row.forEach((value) => { out.push([x, top, columnWidth, value / columnWidth]); top += value / columnWidth; });
      x += columnWidth;
      w -= columnWidth;
    } else {
      const rowHeight = sum / w;
      let left = x;
      row.forEach((value) => { out.push([left, y, value / rowHeight, rowHeight]); left += value / rowHeight; });
      y += rowHeight;
      h -= rowHeight;
    }
    rest = rest.slice(i);
  }
  return out;
}

export default {
  props: {
    items: { type: Array, required: true },
    syndromes: { type: Map, required: true },
    active: { type: String, default: "" },
  },
  data: () => ({ plotWidth: 0, plotHeight: 0 }),
  computed: {
    tiles() {
      const rects = squarify(this.items.map(([, count]) => count), 0, 0, 100, 100);
      return this.items.map(([name, count], index) => {
        const [x, y, w, h] = rects[index];
        const syndrome = this.syndromes.get(name);
        const color = syndromeToken(syndrome);
        const tinted = color !== "n2";
        const ramp = rampColor(this.items.length > 1 ? index / (this.items.length - 1) : 0);
        // 扣除瓷砖间距、边框和内边距，优先给完整名称留出空间。
        const charactersPerLine = Math.floor((w * this.plotWidth / 100 - 14) / 12);
        const nameHeight = charactersPerLine > 0 ? Math.ceil(Array.from(name).length / charactersPerLine) * 14 : Infinity;
        const innerHeight = h * this.plotHeight / 100 - 12;
        return {
          name, count,
          description: `${name} · ${this.format(count)} 条${syndrome ? ` · 最常对应 ${syndrome}` : ""}`,
          hasNameSpace: innerHeight >= nameHeight,
          hasCountSpace: innerHeight >= nameHeight + 14,
          bounds: {
            left: `calc(${x}% + 2px)`, top: `calc(${y}% + 2px)`,
            width: `calc(${w}% - 4px)`, height: `calc(${h}% - 4px)`,
          },
          // 底色按医案数排名取暖→冷阶梯（与面积同向编码数量）；有对应证型的方剂在左侧加一条证型色标记。
          colors: {
            background: `linear-gradient(155deg, color-mix(in oklab, ${ramp} 52%, transparent), color-mix(in oklab, ${ramp} 22%, transparent))`,
            borderColor: `color-mix(in oklab, ${ramp} 70%, transparent)`,
            ...(tinted ? { "--tile-c": `var(--${color})` } : {}),
          },
        };
      });
    },
    useLabelGrid() { return this.tiles.some((tile) => !tile.hasNameSpace); },
  },
  mounted() {
    const plot = this.$refs.plot;
    this.plotSizeObserver = new ResizeObserver(([entry]) => {
      this.plotWidth = entry.contentRect.width;
      this.plotHeight = entry.contentRect.height;
    });
    this.plotSizeObserver.observe(plot);
  },
  beforeDestroy() { this.plotSizeObserver.disconnect(); },
  methods: {
    format: (count) => formatNumber.format(count),
  },
};
</script>

<style scoped>
.treemap { position: relative; height: var(--treemap-h, 220px); margin: -2px; }
.tile {
  position: absolute; display: flex; flex-direction: column; align-items: flex-start; gap: 1px;
  margin: 0; padding: 3px 4px; border: 1px solid; border-radius: 8px;
  box-shadow: inset 0 1px 0 var(--hi2), inset 4px 0 0 var(--tile-c, transparent); color: var(--text); text-align: left; cursor: pointer;
}
.tile:hover { box-shadow: inset 0 1px 0 var(--hi2), inset 4px 0 0 var(--tile-c, transparent), 0 0 0 2px var(--accent-ring); }
.tile[aria-pressed="true"] { outline: 2px solid var(--accent); outline-offset: 1px; }
.tile-name { max-width: 100%; font-size: 11.5px; line-height: 14px; font-weight: 600; overflow-wrap: anywhere; }
.tile-count { font: 500 11px/13px var(--mono); color: var(--text2); }
.treemap.label-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px; overflow: auto; }
.label-grid .tile { position: relative; min-width: 0; }
</style>
