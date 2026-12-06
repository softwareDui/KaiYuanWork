<template>
  <div class="ranks">
    <p v-if="!items.length">当前筛选下暂无可展示的记录</p>
    <button v-for="item in items" :key="item.key" type="button" :disabled="!item.count"
      :aria-pressed="active === item.key" :title="item.label + ' · ' + item.display"
      @click="$emit('choose', { type, values: [item.key], label: item.label })">
      <span>{{ item.label }}</span>
      <span class="track"><i :style="{ width: (100 * item.count / ceiling) + '%' }"></i></span>
      <strong>{{ item.display }}</strong>
    </button>
  </div>
</template>

<script>
export default {
  props: {
    type: { type: String, required: true },
    items: { type: Array, required: true },
    ceiling: { type: Number, required: true },
    active: { type: String, default: "" },
  },
};
</script>

<style scoped>
.ranks { margin-top: 8px; color: #c9e2f7; font-size: 12px; }
button {
  display: grid; grid-template-columns: minmax(55px, 34%) minmax(0, 1fr) auto;
  align-items: center; text-align: left; gap: 6px; color: #e5f3ff; background: none;
  border: 0; border-radius: 3px; width: 100%; min-height: 30px; padding: 3px 0; cursor: pointer;
}
button > span:first-child { overflow-wrap: anywhere; }
button[aria-pressed="true"], button:hover:enabled { background: #3159866b; }
button:disabled { cursor: default; }
button:focus-visible { outline: 1px solid #9af4ff; }
.track { height: 6px; border-radius: 6px; background: #244b6a; }
i {
  display: block; height: 100%; border-radius: inherit;
  background: linear-gradient(90deg, #5374df, #389fcd 62%, #a5fbe7);
  box-shadow: inset 0 1px #d2f9ff8c, 0 0 7px #75c6ff3a;
}
strong { white-space: nowrap; font-size: 11px; }
</style>
