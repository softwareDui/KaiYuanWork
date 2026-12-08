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
        <svg class="search-symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></svg>
        <input
          ref="query"
          v-model="query"
          placeholder="搜索对话或聊天内容…"
          aria-label="搜索标题和聊天内容"
          @keydown.down.prevent="move(1)"
          @keydown.up.prevent="move(-1)"
          @keydown.enter.prevent="open"
        /><button @click="$emit('close')" aria-label="关闭搜索">×</button>
      </div>
      <div v-if="query.trim()" class="search-results" :aria-busy="busy">
        <p v-if="busy">正在搜索…</p>
        <p v-else-if="error" role="alert">{{ error }}</p>
        <p v-else-if="!results.length">未找到相关对话</p>
        <button
          v-for="(hit, index) in results"
          ref="resultButtons"
          :key="index"
          :class="{ active: index === active }"
          @click="$emit('select', hit)"
        >
          <svg class="search-hit-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8l-5 3V6a2 2 0 0 1 2-2Z"/><path d="M7 9h10M7 13h6"/></svg>
          <div class="search-hit-content"><strong>{{ hit.title }}</strong>
            <span><template v-for="(part, partIndex) in segments(hit.snippet)"><mark v-if="part.match" :key="partIndex">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></span>
          </div>
        </button>
      </div>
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
    this.returnFocus = document.activeElement;
    this.$refs.query.focus();
  },
  beforeDestroy() {
    clearTimeout(this.timer);
    this.sequence++;
    if (this.returnFocus && this.returnFocus.isConnected) this.returnFocus.focus();
  },
  methods: {
    move(n) {
      if (this.results.length) {
        this.active =
          (this.active + n + this.results.length) % this.results.length;
        this.$nextTick(() => this.$refs.resultButtons?.[this.active]?.scrollIntoView({block:'nearest'}));
      }
    },
    segments(value) {
      const text = (value || '').replace(/\|?(?:\s*:?-{3,}:?\s*\|)+/g, ' ').replace(/[`*_#>]/g, '').replace(/\|/g, ' · ').replace(/\s+/g, ' ').trim(), term = this.query.trim();
      if (!term) return [{text, match:false}];
      const parts = []; let start = 0, index;
      while ((index = text.toLocaleLowerCase().indexOf(term.toLocaleLowerCase(), start)) !== -1) {
        if (index > start) parts.push({text:text.slice(start,index),match:false});
        parts.push({text:text.slice(index,index+term.length),match:true});
        start = index + term.length;
      }
      if (start < text.length) parts.push({text:text.slice(start),match:false});
      return parts;
    },
    open() {
      if (this.results[this.active])
        this.$emit("select", this.results[this.active]);
    },
  },
};
</script>
