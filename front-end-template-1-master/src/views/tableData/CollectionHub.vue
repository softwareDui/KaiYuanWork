<template>
  <section class="ui-card tm-console-card" aria-label="采集任务与调度控制台">
    <div class="console-head">
      <div>
        <div class="eyebrow-row">
          <span class="status-pill" :class="statusClass">
            <i class="pulse-dot"></i>
            {{ statusLabel }}
          </span>
        </div>
        <h3 class="panel-title">中医医案采集与调度控制台</h3>
      </div>

      <div class="console-actions">
        <button
          type="button"
          class="tm-btn tm-btn-outline"
          :disabled="busy || !state || !state.hasMore"
          @click="$emit('toggle-auto')"
        >
          {{ state && state.enabled ? "暂停自动采集" : "开启自动采集" }}
        </button>
        <button
          type="button"
          class="tm-btn tm-btn-primary"
          :disabled="busy || !state || !state.hasMore"
          @click="$emit('collect-now')"
        >
          {{
            busy
              ? "正在采集入库…"
              : !state || !state.hasMore
              ? "已全部入库"
              : pendingRequest
              ? "重试上次采集"
              : "立即采集"
          }}
        </button>
      </div>
    </div>

    <div v-if="state" class="console-body">
      <!-- 采集池总进度条 -->
      <div class="pool-progress-box">
        <div class="pool-progress-head">
          <span>
            数据来源：<b>中医医案数据集</b>
          </span>
          <span class="pool-nums">
            已入库 <b>{{ formatNum(state.total) }}</b> / {{ formatNum(state.poolTotal) }} 条
            （{{ progressPctText }}）
          </span>
        </div>
        <div class="pool-bar">
          <span class="pool-bar-fill" :style="{ width: progressPct + '%' }"></span>
        </div>
        <div class="pool-progress-foot">
          <span>
            待采集池剩余 {{ formatNum(state.poolRemaining) }} 条 · 单次模拟成功采集
            {{ state.batchMin || 320 }}–{{ state.batchMax || 880 }} 条
          </span>
          <span>当前自动间隔：{{ currentInterval }} 分钟</span>
        </div>
      </div>

      <!-- 自动采集周期设置（可手动选择或自定义） -->
      <div class="interval-box">
        <div class="interval-head">
          <span class="interval-title">自动采集时间间隔</span>
        </div>
        <div class="interval-controls">
          <div class="interval-presets" role="group" aria-label="快速选择采集间隔">
            <button
              v-for="m in presetIntervals"
              :key="m"
              type="button"
              :class="['interval-pill', { active: currentInterval === m }]"
              :disabled="intervalBusy || busy"
              @click="applyInterval(m)"
            >
              {{ m }} 分钟
            </button>
          </div>
          <div class="interval-custom">
            <input
              v-model.number="customMinutes"
              type="number"
              min="1"
              max="1440"
              step="1"
              aria-label="自定义采集间隔分钟数"
              class="interval-input"
              @keyup.enter="applyCustomInterval"
            />
            <span class="interval-unit">分钟</span>
            <button
              type="button"
              class="tm-btn tm-btn-outline tm-btn-xs"
              :disabled="intervalBusy || busy || !isValidCustom"
              @click="applyCustomInterval"
            >
              {{ intervalBusy ? "保存中…" : "应用" }}
            </button>
          </div>
        </div>
      </div>

      <!-- 调度与心跳明细 -->
      <div class="task-meta-grid">
        <div class="task-meta-item">
          <span class="meta-label">采集服务</span>
          <strong :class="state.online ? 'text-teal' : 'text-amber'">
            {{ state.online ? "在线运行中" : "离线（手动采集可用）" }}
          </strong>
          <small>{{ state.schedulerSeen ? "最近检查：" + formatTime(state.schedulerSeen) : "尚未检查" }}</small>
        </div>

        <div class="task-meta-item">
          <span class="meta-label">自动采集策略</span>
          <strong :class="state.enabled ? 'text-teal' : 'text-muted'">
            {{ state.enabled ? "已开启 · 每 " + currentInterval + " 分钟" : "已暂停" }}
          </strong>
          <small>
            {{
              state.nextAt
                ? "下次计划：" + formatTime(state.nextAt)
                : state.enabled && !state.online
                ? "自动采集暂不可用"
                : ""
            }}
          </small>
        </div>

        <div class="task-meta-item">
          <span class="meta-label">版本与异常状态</span>
          <strong :class="state.failed ? 'text-red' : 'text-blue'">
            {{ state.failed ? "异常待重试" : "V" + state.versionId + " 正常" }}
          </strong>
          <small v-if="pendingRequest">上次采集尚未确认</small>
        </div>
      </div>
    </div>

    <div v-if="error" class="console-error" role="alert">
      <span>{{ error }}</span>
      <button type="button" class="tm-btn tm-btn-sm tm-btn-outline" @click="$emit('refresh')">
        刷新状态
      </button>
    </div>
  </section>
</template>

<script>
import { formatTime } from "./meta";

export default {
  name: "CollectionHub",
  props: {
    state: { type: Object, default: null },
    busy: { type: Boolean, default: false },
    intervalBusy: { type: Boolean, default: false },
    error: { type: String, default: "" },
    pendingRequest: { type: String, default: "" },
  },
  data() {
    return {
      presetIntervals: [1, 3, 5, 10, 15, 30, 60],
      customMinutes: 5,
    };
  },
  watch: {
    "state.intervalMinutes": {
      immediate: true,
      handler(val) {
        if (typeof val === "number" && val >= 1) {
          this.customMinutes = val;
        }
      },
    },
  },
  computed: {
    currentInterval() {
      return (this.state && this.state.intervalMinutes) || 5;
    },
    isValidCustom() {
      const n = Number(this.customMinutes);
      return Number.isInteger(n) && n >= 1 && n <= 1440 && n !== this.currentInterval;
    },
    progressPct() {
      if (!this.state || !this.state.poolTotal) return 0;
      return Math.min(100, (100 * this.state.total) / this.state.poolTotal);
    },
    progressPctText() {
      if (!this.state || !this.state.poolTotal) return "—";
      return this.progressPct.toFixed(2) + "%";
    },
    statusClass() {
      const s = this.state;
      if (!s) return "is-muted";
      if (s.failed) return "is-danger";
      if (!s.hasMore) return "is-done";
      if (s.enabled && s.online) return "is-running";
      if (s.enabled && !s.online) return "is-warn";
      return "is-paused";
    },
    statusLabel() {
      const s = this.state;
      if (!s) return "读取中";
      if (s.failed) return "调度异常";
      if (!s.hasMore) return "采集完成";
      if (s.enabled && s.online) return "自动采集中";
      if (s.enabled && !s.online) return "自动采集不可用";
      return "已暂停";
    },
  },
  methods: {
    formatTime,
    formatNum(n) {
      if (n === null || n === undefined) return "—";
      return Number(n).toLocaleString("zh-CN");
    },
    applyInterval(minutes) {
      if (this.intervalBusy || this.busy || minutes === this.currentInterval) return;
      this.customMinutes = minutes;
      this.$emit("update-interval", minutes);
    },
    applyCustomInterval() {
      const n = Number(this.customMinutes);
      if (!Number.isInteger(n) || n < 1 || n > 1440) {
        this.$message && this.$message.warning("请输入 1 至 1440 之间的整数分钟数");
        return;
      }
      if (n !== this.currentInterval) {
        this.$emit("update-interval", n);
      }
    },
  },
};
</script>

<style scoped>
.tm-console-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.console-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.eyebrow-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}

.eyebrow-tag {
  font-size: 11px;
  letter-spacing: 0.14em;
  color: var(--accent-text);
  font-weight: 700;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid transparent;
}

.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

.is-running {
  background: var(--ok-soft);
  border-color: var(--ok);
  color: var(--ok);
}
.is-running .pulse-dot {
  box-shadow: none;
}
.is-warn {
  background: var(--warn-soft);
  border-color: var(--warn);
  color: var(--warn);
}
.is-danger {
  background: var(--bad-soft);
  border-color: var(--bad);
  color: var(--bad);
}
.is-paused,
.is-muted {
  background: var(--inset);
  border-color: var(--line2);
  color: var(--text);
}
.is-done {
  background: var(--info-soft);
  border-color: var(--line2);
  color: var(--text);
}

.panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  letter-spacing: 0.02em;
  color: var(--text);
}

.panel-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--text2);
  line-height: 1.5;
}

.console-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.console-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.pool-progress-box {
  background: var(--inset);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pool-progress-head,
.pool-progress-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.pool-progress-head b {
  color: var(--text);
}

.pool-nums b {
  color: var(--accent-text);
}

.pool-bar {
  height: 8px;
  border-radius: 999px;
  background: var(--inset);
  overflow: hidden;
}

.pool-bar-fill {
  display: block;
  height: 100%;
  min-width: 4px;
  border-radius: 999px;
  background: linear-gradient(180deg, var(--accent-hi), var(--accent));
  transition: width 0.35s ease;
}

.pool-progress-foot {
  color: var(--text2);
  font-size: 12px;
}

.interval-box {
  background: var(--inset);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 12px 15px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.interval-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
}

.interval-title {
  font-size: 13px;
  font-weight: 650;
  color: var(--text);
}

.interval-head small {
  font-size: 12px;
  color: var(--text2);
}

.interval-controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.interval-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.interval-pill {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--line2);
  background: var(--inset);
  color: var(--text);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
  font-variant-numeric: tabular-nums;
}

.interval-pill:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--accent-text);
}

.interval-pill.active {
  background: linear-gradient(180deg, var(--accent-hi), var(--accent));
  border-color: transparent;
  color: var(--ink);
  font-weight: 700;
}

.interval-pill:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.interval-custom {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.interval-input {
  width: 68px;
  height: 28px;
  padding: 2px 8px;
  border-radius: 7px;
  border: 1px solid var(--line2);
  background: var(--inset);
  color: var(--text);
  font-size: 12.5px;
  text-align: center;
  color-scheme: dark;
  font-variant-numeric: tabular-nums;
}

.interval-input:focus {
  outline: none;
  border-color: var(--accent);
}

.interval-unit {
  font-size: 12px;
  color: var(--text2);
}

.task-meta-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.task-meta-item {
  background: var(--glass);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.meta-label {
  font-size: 12px;
  color: var(--text2);
}

.task-meta-item strong {
  font-size: 15px;
  font-variant-numeric: tabular-nums;
}

.task-meta-item small {
  font-size: 12px;
  color: var(--text2);
  line-height: 1.4;
}

.text-teal {
  color: var(--accent-text);
}
.text-amber {
  color: var(--warn);
}
.text-red {
  color: var(--bad);
}
.text-blue {
  color: var(--text);
}
.text-muted {
  color: var(--text);
}

.console-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--bad-soft);
  border: 1px solid var(--bad);
  color: var(--bad);
  font-size: 13px;
}

@media (max-width: 820px) {
  .task-meta-grid {
    grid-template-columns: 1fr;
  }
}
</style>
