<template>
  <div class="page-frame-content" :class="{ 'workspace-frame': workspace }">
    <slot />
  </div>
</template>

<script>
// 旧版用 DataV 边框包住页面；新版由 App.vue 统一排版，这里只保留一个普通容器以兼容引用。
export default {
  props: { workspace: Boolean },
};
</script>

<style scoped>
.page-frame-content {
  min-width: 0;
}
</style>
