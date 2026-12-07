<template>
  <div class="home">
    <dv-border-box-10 class="outer-border">
      <div class="naca">
        <!-- 顶部装饰：两侧线条可伸缩，窄屏自动隐藏，不再固定 1400px 总宽 -->
        <div class="index-header">
          <div class="deco-row">
            <dv-decoration-10 class="deco-line" />
            <dv-decoration-8 class="deco-wing" :color="['#568aea', '#000000']" />
            <div class="deco-title">可视化平台</div>
            <dv-decoration-8 class="deco-wing" :reverse="true" :color="['#568aea', '#000000']" />
            <dv-decoration-10 class="deco-line deco-line--rev" />
          </div>
          <dv-decoration-5 class="deco-5" :color="['#568aea', '#000000']" />
        </div>

        <!-- 筛选栏：可换行 -->
        <div class="filter-bar" @click.stop>
          <div
            v-for="f in filterDefs"
            :key="f.key"
            class="filter-group filter-dropdown"
            :class="{ open: openDropdown === f.key }"
          >
            <div class="filter-header" @click.stop="toggleDropdown(f.key)">
              <span class="filter-label">{{ f.label }}</span>
              <div class="filter-display" :class="{ 'long-display': f.key === 'disease' }" :title="getDisplayText(f.key)">
                {{ getDisplayText(f.key) }}
              </div>
              <span class="filter-arrow">▼</span>
            </div>
            <div class="filter-panel" v-if="openDropdown === f.key">
              <label class="filter-panel-item">
                <input type="checkbox" :checked="filters[f.key].length === 0" @change="setAll(f.key)" />
                全部
              </label>
              <label v-for="opt in f.options" :key="opt.value" class="filter-panel-item">
                <input
                  type="checkbox"
                  :checked="filters[f.key].includes(opt.value)"
                  @change="toggleOption(f.key, opt.value)"
                />
                {{ opt.label }}
              </label>
            </div>
          </div>

          <div class="filter-actions">
            <button class="filter-reset" @click="resetFilters">重置筛选</button>
            <button class="fullscreen-btn" @click="toggleFullScreen">
              {{ isFullscreen ? "退出全屏" : "全屏展示" }}
            </button>
          </div>
        </div>

        <div class="index-content">
          <!-- 左列 -->
          <section class="col col-left">
            <dv-border-box-12 class="panel">
              <div class="panel-inner">
                <div class="title">各年龄段记录构成比 <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('age')">解释这张图</button></div>
                <div ref="ageChart" class="chart chart-age"></div>
              </div>
            </dv-border-box-12>

            <dv-border-box-8 class="panel">
              <div class="panel-inner">
                <div class="title">
                  病种构成
                  <select v-model="assistantDisease" class="assistant-disease" aria-label="要解释的病种"><option value="">全部病种</option><option v-for="item in fullDiseaseStats" :key="item.name" :value="item.name">{{ item.name }}</option></select>
                  <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('disease', assistantDisease || null)">解释这张图</button>
                  <button v-if="tracking && tracking.currentVersion" class="trace-entry-btn" :disabled="loading" @click="askAssistant('disease', assistantDisease || centerData.maxType, true)">解释这次变化</button>
                  <span class="title-sub">点击病种可追踪变化</span>
                  <button
                    v-if="fullDiseaseStats.length"
                    class="trace-entry-btn"
                    @click="openChangeTrace(centerData.maxType || fullDiseaseStats[0].name, 'share')"
                  >
                    变化追踪 ↗
                  </button>
                </div>
                <div ref="diseaseRadar" class="chart chart-radar"></div>
                <div v-if="diseaseDeltaList.length" class="disease-delta-strip">
                  <span
                    v-for="item in diseaseDeltaList"
                    :key="item.name"
                    class="disease-analysis-item"
                    ><button
                      class="disease-delta-pill"
                    :title="`点击追踪【${item.name}】变化`"
                    @click="openChangeTrace(item.name, 'share')"
                  >
                    <span class="dd-name">{{ item.name }}</span>
                    <span class="dd-share">{{ item.share }}%</span>
                    <span v-if="item.deltaPp != null" :class="['dd-delta', item.deltaClass]">
                      {{ item.deltaPp > 0 ? "+" : ""
                        }}{{ item.deltaPp.toFixed(2) }}pp
                    </span>
                  </button
                    ><button
                      class="trace-entry-btn"
                      :disabled="loading"
                      @click="askAssistant('disease', item.name, true)"
                    >
                      解释这次变化
                    </button></span
                  >
                </div>
              </div>
            </dv-border-box-8>

            <dv-border-box-3 class="panel panel-grow">
              <div class="panel-inner panel-inner--cases">
                <div class="title">
                  病例列表
                  <span class="title-sub">共 {{ casesData.length }} 条</span>
                </div>
                <div class="cases-scroll">
                  <table class="cases-table">
                    <thead>
                      <tr>
                        <th>编号</th>
                        <th>求诊类型</th>
                        <th>性别</th>
                        <th>年龄</th>
                        <th>身高</th>
                        <th>体重</th>
                        <th>患病时长</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="(c, i) in casesData" :key="c[0] != null ? c[0] : i">
                        <td>{{ c[0] }}</td>
                        <td class="td-strong">{{ c[1] }}</td>
                        <td>{{ c[2] }}</td>
                        <td>{{ c[3] }}</td>
                        <td>{{ c[10] }}</td>
                        <td>{{ c[11] }}</td>
                        <td class="td-ellipsis" :title="c[12]">{{ c[12] }}</td>
                      </tr>
                      <tr v-if="!casesData.length">
                        <td colspan="7" class="td-empty">暂无符合条件的病例</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </dv-border-box-3>
          </section>

          <!-- 右列 -->
          <section class="col col-center">
            <div class="above">
              <div class="aboveOne">
                <div class="block">
                  <div class="title">
                    疾病数据信息
                    <button
                      v-if="tracking && tracking.currentVersion"
                      class="version-pill-btn"
                      :title="`计算版本 ${tracking.currentVersion.versionLabel}（${tracking.currentVersion.createdAt || ''}），点击进入变化追踪`"
                      @click="openChangeTrace(centerData.maxType, 'count')"
                    >
                      {{ tracking.currentVersion.versionLabel }} · 变化追踪 ↗
                    </button>
                  </div>
                  <div class="kpi-grid">
                    <div
                      v-for="k in kpiList"
                      :key="k.label"
                      :class="['kpi-card', { 'kpi-card--clickable': !!k.traceTarget },
                      ]"
                      @click="k.traceTarget && openChangeTrace(k.traceTarget, k.traceMetric)"
                    >
                      <div class="kpi-value" :title="String(k.value)">{{ k.value === "" || k.value == null ? "—" : k.value }}</div>
                      <div class="kpi-label">
                        {{ k.label }}
                        <span v-if="k.deltaText" :class="['kpi-delta', k.deltaClass]">{{ k.deltaText }}</span>
                      </div>
                      <button
                        v-if="k.traceTarget"
                        class="trace-entry-btn"
                        :disabled="loading"
                        @click.stop="
                          askAssistant(
                            'disease',
                            k.traceMetric === 'count' ? null : k.traceTarget,
                            true,
                            k.traceMetric
                          )
                        "
                      >
                        解释这次变化
                      </button>
                    </div>
                  </div>
                </div>

                <div class="block">
                  <div class="title">男女性别记录构成比 <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('gender')">解释这张图</button></div>
                  <div class="gender-row">
                    <div class="gender-item">
                      <dv-active-ring-chart :config="config2" class="gender-ring" />
                      <div class="gender-caption"><i class="dot dot-male"></i>男性病种分布</div>
                    </div>
                    <div class="gender-item">
                      <dv-water-level-pond :config="config4" class="gender-pond" />
                      <div class="gender-caption">男 {{ genderRatio.male }}% · 女 {{ genderRatio.female }}%</div>
                    </div>
                    <div class="gender-item">
                      <dv-active-ring-chart :config="config3" class="gender-ring" />
                      <div class="gender-caption"><i class="dot dot-female"></i>女性病种分布</div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="aboveTwo">
                <dv-border-box-9 class="panel" :color="['#568aea']">
                  <div class="panel-inner">
                    <div class="title">
                      科室记录构成比
                      <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('department')">解释这张图</button>
                      <span class="title-sub">前 {{ deptTopN }} 名</span>
                    </div>
                    <div ref="deptChart" class="chart chart-dept"></div>
                  </div>
                </dv-border-box-9>
                <dv-border-box-1 class="panel">
                  <div class="panel-inner">
                    <div class="title">病种频次云图 <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('disease')">解释这张图</button></div>
                    <div ref="wordChart" class="chart chart-word"></div>
                  </div>
                </dv-border-box-1>
              </div>
            </div>

            <div class="below">
              <dv-border-box-13 class="panel panel-grow">
                <div class="panel-inner">
                  <div class="title">
                    各病种平均身高 / 体重
                    <button class="trace-entry-btn" :disabled="loading" @click="askAssistant('body')">解释这张图</button>
                    <span class="title-sub">点击柱子可按病种筛选</span>
                  </div>
                  <div ref="bodyChart" class="chart chart-body"></div>
                </div>
              </dv-border-box-13>
            </div>
          </section>
        </div>
      </div>
    </dv-border-box-10>

    <transition name="fade">
      <div v-if="loading" class="loading-mask">
        <dv-loading>加载中...</dv-loading>
      </div>
    </transition>
    <ChartSelectionAssistant :loading="loading" :get-targets="getAssistantTargets" @analyze="askAssistant($event)" />
  </div>
</template>

<script>
import ChartSelectionAssistant from "../components/assistant/ChartSelectionAssistant.vue";
import { observeCases } from "../api/caseUpdates";
import { startChartAnalysis } from "../api/assistant";
import { buildChartContext } from "../utils/assistantPresentation.mjs";
import {
  PALETTE,
  TOOLTIP,
  AXIS_LABEL,
  AXIS_LINE,
  SPLIT_LINE,
  LEGEND_TEXT,
  wrapLabel,
  truncate,
  tipRow,
} from "@/utils/chartTheme";

export default {
  name: "Index",
  components: { ChartSelectionAssistant },
  data() {
    return {
      loading: true,
      casesData: [],
      centerData: {
        maxNum: "",
        maxType: "",
        maxDep: "",
        maxHos: "",
        maxAge: "",
        minAge: "",
      },
      overview: null,
      tracking: null,
      assistantDisease: "",
      pieData: [],
      fullDiseaseStats: [],
      circleData: [],
      lastData: { xData: [], y1Data: [], y2Data: [], heightValid: [], weightValid: [],
      },
      deptTopN: 8,
      genderRatio: { male: 0, female: 0 },
      // 前端筛选条件（多选，空数组表示“全部”）
      filters: { age: [], gender: [], disease: [], time: [] },
      // 标签与图表中的年龄段名称保持一致（取值仍按后端约定）
      ageOptions: [
        { value: "0-10", label: "0-9岁" },
        { value: "10-20", label: "10-19岁" },
        { value: "20-30", label: "20-29岁" },
        { value: "30-40", label: "30-39岁" },
        { value: "40-50", label: "40-49岁" },
        { value: "50-60", label: "50-59岁" },
        { value: "60+", label: "60岁以上" },
      ],
      diseaseOptions: [],
      timeOptions: [],
      isFullscreen: false,
      openDropdown: null,
      config2: {
        lineWidth: 14,
        radius: "58%",
        activeRadius: "66%",
        activeTimeGap: 2500,
        digitalFlopStyle: { fontSize: 13, fill: "#fff" },
        data: [{ name: "加载中", value: 1 }],
      },
      config3: {
        lineWidth: 14,
        radius: "58%",
        activeRadius: "66%",
        activeTimeGap: 2500,
        digitalFlopStyle: { fontSize: 13, fill: "#fff" },
        data: [{ name: "加载中", value: 1 }],
      },
      config4: {
        data: [0],
        shape: "roundRect",
        formatter: "{value}%",
      },
    };
  },
  computed: {
    filterDefs() {
      return [
        { key: "age", label: "年龄", options: this.ageOptions },
        {
          key: "gender",
          label: "性别",
          options: [
            { value: "男", label: "男" },
            { value: "女", label: "女" },
          ],
        },
        {
          key: "disease",
          label: "疾病类型",
          options: this.diseaseOptions.map((d) => ({ value: d, label: d })),
        },
        {
          key: "time",
          label: "时间",
          options: this.timeOptions.map((d) => ({ value: d, label: d })),
        },
      ];
    },
    kpiList() {
      const c = this.centerData;
      const tr = this.tracking;
      const hasCmp = tr && tr.hasComparison;
      let totalDeltaText = "";
      let totalDeltaClass = "";
      if (hasCmp && tr.totalDelta != null) {
        const td = Number(tr.totalDelta);
        totalDeltaText = td > 0 ? `+${td}条` : td < 0 ? `${td}条` : "持平";
        totalDeltaClass = td > 0 ? "kd-up" : td < 0 ? "kd-down" : "kd-flat";
      }
      let topDeltaText = "";
      let topDeltaClass = "";
      if (hasCmp && c.maxType && tr.diseaseDeltas && tr.diseaseDeltas[c.maxType]) {
        const pp = tr.diseaseDeltas[c.maxType].shareDeltaPp;
        if (pp != null) {
          topDeltaText = `${pp > 0 ? "+" : ""}${pp.toFixed(2)}pp`;
          topDeltaClass = pp > 0 ? "kd-up" : pp < 0 ? "kd-down" : "kd-flat";
        }
      }
      return [
        {
          label: "数据数量",
          value: c.maxNum,
          deltaText: totalDeltaText,
          deltaClass: totalDeltaClass,
          traceTarget: c.maxType || (this.fullDiseaseStats[0] && this.fullDiseaseStats[0].name) || "",
          traceMetric: "count",
        },
        {
          label: "收录最多病种",
          value: c.maxType,
          deltaText: topDeltaText,
          deltaClass: topDeltaClass,
          traceTarget: c.maxType || "",
          traceMetric: "share",
        },
        { label: "收录最多科室", value: c.maxDep },
        { label: "最大患者年龄", value: c.maxAge },
        { label: "最小患者年龄", value: c.minAge },
        { label: "收录最多医院", value: c.maxHos },
      ];
    },
    diseaseDeltaList() {
      const items = this.overview && this.overview.disease && this.overview.disease.items;
      if (!items || !items.length) return [];
      const tr = this.tracking;
      const deltas = (tr && tr.diseaseDeltas) || {};
      const hasCmp = !!(tr && tr.hasComparison);
      return items.slice(0, 7).map((it) => {
        const d = deltas[it.name];
        const pp = hasCmp && d && d.shareDeltaPp != null ? Number(d.shareDeltaPp) : null;
        return {
          name: it.name,
          share: it.share != null ? Number(it.share).toFixed(1) : "0.0",
          deltaPp: pp,
          deltaClass: pp > 0 ? "dd-up" : pp < 0 ? "dd-down" : "dd-flat",
        };
      });
    },
  },
  methods: {
    getAssistantTargets() { return [["ageChart","age","年龄分布"],["diseaseRadar","disease","病种构成"],["deptChart","department","科室构成"],["wordChart","disease","病种频次"],["bodyChart","body","身高与体重"]].map(([ref,topic,label])=>({element:this.$refs[ref],topic,label})); },
    async askAssistant(topic, targetDisease = null, changes = false,
      metric = "share"
    ) {
      if (this.loading || !this.overview || !this.overview.analysisContext) return;
      const context = buildChartContext(this.overview, this.tracking, { topic, targetDisease,
        changes,
        metric,
      });
      const label = metric === "count" ? "病例数" : "病例构成比";
      try { await startChartAnalysis(context, changes ? `请解释${targetDisease || "所选病例"
              }这次${label}变化，以及相关批次的影响。` : `请分析当前${
                {age: "年龄分布",disease: "病种构成",gender: "性别分布",department: "科室构成",body: "身高体重",
                }[topic]}图表${targetDisease ? "，重点解释" +targetDisease+ "的数量和占比"
                  : ""
              }。`); }
      catch(error) { this.$message.error(
          (error.response && error.response.data.message) ||
            "读取图表数据失败，请重试"
        ); }
    },
    // ---------------- 筛选 ----------------
    applyFilters() {
      this.fetchHomeData();
    },
    buildQueryParams() {
      const params = {};
      if (this.filters.age.length) params.ageBand = this.filters.age.join(",");
      if (this.filters.gender.length) params.gender = this.filters.gender.join(",");
      if (this.filters.disease.length) params.disease = this.filters.disease.join(",");
      if (this.filters.time.length) params.time = this.filters.time.join(",");
      return params;
    },
    resetFilters() {
      this.filters = { age: [], gender: [], disease: [], time: [] };
      this.openDropdown = null;
      this.applyFilters();
    },
    setAll(field) {
      this.filters[field] = [];
      this.applyFilters();
    },
    toggleOption(field, value) {
      const arr = this.filters[field] || [];
      const next = arr.includes(value) ? arr.filter((v) => v !== value) : [...arr, value];
      this.$set(this.filters, field, next);
      this.applyFilters();
    },
    getDisplayText(field) {
      const arr = this.filters[field] || [];
      if (!arr.length) return "全部";
      if (field === "age") {
        const map = {};
        this.ageOptions.forEach((o) => (map[o.value] = o.label));
        return arr.map((v) => map[v] || v).join("、");
      }
      return arr.join("、");
    },
    toggleDropdown(field) {
      this.openDropdown = this.openDropdown === field ? null : field;
    },
    closeDropdown() {
      this.openDropdown = null;
    },
    // 图表上的年龄段名称（如 "30-39岁"、"60岁以上"）转换为筛选取值
    ageNameToBand(name) {
      const low = parseInt(name, 10);
      if (Number.isNaN(low)) return null;
      return low >= 60 ? "60+" : `${low}-${low + 10}`;
    },
    toggleFullScreen() {
      const doc = window.document;
      const el = doc.documentElement;
      const request =
        el.requestFullscreen || el.mozRequestFullScreen || el.webkitRequestFullScreen || el.msRequestFullscreen;
      const cancel =
        doc.exitFullscreen || doc.mozCancelFullScreen || doc.webkitExitFullscreen || doc.msExitFullscreen;
      if (!doc.fullscreenElement && request) {
        request.call(el);
      } else if (cancel) {
        cancel.call(doc);
      }
    },
    onFullscreenChange() {
      this.isFullscreen = !!document.fullscreenElement;
    },

    openChangeTrace(targetDisease, metric = "share") {
      const query = {
        target: targetDisease || this.centerData.maxType || "",
        metric,
      };
      if (this.tracking && this.tracking.currentVersion) {
        query.to = this.tracking.currentVersion.id;
        if (this.tracking.previousVersion) {
          query.from = this.tracking.previousVersion.id;
        }
      }
      if (this.filters.age.length) query.f_age = this.filters.age.join(",");
      if (this.filters.gender.length) query.f_gender = this.filters.gender.join(",");
      if (this.filters.disease.length) query.f_disease = this.filters.disease.join(",");
      if (this.filters.time.length) query.f_time = this.filters.time.join(",");
      this.$router.push({ path: "/change-trace", query });
    },
    restoreFiltersFromRoute() {
      const q = this.$route.query || {};
      const split = (val) =>
        val ? String(val).split(",").filter(Boolean) : [];
      if (q.f_age || q.f_gender || q.f_disease || q.f_time) {
        this.filters = {
          age: split(q.f_age),
          gender: split(q.f_gender),
          disease: split(q.f_disease),
          time: split(q.f_time),
        };
      }
    },
    // ---------------- 数据 ----------------
    applyOverview(overview, casesList) {
      this.overview = overview;
      this.tracking = (overview && overview.tracking) || null;
      this.casesData = casesList || [];
      const kpi = overview.kpi || {};
      const nz = (v) => (v === null || v === undefined ? "" : v);

      this.centerData = {
        maxNum: overview.total,
        maxType: kpi.maxType || "",
        maxDep: kpi.maxDepartment || "",
        maxHos: kpi.maxHospital || "",
        maxAge: nz(kpi.maxAge),
        minAge: nz(kpi.minAge),
      };

      this.pieData = (overview.age.bins || []).map((i) => ({ name: i.name, value: i.value,
      }));
      this.fullDiseaseStats = (overview.disease.items || []).map((i) => ({ name: i.name, value: i.value,
      }));
      if (!this.fullDiseaseStats.some(
          (item) =>item.name===this.assistantDisease)) this.assistantDisease= "";

      const gItems = overview.gender.items || {};
      this.config2 = { ...this.config2, data: gItems.male && gItems.male.length ? gItems.male : [{ name: "无", value: 0 }],
      };
      this.config3 = { ...this.config3, data: gItems.female && gItems.female.length ? gItems.female : [{ name: "无", value: 0 }],
      };

      // ratio 后端约定为 [女, 男]
      const ratio = overview.gender.ratio || [0, 0];
      const female = Number(ratio[0]) || 0;
      const male = Number(ratio[1]) || 0;
      this.genderRatio = { male, female };
      const maleBigger = male >= female;
      this.config4 = {
        ...this.config4,
        data: [maleBigger ? male : female],
        formatter: (maleBigger ? "男 " : "女 ") + "{value}%",
      };

      this.circleData = (overview.department.items || [])
        .map((i) => ({ name: i.name, value: i.value, share: i.share }))
        .sort((a, b) => b.value - a.value);

      const body = overview.body.items || [];
      this.lastData = {
        xData: body.map((i) => i.name),
        y1Data: body.map((i) => i.height),
        y2Data: body.map((i) => i.weight),
        heightValid: body.map((i) => i.heightValid),
        weightValid: body.map((i) => i.weightValid),
      };

      this.$nextTick(() => this.renderAll());
    },
    async fetchHomeData(refreshOptions = false) {
      const seq = (this.homeSeq = (this.homeSeq || 0) + 1);
      this.loading = true;
      try {
        const res = await this.$http.get("/getHomeData", { params: this.buildQueryParams(),
        });
        const data = res.data;

        // 疾病/时间下拉选项只取一次全量，避免筛选后选项收缩
        if (refreshOptions || !this.diseaseOptions.length || !this.timeOptions.length) {
          const base = await this.$http.get("/getHomeData");
          const rows = (base.data && base.data.casesData) || [];
          this.diseaseOptions = Array.from(new Set(rows.map((r) => r[1]).filter(Boolean)));
          this.timeOptions = Array.from(new Set(rows.map((r) => r[4]).filter(Boolean))).sort();
        }

        if (seq !== this.homeSeq) return;
        this.applyOverview(data.overview, data.casesData);
      } catch (e) {
        console.error("获取大屏数据失败：", e);
      } finally {
        if (seq === this.homeSeq) this.loading = false;
      }
    },

    // ---------------- 图表 ----------------
    // 获取（或首次创建）图表实例；容器尚无尺寸时返回 null，稍后重试
    getChart(key) {
      const dom = this.$refs[key];
      if (!dom || !dom.clientWidth || !dom.clientHeight) return null;
      let chart = this.charts[key];
      if (chart && chart.getDom() !== dom) {
        chart.dispose();
        chart = null;
      }
      if (!chart) {
        chart = this.$echarts.init(dom);
        this.charts[key] = chart;
        if (this.resizeObserver) this.resizeObserver.observe(dom);
      }
      return chart;
    },
    renderAll(retry = 0) {
      const results = [
        this.renderAge(),
        this.renderRadar(),
        this.renderDept(),
        this.renderWord(),
        this.renderBody(),
      ];
      // 页面切换动画期间容器可能还没有尺寸，短暂重试
      if (results.some((ok) => ok === false) && retry < 10) {
        clearTimeout(this.renderRetryTimer);
        this.renderRetryTimer = setTimeout(() => this.renderAll(retry + 1), 200);
      }
    },
    renderAge() {
      const chart = this.getChart("ageChart");
      if (!chart) return false;
      const data = this.pieData;
      const total = data.reduce((s, i) => s + (i.value || 0), 0);
      const narrow = chart.getWidth() < 360;
      chart.setOption(
        {
          color: PALETTE,
          tooltip: {
            ...TOOLTIP,
            trigger: "item",
            formatter: (p) =>
              `<b>${p.name}</b>` + tipRow(p.marker, "记录数", `${p.value} 条`) + tipRow("", "占比", `${p.percent}%`),
          },
          legend: {
            orient: "vertical",
            right: narrow ? 0 : "4%",
            top: "middle",
            icon: "circle",
            itemWidth: 9,
            itemHeight: 9,
            itemGap: narrow ? 6 : 9,
            textStyle: LEGEND_TEXT,
            formatter: (name) => {
              const item = data.find((d) => d.name === name);
              const pct = item && total ? ((item.value / total) * 100).toFixed(1) : "0.0";
              return `${name}  ${pct}%`;
            },
          },
          series: [
            {
              name: "年龄占比",
              type: "pie",
              radius: ["46%", "72%"],
              center: [narrow ? "30%" : "32%", "52%"],
              avoidLabelOverlap: true,
              itemStyle: { borderColor: "#071a3a", borderWidth: 2 },
              label: {
                show: false,
                position: "center",
                formatter: "{b|{b}}\n{d|{d}%}",
                rich: {
                  b: { color: "#cfe3ff", fontSize: 12, lineHeight: 18 },
                  d: { color: "#fff", fontSize: 18, fontWeight: "bold" },
                },
              },
              emphasis: { label: { show: true }, scaleSize: 6 },
              labelLine: { show: false },
              data,
            },
          ],
        },
        true
      );
      chart.off("click");
      chart.on("click", (p) => {
        const band = this.ageNameToBand(p.name);
        this.filters.age = band ? [band] : [];
        this.applyFilters();
      });
      return true;
    },
    // 年龄环图自动轮播高亮（仅高亮，不重建图表）
    rotateAgeHighlight() {
      const chart = this.charts.ageChart;
      if (!chart || !this.pieData.length || this.ageHover) return;
      chart.dispatchAction({ type: "downplay", seriesIndex: 0 });
      this.ageIndex = ((this.ageIndex == null ? -1 : this.ageIndex) + 1) % this.pieData.length;
      chart.dispatchAction({ type: "highlight", seriesIndex: 0, dataIndex: this.ageIndex,
      });
    },
    renderRadar() {
      const chart = this.getChart("diseaseRadar");
      if (!chart) return false;
      const items = this.fullDiseaseStats || [];
      if (!items.length) {
        chart.clear();
        return true;
      }
      const maxValue = Math.max(...items.map((i) => i.value), 1);
      const axisMax = Math.ceil(maxValue * 1.15);
      const total =
        this.overview && this.overview.disease
          ? this.overview.disease.total
          : items.reduce((s, i) => s + i.value, 0);
      const nameIndex = {};
      items.forEach((it, i) => (nameIndex[it.name] = i));
      const labelRich = {};
      items.forEach((it, i) => {
        labelRich[`d${i}`] = { color: PALETTE[i % PALETTE.length], fontSize: 12,
        };
      });
      const radiusRatio = 0.68;

      // 在雷达顶点绘制独立彩色圆点：坐标按雷达几何（起始角 π/2、逆时针等分）计算
      const dotSeries = {
        type: "custom",
        name: "病种",
        z: 5,
        coordinateSystem: "none",
        data: items.map((it) => ({ name: it.name, value: [it.value] })),
        renderItem: (params, api) => {
          const w = api.getWidth();
          const h = api.getHeight();
          const radius = (radiusRatio * Math.min(w, h)) / 2;
          const angle = Math.PI / 2 + (params.dataIndex * 2 * Math.PI) / items.length;
          const ratio = items[params.dataIndex].value / axisMax;
          const color = PALETTE[params.dataIndex % PALETTE.length];
          return {
            type: "circle",
            shape: {
              cx: w / 2 + Math.cos(angle) * radius * ratio,
              cy: h / 2 - Math.sin(angle) * radius * ratio,
              r: 5,
            },
            style: { fill: color, shadowBlur: 8, shadowColor: color },
          };
        },
      };

      chart.setOption(
        {
          tooltip: {
            ...TOOLTIP,
            trigger: "item",
            formatter: (p) => {
              const item = items[nameIndex[p.name]];
              if (!item) return "";
              const share = total ? ((item.value / total) * 100).toFixed(1) : "0.0";
              return (
                `<b>${item.name}</b>` + tipRow("", "记录数", `${item.value} 条`) + tipRow("", "占比", `${share}%`)
              );
            },
          },
          radar: {
            center: ["50%", "50%"],
            radius: `${radiusRatio * 100}%`,
            indicator: items.map((i) => ({ name: i.name, max: axisMax })),
            axisName: {
              formatter: (name) => `{d${nameIndex[name]}|${truncate(name, 5)}}`,
              rich: labelRich,
            },
            splitLine: { lineStyle: { color: "rgba(90, 140, 200, 0.3)", type: "dashed" },
            },
            splitArea: { show: false },
            axisLine: { show: false },
          },
          series: [
            {
              type: "radar",
              name: "总览",
              silent: true,
              symbol: "none",
              lineStyle: { color: "rgba(38, 255, 253, 0.6)", width: 1.5, type: "dashed",
              },
              areaStyle: { color: "rgba(38, 255, 253, 0.08)" },
              data: [{ value: items.map((i) => i.value), name: "总览" }],
            },
            dotSeries,
          ],
        },
        true
      );
      chart.off("click");
      chart.on("click", (p) => {
        if (p && p.name) this.openChangeTrace(p.name, "share");
      });
      return true;
    },
    // 科室：前 N 名横向条形图（原多层同心圆图例错位、且只能看到 5 个科室）
    renderDept() {
      const chart = this.getChart("deptChart");
      if (!chart) return false;
      const denom =
        this.overview && this.overview.department && this.overview.department.denominator
          ? this.overview.department.denominator
          : this.circleData.reduce((s, i) => s + i.value, 0);
      const top = this.circleData.slice(0, this.deptTopN);
      chart.setOption(
        {
          tooltip: {
            ...TOOLTIP,
            trigger: "axis",
            axisPointer: { type: "shadow", shadowStyle: { color: "rgba(82,162,228,0.12)" },
            },
            formatter: (params) => {
              const p = params[0];
              const item = top[p.dataIndex];
              const share = item.share != null ? item.share : denom ? ((item.value / denom) * 100).toFixed(1) : 0;
              return (
                `<b>${item.name}</b>` + tipRow("", "记录数", `${item.value} 条`) + tipRow("", "占比", `${share}%`)
              );
            },
          },
          grid: { left: 4, right: 70, top: 4, bottom: 4, containLabel: true },
          xAxis: { type: "value", show: false, max: (v) => v.max * 1.05 },
          yAxis: {
            type: "category",
            inverse: true,
            data: top.map((i) => i.name),
            axisLine: { show: false },
            axisTick: { show: false },
            axisLabel: { ...AXIS_LABEL, formatter: (v) => truncate(v, 6) },
          },
          series: [
            {
              type: "bar",
              barWidth: "56%",
              data: top.map((i) => i.value),
              showBackground: true,
              backgroundStyle: { color: "rgba(82,162,228,0.08)", borderRadius: 6,
              },
              itemStyle: {
                borderRadius: 6,
                color: new this.$echarts.graphic.LinearGradient(0, 0, 1, 0, [
                  { offset: 0, color: "#1d6fd8" },
                  { offset: 1, color: "#26fffd" },
                ]),
              },
              label: {
                show: true,
                position: "right",
                color: "#d7e9ff",
                fontSize: 12,
                formatter: (p) => {
                  const item = top[p.dataIndex];
                  const share = item.share != null ? item.share : denom ? ((item.value / denom) * 100).toFixed(1) : 0;
                  return `${item.value}  ${share}%`;
                },
              },
            },
          ],
        },
        true
      );
      return true;
    },
    // 词云只在数据变化时重绘（原来每秒重排一次并随机变色，导致闪烁）
    renderWord() {
      const chart = this.getChart("wordChart");
      if (!chart) return false;
      const data = this.fullDiseaseStats.map((d, i) => ({
        ...d,
        textStyle: { color: PALETTE[i % PALETTE.length] },
      }));
      const w = chart.getWidth();
      chart.setOption(
        {
          tooltip: {
            ...TOOLTIP,
            formatter: (p) => `<b>${p.name}</b>` + tipRow("", "记录数", `${p.value} 条`),
          },
          series: [
            {
              type: "wordCloud",
              shape: "square",
              left: "center",
              top: "center",
              width: "98%",
              height: "96%",
              sizeRange: w < 300 ? [12, 20] : [13, 26],
              rotationRange: [0, 0],
              gridSize: 6,
              drawOutOfBound: false,
              layoutAnimation: true,
              emphasis: { focus: "self", textStyle: { fontWeight: "bold", textShadowBlur: 8, textShadowColor: "#26fffd",
                },
              },
              data,
            },
          ],
        },
        true
      );
      chart.off("click");
      chart.on("click", (p) => {
        if (p && p.name) this.openChangeTrace(p.name, "share");
      });
      return true;
    },
    renderBody() {
      const chart = this.getChart("bodyChart");
      if (!chart) return false;
      const d = this.lastData;
      const narrow = chart.getWidth() < 520;
      const fmt = (v) => (v === null || v === undefined ? "无有效记录" : v);
      chart.setOption(
        {
          tooltip: {
            ...TOOLTIP,
            trigger: "axis",
            axisPointer: { type: "shadow", shadowStyle: { color: "rgba(82,162,228,0.12)" },
            },
            formatter: (params) => {
              if (!params || !params.length) return "";
              const idx = params[0].dataIndex;
              const hv = (d.heightValid || [])[idx];
              const wv = (d.weightValid || [])[idx];
              const rows = params.map((p) =>
                tipRow(p.marker, p.seriesName, p.seriesName === "平均身高" ? `${fmt(p.value)} cm` : `${fmt(p.value)} kg`)
              );
              return (
                `<b>${params[0].name}</b>` +
                rows.join("") +
                `<div style="margin-top:4px;color:#8fb3d9;font-size:12px">有效记录：身高 ${hv == null ? "-" : hv} 条 / 体重 ${wv == null ? "-" : wv} 条</div>`
              );
            },
          },
          legend: {
            data: ["平均身高", "平均体重"],
            textStyle: LEGEND_TEXT,
            top: 0,
            itemWidth: 14,
            itemHeight: 9,
          },
          grid: { left: 8, right: 8, top: 40, bottom: 4, containLabel: true },
          xAxis: {
            type: "category",
            data: d.xData,
            axisLine: AXIS_LINE,
            axisTick: { show: false },
            axisLabel: { ...AXIS_LABEL, interval: 0, formatter: (v) => wrapLabel(v, narrow ? 3 : 5),
            },
          },
          yAxis: [
            {
              type: "value",
              name: "体重 kg",
              nameTextStyle: { color: "#8fb3d9", fontSize: 12 },
              axisLine: { show: false },
              axisLabel: AXIS_LABEL,
              splitLine: SPLIT_LINE,
            },
            {
              type: "value",
              name: "身高 cm",
              nameTextStyle: { color: "#8fb3d9", fontSize: 12 },
              // 身高差异较小，按数据范围缩放，避免折线贴在顶部看不出差别
              min: (v) => Math.floor(v.min - 3),
              max: (v) => Math.ceil(v.max + 2),
              axisLine: { show: false },
              axisLabel: AXIS_LABEL,
              splitLine: { show: false },
            },
          ],
          series: [
            {
              name: "平均体重",
              type: "bar",
              barMaxWidth: 34,
              yAxisIndex: 0,
              itemStyle: {
                borderRadius: [6, 6, 0, 0],
                color: new this.$echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: "#26fffd" },
                  { offset: 1, color: "rgba(29, 111, 216, 0.25)" },
                ]),
              },
              emphasis: { itemStyle: { color: "#5ff5ff" } },
              label: { show: !narrow, position: "top", color: "#bfe9ff", fontSize: 11,
              },
              data: d.y2Data,
            },
            {
              name: "平均身高",
              type: "line",
              yAxisIndex: 1,
              smooth: true,
              symbol: "circle",
              symbolSize: 8,
              lineStyle: { color: "#f6bd16", width: 2 },
              itemStyle: { color: "#f6bd16", borderColor: "#071a3a", borderWidth: 2,
              },
              data: d.y1Data,
            },
          ],
        },
        true
      );
      chart.off("click");
      chart.on("click", (p) => {
        if (!p.name) return;
        this.filters.disease = [p.name];
        this.applyFilters();
      });
      return true;
    },
    onChartResize(entries) {
      cancelAnimationFrame(this.resizeRaf);
      this.resizeRaf = requestAnimationFrame(() => {
        entries.forEach((e) => {
          const chart = this.$echarts.getInstanceByDom(e.target);
          if (chart) chart.resize();
        });
        // 宽度跨过阈值时需要换用紧凑配置
        clearTimeout(this.relayoutTimer);
        this.relayoutTimer = setTimeout(() => this.renderAll(), 250);
      });
    },
  },
  created() {
    this.charts = {};
    this.restoreFiltersFromRoute();
  },
  mounted() {
    if (window.ResizeObserver) {
      this.resizeObserver = new window.ResizeObserver(this.onChartResize);
    } else {
      this.onWinResize = () => Object.values(this.charts).forEach((c) => c.resize());
      window.addEventListener("resize", this.onWinResize);
    }
    this.ageTimer = setInterval(this.rotateAgeHighlight, 2500);
    this.stopUpdates = observeCases(() => this.fetchHomeData(true));
    this.fetchHomeData();
    document.addEventListener("click", this.closeDropdown);
    document.addEventListener("fullscreenchange", this.onFullscreenChange);
  },
  beforeDestroy() {
    clearInterval(this.ageTimer);
    clearTimeout(this.renderRetryTimer);
    clearTimeout(this.relayoutTimer);
    cancelAnimationFrame(this.resizeRaf);
    if (this.stopUpdates) this.stopUpdates();
    if (this.resizeObserver) this.resizeObserver.disconnect();
    if (this.onWinResize) window.removeEventListener("resize", this.onWinResize);
    document.removeEventListener("click", this.closeDropdown);
    document.removeEventListener("fullscreenchange", this.onFullscreenChange);
    Object.values(this.charts).forEach((c) => c.dispose());
    this.charts = {};
  },
};
</script>

<style lang="less" scoped>
.home {
  position: relative;
  width: 100%;
  min-height: calc(100vh - 100px);
}

.outer-border {
  width: 100%;
  height: auto;
}

.naca {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 4px clamp(10px, 1.2vw, 18px) clamp(12px, 1.2vw, 18px);
}

/* ---------- 顶部装饰 ---------- */
.index-header {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.deco-row {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
}
.deco-line {
  flex: 1 1 0;
  min-width: 0;
  max-width: 450px;
  height: 2px;
  align-self: flex-start;
  margin-top: 6px;
}
.deco-line--rev {
  transform: rotateY(180deg);
}
.deco-wing {
  flex: 0 1 180px;
  min-width: 80px;
  height: 46px;
}
.deco-title {
  flex: 0 0 auto;
  padding: 0 14px;
  color: #eeecec;
  font-size: 18px;
  font-weight: bold;
  letter-spacing: 2px;
  white-space: nowrap;
}
.deco-5 {
  width: clamp(120px, 12%, 220px);
  height: 18px;
}

/* ---------- 筛选栏 ---------- */
.filter-bar {
  position: relative;
  z-index: 20;
  margin: 8px 0 4px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: #e6f7ff;
}
.filter-group {
  display: flex;
  align-items: center;
  padding: 5px 12px;
  border-radius: 16px;
  border: 1px solid rgba(86, 138, 234, 0.8);
  background: rgba(6, 25, 60, 0.85);
  box-shadow: 0 0 8px rgba(86, 138, 234, 0.45);
  transition: box-shadow 0.2s;

  &:hover,
  &.open {
    box-shadow: 0 0 12px rgba(86, 138, 234, 0.9);
  }
}
.filter-label {
  margin-right: 6px;
  color: #9ad6ff;
  white-space: nowrap;
}
.filter-dropdown {
  position: relative;
  cursor: pointer;
}
.filter-header {
  display: flex;
  align-items: center;
  min-width: 0;
}
.filter-display {
  min-width: 64px;
  max-width: 160px;
  padding: 0 4px;
  color: #fff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.long-display {
  max-width: 200px;
}
.filter-arrow {
  margin-left: 4px;
  font-size: 10px;
  color: #9ad6ff;
  transition: transform 0.2s;
}
.open .filter-arrow {
  transform: rotate(180deg);
}
.filter-panel {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  z-index: 30;
  min-width: 100%;
  width: max-content;
  max-width: ~"min(280px, 86vw)";
  max-height: 260px;
  padding: 6px 4px;
  background: rgba(3, 14, 40, 0.98);
  border-radius: 8px;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.5), 0 0 10px rgba(86, 138, 234, 0.6);
  border: 1px solid rgba(86, 138, 234, 0.9);
  overflow-y: auto;
  cursor: default;
}
.filter-panel-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 4px;
  font-size: 13px;
  color: #e6f7ff;
  cursor: pointer;

  &:hover {
    background: rgba(82, 162, 228, 0.18);
  }
}
.filter-actions {
  display: flex;
  gap: 10px;
}
.filter-reset,
.fullscreen-btn {
  padding: 6px 14px;
  border-radius: 16px;
  border: 1px solid rgba(86, 138, 234, 0.9);
  background: linear-gradient(90deg, rgba(29, 75, 167, 0.9), rgba(33, 119, 203, 0.9));
  color: #e6f7ff;
  cursor: pointer;
  font-size: 13px;
  white-space: nowrap;
  box-shadow: 0 0 8px rgba(86, 138, 234, 0.6);

  &:hover {
    background: linear-gradient(90deg, rgba(50, 132, 255, 0.95), rgba(108, 192, 255, 0.95));
  }
}

/* ---------- 主体栅格 ---------- */
.index-content {
  display: grid;
  grid-template-columns: minmax(0, 4fr) minmax(0, 6fr);
  gap: 12px;
  margin-top: 10px;
  align-items: stretch;
}
.col {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}
.panel {
  width: 100%;
  height: auto;
  min-width: 0;
}
.panel-grow {
  flex: 1 1 auto;
}
.panel-inner {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 12px 16px 12px;
  color: #eaf3ff;
}
.title {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 8px;
  margin-bottom: 6px;
  color: #49b6c9;
  font-size: 17px;
  font-weight: bold;
  text-align: center;
  letter-spacing: 1px;
}
.title-sub {
  font-size: 12px;
  font-weight: normal;
  color: #7f9cc0;
  letter-spacing: 0;
}

.chart {
  width: 100%;
  min-width: 0;
}
.chart-age {
  height: 210px;
}
.chart-radar {
  height: 260px;
}
.chart-dept {
  height: 250px;
}
.chart-word {
  height: 170px;
}
.chart-body {
  flex: 1 1 auto;
  height: 290px;
  min-height: 260px;
}

.above {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: 12px;
}
.aboveOne {
  display: flex;
  flex-direction: column;
  justify-content: space-around;
  gap: 12px;
  min-width: 0;
  padding: 6px 4px;
}
.aboveTwo {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}
.below {
  display: flex;
  flex: 1 1 auto;
}

/* ---------- 指标卡片 ---------- */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.kpi-card {
  min-width: 0;
  padding: 10px 10px 8px;
  text-align: center;
  border-radius: 8px;
  border: 1px solid rgba(86, 138, 234, 0.45);
  background: linear-gradient(180deg, rgba(25, 70, 140, 0.35), rgba(8, 25, 60, 0.55));
  box-shadow: inset 0 0 12px rgba(38, 255, 253, 0.08);
}
.kpi-value {
  color: #26fffd;
  font-size: 20px;
  font-weight: bold;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  text-shadow: 0 0 8px rgba(38, 255, 253, 0.35);
}
.kpi-label {
  margin-top: 4px;
  color: #9fb8d8;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.kpi-card--clickable {
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s;
  &:hover {
    border-color: rgba(38, 255, 253, 0.85);
    box-shadow: 0 0 12px rgba(38, 255, 253, 0.22);
  }
}
.kpi-delta {
  margin-left: 4px;
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
}
.kd-up {
  background: rgba(34, 197, 94, 0.18);
  color: #4ade80;
}
.kd-down {
  background: rgba(255, 107, 129, 0.18);
  color: #ff8598;
}
.kd-flat {
  background: rgba(148, 163, 184, 0.18);
  color: #cbd5e1;
}
.trace-entry-btn,
.version-pill-btn {
  padding: 2px 9px;
  border-radius: 999px;
  border: 1px solid rgba(38, 255, 253, 0.45);
  background: rgba(38, 255, 253, 0.1);
  color: #7ef9f7;
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  letter-spacing: 0;
  transition: all 0.2s;
  &:hover {
    background: rgba(38, 255, 253, 0.24);
    color: #fff;
  }
}
.disease-delta-strip {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 4px;
}
.disease-delta-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid rgba(82, 162, 228, 0.35);
  background: rgba(8, 25, 60, 0.72);
  color: #d7e9ff;
  font-size: 11px;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s;
  &:hover {
    border-color: #26fffd;
    background: rgba(27, 103, 255, 0.25);
  }
}
.dd-share {
  color: #26fffd;
  font-weight: 600;
}
.dd-delta {
  font-weight: 600;
}
.dd-up {
  color: #4ade80;
}
.dd-down {
  color: #ff8598;
}
.dd-flat {
  color: #94a3b8;
}

/* ---------- 性别 ---------- */
.gender-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-around;
  align-items: flex-end;
  gap: 8px;
}
.gender-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 0;
}
.gender-ring {
  width: 150px;
  height: 130px;
}
.gender-pond {
  width: 104px;
  height: 104px;
  margin-bottom: 13px;
}
.gender-caption {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #b8cde6;
  font-size: 12px;
  white-space: nowrap;
}
.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.dot-male {
  background: #5b8ff9;
}
.dot-female {
  background: #ff6b81;
}

/* ---------- 病例表 ---------- */
.panel-inner--cases {
  min-height: 0;
  padding: 14px 18px 16px;
}
/* 列表高度随所在列剩余空间伸缩，始终留在边框内 */
.cases-scroll {
  flex: 1 1 0;
  min-height: 220px;
  overflow: auto;
  border-radius: 6px;
  background: rgba(6, 20, 48, 0.45);
}
.cases-table {
  width: 100%;
  min-width: 420px;
  border-collapse: collapse;
  font-size: 13px;
  text-align: center;
  color: #e6eef8;

  th {
    position: sticky;
    top: 0;
    z-index: 1;
    padding: 7px 6px;
    background: #12305a;
    color: #9fd3ff;
    font-weight: 600;
    white-space: nowrap;
  }
  td {
    padding: 6px;
    border-bottom: 1px solid rgba(60, 110, 180, 0.2);
    white-space: nowrap;
  }
  tbody tr:nth-child(even) {
    background: rgba(18, 48, 90, 0.35);
  }
  tbody tr:hover {
    background: rgba(82, 162, 228, 0.18);
  }
}
.td-strong {
  color: #26fffd;
}
.td-ellipsis {
  max-width: 90px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.td-empty {
  padding: 24px 0 !important;
  color: #7f9cc0;
}

/* ---------- 加载遮罩 ---------- */
.loading-mask {
  position: absolute;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(5, 18, 49, 0.6);
  color: #cfe3ff;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s;
}
.fade-enter,
.fade-leave-to {
  opacity: 0;
}

/* ---------- 响应式 ---------- */
@media (max-width: 1500px) {
  .kpi-value {
    font-size: 17px;
  }
  .gender-ring {
    width: 130px;
    height: 118px;
  }
}

/* 中等宽度：右列上半部分改为上下排列 */
@media (max-width: 1360px) {
  .above {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

/* 平板及以下：左右两列改为单列 */
@media (max-width: 1100px) {
  .index-content {
    grid-template-columns: minmax(0, 1fr);
  }
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 760px) {
  .above {
    grid-template-columns: minmax(0, 1fr);
  }
  .deco-line {
    display: none;
  }
  .deco-wing {
    flex-basis: 90px;
    height: 36px;
  }
  .deco-title {
    font-size: 16px;
  }
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .filter-bar {
    gap: 8px;
  }
  .filter-group {
    flex: 1 1 calc(50% - 8px);
    min-width: 0;
    padding: 5px 10px;
  }
  .filter-header {
    width: 100%;
  }
  .filter-display {
    flex: 1;
    min-width: 0;
    max-width: none;
  }
  .filter-actions {
    flex: 1 1 100%;
    justify-content: center;
  }
  .chart-radar {
    height: 240px;
  }
  .panel-inner {
    padding: 10px 10px;
  }
  .gender-row {
    flex-wrap: nowrap;
    gap: 4px;
  }
  .gender-ring {
    width: 112px;
    height: 104px;
  }
  .gender-pond {
    width: 84px;
    height: 84px;
    margin-bottom: 10px;
  }
  .gender-caption {
    font-size: 11px;
    gap: 4px;
  }
}

@media (max-width: 420px) {
  .filter-label {
    margin-right: 2px;
  }
  .gender-ring {
    width: 104px;
    height: 100px;
  }
}
</style>

<style scoped>
.assistant-disease{max-width:130px;margin-left:8px;border:1px solid #30669b;border-radius:5px;padding:3px 5px;background:#081a36;color:#7bd8ed;font-size:12px;
}.trace-entry-btn:disabled{opacity: 0.5;cursor:wait;
}
</style>

<style scoped>
.disease-analysis-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.disease-analysis-item > .trace-entry-btn {
  margin: 0;
  font-size: 11px;
}
</style>
