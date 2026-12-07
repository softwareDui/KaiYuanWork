<template>
  <div class="ai-chat-modern" :class="{ compact }">
    <!-- 左侧对话列表 -->
    <div
      v-if="sidebarVisible"
      class="sidebar-backdrop"
      @click="sidebarVisible = false"
    ></div>
    <div class="sidebar-conversations" :class="{ hidden: !sidebarVisible }">
      <div class="sidebar-header"><button class="sidebar-close" aria-label="关闭对话列表" @click="sidebarVisible=false">×</button>
        <h3>
          对话管理
          <span class="conversation-count">{{ conversations.length }}</span>
        </h3>
        <button @click="createNewChat" class="new-chat-btn">
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
          >
            <path
              d="M12 5v14M5 12h14"
              stroke-width="2"
              stroke-linecap="round"
            />
          </svg>
          新建对话
        </button>
      </div>

      <label class="conversation-search"
        ><span>⌕</span
        ><input
          v-model="conversationSearch"
          placeholder="搜索对话"
          aria-label="搜索对话"
      /></label>
      <div class="conversations-list">
        <div
          v-for="conv in filteredConversations"
          :key="conv.id"
          :class="[
            'conversation-item',
            { active: currentConversationId === conv.id },
          ]"
          @click="switchConversation(conv.id)"
          role="button" tabindex="0" @keydown.enter.self="switchConversation(conv.id)" @keydown.space.prevent.self="switchConversation(conv.id)"
        >
          <div class="conv-info">
            <div v-if="editingId === conv.id" class="conv-edit">
              <input
                v-model="editingTitle"
                @keyup.enter="saveTitle(conv.id)"
                @keyup.esc="cancelEdit"
                @blur="saveTitle(conv.id)"
                class="edit-input"
                ref="editInput"
              />
            </div>
            <div v-else class="conv-title">{{ conv.title }}</div>
            <div class="conv-time">{{ formatDate(conv.updatedAt) }}</div>
          </div>

          <div class="conv-actions">
            <button
              @click.stop="startEdit(conv)"
              class="action-btn"
              title="重命名"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
              >
                <path
                  d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"
                  stroke-width="2"
                />
                <path
                  d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"
                  stroke-width="2"
                />
              </svg>
            </button>
            <button
              @click.stop="deleteConversation(conv.id)"
              class="action-btn delete"
              title="删除"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
              >
                <path
                  d="M3 6h18M8 6V4a2 2 0 012-2h4a2 2 0 012 2v2m3 0v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6h14z"
                  stroke-width="2"
                />
              </svg>
            </button>
          </div>
        </div>

        <div v-if="conversations.length === 0" class="no-conversations">
          暂无对话记录
        </div>
      </div>
    </div>

    <!-- 主聊天区域 -->
    <div class="main-chat-area">
      <div class="chat-header">
        <button @click="toggleSidebar" class="sidebar-toggle" aria-label="切换对话列表">
          <svg
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
          >
            <path
              d="M3 12h18M3 6h18M3 18h18"
              stroke-width="2"
              stroke-linecap="round"
            />
          </svg>
        </button>
        <div class="header-info">
          <h2>
            {{ currentConversation ? currentConversation.title : "AI医疗助手" }}
          </h2>
        </div>
        <div class="header-actions">
          <span class="model-label">DeepSeek</span>
          <span
            :class="[
              'connection-status',
              wsConnected ? 'connected' : 'disconnected',
            ]"
          >
            <span class="status-dot"></span>
            {{ wsConnected ? "已连接" : "未连接" }}
          </span>
        </div>
      </div>

      <div v-if="currentConversation" class="analysis-context">
        <span>{{ contextLabel }}</span>
        <span v-if="hasNewVersion"
          >已有新版本 V{{ state.latestVersionId }}</span
        >
      </div>
      <div
        v-if="currentConversation && currentConversation.cardReference"
        class="analysis-context"
      >
        <span>追问：{{ currentConversation.cardReference.label }}</span
        ><button @click="cancelReference">取消引用</button>
      </div>
      <div
        v-if="state.error || (currentConversation && currentConversation.error)"
        class="analysis-error"
        role="alert"
      >
        {{ state.error || currentConversation.error }}
        <button v-if="!state.ready" @click="initialize">重试连接</button>
      </div>
      <div class="chat-content">
        <!-- 欢迎界面 -->
        <div v-if="!currentMessages.length" class="welcome-screen">
          <div class="welcome-icon">
            <img
              src="../../assets/doctor-avatar.svg"
              alt="AI助手"
              @error="handleImageError"
            />
          </div>
          <div class="welcome-kicker">DEEPSEEK · 医疗数据助手</div>
          <h3>从一个问题，读懂数据</h3>
          <div class="quick-prompts">
            <div class="prompt-tabs">
              <button
                :class="{ active: promptCategory === 'data' }"
                @click="promptCategory = 'data'"
              >
                数据分析</button
              ><button
                :class="{ active: promptCategory === 'health' }"
                @click="promptCategory = 'health'"
              >
                健康咨询
              </button>
            </div>
            <div class="prompt-grid">
              <button
                v-for="prompt in activePrompts"
                :key="prompt.title"
                class="prompt-card"
                @click="quickStart(prompt.question)"
              >
                <span class="prompt-icon">{{ prompt.icon }}</span
                ><span class="prompt-text"
                  ><strong>{{ prompt.title }}</strong
                  ><small>{{ prompt.caption }}</small></span
                ><span class="prompt-arrow">↗</span>
              </button>
            </div>
          </div>
        </div>

        <!-- 消息列表 -->
        <div v-else class="messages-container" ref="messagesContainer">
          <div
            v-for="(message, index) in currentMessages"
            :key="index"
            class="message-wrapper"
          >
            <div :class="['message-row', message.role]">
              <div class="message-avatar">
                <img
                  v-if="message.role === 'assistant'"
                  src="../../assets/doctor-avatar.svg"
                  alt="助手"
                  @error="handleImageError"
                />
                <div v-else class="user-icon">用</div>
              </div>
              <div class="message-body">
                <div class="message-header">
                  <span class="message-author">{{
                    message.role === "assistant" ? "AI医疗助手" : "您"
                  }}</span>
                  <span class="message-time">{{ message.time }}</span
                  ><button
                    v-if="message.role === 'assistant'"
                    class="copy-answer"
                    @click="copyAnswer(message.content)"
                  >
                    复制回答
                  </button>
                </div>
                <div
                  class="message-content"
                  v-html="formatMessage(message.content)"
                ></div>
                <EvidenceCard
                  v-for="(evidence, index) in message.evidence || []"
                  :key="index"
                  :evidence="evidence"
                  :latest-version-id="state.latestVersionId"
                  :busy="isLoading"
                  @navigate="navigateEvidence"
                  @followup="referenceCard(message, index)"
                  @refresh="refreshCard(message, index)"
                />
                <button
                  v-if="message.role === 'user' && message.status === 'failed'"
                  class="analysis-retry"
                  @click="retryMessage(message)"
                >
                  重试这条消息
                </button>
              </div>
            </div>
          </div>

          <!-- 加载中 -->
          <div v-if="isLoading" class="message-wrapper">
            <div class="message-row assistant">
              <div class="message-avatar">
                <img
                  src="../../assets/doctor-avatar.svg"
                  alt="助手"
                  @error="handleImageError"
                />
              </div>
              <div class="message-body">
                <div class="message-header">
                  <span class="message-author">AI医疗助手</span>
                </div>
                <div class="typing-animation">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区域 -->
      <div class="chat-input-area">
        <div class="input-container">
          <textarea
            v-model="inputMessage"
            @keydown.enter.prevent="handleEnterKey"
            placeholder="询问系统数据，或继续追问…"
            class="chat-input"
            :disabled="isLoading"
            rows="1"
            ref="chatInput"
          ></textarea>
          <button
            @click="sendMessage"
            :disabled="!inputMessage.trim() || isLoading || !wsConnected"
            class="send-btn"
            aria-label="发送问题"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
            >
              <path
                d="M22 2L11 13M22 2L15 22L11 13L2 9L22 2Z"
                stroke-width="2"
                stroke-linecap="round"
              />
            </svg>
          </button>
        </div>
        <div class="input-tips">
          <span v-if="isLoading" class="send-status">正在等待回复…</span>
          <span v-else-if="failedMessage" class="send-failed"
            >发送失败，内容已恢复，可直接重试</span
          >
          <span>Shift + Enter 换行 | Enter 发送</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { marked } from "marked";
import DOMPurify from "dompurify";
import {
  analysisTitle,
  analysisScope,
  activeAnalysisContext,
} from "../../utils/assistantPresentation.mjs";
import EvidenceCard from "./EvidenceCard.vue";
import {
  assistantState,
  initializeAssistant,
  createConversation,
  selectConversation,
  renameConversation,
  deleteConversation,
  sendQuestion,
  checkLatestVersion,
} from "../../api/assistant";

export default {
  name: "AssistantPanel",
  components: { EvidenceCard },
  props: { compact: { type: Boolean, default: false } },
  data() {
    return {
      state: assistantState,
      inputMessage: "",
      conversationSearch: "",
      promptCategory: "data",
      prompts: [
        {
          title: "病种排行",
          caption: "数量、占比与并列排名",
          icon: "▥",
          question: "当前哪些病种最多？",
        },
        {
          title: "人群比较",
          caption: "比较男女的病种构成",
          icon: "⇄",
          question: "比较男女病例的病种分布",
        },
        {
          title: "年龄分布",
          caption: "分析不同年龄段的病例",
          icon: "◴",
          question: "分析当前病例的年龄分布",
        },
        {
          title: "数据概况",
          caption: "了解系统收录情况",
          icon: "▦",
          question: "概括当前系统收录的数据",
        },
        {
          title: "感冒护理",
          caption: "症状与就医建议",
          icon: "＋",
          question: "感冒时如何护理，什么情况需要就医？",
        },
        {
          title: "高血压饮食",
          caption: "了解日常饮食注意事项",
          icon: "◇",
          question: "高血压患者日常饮食注意事项",
        },
        {
          title: "体检报告",
          caption: "理解常见体检指标",
          icon: "≡",
          question: "如何看懂体检报告？",
        },
        {
          title: "儿童发热",
          caption: "了解应急处理方法",
          icon: "⊕",
          question: "儿童发烧应急处理方法",
        },
      ],
      editingId: null,
      editingTitle: "",
      sidebarVisible: !this.compact && window.innerWidth > 768,
    };
  },
  computed: {
    activePrompts() {
      return this.promptCategory === "data"
        ? this.prompts.slice(0, 4)
        : this.prompts.slice(4);
    },
    filteredConversations() {
      const term = this.conversationSearch.trim().toLowerCase();
      return this.conversations.filter((item) =>
        item.title.toLowerCase().includes(term)
      );
    },
    conversations() {
      return this.state.conversations;
    },
    currentConversationId() {
      return this.state.currentId;
    },
    currentConversation() {
      return this.conversations.find(
        (item) => item.id === this.state.currentId
      );
    },
    currentMessages() {
      return this.currentConversation
        ? this.currentConversation.messages || []
        : [];
    },
    isLoading() {
      return this.currentMessages.some(
        (item) => item.status === "sending" || item.status === "pending"
      );
    },
    failedMessage() {
      return this.currentMessages.some((item) => item.status === "failed");
    },
    wsConnected() {
      return this.state.connected;
    },
    contextLabel() {
      const context = activeAnalysisContext(this.currentConversation) || {};
      const range = context.fromVersionId
        ? `V${context.fromVersionId} → V${context.toVersionId}`
        : `V${context.versionId || "—"}`;
      const subject =
        context.mode === "groups"
          ? (context.groups || []).map((group) => group.label).join(" / ")
          : context.targetDisease || "";
      return context.mode === "groups"
        ? `人群比较 · ${subject} ${range}`
        : analysisScope(context);
    },
    hasNewVersion() {
      const context =
        this.currentConversation && this.currentConversation.context;
      return context && this.state.latestVersionId > context.versionId;
    },
  },
  watch: {
    currentMessages: {
      deep: true,
      handler() {
        this.$nextTick(this.scrollToBottom);
      },
    },
  },
  mounted() {
    this.initialize();
    this.fitHeight();
    window.addEventListener("resize", this.fitHeight);
    this.versionTimer = setInterval(
      () => checkLatestVersion().catch(() => {}),
      15000
    );
  },
  beforeDestroy() {
    clearInterval(this.versionTimer);
    window.removeEventListener("resize", this.fitHeight);
  },
  methods: {
    async copyAnswer(content) {
      try {
        await navigator.clipboard.writeText(content);
        this.$message.success("回答已复制");
      } catch (_) {
        this.$message.error("复制失败，请选择文字复制");
      }
    },
    async initialize() {
      try {
        await initializeAssistant();
        await checkLatestVersion();
      } catch (_) {
        /* 页面显示可重试状态 */
      }
    },
    fitHeight() {
      if (!this.compact && this.$el)
        this.$el.style.height = `${Math.max(
          420,
          window.innerHeight - this.$el.getBoundingClientRect().top - 16
        )}px`;
    },
    async createNewChat() {
      try {
        await createConversation();
      } catch (error) {
        this.showError(error);
      }
    },
    async switchConversation(id) {
      try {
        await selectConversation(id);
        if (window.innerWidth <= 768) this.sidebarVisible = false;
      } catch (error) {
        this.showError(error);
      }
    },
    async deleteConversation(id) {
      try {
        await this.$confirm("确定删除这个会话及聊天记录吗？", "删除会话", {
          type: "warning",
        });
        await deleteConversation(id);
      } catch (error) {
        if (error !== "cancel" && error !== "close") this.showError(error);
      }
    },
    startEdit(conversation) {
      this.editingId = conversation.id;
      this.editingTitle = conversation.title;
    },
    async saveTitle(id) {
      if (this.editingId !== id) return;
      const title = this.editingTitle.trim();
      this.cancelEdit();
      if (title) {
        try {
          await renameConversation(id, title);
        } catch (error) {
          this.showError(error);
        }
      }
    },
    cancelEdit() {
      this.editingId = null;
      this.editingTitle = "";
    },
    toggleSidebar() {
      this.sidebarVisible = !this.sidebarVisible;
    },
    sendMessage() {
      const reference =
        this.currentConversation && this.currentConversation.cardReference;
      if (
        sendQuestion(
          this.inputMessage,
          undefined,
          this.currentConversationId,
          reference && reference.replyTo
        )
      ) {
        this.inputMessage = "";
        this.cancelReference();
        this.$nextTick(this.scrollToBottom);
      }
    },
    retryMessage(message) {
      sendQuestion(message.content, message.requestId);
    },
    quickStart(question) {
      this.inputMessage = question;
      this.sendMessage();
    },
    handleEnterKey(event) {
      if (event.isComposing) return;
      if (event.shiftKey) {
        const input = event.target;
        const start = input.selectionStart;
        this.inputMessage =
          this.inputMessage.slice(0, start) +
          "\n" +
          this.inputMessage.slice(input.selectionEnd);
        this.$nextTick(() => {
          input.selectionStart = input.selectionEnd = start + 1;
        });
      } else this.sendMessage();
    },
    formatMessage(content) {
      return DOMPurify.sanitize(
        marked.parse(content || "", {
          breaks: true,
          gfm: true,
          headerIds: false,
          mangle: false,
        })
      );
    },
    formatDate(value) {
      return new Date(value).toLocaleString("zh-CN", {
        month: "numeric",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    },
    scrollToBottom() {
      const element = this.$refs.messagesContainer;
      if (element) element.scrollTop = element.scrollHeight;
    },
    handleImageError(event) {
      event.target.style.visibility = "hidden";
    },
    showError(error) {
      this.$message.error(
        (error.response && error.response.data.message) ||
          error.message ||
          "操作失败，请重试"
      );
    },
    navigateEvidence(action) {
      this.state.drawerOpen = false;
      this.$router
        .push({ path: action.path, query: action.query })
        .catch(() => {});
    },
    referenceCard(message, index) {
      const evidence = message.evidence[index];
      this.$set(this.currentConversation, "cardReference", {
        label: `${analysisTitle(evidence.context)} · ${analysisScope(
          evidence.context
        )}`,
        replyTo: { requestId: message.requestId, evidenceIndex: index },
      });
      this.$nextTick(() => this.$refs.chatInput.focus());
    },
    cancelReference() {
      if (this.currentConversation)
        this.$set(this.currentConversation, "cardReference", null);
    },
    refreshCard(message, index) {
      const replyTo = {
        requestId: message.requestId,
        evidenceIndex: index,
        refreshLatest: true,
      };
      if (
        sendQuestion(
          "请按新版本重新解释这张卡片。",
          undefined,
          this.currentConversationId,
          replyTo
        )
      )
        this.cancelReference();
    },
  },
};
</script>
<style scoped>
@import "../../views/AiChatModern.css";
.compact {
  height: 100%;
  min-height: 0;
  border: 0;
  border-radius: 0;
}
.compact .sidebar-conversations {
  width: 200px;
  flex-basis: 200px;
}
.analysis-context {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 18px;
  color: #9fc3e5;
  background: rgba(44, 90, 160, 0.16);
  border-bottom: 1px solid rgba(82, 162, 228, 0.2);
  font-size: 12px;
}
.analysis-context span {
  overflow-wrap: anywhere;
}
.analysis-context button,
.analysis-retry,
.analysis-error button {
  background: transparent;
  border: 1px solid #30669b;
  color: #65d9ec;
  border-radius: 5px;
  padding: 5px 8px;
  cursor: pointer;
}
.analysis-error {
  padding: 10px 18px;
  color: #ffbba6;
  font-size: 13px;
}
.analysis-retry {
  margin-top: 8px;
}
.message-body {
  min-width: 0;
}
.message-content {
  overflow-wrap: anywhere;
}
.message-content ::v-deep table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
  font-size: 13px;
}
.message-content ::v-deep th,
.message-content ::v-deep td {
  padding: 8px 10px;
  text-align: left;
  border: 1px solid rgba(82, 162, 228, 0.25);
}
.message-content ::v-deep th {
  color: #7edbef;
  background: rgba(44, 90, 160, 0.2);
}
@media (max-width: 768px) {
  .compact .sidebar-conversations {
    width: 240px;
    flex-basis: 240px;
  }
  .analysis-context {
    padding: 8px 12px;
  }
  .compact .chat-header {
    padding: 12px;
  }
  .message-content {
    overflow-x: auto;
  }
}
</style>
