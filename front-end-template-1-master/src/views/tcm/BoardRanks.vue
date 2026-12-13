<template>
  <div class="ui-bars ranks" :style="{ '--lw': labelWidth, '--vw': valueWidth }">
    <p v-if="!items.length" class="ui-note">当前筛选下暂无可展示的记录</p>
    <button v-for="item in items" :key="item.key" type="button" class="ui-bar" :disabled="!item.count"
      :aria-pressed="String(active === item.key)" :title="item.label + ' · ' + item.value + (item.unit || '')"
      @click="$emit('choose', { type, values: [item.key], label: item.label })">
      <span>{{ item.label }}</span>
      <span class="ui-rail"><em class="ui-fill" :style="fill(item)"></em></span>
      <span class="ui-v">{{ item.value }}<small v-if="item.unit">{{ item.unit }}</small></span>
    </button>
  </div>
</template>

<script>
export default {
  props: {
    type: { type: String, required: true },
    // { key, label, count, value, unit, color }；color 为 CSS 变量名（如 "p3"），缺省用单色 --q
    items: { type: Array, required: true },
    ceiling: { type: Number, required: true },
    active: { type: String, default: "" },
    labelWidth: { type: String, default: "4.5em" },
    valueWidth: { type: String, default: "4.6em" },
  },
  methods: {
    fill(item) {
      const c = item.color || "q";
      return {
        width: Math.min(100, (100 * item.count) / this.ceiling) + "%",
        "--c": `var(--${c})`,
        "--c2": `var(--${c}a)`,
      };
    },
  },
};
</script>

<style scoped>
.ranks { gap: 5px; }
.ranks .ui-bar { padding-block: 4px; }
</style>
