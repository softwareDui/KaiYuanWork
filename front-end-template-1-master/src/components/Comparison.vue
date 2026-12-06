<template>
  <main class="course">
    <div class="split">
      <h2>{{ trace ? "变化追踪" : "分组对比" }}</h2>
      <button @click="latest" :disabled="busy">查看最新版本</button>
    </div>
    <p v-if="newer" class="accent">有新的采集版本，当前结果保持不变。</p>
    <section class="box">
      <div class="row">
        <label v-if="trace"
          >起始版本<select v-model="start">
            <option v-for="v in versions" :key="v.versionId" :value="v.versionId">{{ caption(v) }}</option>
          </select></label
        >
        <label
          >{{ trace ? "结束版本" : "采集版本"
          }}<select v-model="end">
            <option v-for="v in versions" :key="v.versionId" :value="v.versionId">{{ caption(v) }}</option>
          </select></label
        >
        <label
          >统计维度<select v-model="dimension">
            <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
          </select></label
        >
      </div>
      <div class="grid space">
        <div>
          <h3 class="space accent">{{ trace ? "筛选条件" : "A 组" }}</h3>
          <Filters v-model="a" :version="end" />
        </div>
        <div v-if="!trace">
          <h3 class="space blue">B 组</h3>
          <Filters v-model="b" :version="end" />
        </div>
      </div>
      <p v-if="trace && versions.length === 1" class="space">
        目前只有一次采集。请到医案管理采集下一批后再比较。
      </p>
      <p v-else-if="trace && start >= end" class="error">起始版本应早于结束版本。</p>
      <button
        :disabled="busy || !end || (trace && (!start || start >= end))"
        class="primary"
        @click="analyze"
      >
        {{ busy ? "正在统计…" : trace ? "分析变化" : "比较两组" }}
      </button>
    </section>
    <section v-if="result" class="box">
      <h3>
        {{ labels[applied.dimension] }}分布 · 版本 {{ trace ? applied.afterVersionId + " → " : ""
        }}{{ result.versionId }}
      </h3>
      <div class="stats">
        <div v-for="k in sides" :key="k" class="stat">
          {{ side(k) }} · {{ scopeName(group(k)) }}
          <b
            ><button class="link" :class="{ blue: k === 'b' }" @click="drill(k)">
              {{ result[k].total.toLocaleString() }} 条 ↗
            </button></b
          >
          <small
            >有{{ labels[applied.dimension] }} {{ result[k].coverage[coverageKey] }} 条 ·
            {{ pct(result[k].coverage[coverageKey], result[k].total) }}</small
          >
        </div>
      </div>
      <p class="muted space">
        按两组计数之和取前 15 项。占比以各组全部医案为分母，多值项可能重叠。点击数字查看明细。
      </p>
      <div class="scroll">
        <table style="min-width: 610px">
          <thead>
            <tr>
              <th>项目</th>
              <th>{{ side("a") }}</th>
              <th>{{ side("b") }}</th>
              <th v-if="trace">新增</th>
              <th>{{ trace ? "后 − 前" : "A − B" }}（百分点）</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in result.items" :key="r.value">
              <td class="summary">{{ r.name }}</td>
              <td v-for="k in ['a', 'b']" :key="k" style="width: 23%">
                <button class="link" :class="{ blue: k === 'b' }" @click="drill(k, r)">
                  {{ r[k] }} 条 · {{ pct(r[k], result[k].total) }}
                </button>
                <div class="meter" :class="{ blue: k === 'b' }">
                  <i :style="{ width: result[k].total ? pct(r[k], result[k].total) : 0 }" />
                </div>
              </td>
              <td v-if="trace">
                <button class="link" @click="drill('added', r)">+{{ r.b - r.a }}</button>
              </td>
              <td>{{ delta(r) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="!result.items.length" class="empty">当前范围没有此维度的记录</p>
    </section>
    <el-dialog :title="title" :visible.sync="open" custom-class="course-dialog" append-to-body>
      <CaseList v-if="open" :scope="selection" />
    </el-dialog>
  </main>
</template>
<script>
import Filters from "./Filters.vue";
import CaseList from "./CaseList.vue";
import { get, post, pct, scopeName, labels, errorText } from "../api/tcm";
import { observeCases } from "../api/caseUpdates";
export default {
  components: { Filters, CaseList },
  props: { trace: Boolean },
  data() {
    return {
      labels,
      a: this.trace ? {} : { sex: "女" },
      b: { sex: "男" },
      dimension: "syndrome",
      versions: [],
      start: null,
      end: null,
      applied: null,
      result: null,
      busy: false,
      open: false,
      selection: null,
      title: "",
      observed: 0,
    };
  },
  computed: {
    newer() {
      return this.observed > (this.versions[0]?.versionId || this.observed);
    },
    sides() {
      return this.trace ? ["a", "b", "added"] : ["a", "b"];
    },
    coverageKey() {
      return this.applied.dimension === "ageBand" ? "age" : this.applied.dimension;
    },
  },
  created() {
    this.latest();
    this.stop = observeCases((v) => {
      this.observed = v;
    });
  },
  beforeDestroy() {
    this.stop();
  },
  methods: {
    pct,
    scopeName,
    caption(v) {
      return v.versionId + " · " + v.completedAt.replace("T", " ");
    },
    side(k) {
      return this.trace ? { a: "采集前", b: "采集后", added: "区间新增" }[k] : k.toUpperCase() + " 组";
    },
    group(k) {
      return this.trace ? this.applied.filters : k === "a" ? this.applied.groupA : this.applied.groupB;
    },
    async latest() {
      this.busy = true;
      try {
        this.versions = await get("/tcm/versions");
        this.end = this.versions[0].versionId;
        this.start = this.versions[1]?.versionId;
        if (!this.trace || this.start) await this.analyze();
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    async analyze() {
      this.busy = true;
      const spec = {
        versionId: this.end,
        dimension: this.dimension,
        ...(this.trace
          ? { afterVersionId: this.start, filters: this.a }
          : { groupA: this.a, groupB: this.b }),
      };
      try {
        this.result = await post(this.trace ? "/tcm/changes" : "/tcm/compare", spec);
        this.applied = spec;
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    delta(r) {
      const { a, b } = this.result;
      if (!a.total || !b.total) return "—";
      const d = (r.a / a.total - r.b / b.total) * (this.trace ? -100 : 100);
      return (d > 0 ? "+" : "") + d.toFixed(2);
    },
    drill(k, item) {
      const s = this.applied;
      this.selection = {
        filters: this.group(k),
        versionId: this.trace && k === "a" ? s.afterVersionId : s.versionId,
        afterVersionId: k === "added" ? s.afterVersionId : undefined,
        item: item ? { dimension: s.dimension, value: item.value } : undefined,
      };
      this.title = this.side(k) + (item ? " · " + item.name : "");
      this.open = true;
    },
  },
};
</script>
