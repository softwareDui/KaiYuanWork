<template>
  <div
    class="assistant-workspace"
    :class="{ compact }"
    @keydown.esc="
      searchOpen = false;
      sidebarOpen = false;
    "
  >
    <div
      v-if="sidebarOpen"
      class="conversation-backdrop"
      @click="sidebarOpen = false"
    ></div>
    <ConversationSidebar
      v-show="sidebarOpen"
      :conversations="state.conversations"
      :current-id="state.currentId"
      :has-more="state.listHasMore"
      :loading="loadingList"
      @new="newChat"
      @select="switchChat"
      @close="sidebarOpen = false"
      @search="searchOpen = true"
      @rename="rename"
      @update="update"
      @remove="remove"
      @more="moreConversations"
    />
    <main class="assistant-main" :class="{'is-empty': !messages.length}">
      <header class="assistant-header">
        <button
          class="sidebar-toggle"
          @click="sidebarOpen = !sidebarOpen"
          aria-label="切换对话列表"
        >
          <template v-if="compact || scope">☰</template>
          <svg v-else viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M9 5v14"/></svg>
        </button>
        <h2>{{ current ? current.title : "AI助手" }}</h2>
        <template v-if="compact || scope">
          <span class="model-badge">分析助手</span>
          <span class="connection-state" :class="{ online: state.connected }">{{
          state.connected ? "已连接" : "连接中"
          }}</span>
        </template>
      </header>
      <div v-if="reference" class="reference-notice">
        <span>追问：{{ reference.label }}</span
        ><button @click="reference = null">取消引用</button>
      </div>
      <div v-if="state.error || error" class="assistant-error" role="alert">
        {{ error || state.error
        }}<button v-if="!state.ready" @click="initialize">重新连接</button>
      </div>
      <div ref="scroller" class="assistant-scroll" @scroll="onScroll">
        <div v-if="!messages.length" class="assistant-welcome">
          <span v-if="compact || scope" class="welcome-mark">✦</span>
          <div class="welcome-tabs">
            <button
              :class="{ active: category === 'data' }"
              @click="category = 'data'"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19h16M7 15v-4m5 4V5m5 10V8"/></svg>
              数据分析</button
            ><button
              :class="{ active: category === 'health' }"
              @click="category = 'health'"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3H5v6a5 5 0 0 0 10 0V3h-3M10 14v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="11" r="2"/></svg>
              医疗咨询
            </button>
          </div>
          <div class="welcome-prompts">
            <button v-for="(p, index) in prompts" :key="p[0]" @click="preset(p[1])">
              <svg class="prompt-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <template v-if="category === 'data'">
                  <path v-if="index === 0" d="M5 19V13M12 19V5M19 19V9" />
                  <path v-else-if="index === 1" d="M8 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM16 11a3 3 0 1 0 0-6M2 20v-3a6 6 0 0 1 12 0v3M17 14a5 5 0 0 1 5 5v1" />
                  <path v-else-if="index === 2" d="M3 19h18M3 17c5 0 4-12 9-12s4 12 9 12" />
                  <path v-else d="M13 3v8h8A9 9 0 1 1 13 3ZM16 3a8 8 0 0 1 5 5h-5V3Z" />
                </template>
                <template v-else>
                  <path v-if="index === 0" d="M5 12h4l2-6 3 12 2-6h3M4 4h16v16H4Z" />
                  <path v-else-if="index === 1" d="M12 7c-6-5-12 3-7 10 3 5 5 2 7 2s4 3 7-2c5-7-1-15-7-10ZM12 7V3m0 2 4-2" />
                  <path v-else-if="index === 2" d="M8 3h8v3H8ZM8 4H5v17h14V4h-3M8 11h8M8 15h5" />
                  <path v-else d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0ZM12 10v7M17 6h3M17 10h2" />
                </template>
              </svg>
              <span class="prompt-label">{{ p[0] }}</span>
            </button>
          </div>
        </div>
        <div v-else class="assistant-messages">
          <button
            v-if="current.hasMore"
            class="load-more"
            :disabled="loadingHistory"
            @click="earlier"
          >
            {{ loadingHistory ? "加载中…" : "加载更早消息" }}
          </button>
          <article
            v-for="message in messages"
            :key="message.role + message.requestId"
            class="assistant-message"
            :class="[
              message.role,
              {
                highlighted:
                  hit &&
                  message.requestId === hit.requestId &&
                  message.role === hit.role,
              },
            ]"
            :data-request="message.requestId"
            :data-role="message.role"
          >
            <div class="message-meta">
              <strong>{{
                message.role === "assistant" ? "AI助手" : "您"
              }}</strong
              ><time>{{ formatTime(message.time) }}</time
              ><button
                v-if="message.role === 'assistant'"
                @click="copy(message.content)"
              >
                复制
              </button>
            </div>
            <div class="message-text" v-html="markdown(message.content)"></div>
            <EvidenceCard
              v-for="(evidence, index) in message.evidence || []"
              :key="index"
              :evidence="evidence"
              :latest-version-id="state.latestVersionId"
              :busy="busy"
              @navigate="navigate"
              @followup="referenceCard(message, index)"
              @refresh="refreshCard(message, index)"
            />
            <span v-if="message.status === 'cancelled'" class="message-status"
              >已停止生成</span
            ><button
              v-if="message.role === 'user' && message.status === 'failed'"
              class="retry-button"
              @click="retry(message)"
            >
              发送失败，重试
            </button>
          </article>
          <div v-if="busy" class="generation-status" role="status">
            正在分析<span>…</span>
          </div>
        </div>
      </div>
      <AssistantComposer
        ref="composer"
        v-model="draft"
        :busy="busy"
        :connected="state.connected"
        :submitting="submitting"
        @send="send"
        @stop="stop"
      />
    </main>
    <ConversationSearch
      v-if="searchOpen"
      @close="searchOpen = false"
      @select="openHit"
    />
  </div>
</template>
<script>
import { marked } from "marked";
import DOMPurify from "dompurify";
import EvidenceCard from "./EvidenceCard.vue";
import ConversationSidebar from "./ConversationSidebar.vue";
import ConversationSearch from "./ConversationSearch.vue";
import AssistantComposer from "./AssistantComposer.vue";
import * as api from "../../api/assistant";
import {
  analysisTitle,
  analysisScope,
} from "../../utils/assistantPresentation.mjs";
export default {
  name: "AssistantPanel",
  components: {
    EvidenceCard,
    ConversationSidebar,
    ConversationSearch,
    AssistantComposer,
  },
  props: { compact: Boolean, scope: Object },
  data() {
    return {
      state: api.assistantState,
      sidebarOpen: !this.compact && window.innerWidth > 768,
      searchOpen: false,
      error: "",
      category: "data",
      drafts: {},
      reference: null,
      hit: null,
      submitting: false,
      loadingHistory: false,
      loadingList: false,
      follow: true,
    };
  },
  computed: {
    current() {
      return this.state.conversations.find(
        (c) => c.id === this.state.currentId
      );
    },
    messages() {
      return this.current?.messages || [];
    },
    busy() {
      return this.messages.some((m) =>
        ["sending", "pending"].includes(m.status)
      );
    },
    draft: {
      get() {
        return this.drafts[this.state.currentId] || "";
      },
      set(value) {
        this.$set(this.drafts, this.state.currentId, value);
        localStorage.setItem("tcm_assistant_draft_" + this.state.currentId, value);
      },
    },
    prompts() {
      return this.category === "data"
        ? [
            ["证型排行", "当前哪些证型最多？"],
            ["人群比较", "比较男女医案的证型分布"],
            ["年龄分布", "分析当前医案的年龄分布"],
            ["数据概况", "概括当前已采集医案的数据和字段覆盖情况"],
          ]
        : [
            ["感冒护理", "感冒时如何护理，什么情况需要就医？"],
            ["高血压饮食", "高血压患者日常饮食注意事项"],
            ["体检报告", "如何看懂体检报告？"],
            ["儿童发热", "儿童发烧应急处理方法"],
          ];
    },
  },
  watch: {
    "state.currentId": {
      immediate: true,
      handler(id) {
        if (id && !Object.prototype.hasOwnProperty.call(this.drafts, id))
          this.$set(
            this.drafts,
            id,
            localStorage.getItem("tcm_assistant_draft_" + id) || ""
          );
        this.reference = null;
        this.hit = null;
        this.follow = true;
        this.$nextTick(() => this.bottom());
      },
    },
    messages: {
      deep: true,
      handler() {
        if (this.follow && !this.loadingHistory && !this.hit)
          this.$nextTick(this.bottom);
      },
    },
  },
  mounted() {
    this.initialize();
    this.fit();
    window.addEventListener("resize", this.fit);
    window.addEventListener("keydown", this.shortcut);
    this.timer = setInterval(
      () => api.checkLatestVersion().catch(() => {}),
      15000
    );
  },
  beforeDestroy() {
    clearInterval(this.timer);
    window.removeEventListener("resize", this.fit);
    window.removeEventListener("keydown", this.shortcut);
  },
  methods: {
    async initialize() {
      try {
        await api.initializeAssistant();
        if (this.scope && !this.scopeOpened) {
          this.scopeOpened = true;
          await api.startChartAnalysis({...this.scope, dimension: "syndrome"}, "分析所选医案");
          api.assistantState.drawerOpen = false;
        }
        await api.checkLatestVersion();
      } catch (e) {
        this.fail(e);
      }
    },
    fit() {
      if (this.compact) return;
      const style = window.getComputedStyle(this.$el);
      const bottomSpace = parseFloat(style.getPropertyValue("--page-frame-bottom-space")) || 16;
      const availableHeight = window.innerHeight
        - this.$el.getBoundingClientRect().top - bottomSpace - parseFloat(style.marginBottom);
      this.$el.style.height = Math.max(360, availableHeight) + "px";
    },
    shortcut(e) {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        this.searchOpen = true;
      }
    },
    fail(e) {
      this.error = e.response?.data?.message || "操作失败，请重试";
    },
    newChat() {
      api.startNewConversation();
      this.error = "";
      if (window.innerWidth <= 768) this.sidebarOpen = false;
      this.$nextTick(() => this.$refs.composer.focus());
    },
    async switchChat(id) {
      this.error = "";
      try {
        await api.selectConversation(id);
        if (window.innerWidth <= 768) this.sidebarOpen = false;
      } catch (e) {
        this.fail(e);
      }
    },
    async rename({ id, title, done }) {
      try {
        await api.updateConversation(id, { title });
        done();
      } catch (e) {
        this.fail(e);
      }
    },
    async update({ id, values }) {
      try {
        await api.updateConversation(id, values);
      } catch (e) {
        this.fail(e);
      }
    },
    async moreConversations() {
      this.loadingList = true;
      try {
        await api.loadMoreConversations();
      } catch (e) {
        this.fail(e);
      } finally {
        this.loadingList = false;
      }
    },
    async remove(ids) {
      try {
        await this.$confirm(
          "将删除所选 " + ids.length + " 个对话及其全部聊天记录。",
          "删除对话",
          { type: "warning" }
        );
        const failed = await api.removeConversations(ids);
        if (failed.length)
          this.error = failed.length + " 个对话删除失败，其余已删除";
      } catch (e) {
        if (e !== "cancel" && e !== "close") this.fail(e);
      }
    },
    async send() {
      if (this.submitting || this.busy || !this.draft.trim()) return;
      const id = this.state.currentId,
        text = this.draft;
      this.submitting = true;
      this.error = "";
      this.hit = null;
      this.follow = true;
      try {
        if (
          await api.submitQuestion(text, this.reference?.replyTo || null, id)
        ) {
          this.$set(this.drafts, id, "");
          localStorage.removeItem("tcm_assistant_draft_" + id);
          if (
            this.state.currentId === id ||
            !this.drafts[this.state.currentId]
          ) {
            this.$set(this.drafts, this.state.currentId, "");
            localStorage.removeItem("tcm_assistant_draft_" + this.state.currentId);
          }
          this.reference = null;
        }
      } catch (e) {
        this.fail(e);
      } finally {
        this.submitting = false;
      }
    },
    preset(text) {
      this.draft = text;
      this.send();
    },
    async stop() {
      try {
        await api.stopAnswer();
      } catch (e) {
        this.fail(e);
      }
    },
    retry(m) {
      api.sendQuestion(m.content, m.requestId);
    },
    async earlier() {
      this.loadingHistory = true;
      const scroll = this.$refs.scroller,
        height = scroll.scrollHeight;
      try {
        await api.loadEarlier(this.state.currentId);
        await this.$nextTick();
        scroll.scrollTop += scroll.scrollHeight - height;
      } catch (e) {
        this.fail(e);
      } finally {
        this.loadingHistory = false;
      }
    },
    async openHit(hit) {
      try {
        this.searchOpen = false;
        await api.openSearchResult(hit);
        this.hit = hit;
        this.follow = false;
        await this.$nextTick();
        const node = [...this.$el.querySelectorAll("[data-request]")].find(
          (el) =>
            el.dataset.request === hit.requestId && el.dataset.role === hit.role
        );
        if (node) node.scrollIntoView({ block: "center" });
        if (window.innerWidth <= 768) this.sidebarOpen = false;
      } catch (e) {
        this.fail(e);
      }
    },
    markdown(value) {
      return DOMPurify.sanitize(marked.parse(value || ""));
    },
    formatTime(value) {
      return value
        ? new Date(value).toLocaleString("zh-CN", {
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
          })
        : "";
    },
    async copy(text) {
      try {
        await navigator.clipboard.writeText(text);
        this.$message.success("已复制");
      } catch (_) {
        this.error = "复制失败，请选择文字复制";
      }
    },
    referenceCard(message, index) {
      const e = message.evidence[index];
      this.reference = {
        label: analysisTitle(e.context) + " · " + analysisScope(e.context),
        replyTo: { requestId: message.requestId, evidenceIndex: index },
      };
      this.$refs.composer.focus();
    },
    refreshCard(message, index) {
      if (!this.busy)
        api.sendQuestion(
          "请按新版本重新解释这张卡片。",
          undefined,
          this.state.currentId,
          {
            requestId: message.requestId,
            evidenceIndex: index,
            refreshLatest: true,
          }
        );
    },
    navigate(action) {
      this.state.drawerOpen = false;
      this.$router
        .push({ path: action.path, query: action.query })
        .catch(() => {});
    },
    bottom() {
      const node = this.$refs.scroller;
      if (node) node.scrollTop = node.scrollHeight;
    },
    onScroll() {
      const el = this.$refs.scroller;
      this.follow = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    },
  },
};
</script>
<style>
@import "../../views/AiChatModern.css";
</style>
