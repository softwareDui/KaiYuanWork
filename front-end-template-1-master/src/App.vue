<template>
  <div id="app" :class="{ 'workspace-app': !isHome }">
    <Header />
    <main id="main" :class="['app-main', { 'workspace-frame': !isHome }]">
      <transition name="page" mode="out-in">
        <router-view />
      </transition>
    </main>
    <AssistantWindow />
  </div>
</template>

<script>
import Header from "@/components/Header.vue";
import AssistantWindow from "@/components/assistant/AssistantDrawer.vue";
import "@/views/AiChatModern.css";
import "@/views/workspace.css";
export default {
  components: { AssistantWindow, Header },
  computed: {
    isHome() {
      return this.$route.name === "Index";
    },
  },
};
</script>

<style scoped>
.app-main {
  max-width: var(--page-max, 1680px);
  margin: 0 auto;
  padding: 18px 24px 28px;
  min-width: 0;
}
.page-enter-active,
.page-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.page-enter,
.page-leave-to {
  opacity: 0;
  transform: translateY(6px);
}
</style>

<style>
html {
  -webkit-text-size-adjust: 100%;
}
*,
*::before,
*::after {
  box-sizing: border-box;
}
#app {
  min-height: 100vh;
  width: 100%;
  font-size: 14px;
  line-height: 1.5;
  /* 兜底：任何页面内部组件都不应把整页撑出横向滚动条 */
  overflow-x: clip;
}
img,
svg,
canvas,
video {
  max-width: 100%;
}
</style>
