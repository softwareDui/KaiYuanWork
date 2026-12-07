<template>
  <div v-if="state.drawerOpen" class="assistant-overlay">
    <aside
      class="assistant-window"
      :class="{ maximized }"
      :style="windowStyle"
      role="dialog"
      :aria-label="drawerTitle"
      @keydown.esc="close"
    >
      <header class="window-titlebar" @pointerdown="beginDrag" @pointermove="drag" @pointerup="endDrag" @pointercancel="endDrag" @lostpointercapture="endDrag" @dblclick="toggleMaximize">
        <strong>{{ drawerTitle }}</strong>
        <div @dblclick.stop>
          <button v-if="!state.demoEvidence" @click="openFullPage">
            完整会话</button
          ><button class="window-icon-button" @click="toggleMaximize" :aria-label="maximized ? '还原窗口' : '最大化窗口'" :title="maximized ? '还原' : '最大化'">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path v-if="maximized" d="M7 6V3h10v10h-3M3 7h10v10H3Z" /><rect v-else x="4" y="4" width="12" height="12" rx="1" /></svg>
          </button><button class="window-icon-button window-close" @click="close" aria-label="关闭助手" title="关闭">×</button>
        </div>
      </header>
      <div v-if="state.opening" class="assistant-opening" role="status">
        正在读取图表范围…
      </div>
      <div v-else-if="state.demoEvidence" class="assistant-demo">
        <strong>演示数据 · 本地说明</strong
        ><EvidenceCard
          :evidence="state.demoEvidence"
          @navigate="navigateDemo"
        />
      </div>
      <AssistantPanel v-else compact />
    </aside>
  </div>
</template>
<script>
import AssistantPanel from "./AssistantPanel.vue";
import { assistantState } from "../../api/assistant";
import EvidenceCard from "./EvidenceCard.vue";
import { fitAssistantWindow } from "../../utils/assistantWindow.mjs";
import {
  analysisTitle,
  activeAnalysisContext,
} from "../../utils/assistantPresentation.mjs";
export default {
  components: { AssistantPanel, EvidenceCard },
  data: () => ({ state: assistantState, maximized: false, bounds: null, dragStart: null }),
  computed: {
    windowStyle() {
      if (this.maximized) return { inset: '8px', width: 'auto', height: 'auto' };
      if (!this.bounds) return {};
      return Object.fromEntries(Object.entries(this.bounds).map(([key, value]) => [key, value + 'px']));
    },
    drawerTitle() {
      const current = this.state.conversations.find(
        (item) => item.id === this.state.currentId
      );
      return analysisTitle(
        this.state.demoEvidence?.context ||
          (this.state.opening
            ? this.state.drawerContext
            : activeAnalysisContext(current)) ||
          this.state.drawerContext ||
          {}
      );
    },
  },
  watch: {
    "state.drawerOpen"(open) {
      if (open) {
        this.fitWindow();
        this.$nextTick(() => {
          const input = this.$el.querySelector("textarea");
          if (input) input.focus();
        });
      } else this.endDrag();
    },
  },
  mounted() {
    this.fitWindow();
    window.addEventListener('resize', this.fitWindow);
  },
  beforeDestroy() {
    window.removeEventListener('resize', this.fitWindow);
  },
  methods: {
    fitWindow(position = this.bounds) {
      // Resize events carry an Event, not saved coordinates.
      if (!position || !Number.isFinite(position.left)) position = this.bounds;
      this.bounds = fitAssistantWindow({ width: window.innerWidth, height: window.innerHeight }, position);
    },
    beginDrag(event) {
      if (this.maximized || event.button !== 0 || event.target.closest('button')) return;
      event.preventDefault();
      this.dragStart = { x: event.clientX, y: event.clientY, ...this.bounds };
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    drag(event) {
      if (!this.dragStart) return;
      this.fitWindow({ left: this.dragStart.left + event.clientX - this.dragStart.x, top: this.dragStart.top + event.clientY - this.dragStart.y });
    },
    endDrag() { this.dragStart = null; },
    toggleMaximize() {
      this.endDrag();
      this.maximized = !this.maximized;
    },
    close() {
      this.state.drawerOpen = false;
    },
    openFullPage() {
      this.close();
      this.$router.push("/ai-chat").catch(() => {});
    },
    navigateDemo(action) {
      this.close();
      this.$router
        .push({
          path: "/change-trace",
          query: { ...action.query, sandbox: "1" },
        })
        .catch(() => {});
    },
  },
};
</script>
<style scoped>
.assistant-overlay {
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 2100;

}
.assistant-window {
  position: absolute;
  pointer-events: auto;
  width: min(960px, calc(100vw - 48px));
  height: min(760px, calc(100vh - 48px));
  overflow: hidden;
  border-radius: 14px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: #051231;
  border: 1px solid #3a576d;
  box-shadow: 0 20px 64px rgba(0, 0, 0, 0.45);
}
.assistant-window > header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 18px;
  border-bottom: 1px solid #28496e;
  color: #cce4ef;
  cursor: grab;
  touch-action: none;
  user-select: none;
  flex: none;
}
.assistant-window > header strong {
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  padding-right: 12px;
}
.assistant-window > header:active { cursor: grabbing; }
.assistant-window > header div {
  flex: none;
  align-items: center;
  display: flex;
  gap: 10px;
}
.assistant-window > header button {
  color: #bbdff7;
  border: 1px solid #30669b;
  border-radius: 6px;
  background: rgba(44, 90, 160, 0.25);
  padding: 6px 10px;
  cursor: pointer;
}
.assistant-window > header .window-icon-button {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  width: 32px;
  height: 32px;
  background: transparent;
  border: 0;
  font-size: 26px;
}
.window-icon-button svg { width: 18px; height: 18px; }
.assistant-window > header button:hover { background: #23425b; }
.assistant-window > header .window-close:hover { background: #633743; color: #fff; }
.assistant-window > header button:focus-visible { outline: 2px solid #68c7c4; outline-offset: 2px; }
.assistant-window > .assistant-workspace {
  flex: 1;
  min-height: 0;
}
.assistant-opening {
  padding: 24px;
  color: #9fc3e5;
}
.assistant-demo {
  padding: 16px;
  overflow: auto;
  color: #ffd38b;
}
</style>
