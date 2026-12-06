<template>
  <main class="course">
    <div class="split">
      <h2>医案管理</h2>
      <span class="pill" v-if="state">当前版本 {{ state.versionId }}</span>
    </div>
    <section class="box">
      <div class="split">
        <div>
          <h3>中医医案采集</h3>
          <small>{{ schedule }}</small>
        </div>
        <div class="row">
          <button :disabled="busy || !state || !state.hasMore" @click="toggle">
            {{ state && state.enabled ? "暂停自动采集" : "开启自动采集" }}
          </button>
          <button class="primary" :disabled="busy || !state || !state.hasMore" @click="run">
            {{ busy ? "正在处理…" : pending ? "重试上次采集" : "立即采集" }}
          </button>
        </div>
      </div>
      <div v-if="state" class="stats">
        <div class="stat">
          累计医案<b>{{ state.total.toLocaleString() }}</b>
        </div>
        <div class="stat">
          最近新增<b>+{{ state.inserted.toLocaleString() }}</b>
        </div>
        <div class="stat">
          最近采集<b style="font-size: 19px">{{ state.completedAt.replace("T", " ") }}</b>
        </div>
        <div v-if="coverage" class="stat">
          证型覆盖率<b>{{ pct(coverage.syndrome, state.total) }}</b>
        </div>
        <div v-if="coverage" class="stat">
          西医诊断覆盖率<b>{{ pct(coverage.western, state.total) }}</b>
        </div>
      </div>
      <p v-if="error" class="error">{{ error }} <button @click="refresh">刷新状态</button></p>
    </section>
    <section class="box" v-if="state">
      <div class="split">
        <h3>医案检索</h3>
        <button v-if="scope.versionId !== state.versionId" @click="apply">查看最新版本</button>
      </div>
      <div class="row space">
        <Filters v-model="filters" :version="state.versionId" /><button class="primary" @click="apply">
          查询
        </button>
      </div>
      <CaseList ref="list" :scope="scope" />
    </section>
  </main>
</template>
<script>
import CaseList from "../components/CaseList.vue";
import Filters from "../components/Filters.vue";
import { observeCases } from "../api/caseUpdates";
import { get, post, errorText, pct } from "../api/tcm";
export default {
  components: { CaseList, Filters },
  data: () => ({
    state: null,
    scope: {},
    filters: {},
    busy: false,
    error: "",
    coverage: null,
    seq: 0,
    pending: sessionStorage.getItem("collectionRequest"),
  }),
  computed: {
    schedule() {
      const s = this.state;
      if (!s) return "正在读取采集状态";
      if (!s.hasMore) return "暂无新增医案";
      if (!s.enabled) return "自动采集已暂停 · 间隔 5 分钟";
      if (!s.online) return "自动采集服务离线 · 可手动采集";
      if (s.failed) return "自动采集异常 · 等待重试";
      return "下次采集 " + s.nextAt.replace("T", " ");
    },
  },
  created() {
    this.refresh();
    this.stop = observeCases(() => this.refresh());
    this.timer = setInterval(() => this.refresh(), 15000);
  },
  beforeDestroy() {
    this.stop();
    clearInterval(this.timer);
  },
  methods: {
    pct,
    apply() {
      this.scope = { versionId: this.state.versionId, filters: this.filters };
    },
    async refresh() {
      const seq = ++this.seq;
      try {
        const state = await get("/tcm/collection");
        if (seq !== this.seq) return;
        this.error = "";
        const list = this.$refs.list;
        if (this.state?.versionId !== state.versionId) {
          this.coverage = null;
          if (!list || (list.page === 1 && !list.assistant && !list.opened && !list.busy))
            this.scope = { versionId: state.versionId, filters: this.scope.filters || {} };
        }
        this.state = state;
        if (!this.coverage) {
          const result = await post("/tcm/overview", { versionId: state.versionId });
          if (this.state.versionId === result.versionId) this.coverage = result.coverage;
        }
      } catch (e) {
        if (seq === this.seq) this.error = errorText(e);
      }
    },
    async toggle() {
      this.busy = true;
      try {
        await this.$http.patch("/tcm/collection", { enabled: !this.state.enabled });
        await this.refresh();
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    async run() {
      this.busy = true;
      try {
        this.pending = this.pending || crypto.randomUUID();
        sessionStorage.setItem("collectionRequest", this.pending);
        const result = await post("/tcm/collection", { requestId: this.pending });
        this.pending = null;
        sessionStorage.removeItem("collectionRequest");
        this.$message.success("版本 " + result.versionId + " · 新增 " + result.inserted + " 条医案");
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        await this.refresh();
        this.busy = false;
      }
    },
  },
};
</script>
