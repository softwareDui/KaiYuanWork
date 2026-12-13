<template>
  <div class="treemap-wrap">
    <p v-if="!items.length" class="ui-note">当前筛选下暂无可展示的记录</p>
    <div v-else class="treemap">
      <button v-for="tile in tiles" :key="tile.name" type="button" class="tile" :style="tile.style"
        :title="tile.name + ' · ' + format(tile.value) + ' 条' + (tile.syndrome ? ' · 最常对应 ' + tile.syndrome : '')"
        :aria-pressed="String(active === tile.name)" @click="$emit('choose', { type: 'formula', values: [tile.name], label: tile.name })">
        <span class="name">{{ tile.name }}</span>
        <span class="val">{{ format(tile.value) }}</span>
      </button>
    </div>
    <div v-if="keys.length" class="ui-sub key" title="按桑基图中该方剂最常对应的证型着色；未进入桑基图的方剂为灰色">
      <span class="sws"><i v-for="s in keys" :key="s" class="ui-sw" :style="{ '--c': synVar(s), borderRadius: '2px' }" :title="s"></i></span>
      颜色 = 最常对应的证型
    </div>
  </div>
</template>

<script>
import { syndromeSlot, syndromeVar } from "@/theme/syndrome";

// 方形化矩形树图（squarify）：返回以百分比表示的 [x, y, w, h]。
function squarify(values, x, y, w, h) {
  const total = values.reduce((a, b) => a + b, 0) || 1;
  let rest = values.map((v) => (v / total) * w * h);
  const out = [];
  const worst = (row, side) => {
    const s = row.reduce((a, b) => a + b, 0);
    return Math.max(...row.map((r) => Math.max((side * side * r) / (s * s), (s * s) / (side * side * r))));
  };
  while (rest.length) {
    const side = Math.min(w, h);
    const row = [rest[0]];
    let i = 1;
    while (i < rest.length && worst([...row, rest[i]], side) <= worst(row, side)) row.push(rest[i++]);
    const s = row.reduce((a, b) => a + b, 0);
    if (w >= h) {
      const cw = s / h;
      let yy = y;
      row.forEach((r) => { out.push([x, yy, cw, r / cw]); yy += r / cw; });
      x += cw; w -= cw;
    } else {
      const rh = s / w;
      let xx = x;
      row.forEach((r) => { out.push([xx, y, r / rh, rh]); xx += r / rh; });
      y += rh; h -= rh;
    }
    rest = rest.slice(i);
  }
  return out;
}

export default {
  props: {
    items: { type: Array, required: true }, // [[方剂, 医案数], ...]
    syndromes: { type: Map, required: true }, // 方剂 → 证型
    active: { type: String, default: "" },
  },
  computed: {
    tiles() {
      const rects = squarify(this.items.map(([, v]) => v), 0, 0, 100, 100);
      return this.items.map(([name, value], i) => {
        const [x, y, w, h] = rects[i];
        const syndrome = this.syndromes.get(name) || "";
        const slot = syndromeSlot(syndrome);
        const c = slot ? `p${slot}` : "n2";
        return {
          name, value, syndrome,
          style: {
            left: `calc(${x}% + 2px)`, top: `calc(${y}% + 2px)`,
            width: `calc(${w}% - 4px)`, height: `calc(${h}% - 4px)`,
            background: `linear-gradient(155deg, var(--${c}a), var(--${slot ? c + "d" : "n2b"}))`,
            borderColor: slot ? `var(--${c}c)` : "var(--line2)",
          },
        };
      });
    },
    keys() {
      const seen = [];
      this.tiles.forEach((t) => { if (t.syndrome && syndromeSlot(t.syndrome) && !seen.includes(t.syndrome)) seen.push(t.syndrome); });
      return seen;
    },
  },
  methods: {
    synVar: (name) => syndromeVar(name),
    format: (n) => n.toLocaleString("zh-CN"),
  },
};
</script>

<style scoped>
.treemap-wrap { display: flex; flex-direction: column; min-height: 0; }
.treemap { position: relative; height: var(--treemap-h, 220px); margin: -2px; }
.tile {
  position: absolute; display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
  margin: 0; padding: 7px 8px; overflow: hidden; border: 1px solid; border-radius: 8px;
  box-shadow: inset 0 1px 0 var(--hi2); color: var(--text); text-align: left; cursor: pointer;
  container-type: size; transition: box-shadow .15s, filter .15s;
}
.tile:hover { box-shadow: inset 0 1px 0 var(--hi2), 0 0 0 2px var(--accent-ring); }
.tile[aria-pressed="true"] { outline: 2px solid var(--accent); outline-offset: 1px; }
.name { max-width: 100%; font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.val { font: 500 11.5px var(--mono); color: var(--text2); }
@container (max-height: 50px) { .val { display: none; } }
@container (max-height: 32px) { .name { display: none; } }
@container (max-width: 40px) { .name, .val { display: none; } }
.key { display: flex; align-items: center; gap: 6px; margin-top: 10px; }
.sws { display: inline-flex; gap: 2px; }
</style>
