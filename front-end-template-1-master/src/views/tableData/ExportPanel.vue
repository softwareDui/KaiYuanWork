<template>
  <section class="tm-card tm-export-card" aria-label="多格式数据导出与入库说明">
    <div class="export-head">
      <div>
        <span class="eyebrow-tag">DATA EXCHANGE</span>
        <h3 class="panel-title">数据导出与格式转换</h3>
        <p class="panel-sub">支持基于不可变版本导出全部或当前筛选范围医案，自动执行公式注入防护与隐私字段脱敏</p>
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
          <small>{{ fmt.desc }}</small>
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
      提示：Excel 单次最多导出 50,000 条记录，当前匹配数超出上限，请缩小筛选范围或改用 CSV 格式。
    </p>

    <!-- 标准化入库说明（替代旧版手工导入） -->
    <div class="ingestion-note">
      <div class="note-title">标准化批次入库机制说明</div>
      <p>
        当前系统对接经过 SHA-256 与行数校验的标准化中医医案数据包，按批次顺序事务入库并生成不可变版本（<code>batch_id</code>），取代旧版任意文件覆盖导入与全库回滚，以确保统计口径、对比分析与历史报告可 100% 复现。
      </p>
    </div>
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
        { value: "csv", badge: "CSV", title: "CSV 表格", desc: "流式导出 · 支持百万行级" },
        { value: "xlsx", badge: "XLSX", title: "Excel 工作簿", desc: "带表头样式 · 上限 5 万条" },
        { value: "json", badge: "JSON", title: "结构化 JSON", desc: "UTF-8 缩进 · 便于二次分析" },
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
  background: linear-gradient(155deg, rgba(23, 62, 110, 0.92), rgba(14, 41, 78, 0.96));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 14px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  box-shadow: 0 10px 24px rgba(5, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
}

.eyebrow-tag {
  display: inline-block;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #93c5fd;
  font-weight: 700;
  margin-bottom: 5px;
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

.export-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.block-label {
  font-size: 12.5px;
  font-weight: 600;
  color: #d6ebff;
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
  border: 1px solid rgba(104, 178, 246, 0.4);
  background: rgba(24, 64, 114, 0.8);
  color: #f0f7ff;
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
  color: #b5d2ef;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.range-btn:hover {
  border-color: rgba(126, 247, 230, 0.65);
}

.range-btn.active {
  border-color: #67f3dc;
  background: linear-gradient(155deg, rgba(30, 96, 130, 0.9), rgba(22, 68, 108, 0.94));
  box-shadow: 0 0 0 1px rgba(103, 243, 220, 0.32);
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
  border: 1px solid rgba(104, 178, 246, 0.4);
  background: rgba(24, 64, 114, 0.8);
  color: #f0f7ff;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 4px;
  transition: all 0.18s ease;
}

.format-card:hover {
  border-color: rgba(125, 211, 252, 0.72);
}

.format-card.active {
  border-color: #7dd3fc;
  background: linear-gradient(155deg, rgba(37, 88, 152, 0.92), rgba(26, 67, 120, 0.95));
  box-shadow: 0 0 0 1px rgba(125, 211, 252, 0.35);
}

.format-ext {
  display: inline-block;
  align-self: flex-start;
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 11px;
  font-weight: 700;
  background: rgba(96, 165, 250, 0.28);
  color: #dbeafe;
}

.format-name {
  font-size: 13.5px;
  font-weight: 650;
}

.format-card small {
  font-size: 11.5px;
  color: #b5d2ef;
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
  color: #d6ebff;
  font-variant-numeric: tabular-nums;
}

.export-summary b {
  color: #7ef7e6;
}

.export-warn {
  margin: 0;
  padding: 8px 12px;
  border-radius: 8px;
  background: rgba(245, 158, 11, 0.2);
  border: 1px solid rgba(252, 211, 77, 0.48);
  color: #fef3c7;
  font-size: 12.5px;
}

.ingestion-note {
  margin-top: auto;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(20, 56, 100, 0.82);
  border: 1px solid rgba(104, 182, 250, 0.3);
  border-left: 3px solid #67f3dc;
}

.note-title {
  font-size: 13px;
  font-weight: 650;
  color: #e0f2fe;
  margin-bottom: 4px;
}

.ingestion-note p {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: #bdd7f2;
}

.ingestion-note code {
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(94, 234, 212, 0.18);
  color: #99f6e4;
}

@media (max-width: 640px) {
  .range-tabs,
  .format-grid {
    grid-template-columns: 1fr;
  }
}
</style>
