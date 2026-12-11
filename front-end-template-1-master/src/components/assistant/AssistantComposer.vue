<template>
  <div class="assistant-composer">
    <div class="composer-box">
      <textarea
        ref="input"
        :value="value"
        @input="input"
        @keydown.enter="enter"
        placeholder="询问系统数据，或继续追问…"
        aria-label="输入问题"
        rows="2"
        maxlength="4000"
      /><button
        v-if="busy"
        class="stop-button"
        @click="$emit('stop')"
        aria-label="停止生成"
        title="停止生成"
      >
        <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><rect x="4.5" y="4.5" width="11" height="11" rx="1.5"/></svg></button
      ><button
        v-else
        class="send-button"
        :disabled="!value.trim() || !connected || submitting"
        @click="$emit('send')"
        aria-label="发送问题"
        title="发送问题"
      >
        ➤
      </button>
    </div>
    <div class="composer-hint">
      <span>{{ connected ? "DeepSeek" : "正在连接对话服务…" }}</span
      ><span>Enter 发送 · Shift + Enter 换行</span>
    </div>
  </div>
</template>
<script>
export default {
  props: {
    value: { type: String, default: "" },
    busy: Boolean,
    connected: Boolean,
    submitting: Boolean,
  },
  watch: { value() { this.$nextTick(this.fitHeight); } },
  mounted() { this.fitHeight(); },
  methods: {
    input(event) {
      this.$emit('input', event.target.value);
      this.fitHeight();
    },
    fitHeight() {
      const input = this.$refs.input;
      if (!input) return;
      input.style.height = 'auto';
      input.style.height = Math.min(input.scrollHeight, 150) + 'px';
    },
    enter(event) {
      if (event.isComposing || event.shiftKey) return;
      event.preventDefault();
      if (!this.busy && !this.submitting && this.connected && this.value.trim())
        this.$emit("send");
    },
    focus() {
      this.$refs.input.focus();
    },
  },
};
</script>
