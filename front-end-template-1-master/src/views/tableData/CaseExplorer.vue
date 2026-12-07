<template>
  <section class="tm-card tm-explorer" aria-label="多条件医案检索与数据演示">
    <!-- 顶部栏 -->
    <div class="explorer-head">
      <div>
        <span class="eyebrow-tag">CASE EXPLORER</span>
        <h3 class="panel-title">医案检索与数据演示</h3>
        <p class="panel-sub">
          支持多条件交集筛选、常用方案保存、逐行自动滚动演示与脱敏病例详情查看
        </p>
      </div>

      <div class="explorer-head-actions">
        <button
          type="button"
          class="tm-btn tm-btn-sm"
          :class="autoScroll ? 'tm-btn-primary' : 'tm-btn-outline'"
          :aria-pressed="autoScroll"
          @click="toggleAutoScroll"
          title="开启后将逐行自动滚动浏览当前列表，鼠标悬停或手动滚动时自动暂停"
        >
          {{ autoScroll ? (scrollPaused ? "演示中（已暂停）" : "停止自动演示") : "自动滚动演示" }}
        </button>
        <button
          type="button"
          class="tm-btn tm-btn-outline tm-btn-sm"
          :disabled="!data || busy"
          @click="assistant = true"
        >
          分析这些医案
        </button>
        <button
          type="button"
          class="tm-btn tm-btn-ghost tm-btn-sm"
          :disabled="saving || !data || !data.total"
          @click="quickExportCsv"
        >
          {{ saving ? "导出中…" : "导出 CSV" }}
        </button>
      </div>
    </div>

    <!-- 多条件组合检索表单 -->
    <form class="filter-panel" @submit.prevent="submitSearch">
      <div class="filter-primary-row">
        <div class="field-group">
          <span class="field-label">性别</span>
          <div class="seg-group" role="group" aria-label="性别筛选">
            <button
              v-for="opt in sexOptions"
              :key="opt.value"
              type="button"
              :class="['seg-btn', { active: (draft.sex || '') === opt.value }]"
              @click="setDraft('sex', opt.value)"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <label class="field-group field-age">
          <span class="field-label">年龄段</span>
          <select
            class="tm-input"
            aria-label="年龄段"
            :value="draft.ageBand == null ? '' : draft.ageBand"
            @change="setDraft('ageBand', $event.target.value)"
          >
            <option value="">全部年龄</option>
            <option v-for="(age, i) in ages" :key="age" :value="i">{{ age }}</option>
          </select>
        </label>

        <label class="field-group field-keyword">
          <span class="field-label">主诉 / 现病史关键词</span>
          <input
            class="tm-input"
            type="text"
            maxlength="100"
            :value="draft.keyword || ''"
            @input="setDraft('keyword', $event.target.value)"
            placeholder="如：咳嗽、失眠、恶寒发热…"
          />
        </label>

        <div class="filter-btns">
          <button
            type="button"
            class="tm-btn tm-btn-ghost tm-btn-sm"
            :aria-expanded="showAdvanced"
            @click="showAdvanced = !showAdvanced"
          >
            {{ showAdvanced ? "收起高级筛选" : "更多组合条件" }}
            <span v-if="advancedCount" class="adv-dot">{{ advancedCount }}</span>
          </button>
          <button type="button" class="tm-btn tm-btn-ghost tm-btn-sm" @click="resetAll">
            重置
          </button>
          <button type="submit" class="tm-btn tm-btn-primary tm-btn-sm">执行查询</button>
        </div>
      </div>

      <!-- 高级组合条件（可同时填写多项） -->
      <div v-if="showAdvanced" class="filter-advanced-grid">
        <label v-for="dim in advancedDimensions" :key="dim.key" class="field-group">
          <span class="field-label">{{ dim.label }}</span>
          <input
            class="tm-input"
            type="text"
            :list="'tm-opt-' + dim.key + '-' + _uid"
            :value="draft[dim.key] || ''"
            :placeholder="dim.placeholder"
            @focus="loadSuggestions(dim.key)"
            @input="onSuggestInput(dim.key, $event.target.value)"
          />
          <datalist :id="'tm-opt-' + dim.key + '-' + _uid">
            <option v-for="item in suggestions[dim.key] || []" :key="item.value" :value="item.value" />
          </datalist>
        </label>

        <label class="field-group">
          <span class="field-label">未记录字段（查缺失）</span>
          <select
            class="tm-input"
            aria-label="未记录字段"
            :value="draft.missingField || ''"
            @change="setDraft('missingField', $event.target.value)"
          >
            <option value="">不限（全部记录）</option>
            <option v-for="f in allFields" :key="f.key" :value="f.key">未记录 {{ f.label }}</option>
          </select>
        </label>
      </div>

      <!-- 保存常用筛选方案 -->
      <div class="preset-bar">
        <div class="preset-list">
          <span class="preset-caption">常用方案：</span>
          <span v-if="!presets.length" class="preset-empty">暂未保存方案，配置筛选后可在右侧命名保存</span>
          <div v-for="p in presets" :key="p.id" class="preset-chip">
            <button type="button" class="preset-apply" @click="applyPreset(p)" :title="p.summary">
              {{ p.name }}
            </button>
            <button
              type="button"
              class="preset-del"
              @click="deletePreset(p.id)"
              aria-label="删除方案"
              title="删除此方案"
            >
              ×
            </button>
          </div>
        </div>

        <div class="preset-save">
          <input
            v-model="presetName"
            type="text"
            maxlength="24"
            class="tm-input tm-input-sm"
            placeholder="为当前筛选命名…"
            @keydown.enter.prevent="savePreset"
          />
          <button
            type="button"
            class="tm-btn tm-btn-outline tm-btn-xs"
            :disabled="!hasDraftFilters || !presetName.trim()"
            @click="savePreset"
          >
            保存方案
          </button>
        </div>
      </div>
    </form>

    <!-- 已生效筛选条件标签 -->
    <div class="active-bar" v-if="data || activeChips.length">
      <div class="active-chips">
        <span class="result-meta" v-if="data">
          版本 <b>V{{ data.versionId }}</b> ·
          <span v-if="scope.afterVersionId">仅看 V{{ scope.afterVersionId }} 之后新增 · </span>
          命中 <b>{{ formatNum(data.total) }}</b> 条医案
        </span>
        <span v-for="chip in activeChips" :key="chip.key" class="filter-chip">
          {{ chip.label }}
          <button type="button" @click="removeChip(chip.key)" aria-label="移除筛选">×</button>
        </span>
        <button
          v-if="activeChips.length || scope.afterVersionId"
          type="button"
          class="clear-all-link"
          @click="resetAll"
        >
          清除全部限制
        </button>
      </div>
      <div class="page-size-box">
        <span>每页</span>
        <select class="tm-input tm-input-xs" :value="pageSize" @change="changePageSize($event.target.value)">
          <option :value="25">25 条</option>
          <option :value="50">50 条</option>
          <option :value="100">100 条</option>
        </select>
      </div>
    </div>

    <!-- 状态提示 -->
    <div v-if="busy && !data" class="table-state">正在查询医案记录…</div>
    <div v-else-if="failed" class="table-state is-error">
      <span>加载医案列表失败，请重试</span>
      <button type="button" class="tm-btn tm-btn-outline tm-btn-xs" @click="load(1)">重新加载</button>
    </div>

    <!-- 数据表格 -->
    <template v-if="data">
      <div
        ref="tableScroll"
        class="table-scroll"
        @scroll="onUserScroll"
        @mouseenter="hoveringTable = true"
        @mouseleave="hoveringTable = false"
      >
        <table class="case-table">
          <thead>
            <tr>
              <th style="width: 112px">编号（点击详情）</th>
              <th style="width: 64px">性别</th>
              <th style="width: 66px">年龄</th>
              <th style="min-width: 240px">主诉摘要与症状词</th>
              <th style="min-width: 120px">证型</th>
              <th style="min-width: 120px">方剂</th>
              <th style="min-width: 120px">西医诊断</th>
              <th style="width: 164px">批次 / 采集时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in data.items" :key="r.id" @click="showDetail(r)" class="clickable-row">
              <td>
                <button type="button" class="id-link" @click.stop="showDetail(r)" :title="r.id">
                  #{{ r.id.slice(-6) }}
                </button>
              </td>
              <td>
                <span v-if="r.sex" :class="['sex-tag', r.sex === '女' ? 'sex-f' : 'sex-m']">
                  {{ r.sex }}
                </span>
                <span v-else class="muted-dash">—</span>
              </td>
              <td class="num-cell">{{ r.age == null ? "—" : r.age + " 岁" }}</td>
              <td>
                <div class="chief-cell">
                  <span class="chief-text" :title="r.chiefComplaint">{{
                    r.chiefComplaint || "（未记录主诉）"
                  }}</span>
                  <div v-if="r.symptoms && r.symptoms.length" class="sym-tags">
                    <span v-for="s in r.symptoms.slice(0, 3)" :key="s" class="sym-tag">{{ s }}</span>
                    <span v-if="r.symptoms.length > 3" class="sym-more">+{{ r.symptoms.length - 3 }}</span>
                  </div>
                </div>
              </td>
              <td>
                <span v-if="r.syndrome" class="text-cell">{{ r.syndrome }}</span>
                <span v-else class="muted-dash">未记录</span>
              </td>
              <td>
                <span v-if="r.formula" class="text-cell">{{ r.formula }}</span>
                <span v-else class="muted-dash">未记录</span>
              </td>
              <td>
                <span v-if="r.western" class="text-cell">{{ r.western }}</span>
                <span v-else class="muted-dash">未记录</span>
              </td>
              <td class="time-cell">
                <span class="batch-pill">V{{ r.versionId }}</span>
                <span>{{ formatTime(r.collectedAt) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
        <p v-if="!data.total" class="table-empty">当前筛选条件下没有匹配的医案记录</p>
      </div>

      <!-- 分页器 -->
      <div class="pager-bar">
        <div class="pager-info">
          第 <b>{{ page }}</b> / {{ totalPages }} 页 · 本页 {{ data.items.length }} 条 · 共
          {{ formatNum(data.total) }} 条
        </div>
        <div class="pager-controls">
          <button
            type="button"
            class="tm-btn tm-btn-ghost tm-btn-xs"
            :disabled="page <= 1 || busy"
            @click="load(1)"
          >
            首页
          </button>
          <button
            type="button"
            class="tm-btn tm-btn-outline tm-btn-xs"
            :disabled="page <= 1 || busy"
            @click="load(page - 1)"
          >
            上一页
          </button>
          <span class="jump-box">
            跳至
            <input
              v-model.number="jumpPage"
              type="number"
              min="1"
              :max="totalPages"
              class="tm-input tm-input-xs jump-input"
              @keyup.enter="goJumpPage"
            />
            页
            <button type="button" class="tm-btn tm-btn-ghost tm-btn-xs" @click="goJumpPage">
              跳转
            </button>
          </span>
          <button
            type="button"
            class="tm-btn tm-btn-outline tm-btn-xs"
            :disabled="page >= totalPages || busy"
            @click="load(page + 1)"
          >
            下一页
          </button>
        </div>
      </div>
    </template>

    <!-- 医案分析弹窗 -->
    <el-dialog title="医案统计分析" :visible.sync="assistant" custom-class="course-dialog" append-to-body>
      <Assistant v-if="assistant" :scope="requestPayload" />
    </el-dialog>

    <!-- 医案详情弹窗 -->
    <el-dialog title="脱敏医案详情" :visible.sync="opened" custom-class="course-dialog" append-to-body>
      <div v-if="detail" class="detail-modal">
        <div class="detail-top">
          <div class="detail-id-row">
            <span class="detail-id">{{ detail.id }}</span>
            <button type="button" class="detail-copy-btn" @click="copyId(detail.id)">
              复制编号
            </button>
          </div>
          <span class="detail-time">
            所属批次 V{{ detail.versionId }} · 采集于 {{ formatTime(detail.collectedAt) }}
          </span>
        </div>

        <div class="detail-stats">
          <div class="detail-stat">
            <span>性别</span>
            <b>{{ detail.sex || "未知" }}</b>
          </div>
          <div class="detail-stat">
            <span>年龄</span>
            <b>{{ detail.age == null ? "—" : detail.age + " 岁" }}</b>
          </div>
          <div class="detail-stat">
            <span>身高</span>
            <b>{{ detail.height == null ? "—" : detail.height + " cm" }}</b>
          </div>
          <div class="detail-stat">
            <span>体重</span>
            <b>{{ detail.weight == null ? "—" : detail.weight + " kg" }}</b>
          </div>
        </div>

        <div class="detail-sections">
          <div class="detail-block">
            <div class="detail-block-title">主诉</div>
            <p>{{ detail.chiefComplaint || "未记录" }}</p>
            <div v-if="detail.symptoms && detail.symptoms.length" class="tag-cloud">
              <span v-for="s in detail.symptoms" :key="s" class="detail-tag tag-teal">{{ s }}</span>
            </div>
          </div>

          <div class="detail-block">
            <div class="detail-block-title">现病史（已规则脱敏）</div>
            <p>{{ detail.presentIllness || "未记录" }}</p>
          </div>

          <div class="detail-two-col">
            <div class="detail-block">
              <div class="detail-block-title">中医诊断与证型</div>
              <p><b>中医诊断：</b>{{ detail.tcmDiagnosis || "未记录" }}</p>
              <p><b>辨证证型：</b>{{ detail.syndrome || "未记录" }}</p>
            </div>
            <div class="detail-block">
              <div class="detail-block-title">西医诊断与方剂</div>
              <p><b>西医诊断：</b>{{ detail.western || "未记录" }}</p>
              <p><b>处方方剂：</b>{{ detail.formula || "未记录" }}</p>
            </div>
          </div>

          <div class="detail-block">
            <div class="detail-block-title">提取药味明细（按医案去重）</div>
            <div v-if="detail.herbs && detail.herbs.length" class="tag-cloud">
              <span v-for="h in detail.herbs" :key="h" class="detail-tag tag-blue">{{ h }}</span>
            </div>
            <p v-else>未识别到药味明细</p>
          </div>
        </div>

        <p class="detail-disclaimer">医案记录仅供课程统计与教学分析使用，不构成临床诊疗或用药建议。</p>
      </div>
    </el-dialog>
  </section>
</template>

<script>
import { get, post, download, errorText } from "../../api/tcm";
import Assistant from "../AiChat.vue";
import { AGES, ALL_FIELD_META, COMBINABLE_LABELS, FIELD_LABEL_MAP, describeScope, formatTime } from "./meta";

const PRESETS_STORAGE_KEY = "tcm_case_saved_presets_v1";

export default {
  name: "CaseExplorer",
  components: { Assistant },
  props: {
    scope: { type: Object, required: true },
  },
  data() {
    return {
      ages: AGES,
      allFields: ALL_FIELD_META,
      sexOptions: [
        { value: "", label: "全部" },
        { value: "女", label: "女性" },
        { value: "男", label: "男性" },
      ],
      advancedDimensions: [
        { key: "syndrome", label: "证型", placeholder: "精确名称，如：气滞血瘀证" },
        { key: "formula", label: "方剂", placeholder: "输入或选择方剂名" },
        { key: "western", label: "西医诊断", placeholder: "输入或选择疾病名" },
        { key: "symptom", label: "主诉关键词", placeholder: "输入或选择症状词" },
        { key: "herb", label: "药味", placeholder: "输入或选择中药名" },
      ],
      draft: {},
      showAdvanced: false,
      suggestions: {},
      suggestTimers: {},
      presets: [],
      presetName: "",

      page: 1,
      pageSize: 25,
      jumpPage: 1,
      data: null,
      busy: false,
      failed: false,
      saving: false,
      seq: 0,
      requestPayload: {},

      opened: false,
      detail: null,
      assistant: false,

      autoScroll: false,
      scrollPaused: false,
      hoveringTable: false,
      autoScrollTimer: null,
      resumeScrollTimer: null,
    };
  },
  computed: {
    totalPages() {
      if (!this.data) return 1;
      return Math.max(1, Math.ceil(this.data.total / this.pageSize));
    },
    hasDraftFilters() {
      return Object.keys(this.cleanFilters(this.draft)).length > 0;
    },
    advancedCount() {
      const keys = ["syndrome", "formula", "western", "symptom", "herb", "missingField"];
      return keys.filter((k) => {
        const v = this.draft[k];
        return v !== undefined && v !== null && String(v).trim() !== "";
      }).length;
    },
    activeChips() {
      const filters = (this.scope && this.scope.filters) || {};
      return Object.entries(filters)
        .filter(([, v]) => v !== undefined && v !== null && v !== "")
        .map(([k, v]) => {
          if (k === "missingField") {
            return { key: k, label: `未记录：${FIELD_LABEL_MAP[v] || v}` };
          }
          if (k === "ageBand") {
            return { key: k, label: `年龄段：${AGES[v] || v}` };
          }
          if (k === "chart" && v.label) {
            return { key: k, label: v.label };
          }
          return { key: k, label: `${COMBINABLE_LABELS[k] || k}：${v}` };
        });
    },
  },
  watch: {
    scope: {
      immediate: true,
      deep: true,
      handler(val) {
        this.draft = { ...((val && val.filters) || {}) };
        if (this.advancedCount > 0) this.showAdvanced = true;
        this.assistant = false;
        this.load(1);
      },
    },
  },
  created() {
    this.loadPresets();
  },
  beforeDestroy() {
    this.stopAutoScroll();
    Object.values(this.suggestTimers).forEach((t) => clearTimeout(t));
  },
  methods: {
    formatTime,
    formatNum(n) {
      if (n === null || n === undefined) return "—";
      return Number(n).toLocaleString("zh-CN");
    },
    cleanFilters(raw) {
      const next = {};
      Object.entries(raw || {}).forEach(([k, v]) => {
        if (v === undefined || v === null) return;
        if (k === "ageBand") {
          if (v !== "" && !Number.isNaN(Number(v))) next[k] = Number(v);
        } else if (k === "chart") {
          next[k] = v;
        } else if (String(v).trim()) {
          next[k] = String(v).trim();
        }
      });
      return next;
    },
    setDraft(key, val) {
      const next = { ...this.draft };
      if (val === "" || val === null || val === undefined || !String(val).trim()) {
        delete next[key];
      } else {
        next[key] = key === "ageBand" ? Number(val) : val;
      }
      this.draft = next;
    },
    submitSearch() {
      this.$emit("search", this.cleanFilters(this.draft));
    },
    resetAll() {
      this.draft = {};
      this.$emit("reset-all");
    },
    removeChip(key) {
      const next = { ...((this.scope && this.scope.filters) || {}) };
      delete next[key];
      this.draft = { ...next };
      this.$emit("search", next);
    },
    onSuggestInput(dimension, val) {
      this.setDraft(dimension, val);
      this.loadSuggestions(dimension);
    },
    loadSuggestions(dimension) {
      clearTimeout(this.suggestTimers[dimension]);
      this.suggestTimers[dimension] = setTimeout(async () => {
        const q = (this.draft[dimension] || "").trim();
        try {
          const opts = await post("/tcm/options", {
            versionId: this.scope.versionId,
            dimension,
            q,
          });
          this.$set(this.suggestions, dimension, opts);
        } catch (e) {
          this.$set(this.suggestions, dimension, []);
        }
      }, 220);
    },
    loadPresets() {
      try {
        const raw = localStorage.getItem(PRESETS_STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        this.presets = Array.isArray(parsed) ? parsed : [];
      } catch (e) {
        this.presets = [];
      }
    },
    persistPresets() {
      try {
        localStorage.setItem(PRESETS_STORAGE_KEY, JSON.stringify(this.presets));
      } catch (e) {
        /* 浏览器禁用存储时静默降级 */
      }
    },
    savePreset() {
      const name = this.presetName.trim();
      const filters = this.cleanFilters(this.draft);
      if (!name || !Object.keys(filters).length) return;
      const preset = {
        id: Date.now().toString(36),
        name,
        filters,
        summary: describeScope(filters),
      };
      this.presets = [preset, ...this.presets.filter((p) => p.name !== name)].slice(0, 8);
      this.persistPresets();
      this.presetName = "";
      this.$message.success(`已保存筛选方案「${name}」`);
    },
    applyPreset(preset) {
      this.draft = { ...preset.filters };
      if (this.advancedCount > 0) this.showAdvanced = true;
      this.$emit("search", { ...preset.filters });
    },
    deletePreset(id) {
      this.presets = this.presets.filter((p) => p.id !== id);
      this.persistPresets();
    },
    changePageSize(val) {
      this.pageSize = Number(val) || 25;
      this.load(1);
    },
    goJumpPage() {
      let target = Number(this.jumpPage) || 1;
      if (target < 1) target = 1;
      if (target > this.totalPages) target = this.totalPages;
      this.jumpPage = target;
      this.load(target);
    },
    async load(page) {
      const seq = ++this.seq;
      this.busy = true;
      this.failed = false;
      try {
        const payload = {
          ...(this.scope || {}),
          page,
          pageSize: this.pageSize,
        };
        const data = await post("/tcm/cases/query", payload);
        if (seq !== this.seq) return;
        this.requestPayload = { ...(this.scope || {}), versionId: data.versionId };
        this.data = data;
        this.page = page;
        this.jumpPage = page;
        this.$emit("queried", {
          versionId: data.versionId,
          total: data.total,
          request: this.requestPayload,
        });
        if (this.$refs.tableScroll) this.$refs.tableScroll.scrollTop = 0;
      } catch (e) {
        if (seq === this.seq) {
          this.failed = true;
          this.$message.error(errorText(e));
        }
      } finally {
        if (seq === this.seq) this.busy = false;
      }
    },
    async showDetail(row) {
      try {
        this.detail = await get(
          "/tcm/cases/" + encodeURIComponent(row.id) + "?versionId=" + this.data.versionId
        );
        this.opened = true;
      } catch (e) {
        this.$message.error(errorText(e));
      }
    },
    async copyId(id) {
      try {
        if (navigator.clipboard) {
          await navigator.clipboard.writeText(id);
          this.$message.success("已复制医案编号 " + id);
        }
      } catch (e) {
        this.$message.info("医案编号：" + id);
      }
    },
    async quickExportCsv() {
      if (this.saving || !this.requestPayload.versionId) return;
      this.saving = true;
      try {
        await download(
          "/tcm/cases/export",
          { ...this.requestPayload, format: "csv" },
          `tcm-cases-V${this.requestPayload.versionId}.csv`
        );
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.saving = false;
      }
    },
    toggleAutoScroll() {
      this.autoScroll = !this.autoScroll;
      if (this.autoScroll) this.startAutoScroll();
      else this.stopAutoScroll();
    },
    startAutoScroll() {
      this.stopAutoScroll();
      this.autoScroll = true;
      this.autoScrollTimer = setInterval(() => {
        if (!this.autoScroll || this.hoveringTable || this.scrollPaused) return;
        const container = this.$refs.tableScroll;
        if (!container) return;
        const maxScroll = container.scrollHeight - container.clientHeight;
        if (maxScroll <= 0) return;
        const row = container.querySelector("tbody tr");
        const step = row ? Math.max(44, row.offsetHeight) : 52;
        if (container.scrollTop + step >= maxScroll - 2) {
          container.scrollTo({ top: 0, behavior: "smooth" });
        } else {
          container.scrollTo({ top: container.scrollTop + step, behavior: "smooth" });
        }
      }, 1800);
    },
    stopAutoScroll() {
      if (this.autoScrollTimer) {
        clearInterval(this.autoScrollTimer);
        this.autoScrollTimer = null;
      }
      if (this.resumeScrollTimer) {
        clearTimeout(this.resumeScrollTimer);
        this.resumeScrollTimer = null;
      }
      this.scrollPaused = false;
    },
    onUserScroll() {
      if (!this.autoScroll) return;
      this.scrollPaused = true;
      clearTimeout(this.resumeScrollTimer);
      this.resumeScrollTimer = setTimeout(() => {
        this.scrollPaused = false;
      }, 2800);
    },
  },
};
</script>

<style scoped>
.tm-explorer {
  background: linear-gradient(155deg, rgba(23, 62, 110, 0.92), rgba(14, 41, 78, 0.96));
  border: 1px solid rgba(104, 188, 255, 0.42);
  border-radius: 14px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  box-shadow: 0 10px 24px rgba(5, 18, 42, 0.28), inset 0 1px 0 rgba(186, 236, 255, 0.28);
}

.explorer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.eyebrow-tag {
  display: inline-block;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #7ef7e6;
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
}

.explorer-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.filter-panel {
  background: linear-gradient(160deg, rgba(24, 66, 116, 0.88), rgba(16, 48, 88, 0.92));
  border: 1px solid rgba(104, 182, 250, 0.38);
  border-radius: 12px;
  padding: 15px 17px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.filter-primary-row {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.field-label {
  font-size: 12px;
  color: #cce3fb;
  font-weight: 600;
}

.field-age {
  width: 150px;
}

.field-keyword {
  flex: 1 1 230px;
}

.seg-group {
  display: inline-flex;
  padding: 3px;
  border-radius: 8px;
  background: rgba(16, 45, 82, 0.92);
  border: 1px solid rgba(104, 178, 246, 0.48);
  gap: 2px;
}

.seg-btn {
  padding: 5px 13px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #c5def7;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.seg-btn:hover {
  color: #ffffff;
}

.seg-btn.active {
  background: linear-gradient(120deg, #38bdf8, #5eead4);
  color: #06253b;
  font-weight: 700;
}

.filter-btns {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  flex-wrap: wrap;
}

.adv-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  margin-left: 5px;
  border-radius: 999px;
  background: #67f3dc;
  color: #06253b;
  font-size: 11px;
  font-weight: 700;
}

.filter-advanced-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  padding-top: 10px;
  border-top: 1px dashed rgba(110, 188, 255, 0.35);
}

.tm-input {
  width: 100%;
  min-width: 0;
  height: 36px;
  padding: 6px 11px;
  border-radius: 8px;
  border: 1px solid rgba(108, 182, 248, 0.52);
  background: rgba(18, 52, 94, 0.92);
  color: #ffffff;
  font-size: 13.5px;
  color-scheme: dark;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.tm-input:focus {
  outline: none;
  border-color: #67f3dc;
  box-shadow: 0 0 0 2px rgba(103, 243, 220, 0.18);
}

.tm-input::placeholder {
  color: #9ec0e2;
}

.tm-input-sm {
  height: 30px;
  font-size: 12.5px;
  padding: 4px 10px;
  width: 165px;
}

.tm-input-xs {
  height: 28px;
  font-size: 12px;
  padding: 2px 8px;
  width: auto;
}

.preset-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px solid rgba(104, 178, 246, 0.25);
}

.preset-list {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.preset-caption {
  font-size: 12px;
  color: #b5d2ef;
}

.preset-empty {
  font-size: 12px;
  color: #9bbde0;
}

.preset-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  background: rgba(34, 80, 134, 0.9);
  border: 1px solid rgba(125, 211, 252, 0.45);
  overflow: hidden;
}

.preset-apply {
  border: none;
  background: transparent;
  color: #e6f3ff;
  font-size: 12px;
  padding: 3px 9px;
  cursor: pointer;
}

.preset-apply:hover {
  color: #7ef7e6;
}

.preset-del {
  border: none;
  border-left: 1px solid rgba(125, 211, 252, 0.28);
  background: transparent;
  color: #b5d2ef;
  font-size: 13px;
  padding: 2px 7px;
  cursor: pointer;
}

.preset-del:hover {
  color: #fca5a5;
}

.preset-save {
  display: flex;
  align-items: center;
  gap: 6px;
}

.active-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.active-chips {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.result-meta {
  font-size: 13.5px;
  color: #cde3fa;
  font-variant-numeric: tabular-nums;
}

.result-meta b {
  color: #7ef7e6;
}

.filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(94, 234, 212, 0.2);
  border: 1px solid rgba(110, 247, 224, 0.48);
  color: #ccfbf1;
  font-size: 12px;
}

.filter-chip button {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  padding: 0;
  font-size: 14px;
  line-height: 1;
}

.clear-all-link {
  border: none;
  background: transparent;
  color: #bae6fd;
  font-size: 12.5px;
  cursor: pointer;
  text-decoration: underline;
}

.page-size-box {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #cbe3fa;
}

.table-state {
  padding: 28px 16px;
  text-align: center;
  color: #bdd7f2;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}

.table-state.is-error {
  color: #fecaca;
}

.table-scroll {
  overflow: auto;
  max-height: 540px;
  border: 1px solid rgba(104, 182, 250, 0.42);
  border-radius: 11px;
  background: rgba(16, 46, 86, 0.86);
  box-shadow: inset 0 1px 0 rgba(186, 236, 255, 0.16);
}

.case-table {
  width: 100%;
  min-width: 960px;
  border-collapse: separate;
  border-spacing: 0;
  text-align: left;
  font-size: 13.5px;
  font-variant-numeric: tabular-nums;
}

.case-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: linear-gradient(180deg, #245c9b, #1c4a80);
  color: #ffffff;
  font-weight: 650;
  font-size: 13px;
  padding: 12px 12px;
  border-bottom: 1px solid rgba(114, 204, 255, 0.55);
  white-space: nowrap;
}

.case-table tbody td {
  padding: 10px 12px;
  border-bottom: 1px solid rgba(78, 134, 194, 0.34);
  vertical-align: top;
  color: #f0f7ff;
}

.clickable-row {
  cursor: pointer;
  transition: background 0.14s ease;
}

.clickable-row:nth-child(even) td {
  background: rgba(24, 62, 108, 0.52);
}

.clickable-row:hover td {
  background: rgba(39, 94, 154, 0.65);
}

.id-link {
  border: 1px solid rgba(110, 247, 224, 0.36);
  background: rgba(94, 234, 212, 0.18);
  color: #8bf7e6;
  padding: 3px 8px;
  border-radius: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12.5px;
  font-weight: 650;
  cursor: pointer;
}

.id-link:hover {
  background: #67f3dc;
  color: #06253b;
}

.sex-tag {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 650;
}

.sex-f {
  background: rgba(244, 114, 182, 0.24);
  color: #fbcfe8;
  border: 1px solid rgba(244, 114, 182, 0.42);
}

.sex-m {
  background: rgba(96, 165, 250, 0.25);
  color: #dbeafe;
  border: 1px solid rgba(147, 197, 253, 0.45);
}

.num-cell {
  white-space: nowrap;
  color: #f4f9ff;
}

.chief-cell {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.chief-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.45;
  color: #ffffff;
}

.sym-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.sym-tag {
  padding: 1px 7px;
  border-radius: 4px;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(125, 211, 252, 0.32);
  color: #bae6fd;
  font-size: 11px;
}

.sym-more {
  font-size: 11px;
  color: #b5d2ef;
}

.text-cell {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.45;
  color: #eaf4ff;
}

.muted-dash {
  color: #93b7db;
  font-size: 12.5px;
}

.time-cell {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  color: #c5dff7;
  white-space: nowrap;
}

.batch-pill {
  align-self: flex-start;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(96, 165, 250, 0.25);
  color: #dbeafe;
  font-size: 11px;
  font-weight: 650;
}

.table-empty {
  padding: 36px 12px;
  text-align: center;
  color: #bdd7f2;
  margin: 0;
}

.pager-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.pager-info {
  font-size: 13px;
  color: #cbe3fa;
  font-variant-numeric: tabular-nums;
}

.pager-info b {
  color: #ffffff;
}

.pager-controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.jump-box {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  color: #cbe3fa;
}

.jump-input {
  width: 58px;
  text-align: center;
}

/* 详情弹窗样式 */
.detail-modal {
  color: #f0f7ff;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.detail-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid rgba(104, 182, 250, 0.36);
}

.detail-id-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.detail-id {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 15px;
  font-weight: 700;
  color: #7ef7e6;
}

.detail-copy-btn {
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid rgba(125, 211, 252, 0.55);
  background: rgba(28, 72, 124, 0.9);
  color: #eff7ff;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
}

.detail-copy-btn:hover {
  border-color: #7ef7e6;
  color: #7ef7e6;
}

.detail-time {
  font-size: 12.5px;
  color: #bdd7f2;
  font-variant-numeric: tabular-nums;
}

.detail-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.detail-stat {
  background: rgba(24, 62, 110, 0.85);
  border: 1px solid rgba(104, 182, 250, 0.38);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.detail-stat span {
  font-size: 12px;
  color: #b5d2ef;
}

.detail-stat b {
  font-size: 18px;
  color: #ffffff;
  font-variant-numeric: tabular-nums;
}

.detail-sections {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.detail-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.detail-block {
  background: rgba(22, 56, 100, 0.82);
  border: 1px solid rgba(104, 178, 246, 0.36);
  border-radius: 10px;
  padding: 12px 14px;
}

.detail-block-title {
  font-size: 12.5px;
  font-weight: 650;
  color: #93c5fd;
  margin-bottom: 6px;
}

.detail-block p {
  margin: 0 0 4px;
  font-size: 13.5px;
  line-height: 1.65;
  color: #f4f9ff;
  overflow-wrap: anywhere;
}

.detail-block p:last-child {
  margin-bottom: 0;
}

.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.detail-tag {
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
}

.tag-teal {
  background: rgba(94, 234, 212, 0.2);
  border: 1px solid rgba(110, 247, 224, 0.45);
  color: #a7f3d0;
}

.tag-blue {
  background: rgba(96, 165, 250, 0.22);
  border: 1px solid rgba(147, 197, 253, 0.45);
  color: #dbeafe;
}

.detail-disclaimer {
  margin: 0;
  font-size: 12px;
  color: #b5d2ef;
}

@media (max-width: 960px) {
  .filter-advanced-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .filter-advanced-grid,
  .detail-two-col {
    grid-template-columns: 1fr;
  }
  .detail-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
