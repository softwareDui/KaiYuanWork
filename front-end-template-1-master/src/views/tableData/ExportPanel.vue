<template>
  <section class="ui-card tm-export-card" aria-label="多格式数据导出与入库说明">
    <div class="export-head">
      <div>
        <h3 class="panel-title">数据导出与格式转换</h3>
      </div>
    </div>

    <!-- 导出范围选择 -->
    <div class="export-block">
      <div class="block-label">导出范围</div>
      <div class="range-tabs" role="radiogroup" aria-label="导出范围">
        <button
          type="button"
          :class="['range-btn', { active: scopeMode === 'filtered' }]"
          @click="scopeMode = 'filtered'"
        >
          当前筛选范围
          <small>{{ currentScopeText }}（{{ formatNum(filteredTotal) }} 条）</small>
        </button>
        <button
          type="button"
          :class="['range-btn', { active: scopeMode === 'all' }]"
          @click="scopeMode = 'all'"
        >
          当前版本全量
          <small>V{{ effectiveVersionId }} 全部医案（{{ formatNum(versionTotal) }} 条）</small>
        </button>
      </div>
    </div>

    <!-- 导出格式卡片 -->
    <div class="export-block">
      <div class="block-label">导出格式</div>
      <div class="format-grid">
        <button
          v-for="fmt in formats"
          :key="fmt.value"
          type="button"
          :class="['format-card', { active: selectedFormat === fmt.value }]"
          @click="selectedFormat = fmt.value"
        >
          <span class="format-ext">{{ fmt.badge }}</span>
          <span class="format-name">{{ fmt.title }}</span>
        </button>
      </div>
    </div>

    <div class="export-footer">
      <div class="export-summary">
        将导出 <b>V{{ effectiveVersionId }}</b> ·
        {{ scopeMode === "filtered" ? currentScopeText : "全部医案" }} ·
        <b>{{ formatNum(targetCount) }} 条</b>（{{ selectedFormat.toUpperCase() }}）
      </div>
      <button
        type="button"
        class="tm-btn tm-btn-primary"
        :disabled="exporting || !effectiveVersionId || targetCount === 0"
        @click="handleExport"
      >
        {{ exporting ? "正在生成导出文件…" : "立即导出文件" }}
      </button>
    </div>

    <p v-if="selectedFormat === 'xlsx' && targetCount > 50000" class="export-warn">
      超过 Excel 的 50,000 条上限。请缩小范围或导出 CSV。
    </p>

  </section>
</template>

<script>
import { download, errorText } from "../../api/tcm";
import { describeScope } from "./meta";

export default {
  name: "ExportPanel",
  props: {
    requestScope: { type: Object, default: () => ({}) },
    filteredTotal: { type: Number, default: 0 },
    versionTotal: { type: Number, default: 0 },
    latestVersionId: { type: Number, default: null },
  },
  data() {
    return {
      scopeMode: "filtered",
      selectedFormat: "csv",
      exporting: false,
      formats: [
        { value: "csv", badge: "CSV", title: "CSV 表格" },
        { value: "xlsx", badge: "XLSX", title: "Excel 工作簿" },
        { value: "json", badge: "JSON", title: "JSON 数据" },
      ],
    };
  },
  computed: {
    effectiveVersionId() {
      return (this.requestScope && this.requestScope.versionId) || this.latestVersionId;
    },
    currentScopeText() {
      return describeScope(
        (this.requestScope && this.requestScope.filters) || {},
        this.requestScope && this.requestScope.afterVersionId
      );
    },
    targetCount() {
      return this.scopeMode === "filtered" ? this.filteredTotal : this.versionTotal;
    },
  },
  methods: {
    formatNum(n) {
      if (n === null || n === undefined) return "—";
      return Number(n).toLocaleString("zh-CN");
    },
    async handleExport() {
      if (!this.effectiveVersionId || this.exporting) return;
      if (this.selectedFormat === "xlsx" && this.targetCount > 50000) {
        this.$message.warning("Excel 单次最多导出 50,000 条，请缩小筛选范围或改用 CSV 格式");
        return;
      }
      this.exporting = true;
      try {
        const payload =
          this.scopeMode === "filtered"
            ? { ...this.requestScope, versionId: this.effectiveVersionId, format: this.selectedFormat }
            : { versionId: this.effectiveVersionId, filters: {}, format: this.selectedFormat };
        const filename = `tcm-cases-V${this.effectiveVersionId}.${this.selectedFormat}`;
        await download("/tcm/cases/export", payload, filename);
        this.$message.success(`已开始下载 ${filename}`);
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.exporting = false;
      }
    },
  },
};
</script>

<style scoped>
.tm-export-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.eyebrow-tag {
  display: inline-block;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: var(--accent-text);
  font-weight: 700;
  margin-bottom: 5px;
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

.export-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.block-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
}

.range-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.range-btn {
  text-align: left;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line2);
  background: var(--inset);
  color: var(--text);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 13.5px;
  font-weight: 650;
  transition: all 0.18s ease;
}

.range-btn small {
  font-weight: 400;
  font-size: 12px;
  color: var(--text2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.range-btn:hover {
  border-color: var(--accent-line);
}

.range-btn.active {
  border-color: var(--accent);
  background: var(--glass);
  box-shadow: none;
}

.format-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.format-card {
  text-align: left;
  padding: 11px 12px;
  border-radius: 10px;
  border: 1px solid var(--line2);
  background: var(--inset);
  color: var(--text);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 4px;
  transition: all 0.18s ease;
}

.format-card:hover {
  border-color: var(--line2);
}

.format-card.active {
  border-color: var(--line2);
  background: var(--glass);
  box-shadow: none;
}

.format-ext {
  display: inline-block;
  align-self: flex-start;
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 11px;
  font-weight: 700;
  background: var(--info-soft);
  color: var(--text);
}

.format-name {
  font-size: 13.5px;
  font-weight: 650;
}

.format-card small {
  font-size: 11.5px;
  color: var(--text2);
}

.export-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 4px;
}

.export-summary {
  font-size: 13px;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.export-summary b {
  color: var(--accent-text);
}

.export-warn {
  margin: 0;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--warn-soft);
  border: 1px solid var(--warn);
  color: var(--warn);
  font-size: 12.5px;
}

.ingestion-note {
  margin-top: auto;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--inset);
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
}

.note-title {
  font-size: 13px;
  font-weight: 650;
  color: var(--text);
  margin-bottom: 4px;
}

.ingestion-note p {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--text2);
}

.ingestion-note code {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--accent-soft);
  color: var(--accent-text);
}

@media (max-width: 640px) {
  .range-tabs,
  .format-grid {
    grid-template-columns: 1fr;
  }
}
</style>
