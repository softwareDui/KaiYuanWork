<template>
  <div class="doc" ref="doc">
    <article class="sheet art">
      <!-- ======================= 题名 ======================= -->
      <h1 class="art-title" id="sec-top">{{ title || "中医医案描述性统计分析报告" }}</h1>
      <p v-if="paper.period" class="art-date">统计时段：{{ paper.period }}</p>
      <p class="art-date">{{ paper.date }}</p>

      <!-- ======================= 摘要 ======================= -->
      <section class="abs" id="sec-abs">
        <div class="abs-row">
          <b class="abs-label">【摘要】</b>
          <div class="abs-body">
            <div v-for="part in absParts" :key="part.key" class="abs-part">
              <b>{{ part.label }}</b>
              <Editable
                inline
                :value="textOf('abstract:' + part.key, paper.abstract[part.key])"
                :original="paper.abstract[part.key]"
                :editable="editable"
                @input="edit('abstract:' + part.key, $event)"
              />
            </div>
          </div>
        </div>
        <div class="abs-row abs-row--kw">
          <b class="abs-label">【关键词】</b>
          <span>{{ paper.keywords.join("；") }}</span>
        </div>
      </section>

      <!-- ======================= 1 引言 ======================= -->
      <section class="sec" id="sec-1">
        <h2>1　引言</h2>
        <Editable
          v-for="(p, i) in paper.introduction"
          :key="'intro' + i"
          :value="textOf('intro:' + i, p)"
          :original="p"
          :editable="editable"
          @input="edit('intro:' + i, $event)"
        />
        <!-- 模板中的文字段落作为背景补充 -->
        <Editable
          v-for="b in textBlocks"
          :key="b.id"
          :value="textOf(b.id, fill(b.content))"
          :original="fill(b.content)"
          :editable="editable"
          @input="edit(b.id, $event)"
        />
      </section>

      <!-- ======================= 2 资料与方法 ======================= -->
      <section class="sec" id="sec-2">
        <h2>2　资料与方法</h2>
        <div v-for="(m, i) in paper.methods" :key="'m' + i" class="sub">
          <h3>2.{{ i + 1 }}　{{ m.h }}</h3>
          <Editable
            v-for="(p, j) in m.p"
            :key="'m' + i + '-' + j"
            :value="textOf(`method:${i}:${j}`, p)"
            :original="p"
            :editable="editable"
            @input="edit(`method:${i}:${j}`, $event)"
          />
        </div>
      </section>

      <!-- ======================= 3 结果 ======================= -->
      <section class="sec" id="sec-3">
        <h2>3　结果</h2>

        <div class="sub" id="sec-3-1">
          <h3>3.1　一般资料</h3>
          <Editable
            :value="textOf('baseline', paper.baselineText)"
            :original="paper.baselineText"
            :editable="editable"
            @input="edit('baseline', $event)"
          />
          <div class="tbl">
            <div class="tbl-cap"><b>表 1</b>　研究对象一般特征</div>
            <div class="tbl-scroll">
              <table class="three">
                <thead>
                  <tr><th v-for="(h, i) in report.baseline.header" :key="i" :class="{ num: i > 0 }">{{ h }}</th></tr>
                </thead>
                <tbody>
                  <tr v-for="(r, i) in report.baseline.rows" :key="i" :class="{ grp: r.group }">
                    <td :class="{ ind: r.indent }">{{ r.label }}</td>
                    <td v-for="(c, j) in r.cells" :key="j" class="num">{{ c }}</td>
                    <template v-if="report.baseline.meta.stratified">
                      <td class="num">{{ r.stat }}</td>
                      <td class="num" :class="{ sig: isSig(r.p) }">{{ r.p }}</td>
                    </template>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="tbl-note">
              注：年龄、BMI 以有效记录计算；BMI 仅统计成人（≥18 岁），分类参照 WS/T 428—2013。
              <template v-if="report.baseline.meta.stratified">年龄（x̄±s）、BMI 比较采用 Welch t 检验，年龄 M(P25，P75) 采用 Mann-Whitney U 检验，构成比较采用 χ² 检验。</template>
              <template v-if="report.baseline.unknownSex">性别不详 {{ report.baseline.unknownSex }} 份未纳入分层比较。</template>
            </p>
          </div>
        </div>

        <div v-for="item in results" :key="item.spec.id" class="sub" :id="'ch-' + item.spec.id">
          <h3>3.{{ item.no }}　{{ item.heading }}</h3>
          <Editable
            v-if="item.analysis && item.analysis.lead"
            :value="textOf('lead:' + item.spec.id, item.analysis.lead)"
            :original="item.analysis.lead"
            :editable="editable"
            @input="edit('lead:' + item.spec.id, $event)"
          />

          <template v-if="item.data && !item.data.unavailable && !isEmpty(item)">
            <div v-if="item.tab" class="tbl">
              <div class="tbl-cap"><b>表 {{ item.tab }}</b>　{{ tableTitle(item) }}</div>
              <div class="tbl-scroll">
                <table class="three">
                  <thead>
                    <tr><th v-for="(h, i) in tableHead(item)" :key="i" :class="{ num: i >= numFrom(item) }">{{ h }}</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, r) in tableRows(item)" :key="r">
                      <td v-for="(cell, c) in row" :key="c" :class="{ num: c >= numFrom(item), sig: cell.sig }">
                        {{ cell.text }}<sup v-if="cell.mark">{{ cell.mark }}</sup>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p v-if="tableNote(item)" class="tbl-note">{{ tableNote(item) }}</p>
            </div>

            <figure v-if="item.fig" class="fig">
              <div :ref="'chart-' + item.spec.id" class="fig-chart" :style="{ height: chartHeight(item) + 'px' }"></div>
              <figcaption><b>图 {{ item.fig }}</b>　{{ figTitle(item) }}</figcaption>
            </figure>
          </template>
          <p v-else-if="item.data && item.data.unavailable && !(item.analysis && item.analysis.lead)" class="empty-note">
            {{ item.data.unavailable }}
          </p>
        </div>
      </section>

      <!-- ======================= 4 讨论 ======================= -->
      <section class="sec" id="sec-4">
        <h2>4　讨论</h2>
        <div v-for="(d, i) in paper.discussion" :key="'d' + i" class="sub">
          <h3>4.{{ i + 1 }}　{{ d.h }}</h3>
          <Editable
            v-for="(p, j) in d.p"
            :key="'d' + i + '-' + j"
            :value="textOf(`disc:${i}:${j}`, p)"
            :original="p"
            :editable="editable"
            @input="edit(`disc:${i}:${j}`, $event)"
          />
        </div>
      </section>

      <!-- ======================= 5 结论 ======================= -->
      <section class="sec" id="sec-5">
        <h2>5　结论</h2>
        <Editable
          :value="textOf('conclusion', paper.conclusion)"
          :original="paper.conclusion"
          :editable="editable"
          @input="edit('conclusion', $event)"
        />
      </section>

      <!-- ======================= 6 总结 ======================= -->
      <section v-if="paper.summarySection" class="sec" id="sec-6">
        <h2>6　总结</h2>
        <div v-for="(item, i) in paper.summarySection.paras" :key="'s' + i" class="sum-item">
          <b class="sum-head">（{{ "一二三四五六七八"[i] }}）{{ item[0] }}</b>
          <Editable
            inline
            :value="textOf('sum:' + i, item[1])"
            :original="item[1]"
            :editable="editable"
            @input="edit('sum:' + i, $event)"
          />
        </div>
        <div class="tbl">
          <div class="tbl-cap"><b>表 {{ summaryTableNo }}</b>　本期主要指标一览</div>
          <div class="tbl-scroll">
            <table class="three">
              <thead>
                <tr><th v-for="(h, i) in paper.summarySection.table.header" :key="i" :class="{ num: i > 0 }">{{ h }}</th></tr>
              </thead>
              <tbody>
                <tr v-for="(r, i) in paper.summarySection.table.rows" :key="i">
                  <td v-for="(c, j) in r" :key="j" :class="{ num: j > 0 }">{{ c }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-if="paper.summarySection.table.note" class="tbl-note">{{ paper.summarySection.table.note }}</p>
        </div>
      </section>

      <section v-if="noteBlocks.length" class="statement">
        <b>声明</b>
        <Editable
          v-for="b in noteBlocks"
          :key="b.id"
          :value="textOf(b.id, fill(b.content))"
          :original="fill(b.content)"
          :editable="editable"
          @input="edit(b.id, $event)"
        />
      </section>

      <!-- ======================= 参考文献 ======================= -->
      <section class="refs" id="sec-ref">
        <h2>参考文献</h2>
        <ol>
          <li v-for="(r, i) in paper.references" :key="i"><span>[{{ i + 1 }}]</span>{{ r }}</li>
        </ol>
      </section>
    </article>
  </div>
</template>

<script>
import * as echarts from "echarts";
import { BLOCKS, fillVariables, variableValues } from "./templateStore";

/* 学术图表配色：以深灰与黛青为主，少量赭石点缀，适合黑白打印 */
const INK = "#1a1a1a";
const INK2 = "#444";
const MUTED = "#7a7a7a";
const LINE = "#e3e3e3";
const NAVY = "#1e3a5f";
const NAVY2 = "#7c93b5";
const CYAN = "#0891b2";
const RED = "#b4232f";
const PALETTE = ["#1e3a5f", "#0891b2", "#7c93b5", "#b4232f", "#475569", "#38bdf8", "#94a3b8", "#0f766e"];

const pct = (x, d = 1) => (x == null ? "—" : `${(x * 100).toFixed(d)}`);
const fmt = (n) => (n == null ? "—" : Number(n).toLocaleString("en-US").replace(/,/g, " "));
const pval = (p) => (p == null ? "—" : p < 0.001 ? "<0.001" : p.toFixed(3));

/** 可就地编辑的段落（仅本次报告） */
const Editable = {
  name: "Editable",
  props: { value: String, original: String, editable: Boolean, inline: Boolean },
  data: () => ({ editing: false, draft: "" }),
  render(h) {
    if (this.editing) {
      return h("div", { class: "ed ed--on" }, [
        h("textarea", {
          class: "ed-area",
          domProps: { value: this.draft },
          attrs: { rows: Math.min(12, Math.max(3, Math.ceil(this.draft.length / 44))), "aria-label": "编辑段落" },
          on: { input: (e) => (this.draft = e.target.value) },
        }),
        h("div", { class: "ed-actions" }, [
          h("button", { class: "ed-btn ed-btn--ok", attrs: { type: "button" }, on: { click: this.save } }, "完成"),
          h("button", { class: "ed-btn", attrs: { type: "button" }, on: { click: () => (this.editing = false) } }, "取消"),
          this.value !== this.original
            ? h("button", { class: "ed-btn ed-btn--ghost", attrs: { type: "button" }, on: { click: this.reset } }, "恢复自动撰写的文字")
            : null,
        ]),
      ]);
    }
    const lines = String(this.value || "").split("\n").filter((l) => l.trim());
    const tag = this.inline ? "span" : "div";
    return h(tag, { class: ["ed", this.inline ? "ed--inline" : "", this.value !== this.original ? "ed--changed" : ""] }, [
      ...lines.map((l) => h(this.inline ? "span" : "p", l)),
      this.editable
        ? h("button", { class: "ed-pen no-print", attrs: { type: "button", title: "修改这段文字（仅本次报告）" }, on: { click: this.start } }, "✎")
        : null,
    ]);
  },
  methods: {
    start() {
      this.draft = this.value || "";
      this.editing = true;
    },
    save() {
      this.$emit("input", this.draft);
      this.editing = false;
    },
    reset() {
      this.$emit("input", null);
      this.editing = false;
    },
  },
};

export default {
  name: "ReportPaper",
  components: { Editable },
  props: {
    report: { type: Object, required: true },
    blocks: { type: Array, required: true },
    title: { type: String, default: "" },
    subtitle: { type: String, default: "" },
    texts: { type: Object, default: () => ({}) },
    editable: { type: Boolean, default: true },
  },
  data: () => ({
    absParts: [
      { key: "objective", label: "目的" },
      { key: "methods", label: "方法" },
      { key: "results", label: "结果" },
      { key: "conclusion", label: "结论" },
    ],
  }),
  computed: {
    paper() {
      return this.report.paper;
    },
    versionTime() {
      return (this.report.versionTime || "").replace("T", " ").slice(0, 16);
    },
    vars() {
      return variableValues(this.report, this.title);
    },
    textBlocks() {
      return this.blocks.filter((b) => b.type === "text");
    },
    noteBlocks() {
      return this.blocks.filter((b) => b.type === "note");
    },
    summaryTableNo() {
      return 1 + this.results.filter((r) => r.tab).length + 1;
    },
    /** 3.2 起的结果小节，表 1 已被一般资料占用 */
    results() {
      const byId = Object.fromEntries((this.report.blocks || []).map((b) => [b.id, b]));
      let no = 1;
      let tab = 1;
      let fig = 0;
      return this.blocks
        .filter((s) => s.type !== "text" && s.type !== "note")
        .map((spec) => {
          const b = byId[spec.id] || {};
          const item = { spec, data: b.data, analysis: b.analysis, heading: spec.title || BLOCKS[spec.type].name, no: ++no, tab: 0, fig: 0 };
          if (this.hasTable(item)) item.tab = ++tab;
          if (this.hasChart(item)) item.fig = ++fig;
          return item;
        });
    },
  },
  watch: {
    report() {
      this.$nextTick(this.renderCharts);
    },
  },
  mounted() {
    this.charts = {};
    if (window.ResizeObserver) {
      this.observer = new window.ResizeObserver(() => Object.values(this.charts).forEach((c) => c.resize()));
      this.observer.observe(this.$refs.doc);
    }
    this.$nextTick(this.renderCharts);
  },
  beforeDestroy() {
    if (this.observer) this.observer.disconnect();
    Object.values(this.charts || {}).forEach((c) => c.dispose());
  },
  methods: {
    fill(text) {
      return fillVariables(text, this.vars);
    },
    textOf(key, fallback) {
      return Object.prototype.hasOwnProperty.call(this.texts, key) ? this.texts[key] : fallback || "";
    },
    edit(key, text) {
      this.$emit("edit-text", { id: key, text });
    },
    /** 导出用：全文所有可编辑文字的最终内容 */
    finalTexts() {
      const p = this.paper;
      const out = {};
      this.absParts.forEach((a) => (out["abstract:" + a.key] = this.textOf("abstract:" + a.key, p.abstract[a.key])));
      p.introduction.forEach((t, i) => (out["intro:" + i] = this.textOf("intro:" + i, t)));
      p.methods.forEach((m, i) => m.p.forEach((t, j) => (out[`method:${i}:${j}`] = this.textOf(`method:${i}:${j}`, t))));
      out.baseline = this.textOf("baseline", p.baselineText);
      p.discussion.forEach((d, i) => d.p.forEach((t, j) => (out[`disc:${i}:${j}`] = this.textOf(`disc:${i}:${j}`, t))));
      out.conclusion = this.textOf("conclusion", p.conclusion);
      if (p.summarySection) p.summarySection.paras.forEach((it, i) => (out["sum:" + i] = this.textOf("sum:" + i, it[1])));
      this.blocks.forEach((b) => {
        if (b.type === "text" || b.type === "note") out[b.id] = this.textOf(b.id, this.fill(b.content));
      });
      this.results.forEach((r) => {
        if (r.analysis && r.analysis.lead) out["lead:" + r.spec.id] = this.textOf("lead:" + r.spec.id, r.analysis.lead);
      });
      return out;
    },
    isSig(p) {
      if (!p || p === "—") return false;
      return p === "<0.001" || parseFloat(p) < 0.05;
    },
    isEmpty(item) {
      const d = item.data;
      if (!d) return false;
      if (["ranking", "compare", "change"].includes(item.spec.type)) return !d.rows.length;
      if (item.spec.type === "trend") return !d.points.length;
      return false;
    },
    hasChart(item) {
      if (!item.data || item.data.unavailable || this.isEmpty(item)) return false;
      const t = item.spec.type;
      if (t === "ranking" || t === "coverage") return item.spec.chart !== "none";
      return ["compare", "change", "trend"].includes(t);
    },
    hasTable(item) {
      if (!item.data || item.data.unavailable || this.isEmpty(item)) return false;
      const t = item.spec.type;
      if (t === "ranking") return item.spec.chart === "none" || item.spec.showTable !== false;
      return ["kpi", "coverage", "compare", "change", "trend"].includes(t);
    },
    numFrom(item) {
      return item.spec.type === "ranking" ? 2 : 1;
    },
    tableTitle(item) {
      const d = item.data;
      switch (item.spec.type) {
        case "ranking":
          return ["sex", "ageBand"].includes(d.dimension) ? `${d.label}构成` : `${d.label}频数分布（前 ${d.rows.length} 位）`;
        case "compare":
          return `${d.a.name}与${d.b.name}${d.label}构成比较〔n（%）〕`;
        case "change":
          return `前期医案与新增医案${d.label}构成比较〔n（%）〕`;
        case "trend":
          return "各批次医案数";
        default:
          return "主要变量记录完整情况";
      }
    },
    figTitle(item) {
      const d = item.data;
      switch (item.spec.type) {
        case "ranking":
          return ["sex", "ageBand"].includes(d.dimension) ? `${d.label}构成（n=${fmt(d.total)}）` : `${d.label}频数分布（前 ${d.rows.length} 位，n=${fmt(d.total)}）`;
        case "compare":
          return `${d.a.name}与${d.b.name}${d.label}构成比（%）`;
        case "change":
          return `前期医案与新增医案${d.label}构成比（%）`;
        case "trend":
          return "医案累计数与各批次新增数";
        default:
          return "各变量记录完整率（%）";
      }
    },
    tableHead(item) {
      const d = item.data;
      switch (item.spec.type) {
        case "ranking":
          return ["序号", d.label, "频数", "构成比（%）", "95%CI（%）"];
        case "compare":
          return [d.label, `${d.a.name}（n=${fmt(d.a.total)}）`, `${d.b.name}（n=${fmt(d.b.total)}）`, "χ² 值", "P 值"];
        case "change":
          return [d.label, `前期（n=${fmt(d.before)}）`, `新增（n=${fmt(d.added)}）`, `合计（%）`, "χ² 值", "P 值"];
        case "trend":
          return ["批次", "本批新增", "累计"];
        default:
          return ["变量", "有效记录数", "完整率（%）"];
      }
    },
    tableRows(item) {
      const d = item.data;
      const c = (text, extra) => ({ text, ...extra });
      const stat = (t) => (t.method === "Fisher" ? "—ᵃ" : t.stat == null ? "—" : t.stat.toFixed(2));
      const nci = (r) => `${pct(r.ci[0])}～${pct(r.ci[1])}`;
      switch (item.spec.type) {
        case "ranking":
          return d.rows.map((r, i) => [c(i + 1), c(r.name), c(fmt(r.count)), c(pct(r.share)), c(r.ci ? nci(r) : "—")]);
        case "compare":
          return d.rows.map((r) => [
            c(r.name),
            c(`${fmt(r.a)}（${pct(r.shareA)}）`),
            c(`${fmt(r.b)}（${pct(r.shareB)}）`),
            c(stat(r.test)),
            c(pval(r.test.p), { sig: r.test.p != null && r.test.p < 0.05, mark: r.test.p != null && r.test.p < d.alpha ? "*" : "" }),
          ]);
        case "change":
          return d.rows.map((r) => [
            c(r.name),
            c(`${fmt(r.a)}（${pct(r.shareBefore)}）`),
            c(`${fmt(r.new)}（${pct(r.shareNew)}）`),
            c(pct(r.shareAfter)),
            c(stat(r.test)),
            c(pval(r.test.p), { sig: r.test.p != null && r.test.p < 0.05, mark: r.test.p != null && r.test.p < d.alpha ? "*" : "" }),
          ]);
        case "trend":
          return d.points.slice(-12).map((p, i, arr) => [c(`第 ${d.points.length - arr.length + i + 1} 批`), c(fmt(p.added)), c(fmt(p.total))]);
        case "kpi":
          return [[c("医案总数"), c(fmt(d.total)), c("—")], ...d.items.map((i) => [c(i.name), c(fmt(i.count)), c(pct(i.share))])];
        case "coverage":
          return d.rows.map((r) => [c(r.name), c(fmt(r.count)), c(pct(r.share))]);
        default:
          return [];
      }
    },
    tableNote(item) {
      const d = item.data;
      if (item.spec.type === "ranking") {
        const multi = ["herb", "symptom"].includes(d.dimension);
        return `注：构成比以纳入医案总数（n=${fmt(d.total)}）为分母；95%CI 采用 Wilson 得分法。${multi ? "按医案去重计数，一份医案可涉及多项，构成比之和可超过 100%。" : ""}`;
      }
      if (item.spec.type === "compare" || item.spec.type === "change") {
        const fisher = d.rows.some((r) => r.test.method === "Fisher");
        return (
          `注：各类别分别以四格表比较，采用 χ² 检验（理论频数 1～5 时采用连续性校正）${fisher ? "；ᵃ 采用 Fisher 确切概率法" : ""}。` +
          `* 经 Bonferroni 法校正后 P<α′（α′=0.05/${d.rows.length}=${d.alpha.toFixed(4)}）。` +
          (item.spec.type === "change" ? "前期医案与新增医案为先后两批资料，互不重叠。" : "")
        );
      }
      if (item.spec.type === "trend" && d.points.length > 12) return `注：表中仅列出最近 12 批，共 ${d.points.length} 批。`;
      return "";
    },
    chartHeight(item) {
      const d = item.data;
      const t = item.spec.type;
      if (t === "trend") return 240;
      if (t === "ranking" && item.spec.chart === "pie") return 240;
      if (t === "ranking" && d.dimension === "ageBand") return 220;
      return Math.max(150, d.rows.length * (t === "compare" || t === "change" ? 28 : 24) + 46);
    },

    /* ---------------- ECharts（学术风格：简洁、少色、可黑白打印） ---------------- */
    renderCharts() {
      const alive = new Set();
      this.results.forEach((item) => {
        if (!item.fig) return;
        const ref = this.$refs["chart-" + item.spec.id];
        const dom = Array.isArray(ref) ? ref[0] : ref;
        if (!dom) return;
        alive.add(item.spec.id);
        let chart = this.charts[item.spec.id];
        if (chart && chart.getDom() !== dom) {
          chart.dispose();
          chart = null;
        }
        if (!chart) chart = this.charts[item.spec.id] = echarts.init(dom);
        chart.setOption(this.option(item), true);
        chart.resize();
      });
      Object.keys(this.charts).forEach((id) => {
        if (!alive.has(id)) {
          this.charts[id].dispose();
          delete this.charts[id];
        }
      });
    },
    base(extra = {}) {
      return {
        animationDuration: 500,
        textStyle: { fontFamily: "SimSun, Songti SC, serif", color: INK2 },
        tooltip: {
          confine: true,
          backgroundColor: "#fff",
          borderColor: "#ccc",
          textStyle: { color: INK, fontSize: 12 },
          extraCssText: "box-shadow:0 4px 14px rgba(0,0,0,.12);",
        },
        ...extra,
      };
    },
    option(item) {
      const d = item.data;
      const t = item.spec.type;
      const axisLabel = { color: INK2, fontSize: 11 };
      const axisLine = { show: true, lineStyle: { color: INK } };
      const short = (s, n = 11) => (String(s).length > n ? String(s).slice(0, n) + "…" : s);

      if (t === "ranking" && item.spec.chart === "pie") {
        return this.base({
          color: PALETTE,
          tooltip: { ...this.base().tooltip, trigger: "item", formatter: (p) => `${p.name}：${fmt(p.value)}（${pct(d.rows[p.dataIndex].share)}%）` },
          legend: { orient: "vertical", left: "62%", top: "middle", icon: "rect", itemWidth: 10, itemHeight: 10, textStyle: { color: INK2, fontSize: 12 },
            formatter: (n) => { const r = d.rows.find((x) => x.name === n); return `${short(n, 10)}　${r ? pct(r.share) + "%" : ""}`; } },
          series: [{ type: "pie", radius: ["0%", "70%"], center: ["32%", "50%"], label: { show: true, color: "#fff", position: "inside", fontSize: 11, formatter: (p) => `${p.percent.toFixed(1)}%` },
            itemStyle: { borderColor: "#fff", borderWidth: 1.5 }, data: d.rows.map((r) => ({ name: r.name, value: r.count })) }],
        });
      }
      if (t === "ranking" && d.dimension === "ageBand") {
        return this.base({
          grid: { left: 8, right: 12, top: 26, bottom: 24, containLabel: true },
          xAxis: { type: "category", data: ["0～17", "18～29", "30～44", "45～59", "60～74", "≥75"], name: "年龄组（岁）", nameLocation: "middle", nameGap: 26,
            nameTextStyle: { color: INK2 }, axisLabel, axisLine, axisTick: { show: true, alignWithLabel: true } },
          yAxis: { type: "value", name: "频数", nameTextStyle: { color: INK2 }, axisLabel, axisLine, splitLine: { show: false } },
          series: [{ type: "bar", barWidth: "52%", itemStyle: { color: NAVY },
            label: { show: true, position: "top", color: INK2, fontSize: 11, formatter: (p) => `${pct(d.rows[p.dataIndex].share)}%` },
            data: d.rows.map((r) => r.count) }],
        });
      }
      if (t === "ranking" || t === "coverage") {
        const rows = d.rows;
        const isCov = t === "coverage";
        return this.base({
          grid: { left: 8, right: 56, top: 6, bottom: 22, containLabel: true },
          xAxis: { type: "value", max: isCov ? 100 : undefined, name: isCov ? "完整率（%）" : "频数", nameLocation: "middle", nameGap: 22,
            nameTextStyle: { color: INK2 }, axisLabel, axisLine, splitLine: { show: false } },
          yAxis: { type: "category", inverse: true, data: rows.map((r) => r.name), axisLine, axisTick: { show: false },
            axisLabel: { color: INK, fontSize: 12, formatter: (v) => short(v, 12) } },
          series: [{ type: "bar", barWidth: 10, itemStyle: { color: (p) => (isCov && rows[p.dataIndex].share < 0.3 ? RED : NAVY) },
            label: { show: true, position: "right", color: INK2, fontSize: 11,
              formatter: (p) => (isCov ? `${p.value}` : `${fmt(p.value)}（${pct(rows[p.dataIndex].share)}%）`) },
            data: rows.map((r) => (isCov ? +(r.share * 100).toFixed(1) : r.count)) }],
        });
      }
      if (t === "compare" || t === "change") {
        // 哑铃图：两组构成比（%），连线长度即差值；P<0.05 的类别以赭石色连线标出
        const rows = d.rows;
        const isCmp = t === "compare";
        const keys = isCmp ? ["shareA", "shareB"] : ["shareBefore", "shareNew"];
        const names = isCmp ? [d.a.name, d.b.name] : ["前期医案", "新增医案"];
        const colors = [NAVY, CYAN];
        const v = (r, k) => (r[k] == null ? 0 : +(r[k] * 100).toFixed(2));
        return this.base({
          legend: { top: 0, right: 0, icon: "circle", itemWidth: 9, textStyle: { color: INK2, fontSize: 12 }, data: names },
          grid: { left: 8, right: 30, top: 28, bottom: 22, containLabel: true },
          tooltip: { ...this.base().tooltip, trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(0,0,0,.04)" } },
            formatter: (ps) => { const r = rows[ps[0].dataIndex]; return `${r.name}<br/>${names[0]}：${pct(r[keys[0]], 2)}%<br/>${names[1]}：${pct(r[keys[1]], 2)}%<br/>P=${pval(r.test.p)}`; } },
          xAxis: { type: "value", name: "构成比（%）", nameLocation: "middle", nameGap: 22, nameTextStyle: { color: INK2 }, axisLabel, axisLine, splitLine: { show: true, lineStyle: { color: LINE, type: "dashed" } },
            min: (e) => Math.max(0, +(e.min - Math.max((e.max - e.min) * 0.15, 0.1)).toFixed(2)),
            max: (e) => +(e.max + Math.max((e.max - e.min) * 0.15, 0.1)).toFixed(2) },
          yAxis: { type: "category", inverse: true, data: rows.map((r) => r.name), axisLine, axisTick: { show: false },
            axisLabel: { color: INK, fontSize: 12, formatter: (x) => short(x, 11) } },
          series: [
            { type: "custom", silent: true, z: 1,
              renderItem: (params, api) => {
                const a = api.coord([api.value(0), api.value(2)]);
                const b = api.coord([api.value(1), api.value(2)]);
                const sig = rows[params.dataIndex].test.p != null && rows[params.dataIndex].test.p < 0.05;
                return { type: "line", shape: { x1: a[0], y1: a[1], x2: b[0], y2: b[1] }, style: { stroke: sig ? CYAN : "#bdbdbd", lineWidth: sig ? 3 : 2 } };
              },
              encode: { x: [0, 1], y: 2 },
              data: rows.map((r, i) => [v(r, keys[0]), v(r, keys[1]), i]) },
            ...keys.map((k, i) => ({ name: names[i], type: "scatter", z: 2, symbol: i === 0 ? "circle" : "diamond", symbolSize: i === 0 ? 9 : 11,
              itemStyle: { color: colors[i] },
              label: { show: true, color: MUTED, fontSize: 10, distance: 6, formatter: (p) => p.value[0] },
              data: rows.map((r, idx) => {
                const self = v(r, k);
                const other = v(r, keys[1 - i]);
                const left = self < other || (self === other && i === 0);
                return { value: [self, idx], label: { position: left ? "left" : "right", show: !(self === other && i === 1) } };
              }) })),
          ],
        });
      }
      if (t === "trend") {
        const pts = d.points;
        return this.base({
          legend: { top: 0, right: 0, textStyle: { color: INK2, fontSize: 12 } },
          grid: { left: 8, right: 8, top: 34, bottom: 4, containLabel: true },
          tooltip: { ...this.base().tooltip, trigger: "axis" },
          xAxis: { type: "category", data: pts.map((p, i) => `第${i + 1}批`), axisLabel, axisLine, axisTick: { alignWithLabel: true } },
          yAxis: [
            { type: "value", name: "本批新增", nameTextStyle: { color: INK2 }, axisLabel, axisLine, splitLine: { show: false } },
            { type: "value", name: "累计", nameTextStyle: { color: INK2 }, axisLabel, axisLine, splitLine: { show: false } },
          ],
          dataZoom: pts.length > 30 ? [{ type: "inside", start: Math.max(0, 100 - (30 / pts.length) * 100), end: 100 }] : [],
          series: [
            { name: "本批新增", type: "bar", barMaxWidth: 24, itemStyle: { color: NAVY2 }, data: pts.map((p) => p.added) },
            { name: "累计医案", type: "line", yAxisIndex: 1, symbol: "circle", symbolSize: 6, lineStyle: { color: INK, width: 1.6 }, itemStyle: { color: INK }, data: pts.map((p) => p.total) },
          ],
        });
      }
      return {};
    },
    /** 导出 Word 用：各图表 PNG（白底、2 倍清晰度） */
    chartImages() {
      const out = {};
      Object.entries(this.charts || {}).forEach(([id, chart]) => {
        try {
          out[id] = chart.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: "#ffffff" });
        } catch (e) {
          /* 单个图表失败不影响导出 */
        }
      });
      return out;
    },
  },
};
</script>
