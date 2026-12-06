<template>
  <main class="course">
    <h2 class="controls">报告生成</h2>
    <section class="box controls">
      <div class="row">
        <select v-model="versionId" aria-label="报告版本">
          <option :value="null">最新版本</option>
          <option v-for="v in versions" :key="v.versionId" :value="v.versionId">
            版本 {{ v.versionId }} · {{ v.total }} 条
          </option>
        </select>
        <Filters v-model="filters" :version="versionId" />
      </div>
      <div class="row space">
        <label v-for="(label, k) in labels" :key="k"
          ><input type="checkbox" v-model="keys" :value="k" />{{ label }}</label
        >
      </div>
      <div class="row">
        <button class="primary" :disabled="busy" @click="generate">
          {{ busy ? "生成中…" : "生成预览" }}
        </button>
        <button @click="remember">保存常用维度</button>
        <small>导出沿用预览时的版本和条件，修改选项后请重新生成。</small>
      </div>
    </section>
    <article v-if="report" class="box paper">
      <div class="split">
        <h2>中医医案统计报告</h2>
        <div class="row controls">
          <button @click="word">导出 Word</button><button @click="print">打印 / 保存 PDF</button>
        </div>
      </div>
      <p class="space">
        版本 {{ report.versionId }} · {{ report.scope }} · {{ report.total.toLocaleString() }} 条医案
      </p>
      <p class="muted space">{{ report.note }}</p>
      <div class="grid">
        <section v-for="section in report.sections" :key="section.title">
          <h3 class="space">{{ section.title }}</h3>
          <table>
            <thead>
              <tr>
                <th>项目</th>
                <th>医案数</th>
                <th>占比</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in section.rows" :key="row.name">
                <td class="summary">{{ row.name }}</td>
                <td>{{ row.count }}</td>
                <td>{{ row.share }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="!section.rows.length" class="empty">没有可统计的记录</p>
        </section>
      </div>
    </article>
  </main>
</template>
<script>
import Filters from "../components/Filters.vue";
import { labels, get, post, download, errorText } from "../api/tcm";
export default {
  components: { Filters },
  data: () => ({
    versionId: null,
    versions: [],
    filters: {},
    labels,
    keys: ["syndrome", "formula"],
    report: null,
    busy: false,
  }),
  created() {
    const stored = localStorage.getItem("reportDimensions");
    if (stored) this.keys = JSON.parse(stored);
    this.generate();
  },
  methods: {
    async generate() {
      this.busy = true;
      const spec = { versionId: this.versionId, filters: this.filters, dimensions: [...this.keys] };
      try {
        this.versions = await get("/tcm/versions");
        this.report = await post("/reports/generate", spec);
        this.spec = { ...spec, versionId: this.report.versionId };
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    remember() {
      localStorage.setItem("reportDimensions", JSON.stringify(this.keys));
      this.$message.success("已保存到当前浏览器");
    },
    print() {
      window.print();
    },
    async word() {
      try {
        await download("/reports/export", this.spec, "中医医案统计报告.docx");
      } catch (e) {
        this.$message.error(errorText(e));
      }
    },
  },
};
</script>
<style>
@media print {
  #header,
  #background-container,
  .controls,
  .el-message {
    display: none !important;
  }
  body,
  .course .paper {
    color: #132941 !important;
    background: white !important;
    border: 0;
  }
  .course .paper .grid {
    display: block;
  }
  .paper section {
    break-inside: avoid;
  }
  .course .paper th,
  .course .paper .muted {
    color: #23496a;
    position: static;
    background: #eee;
  }
}
</style>
