<template>
  <div class="assistant-composer">
    <div class="composer-box">
      <textarea
        ref="input"
        :value="value"
        @input="$emit('input', $event.target.value)"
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
      >
        ■ 停止</button
      ><button
        v-else
        class="send-button"
        :disabled="!value.trim() || !connected || submitting"
        @click="$emit('send')"
        aria-label="发送问题"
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
  methods: {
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
