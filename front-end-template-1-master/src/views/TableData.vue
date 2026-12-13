<template>
  <main class="tcm-manage">
    <div class="ui-ph">
      <div>
        <div class="ui-crumb"><b>03</b> / CASE MANAGEMENT</div>
        <h1>医案管理 <span v-if="state" class="ui-badge" :class="isPinned || scope.afterVersionId ? 'warn' : 'acc'">{{ versionBadgeText }}</span></h1>
      </div>
      <div v-if="state" class="ui-act">
        <span v-if="!state.online" class="ui-badge warn">自动采集不可用</span>
        <button v-if="isPinned" type="button" class="ui-btn" @click="resetToLatest">回到最新版本 V{{ state.versionId }}</button>
        <button type="button" class="ui-btn" :disabled="refreshing" @click="refresh(true)">{{ refreshing ? "刷新中…" : "刷新数据" }}</button>
        <button type="button" class="ui-btn pri" :disabled="busy || !state.hasMore" @click="run">
          {{ busy ? "正在采集中…" : pending ? "重试上次采集" : "立即采集" }}
        </button>
      </div>
    </div>

    <!-- 1. 顶部统计、采集与导出、版本管理、字段质量诊断 -->
    <QualityOverview
      :state="state"
      :overview="overview"
      :loading="overviewLoading"
      :active-missing-field="(scope.filters && scope.filters.missingField) || ''"
      :active-version-label="versionBadgeText"
      @filter-missing="filterByMissing"
    >
      <div class="tm-collection-row">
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

      <template v-slot:side>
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
      </template>
    </QualityOverview>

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
  display: flex;
  flex-direction: column;
  gap: 14px;
  color: var(--text);
}

.ui-ph h1 .ui-badge {
  margin-left: 8px;
  vertical-align: 4px;
}

.tm-collection-row {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}

@media (max-width: 1100px) {
  .tm-collection-row {
    grid-template-columns: 1fr;
  }
}

/* 子组件沿用 tm-btn 类名，外观与 ui-btn 一致 */
.tcm-manage ::v-deep .tm-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border-radius: 9px;
  border: 1px solid var(--line2);
  background: var(--btn);
  color: var(--text);
  font: 500 13px var(--sans);
  white-space: nowrap;
  cursor: pointer;
  text-decoration: none;
  transition: background-color 0.16s, border-color 0.16s, color 0.16s;
}

.tcm-manage ::v-deep .tm-btn:hover:not(:disabled) {
  background: var(--btn-h);
  border-color: var(--accent-line);
}

.tcm-manage ::v-deep .tm-btn-sm {
  height: 30px;
  padding: 0 12px;
  font-size: 12.5px;
}

.tcm-manage ::v-deep .tm-btn-xs {
  height: 26px;
  padding: 0 10px;
  font-size: 12px;
  border-radius: 7px;
}

.tcm-manage ::v-deep .tm-btn-primary {
  background: linear-gradient(180deg, var(--accent-hi), var(--accent));
  border-color: var(--accent-edge);
  color: var(--ink);
  font-weight: 600;
}

.tcm-manage ::v-deep .tm-btn-primary:hover:not(:disabled) {
  background: linear-gradient(180deg, var(--accent-hi), var(--accent));
  border-color: var(--accent-edge);
  filter: brightness(1.06);
}

.tcm-manage ::v-deep .tm-btn-ghost {
  background: transparent;
  border-color: transparent;
  color: var(--text2);
}

.tcm-manage ::v-deep .tm-btn-ghost:hover:not(:disabled) {
  background: var(--accent-soft);
  border-color: transparent;
  color: var(--accent-text);
}

.tcm-manage ::v-deep .tm-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.tcm-manage ::v-deep :is(.tm-btn, button, input, select):focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
</style>
