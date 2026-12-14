<template>
  <section class="course">
    <p v-if="busy" role="status">正在查询医案…</p>
    <button v-if="failed" @click="load(1)">重试</button>
    <template v-if="data">
      <div class="split space">
        <span
          >版本 {{ data.versionId }} · {{ scopeName(request.filters) }} ·
          <b>{{ data.total.toLocaleString() }} 条</b></span
        >
        <div class="row">
          <button @click="assistant = true">分析这些医案</button>
          <button @click="save" :disabled="saving">{{ saving ? "导出中…" : "导出 CSV" }}</button>
        </div>
      </div>
      <div ref="list" class="scroll">
        <table style="min-width: 800px">
          <thead>
            <tr>
              <th>编号</th>
              <th>性别</th>
              <th>年龄</th>
              <th>主诉</th>
              <th>证型</th>
              <th>方剂</th>
              <th>采集时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in data.items" :key="r.id">
              <td>
                <button class="link" @click="show(r)">{{ r.id.slice(-6) }}</button>
              </td>
              <td>{{ r.sex || "—" }}</td>
              <td>{{ r.age == null ? "—" : r.age }}</td>
              <td class="summary">{{ r.chiefComplaint.slice(0, 60) || "—" }}</td>
              <td>{{ r.syndrome || "—" }}</td>
              <td>{{ r.formula || "—" }}</td>
              <td class="case-collected-at">{{ r.collectedAt.replace("T", " ") }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="!data.total" class="empty">没有符合条件的医案</p>
      </div>
      <div class="row space">
        <button :disabled="page === 1 || busy" @click="load(page - 1)">上一页</button>
        <span>{{ page }} / {{ Math.max(1, Math.ceil(data.total / 25)) }}</span>
        <button :disabled="page * 25 >= data.total || busy" @click="load(page + 1)">下一页</button>
      </div>
      <el-dialog title="医案分析" :visible.sync="assistant" custom-class="course-dialog" append-to-body>
        <Assistant v-if="assistant" :scope="request" />
      </el-dialog>
    </template>
    <el-dialog title="医案详情" :visible.sync="opened" custom-class="course-dialog" append-to-body>
      <div class="course" v-if="detail">
        <div class="row">
          <b>{{ detail.id }}</b
          ><span>采集于 {{ detail.collectedAt.replace("T", " ") }}</span>
        </div>
        <div class="stats">
          <div v-for="(name, k) in physical" :key="k" class="stat">
            {{ name }} <b>{{ detail[k] === null || detail[k] === "" ? "—" : detail[k] }}</b>
          </div>
        </div>
        <p v-for="(name, k) in fields" :key="k" class="space">
          <b class="blue">{{ name }}　</b>
          {{ (Array.isArray(detail[k]) ? detail[k].join("、") : detail[k]) || "未记录" }}
        </p>
        <small>医案资料仅供参考，不作诊疗依据。</small>
      </div>
    </el-dialog>
  </section>
</template>
<script>
import { get, post, download, scopeName, errorText } from "../api/tcm";
import Assistant from "../views/AiChat.vue";
export default {
  components: { Assistant },
  props: ["scope"],
  data: () => ({
    page: 1,
    data: null,
    busy: false,
    failed: false,
    saving: false,
    seq: 0,
    opened: false,
    detail: null,
    assistant: false,
    physical: { sex: "性别", age: "年龄", height: "身高 cm", weight: "体重 kg" },
    fields: {
      chiefComplaint: "主诉",
      presentIllness: "现病史",
      western: "西医诊断",
      tcmDiagnosis: "中医诊断",
      syndrome: "证型",
      formula: "方剂",
      herbs: "药味",
    },
  }),
  watch: {
    scope: {
      immediate: true,
      handler() {
        this.data = null;
        this.assistant = false;
        this.load(1);
      },
    },
  },
  methods: {
    scopeName,
    async load(page) {
      const seq = ++this.seq;
      this.busy = true;
      this.failed = false;
      try {
        const data = await post("/tcm/cases/query", { ...this.scope, page, pageSize: 25 });
        if (seq !== this.seq) return;
        this.request = { ...this.scope, versionId: data.versionId };
        this.data = data;
        this.page = page;
        if (this.$refs.list) this.$refs.list.scrollTop = 0;
      } catch (e) {
        if (seq === this.seq) {
          this.failed = true;
          this.$message.error(errorText(e));
        }
      } finally {
        if (seq === this.seq) this.busy = false;
      }
    },
    async show(r) {
      try {
        this.detail = await get(
          "/tcm/cases/" + encodeURIComponent(r.id) + "?versionId=" + this.data.versionId
        );
        this.opened = true;
      } catch (e) {
        this.$message.error(errorText(e));
      }
    },
    async save() {
      this.saving = true;
      try {
        await download("/tcm/cases/export", this.request, "医案汇总.csv");
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped>
.case-collected-at {
  white-space: nowrap;
}
</style>
