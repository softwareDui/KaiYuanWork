<template>
  <section class="tm-card tm-console-card" aria-label="采集任务与调度控制台">
    <div class="console-head">
      <div>
        <div class="eyebrow-row">
          <span class="eyebrow-tag">COLLECTION ENGINE</span>
          <span class="status-pill" :class="statusClass">
            <i class="pulse-dot"></i>
            {{ statusLabel }}
          </span>
        </div>
        <h3 class="panel-title">中医医案采集与调度控制台</h3>
        <p class="panel-sub">{{ scheduleSummary }}</p>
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
            数据源：<b>{{ state.sourceCode || "tcm_struct_general_v2" }}</b>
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
          <small>支持预设快速切换或自定义 1–1440 分钟，修改后自动调度即时生效</small>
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
          <span class="meta-label">后台调度器</span>
          <strong :class="state.online ? 'text-teal' : 'text-amber'">
            {{ state.online ? "在线运行中" : "离线（手动采集可用）" }}
          </strong>
          <small>最近心跳：{{ state.schedulerSeen ? formatTime(state.schedulerSeen) : "未启动调度器" }}</small>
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
                ? "等待启动 python -m medical_app.scheduler"
                : "可随时调整间隔或启停自动任务"
            }}
          </small>
        </div>

        <div class="task-meta-item">
          <span class="meta-label">版本与异常状态</span>
          <strong :class="state.failed ? 'text-red' : 'text-blue'">
            {{ state.failed ? "异常待重试" : "V" + state.versionId + " 正常" }}
          </strong>
          <small>
            {{
              pendingRequest
                ? "检测到未确认请求，可幂等重试"
                : "事务失败自动整批回滚，保障版本一致"
            }}
          </small>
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
      if (s.enabled && !s.online) return "调度器离线";
      return "已暂停";
    },
    scheduleSummary() {
      const s = this.state;
      if (!s) return "正在连接后端采集服务…";
      if (!s.hasMore) return "采集池全部 306,633 条医案已入库完毕，不可变版本记录可供历史溯源。";
      if (s.failed) return "上一次自动调度任务异常，已保留进度游标等待重试；手动采集仍可立即执行。";
      const min = s.batchMin || 320;
      const max = s.batchMax || 880;
      if (!s.enabled) {
        return `自动采集已暂停（当前设定间隔 ${this.currentInterval} 分钟），点击「立即采集」将模拟单次抓取并动态入库 ${min}–${max} 条医案。`;
      }
      if (!s.online) {
        return `已开启自动采集（每 ${this.currentInterval} 分钟），后台调度服务离线（需运行 python -m medical_app.scheduler）；手动采集独立可用。`;
      }
      return `自动调度运行中（间隔 ${this.currentInterval} 分钟）· 下次预计执行 ${formatTime(s.nextAt)}`;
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
  background: linear-gradient(155deg, rgba(23, 62, 110, 0.92), rgba(14, 41, 78, 0.96));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 14px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-shadow: 0 10px 24px rgba(5, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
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
  color: #7ef7e6;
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
  background: rgba(16, 185, 129, 0.22);
  border-color: rgba(110, 231, 183, 0.55);
  color: #a7f3d0;
}
.is-running .pulse-dot {
  box-shadow: 0 0 8px #34d399;
}
.is-warn {
  background: rgba(245, 158, 11, 0.22);
  border-color: rgba(252, 211, 77, 0.55);
  color: #fde68a;
}
.is-danger {
  background: rgba(239, 68, 68, 0.22);
  border-color: rgba(248, 113, 113, 0.55);
  color: #fecaca;
}
.is-paused,
.is-muted {
  background: rgba(148, 163, 184, 0.22);
  border-color: rgba(203, 213, 225, 0.42);
  color: #e2e8f0;
}
.is-done {
  background: rgba(56, 189, 248, 0.22);
  border-color: rgba(125, 211, 252, 0.55);
  color: #bae6fd;
}

.panel-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #ffffff;
}

.panel-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #bdd7f2;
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
  background: rgba(20, 56, 100, 0.85);
  border: 1px solid rgba(104, 182, 250, 0.38);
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
  color: #d6ebff;
  font-variant-numeric: tabular-nums;
}

.pool-progress-head b {
  color: #ffffff;
}

.pool-nums b {
  color: #7ef7e6;
}

.pool-bar {
  height: 8px;
  border-radius: 999px;
  background: rgba(42, 84, 134, 0.92);
  overflow: hidden;
}

.pool-bar-fill {
  display: block;
  height: 100%;
  min-width: 4px;
  border-radius: 999px;
  background: linear-gradient(90deg, #60a5fa, #38bdf8 55%, #67f3dc);
  transition: width 0.35s ease;
}

.pool-progress-foot {
  color: #b5d2ef;
  font-size: 12px;
}

.interval-box {
  background: rgba(20, 56, 100, 0.85);
  border: 1px solid rgba(104, 182, 250, 0.36);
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
  color: #e6f2ff;
}

.interval-head small {
  font-size: 12px;
  color: #a3c5e6;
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
  border: 1px solid rgba(104, 178, 246, 0.42);
  background: rgba(24, 66, 118, 0.8);
  color: #d6ebff;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
  font-variant-numeric: tabular-nums;
}

.interval-pill:hover:not(:disabled) {
  border-color: #7ef7e6;
  color: #7ef7e6;
}

.interval-pill.active {
  background: linear-gradient(120deg, #67f3dc, #4cc9ff);
  border-color: transparent;
  color: #06253b;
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
  border: 1px solid rgba(108, 182, 248, 0.52);
  background: rgba(16, 46, 86, 0.92);
  color: #ffffff;
  font-size: 12.5px;
  text-align: center;
  color-scheme: dark;
  font-variant-numeric: tabular-nums;
}

.interval-input:focus {
  outline: none;
  border-color: #67f3dc;
}

.interval-unit {
  font-size: 12px;
  color: #b5d2ef;
}

.task-meta-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.task-meta-item {
  background: linear-gradient(160deg, rgba(28, 74, 128, 0.78), rgba(19, 53, 96, 0.85));
  border: 1px solid rgba(104, 178, 246, 0.34);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.meta-label {
  font-size: 12px;
  color: #b5d2ef;
}

.task-meta-item strong {
  font-size: 15px;
  font-variant-numeric: tabular-nums;
}

.task-meta-item small {
  font-size: 12px;
  color: #a3c5e6;
  line-height: 1.4;
}

.text-teal {
  color: #7ef7e6;
}
.text-amber {
  color: #fde68a;
}
.text-red {
  color: #fecaca;
}
.text-blue {
  color: #bae6fd;
}
.text-muted {
  color: #e2e8f0;
}

.console-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background: rgba(239, 68, 68, 0.18);
  border: 1px solid rgba(248, 113, 113, 0.5);
  color: #fecaca;
  font-size: 13px;
}

@media (max-width: 820px) {
  .task-meta-grid {
    grid-template-columns: 1fr;
  }
}
</style>
