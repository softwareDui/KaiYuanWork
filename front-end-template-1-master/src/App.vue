<template>
  <div id="app">
    <StarryBackground/>
    <Header />
    <div id="main">
      <!-- 原先是 0.5s 缩小 + 0.5s 放大的 out-in 过渡，切页要等 1 秒，容易让人以为没点中而再点一次 -->
      <transition name="page" mode="out-in">
        <router-view></router-view>
      </transition>
      <AssistantDrawer />
    </div>
  </div>
</template>

<script>
import StarryBackground from "@/components/StarryBackground.vue";
import Header from "@/components/Header.vue";
import AssistantDrawer from "@/components/assistant/AssistantDrawer.vue";
export default {
  components:{
    StarryBackground,
    Header,
    AssistantDrawer
  }
}
</script>

<style lang="less" scoped>
#main{
  padding: 12px clamp(8px, 1.2vw, 16px) 16px;
  box-sizing: border-box;
  width: 100%;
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
*{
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

/* Element 确认框（$confirm）深色适配，与系统整体配色一致 */
body .el-message-box {
  max-width: calc(100vw - 32px);
  background: #0a1a3a;
  border: 1px solid rgba(82, 162, 228, 0.55);
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.55);
}
body .el-message-box__title {
  color: #e5f1ff;
}
body .el-message-box__content,
body .el-message-box__message p {
  color: #c9dcf2;
  line-height: 1.7;
  /* 允许消息中使用换行 */
  white-space: pre-line;
}
body .el-message-box__headerbtn .el-message-box__close {
  color: #8fb3d9;
}
body .el-message-box__btns .el-button--default:not(.el-button--primary):not(.el-button--danger) {
  background: transparent;
  border-color: rgba(82, 162, 228, 0.6);
  color: #9fd3ff;
}
body .v-modal {
  opacity: 0.6;
  background: #000;
}
</style>
