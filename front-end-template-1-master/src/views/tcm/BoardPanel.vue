<template>
  <component :is="frame" class="board-panel" :color="['#468ad9', '#70defc']">
    <section class="panel-content">
      <header>
        <div><h2>{{ title }}</h2><p v-if="hint">{{ hint }}</p></div>
        <span aria-hidden="true">{{ symbol }}</span>
      </header>
      <slot />
    </section>
  </component>
</template>

<script>
export default {
  props: {
    frame: { type: String, required: true },
    title: { type: String, required: true },
    hint: { type: String, default: "" },
    symbol: { type: String, default: "" },
  },
};
</script>

<style scoped>
.board-panel { min-width: 0; min-height: 0; background: linear-gradient(140deg, #122c55ca, #081833ed 68%); }
.panel-content { padding: 15px; height: 100%; min-width: 0; }
header {
  display: flex; justify-content: space-between; align-items: flex-start; gap: 5px;
  border-bottom: 1px solid #3b9ec385; padding: 6px 8px;
  background: linear-gradient(115deg, #20578bc9 0%, #164b78c9 60%, #0f283fbe 61%);
}
h2 { margin: 0; color: #effaff; font-size: 17px; font-weight: 750; line-height: 1.3; }
p { margin: 1px 0 0; color: #c0dbef; font-size: 11px; line-height: 1.35; }
header span { margin: 1px 2px 0 0; color: #6bf6ff; line-height: 1; }
@media (max-width: 560px) { .panel-content { padding: 12px; } }
</style>
