<template>
  <div class="board-matrix">
    <p v-if="words.length < 2" class="ui-note">当前筛选下暂无可展示的记录</p>
    <div v-else class="heat" role="table" :aria-label="'中药共现（' + words.join('、') + '）'"
      :style="{ gridTemplateColumns: `3.6em repeat(${words.length - 1}, minmax(0, 1fr))` }">
      <template v-for="cell in cells">
        <span v-if="cell.kind === 'blank'" :key="cell.key" aria-hidden="true"></span>
        <span v-else-if="cell.kind === 'col'" :key="cell.key" class="hh" role="columnheader">{{ cell.text }}</span>
        <span v-else-if="cell.kind === 'row'" :key="cell.key" class="hh row" role="rowheader">{{ cell.text }}</span>
        <button v-else-if="cell.count" :key="cell.key" type="button" class="hc" :data-lv="cell.lv"
          :title="cell.label + ' · 同案 ' + format(cell.count) + ' 次'"
          :aria-pressed="String(isActive('herbs', cell.values))"
          @click="$emit('select', 'herbs', cell.values, cell.label)">{{ format(cell.count) }}</button>
        <span v-else :key="cell.key" class="hc zero" :title="cell.label + ' · 无同案记录'">0</span>
      </template>
    </div>
    <div class="ui-legend heat-legend">
      <span class="ui-muted">相对最高值 {{ format(maximum) }} 次</span>
      <span v-for="(label, i) in legend" :key="label"><i class="ui-sw heat-sw" :data-lv="i + 1"></i>{{ label }}</span>
    </div>
  </div>
</template>

<script>
// 只画下三角：对角线和重复组合没有意义，原版用“—”占位，这里直接留空。
export default {
  props: {
    herbs: { type: Object, required: true },
    isActive: { type: Function, required: true },
  },
  data: () => ({ legend: ["<25%", "25–50%", "50–75%", "≥75%"] }),
  computed: {
    words() {
      return this.herbs.words || [];
    },
    maximum() {
      return Math.max(1, ...this.herbs.counts.flat());
    },
    cells() {
      const { words } = this;
      const cols = words.slice(0, -1);
      const out = [{ kind: "blank", key: "corner" }];
      cols.forEach((word) => out.push({ kind: "col", key: "c" + word, text: word }));
      words.slice(1).forEach((row, r) => {
        const i = r + 1;
        out.push({ kind: "row", key: "r" + row, text: row });
        cols.forEach((col, j) => {
          const key = i + ":" + j;
          if (j >= i) return out.push({ kind: "blank", key });
          const count = this.herbs.counts[i][j];
          const q = count / this.maximum;
          out.push({
            kind: "cell", key, count, label: row + " ＋ " + col, values: [row, col],
            lv: q >= 0.75 ? 4 : q >= 0.5 ? 3 : q >= 0.25 ? 2 : 1,
          });
        });
      });
      return out;
    },
  },
  methods: {
    format: (n) => n.toLocaleString("zh-CN"),
  },
};
</script>

<style scoped>
.board-matrix { display: flex; flex-direction: column; flex: 1; min-width: 0; min-height: 0; }
.heat { display: grid; gap: 3px; grid-template-rows: minmax(18px, auto); grid-auto-rows: minmax(var(--matrix-row, 27px), auto); }
.hh { font-size: 12px; color: var(--text2); text-align: center; align-self: center; }
.hh.row { text-align: right; padding-right: 8px; }
.hc {
  display: grid; place-items: center; margin: 0; padding: 0; border-radius: 6px;
  border: 1px solid var(--line); font: 500 12.5px var(--mono); font-variant-numeric: tabular-nums;
  cursor: pointer; transition: box-shadow .15s, transform .15s;
}
/* 液态玻璃：同一本草绿按档位取不同浓度，与方剂构成的瓷砖质感一致 */
.hc[data-lv], .heat-sw[data-lv] {
  background: linear-gradient(155deg, color-mix(in oklab, var(--h4) var(--lvp), transparent), color-mix(in oklab, var(--h4) calc(var(--lvp) * .68), transparent));
  border-color: color-mix(in oklab, var(--h4) calc(var(--lvp) + 18%), transparent);
  box-shadow: inset 0 1px 0 var(--hi2);
}
[data-lv="1"] { --lvp: 16%; }
[data-lv="2"] { --lvp: 34%; }
[data-lv="3"] { --lvp: 54%; }
[data-lv="4"] { --lvp: 90%; }
.hc[data-lv="1"] { color: var(--text2); }
.hc[data-lv="2"], .hc[data-lv="3"] { color: var(--h-ink); }
.hc[data-lv="3"] { font-weight: 600; }
.hc[data-lv="4"] { color: var(--h4-ink); font-weight: 600; text-shadow: 0 1px 1px color-mix(in oklab, var(--h4) 60%, transparent); box-shadow: inset 0 1px 0 var(--hi2), 0 0 calc(14px * var(--glowk)) var(--h3); }
.heat-sw[data-lv] { border: 1px solid; box-sizing: border-box; }
button.hc:hover { box-shadow: 0 0 0 2px var(--accent-ring); }
button.hc[aria-pressed="true"] { outline: 2px solid var(--accent); outline-offset: 1px; }
.hc.zero { background: var(--inset); color: var(--muted); cursor: default; }
.heat-legend { padding-top: 8px; font-size: 11.5px; }
</style>
