<template>
  <div class="search-backdrop" @click.self="$emit('close')">
    <section
      class="conversation-search-dialog"
      role="dialog"
      aria-modal="true"
      aria-label="搜索对话"
      @keydown.esc="$emit('close')"
    >
      <div class="search-heading">
        <input
          ref="query"
          v-model="query"
          placeholder="搜索标题和聊天内容"
          aria-label="搜索标题和聊天内容"
          @keydown.down.prevent="move(1)"
          @keydown.up.prevent="move(-1)"
          @keydown.enter.prevent="open"
        /><button @click="$emit('close')" aria-label="关闭搜索">×</button>
      </div>
      <div class="search-results">
        <p v-if="busy">正在搜索…</p>
        <p v-else-if="error" role="alert">{{ error }}</p>
        <p v-else-if="!query.trim()">输入关键词查找历史对话</p>
        <p v-else-if="!results.length">未找到相关对话</p>
        <button
          v-for="(hit, index) in results"
          :key="index"
          :class="{ active: index === active }"
          @click="$emit('select', hit)"
        >
          <strong>{{ hit.title }}</strong
          ><span>{{ hit.snippet }}</span>
        </button>
      </div>
      <footer>↑ ↓ 选择 · Enter 打开 · Esc 关闭</footer>
    </section>
  </div>
</template>
<script>
import { searchConversations } from "../../api/assistant";
export default {
  data: () => ({
    query: "",
    results: [],
    active: 0,
    busy: false,
    error: "",
    sequence: 0,
    timer: null,
  }),
  watch: {
    query() {
      clearTimeout(this.timer);
      const seq = ++this.sequence;
      this.results = [];
      this.active = 0;
      this.error = "";
      if (!this.query.trim()) {
        this.busy = false;
        return;
      }
      this.busy = true;
      this.timer = setTimeout(async () => {
        try {
          const rows = await searchConversations(this.query.trim());
          if (seq === this.sequence) this.results = rows;
        } catch (_) {
          if (seq === this.sequence) this.error = "搜索失败，请重新输入重试";
        } finally {
          if (seq === this.sequence) this.busy = false;
        }
      }, 250);
    },
  },
  mounted() {
    this.$refs.query.focus();
  },
  beforeDestroy() {
    clearTimeout(this.timer);
    this.sequence++;
  },
  methods: {
    move(n) {
      if (this.results.length)
        this.active =
          (this.active + n + this.results.length) % this.results.length;
    },
    open() {
      if (this.results[this.active])
        this.$emit("select", this.results[this.active]);
    },
  },
};
</script>
