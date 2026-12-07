<template>
  <main class="rp">
    <header class="rp-head">
      <div class="rp-brand">
        <svg class="rp-brand-seal" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <linearGradient id="rpBrandGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#7dd3fc" />
              <stop offset="1" stop-color="#5b7cfa" />
            </linearGradient>
          </defs>
          <rect x="6" y="6" width="108" height="108" rx="26" fill="url(#rpBrandGrad)" />
          <path d="M40 28h28l14 14v50H40z" fill="#04121f" opacity="0.88" />
          <path d="M68 28v14h14" fill="none" stroke="#7dd3fc" stroke-width="4" stroke-linejoin="round" />
          <rect x="48" y="70" width="7" height="14" rx="1.5" fill="#7dd3fc" />
          <rect x="58" y="60" width="7" height="24" rx="1.5" fill="#a5b8ff" />
          <rect x="68" y="52" width="7" height="32" rx="1.5" fill="#7dd3fc" />
          <path d="M48 48h14" stroke="#a5b8ff" stroke-width="4" stroke-linecap="round" />
        </svg>
        <div class="rp-head-text">
          <p class="rp-eyebrow">REPORT STUDIO　·　报告工坊</p>
          <h2>报告生成</h2>
          <p class="rp-sub">选一份模板，系统按所选时段与范围撰写含摘要、图表、结论与总结的完整报告，可导出 Word / PDF。</p>
        </div>
      </div>
      <div class="rp-head-right">
        <div class="rp-tabs" role="tablist">
          <button
            v-for="t in tabs"
            :key="t.id"
            type="button"
            role="tab"
            class="rp-tab"
            :class="{ active: tab === t.id }"
            :aria-selected="tab === t.id"
            @click="switchTab(t.id)"
          >
            {{ t.label }}<span v-if="t.id === 'templates'" class="rp-tab-count">{{ templates.length }}</span>
          </button>
        </div>
        <button type="button" class="rp-btn rp-btn--ghost rp-btn--sm" @click="help = true">使用说明</button>
      </div>
    </header>

    <ReportWizard v-if="tab === 'generate'" :key="'gen-' + genKey" :templates="templates" :preselect="preselect" @manage="switchTab('templates')" />
    <TemplateManager
      v-else
      ref="manager"
      :templates="templates"
      :focus="focusTemplate"
      @upsert="upsert"
      @remove="remove"
      @import="importMany"
      @use="useTemplate"
    />

    <el-dialog :visible.sync="help" title="报告生成 · 使用说明" width="680px" custom-class="rp-dialog" append-to-body>
      <div class="rp-help">
        <h4>生成报告</h4>
        <ol>
          <li><b>选择模板</b>：只列出「已发布」的模板。系统内置 4 套中医医案模板，也可使用自建或导入的模板。</li>
          <li><b>范围与参数</b>：选择数据版本（报告固定在该版本，之后的采集不影响结果）、医案范围（性别、年龄、证型等），模板含跨版本模块时选择对比起点；可临时调整各模块的统计维度和显示条数。</li>
          <li><b>确认与导出</b>：生成预览后可直接在预览中修改文字段落；导出 Word（含图表）、打印 / 保存 PDF，或导出同范围的医案明细 CSV。</li>
        </ol>
        <h4>模板库</h4>
        <ul>
          <li>模块共 8 种：文字段落（可插入 <code v-pre>{{总数}}</code>、<code v-pre>{{首位证型}}</code> 等变量）、核心指标、维度排行、两组对比、跨版本变化、采集趋势、字段覆盖、说明 / 免责。</li>
          <li>编辑后「保存为新版本」，再「发布」才会出现在生成列表；「下架」可暂时隐藏；版本记录可恢复。</li>
          <li><b>模板保存在当前浏览器。</b>换电脑或清理缓存前请「导出 JSON」，组员通过「导入模板」使用同一份模板。</li>
        </ul>
        <h4>统计口径</h4>
        <ul>
          <li>占比默认以所选医案总数为分母；缺失值不进入排行，另见字段覆盖。药味、主诉关键词按医案去重，合计可超过 100%。</li>
          <li>数据集没有医院、科室、就诊时间等字段，时间相关分析按「采集版本」进行。同案共现不代表疗效，报告不构成诊断或用药建议。</li>
        </ul>
      </div>
      <span slot="footer"><button type="button" class="rp-btn rp-btn--primary" @click="help = false">知道了</button></span>
    </el-dialog>
  </main>
</template>

<script>
import ReportWizard from "./report/ReportWizard.vue";
import TemplateManager from "./report/TemplateManager.vue";
import { allTemplates, loadUserTemplates, saveUserTemplates } from "./report/templateStore";
import "./report/report.css";

export default {
  name: "Report",
  components: { ReportWizard, TemplateManager },
  data: () => ({
    tabs: [
      { id: "generate", label: "生成报告" },
      { id: "templates", label: "模板库" },
    ],
    tab: "generate",
    userTemplates: [],
    preselect: null,
    focusTemplate: null,
    genKey: 0,
    help: false,
  }),
  computed: {
    templates() {
      return allTemplates(this.userTemplates);
    },
  },
  created() {
    this.userTemplates = loadUserTemplates();
  },
  methods: {
    switchTab(id) {
      if (id === this.tab) return;
      const go = () => {
        this.tab = id;
        if (id === "generate") this.focusTemplate = null;
      };
      if (this.tab === "templates" && this.$refs.manager) this.$refs.manager.confirmLeave(go);
      else go();
    },
    persist() {
      if (!saveUserTemplates(this.userTemplates)) {
        this.$message.error("模板保存失败：浏览器存储不可用或已满，请导出 JSON 备份");
      }
    },
    upsert(tpl) {
      const i = this.userTemplates.findIndex((t) => t.id === tpl.id);
      if (i >= 0) this.userTemplates.splice(i, 1, tpl);
      else this.userTemplates.unshift(tpl);
      this.persist();
    },
    remove(id) {
      this.userTemplates = this.userTemplates.filter((t) => t.id !== id);
      this.persist();
    },
    importMany(list) {
      this.userTemplates = [...list, ...this.userTemplates];
      this.persist();
    },
    useTemplate(id) {
      this.preselect = id;
      this.genKey += 1;
      this.tab = "generate";
    },
  },
  beforeRouteLeave(to, from, next) {
    if (this.tab === "templates" && this.$refs.manager) this.$refs.manager.confirmLeave(() => next());
    else next();
  },
};
</script>
