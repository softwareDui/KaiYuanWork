<template>
  <main class="rp">
    <header class="rp-head">
      <div class="rp-brand">
        <div class="rp-head-text">
          <h2>报告生成</h2>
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
