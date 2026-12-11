<template>
  <div class="st">
    <!-- ======================= 左：设置 ======================= -->
    <aside class="st-side">
      <!-- 01 模板 -->
      <section class="st-sec">
        <header class="st-sec-head">
          <span class="st-no">01</span>
          <h3>报告模板</h3>
          <button v-if="template && !picking" type="button" class="st-link" @click="picking = true">更换</button>
          <button v-else type="button" class="st-link" @click="$emit('manage')">模板库 →</button>
        </header>

        <div v-if="template && !picking" class="st-chosen">
          <div class="st-chosen-top">
            <b>{{ template.name }}</b>
            <span class="st-type" :class="'t-' + template.type">{{ template.type }}</span>
          </div>
          <p>{{ template.scene || "（未填写用途说明）" }}</p>
          <div class="st-dots">
            <span v-for="b in template.blocks" :key="b.id" class="st-dot" :title="catalog[b.type].name + (b.title ? '：' + b.title : '')">{{ catalog[b.type].icon }}</span>
          </div>
        </div>

        <template v-else>
          <input v-model.trim="keyword" class="st-search" placeholder="搜索模板" aria-label="搜索模板" />
          <div class="st-chips" role="group" aria-label="模板类型">
            <button v-for="t in typeFilters" :key="t" type="button" class="st-chip" :class="{ on: typeFilter === t }" @click="typeFilter = t">{{ t }}</button>
          </div>
          <div class="st-tpls">
            <button
              v-for="tpl in visibleTemplates"
              :key="tpl.id"
              type="button"
              class="st-tpl"
              :class="{ on: template && template.id === tpl.id }"
              @click="choose(tpl)"
            >
              <span class="st-tpl-mark" :class="'t-' + tpl.type">{{ tpl.type.slice(0, 1) }}</span>
              <span class="st-tpl-text">
                <b>{{ tpl.name }}</b>
                <small>{{ tpl.blocks.length }} 个章节 · {{ tpl.builtin ? "内置" : "我的 V" + tpl.version }}</small>
              </span>
            </button>
            <p v-if="!visibleTemplates.length" class="st-empty">
              没有已发布的模板。<button type="button" class="st-link" @click="$emit('manage')">去模板库</button>
            </p>
          </div>
        </template>
      </section>

      <!-- 02 数据 -->
      <section class="st-sec" :class="{ disabled: !template }">
        <header class="st-sec-head">
          <span class="st-no">02</span>
          <h3>数据与范围</h3>
        </header>
        <label class="st-field">
          <span>报告标题</span>
          <input v-model.trim="title" maxlength="80" placeholder="默认使用模板名称" :disabled="!template" />
        </label>
        <div class="st-field">
          <span>统计时段 <em>按医案收集日期筛选</em></span>
          <div class="st-chips st-chips--tight" role="group" aria-label="统计时段">
            <button
              v-for="r in quickRanges"
              :key="r.value"
              type="button"
              class="st-chip"
              :class="{ on: range === r.value }"
              :disabled="!template"
              @click="setRange(r.value)"
            >{{ r.label }}</button>
          </div>
          <div v-if="range !== 'all'" class="st-dates">
            <input v-model="startDate" type="date" :max="endDate || undefined" aria-label="开始日期" :disabled="!template" @input="range = 'custom'" />
            <span>至</span>
            <input v-model="endDate" type="date" :min="startDate || undefined" aria-label="结束日期" :disabled="!template" @input="range = 'custom'" />
          </div>
          <em v-if="range !== 'all'" class="st-hint">报告统计该时段内收集的医案，并与等长的上一时段比较。</em>
        </div>
        <label v-if="range === 'all'" class="st-field">
          <span>截至版本</span>
          <select v-model="versionId" :disabled="!template" aria-label="数据版本">
            <option :value="null">最新{{ versions[0] ? `（V${versions[0].versionId} · ${fmt(versions[0].total)} 条）` : "" }}</option>
            <option v-for="v in versions" :key="v.versionId" :value="v.versionId">V{{ v.versionId }} · {{ fmt(v.total) }} 条 · {{ timeText(v.completedAt) }}</option>
          </select>
        </label>
        <div class="st-field">
          <span>医案范围 <em>留空即全部</em></span>
          <div class="st-filters"><Filters v-model="filters" :version="versionId" /></div>
          <div v-if="filterChips.length" class="st-chips">
            <span v-for="c in filterChips" :key="c.key" class="st-chip on">
              {{ c.text }}<button type="button" class="st-x" :aria-label="'移除 ' + c.text" @click="removeFilter(c.key)">×</button>
            </span>
          </div>
        </div>
        <label v-if="hasChange && range === 'all'" class="st-field">
          <span>跨版本对比起点</span>
          <select v-model="baseVersion" aria-label="对比起始版本">
            <option :value="null">模板默认（{{ defaultBaseText }}）</option>
            <option v-for="v in earlierVersions" :key="v.versionId" :value="v.versionId">V{{ v.versionId }} · {{ fmt(v.total) }} 条</option>
          </select>
          <em v-if="!earlierVersions.length" class="st-warn">只有一个版本，跨版本章节会提示需要更早的版本。</em>
        </label>
        <div class="st-field">
          <span>附加分组统计 <em>模板中没有时自动补充对应章节</em></span>
          <div class="st-checks">
            <label><input type="checkbox" v-model="extraGroups" value="ageBand" :disabled="!template" />按年龄分组</label>
            <label><input type="checkbox" v-model="extraGroups" value="sex" :disabled="!template" />按性别分组</label>
          </div>
        </div>
        <details v-if="tweakable.length" class="st-tweaks">
          <summary>微调本次统计维度 <em>{{ tweakable.length }} 个章节</em></summary>
          <div v-for="b in tweakable" :key="b.id" class="st-tweak">
            <div class="st-tweak-head"><span class="st-dot">{{ catalog[b.type].icon }}</span>{{ b.title || catalog[b.type].name }}</div>
            <BlockConfig :value="b" compact @input="updateBlock" />
          </div>
          <button type="button" class="st-link" @click="resetBlocks">恢复模板设置</button>
        </details>
      </section>

      <!-- 03 输出 -->
      <section class="st-sec" :class="{ disabled: !template }">
        <header class="st-sec-head">
          <span class="st-no">03</span>
          <h3>生成选项</h3>
        </header>
        <label class="st-switch">
          <input type="checkbox" v-model="withAi" :disabled="!template" />
          <span class="st-switch-ui"></span>
          <span>
            附加在线解读
            <em>DeepSeek，仅发送总数与字段有效条数</em>
          </span>
        </label>
      </section>

      <section v-if="template" class="st-sec st-preview">
        <header class="st-sec-head">
          <span class="st-no">✓</span>
          <h3>参数预览</h3>
        </header>
        <dl>
          <div><dt>报告</dt><dd>{{ title || template.name }}</dd></div>
          <div><dt>时段</dt><dd>{{ periodLabel }}</dd></div>
          <div><dt>范围</dt><dd>{{ scopeText }}</dd></div>
          <div><dt>维度</dt><dd>{{ dimensionText }}</dd></div>
          <div><dt>解读</dt><dd>{{ withAi ? "附加在线解读" : "不附加" }}</dd></div>
        </dl>
      </section>

      <div class="st-go">
        <button type="button" class="st-btn st-btn--primary st-btn--xl" :disabled="!template || busy" @click="generate">
          <span v-if="busy" class="st-spin"></span>
          {{ busy ? "正在撰写报告…" : report && !stale ? "重新生成" : "生成报告" }}
        </button>
        <p v-if="stale && report" class="st-stale">设置已修改，预览尚未更新</p>
        <button v-if="template" type="button" class="st-reset" :disabled="busy" @click="resetAll">重置设置</button>
      </div>
    </aside>

    <!-- ======================= 中：文档画布 ======================= -->
    <section class="st-canvas">
      <div class="st-bar no-print">
        <div class="st-status">
          <template v-if="report">
            <span class="st-pulse" :class="{ stale }"></span>
            <b>{{ stale ? "预览已过期" : "报告已生成" }}</b>
            <span>V{{ report.versionId }} · {{ fmt(report.total) }} 条 · {{ report.generatedAt.slice(11) }}</span>
          </template>
          <template v-else-if="template"><span class="st-pulse idle"></span><b>草稿预览</b><span>点击「生成报告」填入数据</span></template>
          <template v-else><span class="st-pulse idle"></span><b>未选择模板</b></template>
        </div>
        <div class="st-actions">
          <button type="button" class="st-btn" :disabled="!ready || exporting" @click="exportWord">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1h7l3 3v11H3z" fill="none" stroke="currentColor" stroke-width="1.3" /><path d="M5 7l1 5 2-4 2 4 1-5" fill="none" stroke="currentColor" stroke-width="1.2" /></svg>
            {{ exporting ? "导出中…" : "Word" }}
          </button>
          <button type="button" class="st-btn" :disabled="!ready" @click="printPdf">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6V1h8v5M4 12H2V6h12v6h-2M4 9h8v6H4z" fill="none" stroke="currentColor" stroke-width="1.3" /></svg>
            PDF
          </button>
          <button type="button" class="st-btn" :disabled="!ready || exportingCsv" @click="exportCsv">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 2h12v12H2zM2 6h12M2 10h12M6 2v12" fill="none" stroke="currentColor" stroke-width="1.2" /></svg>
            {{ exportingCsv ? "导出中…" : "明细 CSV" }}
          </button>
        </div>
      </div>

      <div class="st-stage">
        <div v-if="busy && !report" class="doc">
          <div class="sheet sk-sheet"><div class="sk sk-title"></div><div class="sk sk-row short"></div><div class="sk sk-row"></div><div class="sk sk-row"></div></div>
        </div>

        <ReportPaper
          v-else-if="report"
          ref="paper"
          :class="{ 'is-stale': stale }"
          :report="report"
          :blocks="renderBlocks"
          :title="generated.title"
          :subtitle="generated.subtitle"
          :texts="texts"
          @edit-text="editText"
        />

        <!-- 生成前：论文骨架预览 -->
        <div v-else-if="template" class="doc doc--draft">
          <article class="sheet art">
            <h1 class="art-title">{{ title || template.name }}</h1>
            <p class="art-date">（草稿 · 尚未填入数据）</p>
            <ol class="draft-outline">
              <li><b>摘要</b>目的 · 方法 · 结果 · 结论 · 关键词</li>
              <li><b>1</b>引言</li>
              <li><b>2</b>资料与方法<em>资料来源 · 纳入标准 · 变量定义 · 统计学方法</em></li>
              <li><b>3.1</b>一般资料<em>表 1 研究对象一般特征</em></li>
              <li v-for="(b, i) in resultBlocks" :key="b.id"><b>3.{{ i + 2 }}</b>{{ b.title || catalog[b.type].name }}<em>{{ blockSummary(b) }}</em></li>
              <li><b>4</b>讨论<em>主要发现 · 中医学阐释 · 局限性</em></li>
              <li><b>5</b>结论</li>
              <li><b>6</b>总结<em>本期概况 · 人群特征 · 证治特点 · 数据质量 · 下一步建议</em></li>
              <li><b>文献</b>参考文献</li>
            </ol>
            <button type="button" class="st-btn st-btn--primary draft-cta" :disabled="busy" @click="generate">用真实数据撰写这份报告</button>
          </article>
        </div>

        <div v-else class="st-welcome">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            <rect x="6" y="6" width="108" height="108" rx="10" fill="none" stroke="currentColor" stroke-width="4" />
            <text x="60" y="56" text-anchor="middle" font-size="30" font-family="KaiTi, STKaiti, serif" fill="currentColor">医案</text>
            <text x="60" y="92" text-anchor="middle" font-size="30" font-family="KaiTi, STKaiti, serif" fill="currentColor">报告</text>
          </svg>
          <h3>从一份模板开始</h3>
          <p>在左侧选择模板，系统会按所选时段与范围撰写一份含摘要、图表、结论与总结的完整报告。</p>
        </div>
      </div>

      <p v-if="newerVersion" class="st-newer no-print">已采集到新版本 V{{ newerVersion }}，当前报告固定在 V{{ report.versionId }}。</p>
    </section>

    <!-- ======================= 右：大纲 ======================= -->
    <nav class="st-outline no-print" aria-label="报告目录">
      <div class="st-outline-in">
        <h4>文档大纲</h4>
        <ol v-if="report">
          <li v-for="o in outline" :key="o.id" :class="{ on: activeId === o.id }">
            <a :href="'#' + o.id" @click.prevent="scrollTo(o.id)"><span>{{ o.no }}</span>{{ o.text }}</a>
          </li>
        </ol>
        <p v-else class="st-outline-empty">生成后在这里快速跳转章节。</p>
        <div v-if="report" class="st-outline-meta">
          <div><span>结果小节</span><b>{{ outline.length - 7 }}</b></div>
          <div><span>图表</span><b>{{ figureCount }}</b></div>
          <div><span>已改文字</span><b>{{ Object.keys(texts).length }}</b></div>
        </div>
      </div>
    </nav>
  </div>
</template>

<script>
import Filters from "../../components/Filters.vue";
import BlockConfig from "./BlockConfig.vue";
import ReportPaper from "./ReportPaper.vue";
import { get, post, download, errorText, scopeName, labels } from "../../api/tcm";
import { observeCases } from "../../api/caseUpdates";
import { BLOCKS, CHART_TYPES, clone } from "./templateStore";

export default {
  name: "ReportWizard",
  components: { Filters, BlockConfig, ReportPaper },
  props: {
    templates: { type: Array, required: true },
    preselect: { type: String, default: null },
  },
  data: () => ({
    catalog: BLOCKS,
    picking: true,
    keyword: "",
    typeFilter: "全部",
    template: null,
    blocks: [],
    title: "",
    versionId: null,
    filters: {},
    baseVersion: null,
    versions: [],
    withAi: false,
    report: null,
    generated: null,
    texts: {},
    busy: false,
    exporting: false,
    exportingCsv: false,
    latestVersion: null,
    activeId: "sec-abs",
    range: "all",
    startDate: "",
    endDate: "",
    extraGroups: [],
    quickRanges: [
      { value: "all", label: "全部" },
      { value: "today", label: "今日" },
      { value: "7d", label: "近 7 天" },
      { value: "30d", label: "近 30 天" },
      { value: "month", label: "本月" },
      { value: "custom", label: "自定义" },
    ],
  }),
  computed: {
    published() {
      return this.templates.filter((t) => t.status === "published");
    },
    typeFilters() {
      return ["全部", ...Array.from(new Set(this.published.map((t) => t.type)))];
    },
    visibleTemplates() {
      const k = this.keyword.toLowerCase();
      return this.published.filter(
        (t) =>
          (this.typeFilter === "全部" || t.type === this.typeFilter) &&
          (!k || t.name.toLowerCase().includes(k) || (t.scene || "").toLowerCase().includes(k))
      );
    },
    resultBlocks() {
      return this.blocks.filter((b) => b.type !== "note" && b.type !== "text");
    },
    hasChange() {
      return this.blocks.some((b) => b.type === "change");
    },
    tweakable() {
      return this.blocks.filter((b) => ["ranking", "compare", "change"].includes(b.type));
    },
    targetVersion() {
      return this.versionId || (this.versions[0] && this.versions[0].versionId) || null;
    },
    earlierVersions() {
      return this.versions.filter((v) => this.targetVersion && v.versionId < this.targetVersion);
    },
    defaultBaseText() {
      const b = this.blocks.find((x) => x.type === "change");
      return b && b.base === "first" ? "首个版本" : "上一个版本";
    },
    filterChips() {
      return Object.keys(this.filters).map((key) => ({ key, text: scopeName({ [key]: this.filters[key] }) }));
    },
    currentSpec() {
      return JSON.stringify({
        t: this.title, v: this.versionId, f: this.filters, b: this.baseVersion, blocks: this.blocks, ai: this.withAi,
        p: this.period, g: this.extraGroups,
      });
    },
    period() {
      if (this.range === "all" || !this.startDate || !this.endDate) return null;
      return { start: this.startDate, end: this.endDate };
    },
    periodLabel() {
      if (this.range === "all") return this.versionId ? `全部（截至 V${this.versionId}）` : "全部（最新）";
      if (!this.startDate || !this.endDate) return "请选择起止日期";
      return this.startDate === this.endDate ? this.startDate : `${this.startDate} 至 ${this.endDate}`;
    },
    scopeText() {
      return scopeName(this.filters);
    },
    dimensionText() {
      const dims = this.blocks.filter((b) => ["ranking", "compare", "change"].includes(b.type)).map((b) => labels[b.dimension]);
      this.extraGroups.forEach((g) => dims.push(labels[g]));
      return Array.from(new Set(dims)).join("、") || "—";
    },
    stale() {
      return !!this.generated && this.generated.key !== this.currentSpec;
    },
    ready() {
      return !!this.report && !this.stale && !this.busy;
    },
    renderBlocks() {
      return this.generated ? this.generated.blocks : [];
    },
    newerVersion() {
      return this.report && this.latestVersion && this.latestVersion > this.report.versionId ? this.latestVersion : null;
    },
    outline() {
      if (!this.generated) return [];
      const items = [
        { id: "sec-abs", no: "摘", text: "摘要" },
        { id: "sec-1", no: "1", text: "引言" },
        { id: "sec-2", no: "2", text: "资料与方法" },
        { id: "sec-3-1", no: "3.1", text: "一般资料" },
      ];
      let n = 1;
      this.generated.blocks.forEach((b) => {
        if (b.type === "note" || b.type === "text") return;
        n += 1;
        items.push({ id: "ch-" + b.id, no: "3." + n, text: b.title || BLOCKS[b.type].name });
      });
      items.push({ id: "sec-4", no: "4", text: "讨论" });
      items.push({ id: "sec-5", no: "5", text: "结论" });
      items.push({ id: "sec-6", no: "6", text: "总结" });
      items.push({ id: "sec-ref", no: "文", text: "参考文献" });
      return items;
    },
    figureCount() {
      if (!this.report) return 0;
      return this.report.blocks.filter((b) => b.data && !b.data.unavailable && ["ranking", "compare", "change", "trend", "coverage"].includes(b.type)).length;
    },
  },
  watch: {
    preselect: {
      immediate: true,
      handler(id) {
        const tpl = id && this.templates.find((t) => t.id === id);
        if (tpl) this.choose(tpl);
      },
    },
  },
  created() {
    this.loadVersions();
    this.stopUpdates = observeCases(async (v) => {
      this.latestVersion = v;
      await this.loadVersions();
    });
  },
  mounted() {
    this.onScroll = () => {
      if (!this.report) return;
      let current = this.outline[0] && this.outline[0].id;
      for (const o of this.outline) {
        const el = document.getElementById(o.id);
        if (el && el.getBoundingClientRect().top < 160) current = o.id;
      }
      this.activeId = current;
    };
    window.addEventListener("scroll", this.onScroll, { passive: true });
  },
  beforeDestroy() {
    if (this.stopUpdates) this.stopUpdates();
    window.removeEventListener("scroll", this.onScroll);
  },
  methods: {
    fmt: (n) => (n == null ? "—" : Number(n).toLocaleString()),
    timeText: (s) => (s || "").replace("T", " ").slice(5, 16),
    async loadVersions() {
      try {
        this.versions = await get("/tcm/versions");
        if (this.versions[0] && !this.latestVersion) this.latestVersion = this.versions[0].versionId;
      } catch (e) {
        this.$message.error(errorText(e));
      }
    },
    choose(tpl) {
      this.picking = false;
      if (this.template && this.template.id === tpl.id) return;
      this.template = tpl;
      this.blocks = clone(tpl.blocks);
      this.title = tpl.name;
      this.report = null;
      this.generated = null;
      this.texts = {};
    },
    updateBlock(next) {
      const i = this.blocks.findIndex((b) => b.id === next.id);
      if (i >= 0) this.blocks.splice(i, 1, next);
    },
    fmtDate(d) {
      const p = (n) => String(n).padStart(2, "0");
      return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
    },
    setRange(value) {
      this.range = value;
      const today = new Date();
      const end = this.fmtDate(today);
      const back = (days) => this.fmtDate(new Date(today.getTime() - days * 86400000));
      if (value === "today") [this.startDate, this.endDate] = [end, end];
      else if (value === "7d") [this.startDate, this.endDate] = [back(6), end];
      else if (value === "30d") [this.startDate, this.endDate] = [back(29), end];
      else if (value === "month") [this.startDate, this.endDate] = [this.fmtDate(new Date(today.getFullYear(), today.getMonth(), 1)), end];
      else if (value === "custom" && !this.startDate) [this.startDate, this.endDate] = [back(6), end];
    },
    resetAll() {
      this.title = this.template ? this.template.name : "";
      this.versionId = null;
      this.filters = {};
      this.baseVersion = null;
      this.range = "all";
      this.startDate = "";
      this.endDate = "";
      this.extraGroups = [];
      this.withAi = false;
      if (this.template) this.blocks = clone(this.template.blocks);
      this.$message.success("已恢复为模板默认设置");
    },
    resetBlocks() {
      this.blocks = clone(this.template.blocks);
    },
    removeFilter(key) {
      const next = { ...this.filters };
      delete next[key];
      this.filters = next;
    },
    blockSummary(b) {
      if (b.type === "ranking") {
        const natural = ["sex", "ageBand"].includes(b.dimension);
        return `${labels[b.dimension]}${natural ? "" : ` 前 ${b.limit}`} · ${CHART_TYPES[b.chart]}`;
      }
      if (b.type === "compare") {
        const g = (x) => x.name || scopeName(x.filters);
        return `${g(b.groupA)} vs ${g(b.groupB)}`;
      }
      if (b.type === "change") return `${labels[b.dimension]} 版本变化`;
      return BLOCKS[b.type].name;
    },
    scrollTo(id) {
      const el = document.getElementById(id);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    },
    resolveBase(block) {
      if (this.baseVersion) return this.baseVersion;
      const earlier = this.earlierVersions;
      if (!earlier.length) return null;
      return block.base === "first" ? earlier[earlier.length - 1].versionId : earlier[0].versionId;
    },
    async generate() {
      if (!this.template || this.busy) return false;
      this.busy = true;
      const key = this.currentSpec;
      if (this.range !== "all" && !this.period) {
        this.$message.warning("请选择完整的起止日期");
        return false;
      }
      const blocks = clone(this.blocks).map((b) => (b.type === "change" ? { ...b, afterVersionId: this.resolveBase(b) } : b));
      // 原版“图表维度：按年龄 / 性别分组”：模板中没有对应排行时补充章节
      const has = (dim) => blocks.some((b) => b.type === "ranking" && b.dimension === dim);
      const extra = this.extraGroups
        .filter((g) => !has(g))
        .map((g) => ({ id: "extra-" + g, type: "ranking", dimension: g, title: g === "sex" ? "性别构成" : "年龄分布", chart: g === "sex" ? "pie" : "bar", showTable: true, limit: 10 }));
      if (extra.length) {
        const at = blocks.findIndex((b) => b.type !== "text");
        blocks.splice(at < 0 ? blocks.length : at, 0, ...extra);
      }
      try {
        if (!this.versions.length) await this.loadVersions();
        const spec = { versionId: this.range === "all" ? this.versionId : null, filters: { ...this.filters }, blocks };
        if (this.period) spec.period = { ...this.period };
        const report = await post("/reports/template/generate", spec);
        if (this.withAi) {
          const aiText = await this.fetchAi(report.versionId);
          if (aiText) {
            const ai = { id: "ai-explain", type: "text", title: "在线解读", content: aiText };
            const at = blocks.findIndex((b) => b.type === "text") + 1;
            blocks.splice(at, 0, ai);
            report.blocks.splice(at, 0, { id: ai.id, type: "text", data: null, analysis: null });
          }
        }
        this.texts = {};
        this.report = report;
        this.generated = {
          key,
          title: this.title || this.template.name,
          subtitle: this.template.scene,
          blocks,
          spec: { ...spec, versionId: report.versionId },
        };
        this.activeId = "sec-abs";
        this.$nextTick(() => {
          const stage = this.$el.querySelector(".st-stage");
          if (stage && stage.getBoundingClientRect().top < 0) stage.scrollIntoView({ behavior: "smooth" });
        });
        return true;
      } catch (e) {
        this.$message.error(errorText(e));
        return false;
      } finally {
        this.busy = false;
      }
    },
    async fetchAi(versionId) {
      try {
        const text = await post("/assistant/explain", { versionId, filters: { ...this.filters } });
        return typeof text === "string" ? text : "";
      } catch (e) {
        this.$message.warning(`在线解读不可用：${errorText(e)}`);
        return "";
      }
    },
    editText({ id, text }) {
      const next = { ...this.texts };
      if (text == null) delete next[id];
      else next[id] = text;
      this.texts = next;
    },
    fileName(ext) {
      const safe = (this.generated.title || "中医医案统计报告").replace(/[\\/:*?"<>|]/g, "_");
      return `${safe}.${ext}`;
    },
    async exportWord() {
      if (!this.ready) return;
      this.exporting = true;
      try {
        const paper = this.$refs.paper;
        await download(
          "/reports/template/export",
          {
            ...this.generated.spec,
            blocks: this.generated.blocks,
            title: this.generated.title,
            subtitle: this.generated.subtitle,
            texts: paper.finalTexts(),
            charts: paper.chartImages(),
          },
          this.fileName("docx")
        );
        this.$message.success("Word 报告已开始下载");
      } catch (e) {
        let msg = errorText(e);
        if (e.response && e.response.data instanceof Blob) {
          try {
            msg = JSON.parse(await e.response.data.text()).message || msg;
          } catch (x) {
            /* 保持默认提示 */
          }
        }
        this.$message.error(msg);
      } finally {
        this.exporting = false;
      }
    },
    printPdf() {
      const old = document.title;
      document.title = this.fileName("pdf").replace(/\.pdf$/, "");
      window.print();
      setTimeout(() => (document.title = old), 500);
    },
    async exportCsv() {
      this.exportingCsv = true;
      try {
        await download(
          "/tcm/cases/export",
          { versionId: this.report.versionId, filters: this.generated.spec.filters },
          this.fileName("csv").replace(/\.csv$/, "-医案明细.csv")
        );
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.exportingCsv = false;
      }
    },
  },
};
</script>
