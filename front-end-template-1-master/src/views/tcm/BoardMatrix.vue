<template>
  <div class="board-matrix">
    <div v-if="table.columns.length" class="matrix-scroll">
      <table class="heat-table" :aria-label="table.title">
        <thead><tr><th scope="col">{{ table.corner }}</th>
          <th v-for="word in table.columns" :key="word" scope="col">{{ word }}</th></tr></thead>
        <tbody>
          <tr v-for="(name, i) in table.rows" :key="name">
            <th scope="row">{{ name }}</th>
            <td v-for="(cell, j) in table.cells[i]" :key="j" :data-heat="cell.level">
              <button v-if="cell.count" type="button" :title="cell.tip"
                :aria-pressed="isActive(table.key, cell.values)"
                @click="$emit('select', table.key, cell.values, cell.label)">{{ cell.text }}</button>
              <span v-else :title="cell.tip">{{ cell.text }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-else class="heat-empty">当前筛选下暂无可展示的记录</p>
    <div class="heat-legend">
      <span v-for="(label, i) in table.legend" :key="label"><i :data-heat="heatLevels[i]"></i>{{ label }}</span>
      <span><i data-heat="missing"></i>无数据 / 不适用</span>
    </div>
  </div>
</template>

<script>
export default {
  props: {
    table: {type:Object, required:true},
    heatLevels: {type:Array, required:true},
    isActive: {type:Function, required:true},
  },
};
</script>

<style scoped>
.board-matrix { display:flex; flex-direction:column; flex:1; min-width:0; }
.matrix-scroll { overflow:auto; }
.heat-empty {font-size:12px;color:#bedaef;padding:7px}
.heat-table button {cursor:pointer}
.heat-table { border-collapse: separate; border-spacing: 4px; table-layout: fixed; width: 100%; font-size: 11px; text-align: center; margin-top: 7px; }
.heat-table th { height: 23px; letter-spacing: -.025em; color: #d1eaff; font-weight: 500; overflow-wrap: anywhere; }
.heat-table td { height: 28px; font-weight: 700; }
.heat-table button, .heat-table span { display: block; width: 100%; padding: 0; }
.heat-table button { border: 0; border-radius: inherit; min-height: 27px; color: inherit; background: transparent; }
.heat-table button:hover:enabled, .heat-table button[aria-pressed="true"] { background: #69cffa27; outline: 1px solid currentColor; }
[data-heat] {
  --heat-top: #243247; --heat-bottom: #182336; --heat-ink: #becfe2; --heat-border: #445672;
  background: linear-gradient(150deg, var(--heat-top), var(--heat-bottom));
  color: var(--heat-ink); border: 1px solid var(--heat-border); border-radius: 4px;
  box-shadow: inset 0 1px #ffffff20, 0 1px 3px #020b1685;
}
[data-heat="low"] { --heat-top: #5b4c8e; --heat-bottom: #3d3168; --heat-ink: #f5f0ff; --heat-border: #8a79bb; }
[data-heat="medium"] { --heat-top: #3278b6; --heat-bottom: #24588f; --heat-ink: #f1f7ff; --heat-border: #7bb4e9; }
[data-heat="high"] { --heat-top: #66dfe0; --heat-bottom: #3aafb9; --heat-ink: #052433; --heat-border: #98edf7; }
[data-heat="peak"] { --heat-top: #e7fbff; --heat-bottom: #91def5; --heat-ink: #092135; --heat-border: #ccecf7; }
[data-heat="missing"] { background: repeating-linear-gradient(135deg, #1a2738 0 3px, #121d2d 3px 7px); box-shadow: none; color: #7e94ae; }
.heat-legend { display: flex; gap: 5px 9px; flex-wrap: wrap; color: #bcdaef; font-size: 10px; margin: 7px 0 1px; }
.heat-legend span { display: flex; align-items: center; gap: 4px; }
.heat-legend i { display: inline-block; width: 12px; height: 8px; }
.matrix-scroll{flex:1;display:grid}
.heat-table,.heat-table button{font-size:var(--reading)}
.heat-table td,.heat-table button{min-height:34px;height:100%}
.heat-table td{height:auto}
.heat-table th{height:32px}
@media(min-width:1081px) and (min-height:640px) and (max-height:800px) {
  .heat-table {border-spacing:2px}
  .heat-table th,.heat-table td,.heat-table button {line-height:1.1}
  .heat-legend {margin-top:1px}
}
@media(max-width:560px){.heat-table{border-spacing:3px}}
@media(min-width:1081px) and (min-height:640px) {
  .board-matrix,.matrix-scroll {min-height:0}
  .heat-table {margin-top:0;border-spacing:3px;font-size:var(--caption)}
  .heat-table th,.heat-table td,.heat-table button {min-height:0;height:auto;font-size:var(--caption)}
  .heat-table button {height:100%}
  .heat-legend {margin-top:3px}
}
</style>
