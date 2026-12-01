<template>
  <div v-if="state.drawerOpen" class="assistant-overlay" @click.self="close">
    <aside
      class="assistant-drawer"
      role="dialog"
      aria-modal="true"
      :aria-label="drawerTitle"
      @keydown.esc="close"
    >
      <header>
        <strong>{{ drawerTitle }}</strong>
        <div>
          <button v-if="!state.demoEvidence" @click="openFullPage">
            完整会话 ↗</button
          ><button @click="close" aria-label="关闭助手">✕</button>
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
import {
  analysisTitle,
  activeAnalysisContext,
} from "../../utils/assistantPresentation.mjs";
export default {
  components: { AssistantPanel, EvidenceCard },
  data: () => ({ state: assistantState }),
  computed: {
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
      if (open)
        this.$nextTick(() => {
          const input = this.$el.querySelector("textarea");
          if (input) input.focus();
        });
    },
  },
  methods: {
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
  background: rgba(0, 7, 24, 0.5);
  z-index: 2100;
  display: flex;
  justify-content: flex-end;
}
.assistant-drawer {
  width: min(720px, 100vw);
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: #051231;
  border-left: 1px solid #30669b;
  box-shadow: -8px 0 32px rgba(0, 0, 0, 0.3);
}
.assistant-drawer > header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 18px;
  border-bottom: 1px solid #28496e;
  color: #7edbef;
  flex: none;
}
.assistant-drawer > header div {
  display: flex;
  gap: 10px;
}
.assistant-drawer > header button {
  color: #bbdff7;
  border: 1px solid #30669b;
  border-radius: 6px;
  background: rgba(44, 90, 160, 0.25);
  padding: 6px 10px;
  cursor: pointer;
}
.assistant-drawer > .ai-chat-modern {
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
