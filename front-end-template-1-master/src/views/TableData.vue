<template>
  <main class="tcm-manage">
    <!-- 顶部 Hero 状态条 -->
    <header class="tm-hero">
      <div class="tm-hero-left">
        <span class="tm-hero-eyebrow">TCM CASE INGESTION & GOVERNANCE</span>
        <div class="tm-hero-title-row">
          <h2>医案管理与入库中心</h2>
          <span v-if="state" class="hero-version-badge" :class="{ 'is-pinned': isPinned }">
            {{ versionBadgeText }}
          </span>
        </div>
        <p class="tm-hero-sub">
          基于本地校验数据包按批次事务入库，提供字段质量诊断、多条件组合检索、数据演示、多格式导出与不可变版本溯源
        </p>
      </div>

      <div class="tm-hero-actions" v-if="state">
        <span class="hero-status-pill" :class="state.online ? 'is-online' : 'is-offline'">
          <i></i>
          {{ state.online ? "调度器在线" : "调度器离线" }} ·
          {{ state.enabled ? "自动采集已开启" : "自动采集已暂停" }}
        </span>
        <button
          v-if="isPinned"
          type="button"
          class="tm-btn tm-btn-outline tm-btn-sm"
          @click="resetToLatest"
        >
          回到最新版本 (V{{ state.versionId }})
        </button>
        <button
          type="button"
          class="tm-btn tm-btn-ghost tm-btn-sm"
          :disabled="refreshing"
          @click="refresh(true)"
        >
          {{ refreshing ? "刷新中…" : "刷新数据" }}
        </button>
        <button
          type="button"
          class="tm-btn tm-btn-primary tm-btn-sm"
          :disabled="busy || !state.hasMore"
          @click="run"
        >
          {{ busy ? "正在采集中…" : pending ? "重试上次采集" : "立即采集" }}
        </button>
      </div>
    </header>

    <!-- 1. 顶部 KPI 统计 + 11 维字段完整性与缺失率诊断 -->
    <QualityOverview
      :state="state"
      :overview="overview"
      :loading="overviewLoading"
      :active-missing-field="(scope.filters && scope.filters.missingField) || ''"
      :active-version-label="versionBadgeText"
      @filter-missing="filterByMissing"
    />

    <!-- 2. 多条件检索、保存方案、自动滚动演示、详情弹窗 -->
    <div ref="explorerAnchor">
      <CaseExplorer
        v-if="state"
        ref="explorer"
        :scope="scope"
        @search="applySearch"
        @reset-all="resetToLatest"
        @queried="onExplorerQueried"
      />
    </div>

    <!-- 3. 采集任务控制台 + 多格式数据导出（双栏并排） -->
    <div class="tm-two-col">
      <CollectionHub
        :state="state"
        :busy="busy"
        :interval-busy="intervalBusy"
        :error="error"
        :pending-request="pending || ''"
        @toggle-auto="toggle"
        @update-interval="updateInterval"
        @collect-now="run"
        @refresh="refresh(true)"
      />
      <ExportPanel
        :request-scope="lastQueryRequest"
        :filtered-total="lastQueryTotal"
        :version-total="overview ? overview.total : state ? state.total : 0"
        :latest-version-id="state ? state.versionId : null"
      />
    </div>

    <!-- 4. 采集批次增长趋势与版本时间轴 -->
    <VersionTimeline
      :versions="versions"
      :active-version-id="effectiveVersionId"
      :active-after-version-id="scope.afterVersionId || null"
      :latest-version-id="state ? state.versionId : null"
      :is-pinned="isPinned"
      @select-version="selectVersion"
      @view-batch-added="viewBatchAdded"
      @reset-latest="resetToLatest"
    />
  </main>
</template>

<script>
import { observeCases } from "../api/caseUpdates";
import { get, post, errorText } from "../api/tcm";
import QualityOverview from "./tableData/QualityOverview.vue";
import CaseExplorer from "./tableData/CaseExplorer.vue";
import CollectionHub from "./tableData/CollectionHub.vue";
import ExportPanel from "./tableData/ExportPanel.vue";
import VersionTimeline from "./tableData/VersionTimeline.vue";

export default {
  name: "TableData",
  components: {
    QualityOverview,
    CaseExplorer,
    CollectionHub,
    ExportPanel,
    VersionTimeline,
  },
  data() {
    return {
      state: null,
      versions: [],
      overview: null,
      overviewLoading: false,
      scope: { filters: {} },
      pinnedVersionId: null,
      busy: false,
      intervalBusy: false,
      refreshing: false,
      error: "",
      seq: 0,
      pending: sessionStorage.getItem("collectionRequest"),
      lastQueryRequest: {},
      lastQueryTotal: 0,
    };
  },
  computed: {
    effectiveVersionId() {
      return this.scope.versionId || (this.state ? this.state.versionId : null);
    },
    isPinned() {
      return !!(
        this.state &&
        ((this.pinnedVersionId && this.pinnedVersionId !== this.state.versionId) ||
          this.scope.afterVersionId)
      );
    },
    versionBadgeText() {
      if (!this.state) return "";
      const v = this.effectiveVersionId || this.state.versionId;
      if (this.scope.afterVersionId) {
        return `V${this.scope.afterVersionId} → V${v} 批次新增`;
      }
      if (this.pinnedVersionId && this.pinnedVersionId !== this.state.versionId) {
        return `历史快照 V${v}`;
      }
      return `最新版本 V${v}`;
    },
  },
  created() {
    this.refresh(false);
    this.stop = observeCases(() => this.refresh(false));
    this.timer = setInterval(() => this.refresh(false), 15000);
  },
  beforeDestroy() {
    if (this.stop) this.stop();
    clearInterval(this.timer);
  },
  methods: {
    async refresh(manual = false) {
      const seq = ++this.seq;
      if (manual) this.refreshing = true;
      try {
        const [state, versions] = await Promise.all([
          get("/tcm/collection"),
          get("/tcm/versions").catch(() => this.versions),
        ]);
        if (seq !== this.seq) return;
        this.error = "";
        this.versions = Array.isArray(versions) ? versions : [];
        const versionChanged = !this.state || this.state.versionId !== state.versionId;
        this.state = state;

        const explorer = this.$refs.explorer;
        const canAutoUpdateScope =
          !this.isPinned &&
          (!explorer || (explorer.page === 1 && !explorer.assistant && !explorer.opened && !explorer.busy));

        if (versionChanged && canAutoUpdateScope) {
          this.scope = {
            versionId: state.versionId,
            filters: { ...(this.scope.filters || {}) },
          };
          await this.loadOverview(state.versionId);
        } else if (!this.overview) {
          await this.loadOverview(this.effectiveVersionId || state.versionId);
        }
      } catch (e) {
        if (seq === this.seq) this.error = errorText(e);
      } finally {
        if (manual) this.refreshing = false;
      }
    },
    async loadOverview(versionId) {
      if (!versionId) return;
      this.overviewLoading = true;
      try {
        const result = await post("/tcm/overview", { versionId });
        if (result.versionId === (this.effectiveVersionId || this.state?.versionId)) {
          this.overview = result;
        }
      } catch (e) {
        /* 概览加载失败不影响主操作，页面顶部有统一错误提示 */
      } finally {
        this.overviewLoading = false;
      }
    },
    applySearch(filters) {
      const targetVersion = this.pinnedVersionId || (this.state ? this.state.versionId : undefined);
      const next = {
        versionId: targetVersion,
        filters: { ...filters },
      };
      if (this.scope.afterVersionId) {
        next.afterVersionId = this.scope.afterVersionId;
      }
      this.scope = next;
    },
    filterByMissing(fieldKey) {
      const current = (this.scope.filters && this.scope.filters.missingField) || "";
      const nextFilters = { ...(this.scope.filters || {}) };
      if (current === fieldKey) {
        delete nextFilters.missingField;
      } else {
        nextFilters.missingField = fieldKey;
      }
      this.applySearch(nextFilters);
      this.$nextTick(() => {
        if (this.$refs.explorerAnchor) {
          this.$refs.explorerAnchor.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    },
    selectVersion(v) {
      this.pinnedVersionId = v.versionId;
      this.scope = {
        versionId: v.versionId,
        filters: { ...(this.scope.filters || {}) },
      };
      this.loadOverview(v.versionId);
      if (this.$refs.explorerAnchor) {
        this.$refs.explorerAnchor.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
    viewBatchAdded({ version, prevVersionId }) {
      this.pinnedVersionId = version.versionId;
      const next = {
        versionId: version.versionId,
        filters: { ...(this.scope.filters || {}) },
      };
      if (prevVersionId) {
        next.afterVersionId = prevVersionId;
      }
      this.scope = next;
      this.loadOverview(version.versionId);
      if (this.$refs.explorerAnchor) {
        this.$refs.explorerAnchor.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
    resetToLatest() {
      this.pinnedVersionId = null;
      const latestId = this.state ? this.state.versionId : undefined;
      this.scope = {
        versionId: latestId,
        filters: {},
      };
      this.loadOverview(latestId);
    },
    onExplorerQueried({ total, request }) {
      this.lastQueryTotal = total;
      this.lastQueryRequest = request;
    },
    async toggle() {
      if (!this.state || this.busy) return;
      this.busy = true;
      try {
        await this.$http.patch("/tcm/collection", { enabled: !this.state.enabled });
        await this.refresh(false);
        this.$message.success(this.state.enabled ? "已开启自动采集" : "已暂停自动采集");
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    async updateInterval(intervalMinutes) {
      if (!this.state || this.intervalBusy || this.busy) return;
      this.intervalBusy = true;
      try {
        const res = await this.$http.patch("/tcm/collection", { intervalMinutes });
        const nextState = res && res.data;
        if (nextState && typeof nextState.intervalMinutes === "number") {
          this.state = nextState;
        } else {
          await this.refresh(false);
        }
        this.$message.success(`自动采集间隔已更新为 ${intervalMinutes} 分钟`);
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.intervalBusy = false;
      }
    },
    async run() {
      if (!this.state || this.busy || !this.state.hasMore) return;
      this.busy = true;
      try {
        this.pending = this.pending || this.createUuid();
        sessionStorage.setItem("collectionRequest", this.pending);
        const result = await post("/tcm/collection", { requestId: this.pending });
        this.pending = null;
        sessionStorage.removeItem("collectionRequest");
        this.pinnedVersionId = null;
        this.$message.success(`采集成功 · 版本 V${result.versionId} 本次成功入库 ${result.inserted} 条医案`);
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        await this.refresh(false);
        this.busy = false;
      }
    },
    createUuid() {
      if (typeof crypto !== "undefined" && crypto.randomUUID) {
        return crypto.randomUUID();
      }
      return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        const v = c === "x" ? r : (r & 0x3) | 0x8;
        return v.toString(16);
      });
    },
  },
};
</script>

<style scoped>
.tcm-manage {
  width: min(1440px, 100%);
  margin: 8px auto 52px;
  padding: 12px 14px 20px;
  border-radius: 18px;
  background: radial-gradient(circle at 12% 0%, rgba(56, 189, 248, 0.14), transparent 42%),
    radial-gradient(circle at 88% 8%, rgba(94, 234, 212, 0.12), transparent 38%),
    linear-gradient(180deg, rgba(16, 44, 82, 0.42), rgba(10, 29, 58, 0.56));
  border: 1px solid rgba(96, 175, 250, 0.24);
  color: #f0f7ff;
  font-family: system-ui, "Microsoft YaHei", sans-serif;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.tm-hero {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding: 20px 24px;
  border-radius: 14px;
  background: radial-gradient(circle at 8% 20%, rgba(94, 234, 212, 0.22), transparent 45%),
    radial-gradient(circle at 92% 85%, rgba(96, 165, 250, 0.24), transparent 46%),
    linear-gradient(130deg, rgba(30, 82, 142, 0.92), rgba(20, 57, 104, 0.95) 55%, rgba(18, 68, 114, 0.94));
  border: 1px solid rgba(114, 204, 255, 0.48);
  box-shadow: 0 12px 30px rgba(6, 20, 44, 0.32), inset 0 1px 0 rgba(186, 236, 255, 0.36);
}

.tm-hero-left {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.tm-hero-eyebrow {
  font-size: 11px;
  letter-spacing: 0.16em;
  color: #7ef7e6;
  font-weight: 700;
}

.tm-hero-title-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.tm-hero-title-row h2 {
  margin: 0;
  font-size: clamp(22px, 2vw, 29px);
  font-weight: 750;
  color: #ffffff;
  letter-spacing: 0.03em;
  text-shadow: 0 2px 12px rgba(94, 234, 212, 0.25);
}

.hero-version-badge {
  padding: 4px 13px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 700;
  background: rgba(94, 234, 212, 0.22);
  border: 1px solid rgba(110, 247, 224, 0.58);
  color: #99f6e4;
  font-variant-numeric: tabular-nums;
}

.hero-version-badge.is-pinned {
  background: rgba(251, 191, 36, 0.22);
  border-color: rgba(252, 211, 77, 0.62);
  color: #fde68a;
}

.tm-hero-sub {
  margin: 0;
  font-size: 13.5px;
  color: #cbe3fa;
  line-height: 1.5;
}

.tm-hero-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.hero-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 13px;
  border-radius: 999px;
  font-size: 12.5px;
  border: 1px solid rgba(125, 211, 252, 0.44);
  background: rgba(19, 52, 92, 0.85);
  color: #e2f1ff;
}

.hero-status-pill i {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.hero-status-pill.is-online i {
  background: #4ade80;
  box-shadow: 0 0 10px #4ade80;
}

.hero-status-pill.is-offline i {
  background: #fcd34d;
  box-shadow: 0 0 8px rgba(252, 211, 77, 0.6);
}

.tm-two-col {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 18px;
  align-items: stretch;
}

/* 统一亮色按钮体系（透传至子组件） */
.tcm-manage ::v-deep .tm-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border-radius: 8px;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 600;
  padding: 8px 16px;
  border: 1px solid transparent;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
  transition: all 0.18s ease;
}

.tcm-manage ::v-deep .tm-btn-sm {
  font-size: 13px;
  padding: 6px 13px;
}

.tcm-manage ::v-deep .tm-btn-xs {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 6px;
}

.tcm-manage ::v-deep .tm-btn-primary {
  background: linear-gradient(120deg, #67f3dc, #4cc9ff);
  color: #06253b;
  border-color: rgba(207, 250, 254, 0.45);
  font-weight: 700;
  box-shadow: 0 4px 14px rgba(56, 189, 248, 0.28);
}

.tcm-manage ::v-deep .tm-btn-primary:hover:not(:disabled) {
  filter: brightness(1.07);
  transform: translateY(-1px);
  box-shadow: 0 6px 18px rgba(94, 234, 212, 0.36);
}

.tcm-manage ::v-deep .tm-btn-outline {
  background: rgba(30, 74, 126, 0.88);
  border-color: rgba(125, 211, 252, 0.58);
  color: #eff7ff;
}

.tcm-manage ::v-deep .tm-btn-outline:hover:not(:disabled) {
  border-color: #7ef7e6;
  color: #7ef7e6;
  background: rgba(36, 88, 146, 0.94);
}

.tcm-manage ::v-deep .tm-btn-ghost {
  background: rgba(24, 62, 108, 0.78);
  border-color: rgba(104, 175, 242, 0.42);
  color: #d6ebff;
}

.tcm-manage ::v-deep .tm-btn-ghost:hover:not(:disabled) {
  border-color: rgba(125, 211, 252, 0.78);
  color: #ffffff;
  background: rgba(32, 78, 132, 0.9);
}

.tcm-manage ::v-deep .tm-btn:disabled {
  opacity: 0.48;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.tcm-manage ::v-deep .tm-btn:focus-visible,
.tcm-manage ::v-deep button:focus-visible,
.tcm-manage ::v-deep input:focus-visible,
.tcm-manage ::v-deep select:focus-visible {
  outline: 2px solid #fde047;
  outline-offset: 2px;
}

@media (max-width: 1080px) {
  .tm-two-col {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .tcm-manage {
    padding: 8px;
    gap: 14px;
  }
  .tm-hero {
    padding: 15px 16px;
  }
}
</style>
