<template>
  <div id="app" :class="{ 'workspace-app': !isHome }">
    <StarryBackground />
    <div id="main">
      <component :is="isHome ? 'div' : 'PageFrame'" :class="{ 'page-frame-fill': !isHome }" v-bind="isHome ? {} : { workspace: true }">
        <Header v-if="!isHome" compact />
        <transition name="page" mode="out-in">
          <router-view />
        </transition>
      </component>
    </div>
    <AssistantWindow />
  </div>
</template>

<script>
import StarryBackground from "@/components/StarryBackground.vue";
import Header from "@/components/Header.vue";
import PageFrame from "@/components/PageFrame.vue";
import AssistantWindow from "@/components/assistant/AssistantDrawer.vue";
import "@/views/AiChatModern.css";
import "@/views/workspace.css";
export default {
  components: {
    AssistantWindow,
    StarryBackground,
    Header,
    PageFrame,
  },
  computed: {
    isHome() {
      return this.$route.name === "Index";
    },
  },
};
</script>

<style lang="less" scoped>
#main {
  padding: 12px clamp(8px, 1.2vw, 16px) 16px;
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}
#main > .page-frame-fill {
  --page-frame-bottom-space: 34px;
  min-height: calc(100vh - 28px);
}
@media (max-width: 560px) {
  #main > .page-frame-fill {
    --page-frame-bottom-space: 26px;
  }
}
@media (min-width: 961px) {
  #main > .page-frame-fill {
    --page-frame-vertical-space: 112px;
  }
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
* {
  position: relative;
  padding: 0;
  margin: 0;
}
</style>

<style>
html {
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  padding: 0;
  background: #051231;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

#app {
  min-height: 100vh;
  width: 100%;
  /* 兜底：任何页面内部组件都不应把整页撑出横向滚动条 */
  overflow-x: clip;
}

img,
svg,
canvas,
video {
  max-width: 100%;
}

/* 统一的细滚动条 */
* {
  scrollbar-width: thin;
  scrollbar-color: rgba(82, 162, 228, 0.6) transparent;
}
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
::-webkit-scrollbar-track {
  background: transparent;
}
::-webkit-scrollbar-thumb {
  background: rgba(82, 162, 228, 0.55);
  border-radius: 3px;
}

body .v-modal {
  opacity: 0.6;
  background: #000;
}
</style>
