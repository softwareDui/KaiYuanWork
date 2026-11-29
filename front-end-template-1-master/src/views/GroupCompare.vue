<template>
  <div class="group-compare-container">
    <!-- 页面标题 -->
    <div class="page-header">
      <div class="page-title">病例分组对比</div>
      <div class="page-desc">两组样本量不同时，按组内占比比较</div>
    </div>

    <!-- 筛选条件 -->
    <div class="panel filter-panel">
      <div class="panel-header">
        <div class="panel-title">筛选条件</div>
        <div class="panel-header-tip">
          分别为 A / B 两组设置人群范围，病种、性别与科室留空表示不限
        </div>
      </div>

      <div class="group-filter-grid">
        <div
          v-for="g in groupForms"
          :key="g.key"
          :class="['group-card', 'group-' + g.key.toLowerCase()]"
        >
          <div class="group-card-header">
            <span class="group-badge">{{ g.key }}</span>
            <span class="group-name">{{ g.label }}</span>
            <span class="group-age-tip">年龄 {{ ageText(g) }}</span>
          </div>

          <div class="filter-grid">
            <div class="field">
              <label>年龄下限（岁）</label>
              <input
                v-model.number="g.ageMin"
                type="number"
                min="0"
                max="120"
                placeholder="不限"
              />
            </div>
            <div class="field">
              <label>年龄上限（岁）</label>
              <input
                v-model.number="g.ageMax"
                type="number"
                min="0"
                max="120"
                placeholder="不限"
              />
            </div>
            <div class="field">
              <label>性别</label>
              <select v-model="g.gender">
                <option value="">全部</option>
                <option value="男">男</option>
                <option value="女">女</option>
              </select>
            </div>
            <div class="field">
              <label>病种</label>
              <select v-model="g.disease">
                <option value="">全部</option>
                <option v-for="d in diseaseOptions" :key="d" :value="d">
                  {{ d }}
                </option>
              </select>
            </div>
            <div class="field field-wide">
              <label>科室</label>
              <input
                v-model.trim="g.department"
                type="text"
                placeholder="如：心内科，留空表示不限"
                @keyup.enter="handleQuery"
              />
            </div>
          </div>
        </div>
      </div>

      <div class="dimension-row">
        <span class="dimension-label">对比维度</span>
        <div class="dimension-chips">
          <span
            v-for="d in dimensionOptions"
            :key="d.value"
            :class="['dim-chip', dimension === d.value ? 'active' : '']"
            @click="changeDimension(d.value)"
          >
            {{ d.label }}
          </span>
        </div>
        <div class="filter-actions">
          <button class="btn primary" :disabled="loading" @click="handleQuery">
            {{ loading ? '查询中...' : '开始对比' }}
          </button>
          <button class="btn ghost" :disabled="loading" @click="resetFilters">
            重置条件
          </button>
        </div>
      </div>
    </div>

    <!-- 结果区 -->
    <div class="result-wrap">
      <template v-if="result && !isEmpty">
        <!-- 两组概况 -->
        <div class="group-summary-grid">
          <div
            v-for="g in summaryGroups"
            :key="g.key"
            :class="['group-summary', 'group-' + String(g.key).toLowerCase()]"
          >
            <div class="summary-head">
              <span class="group-badge">{{ g.key }}</span>
              <span class="summary-name">{{ g.label }}</span>
              <span class="summary-total">
                <b>{{ g.total }}</b> 条记录
              </span>
            </div>
            <div class="summary-filter" :title="g.filterText || '全部记录'">
              筛选：{{ g.filterText || '全部记录' }}
            </div>
          </div>
        </div>

        <!-- 分组柱状图 -->
        <div class="panel chart-panel">
          <div class="panel-header">
            <div class="panel-title">
              分布对比 · 按{{ result.dimensionLabel || dimensionText(result.dimension) }}
            </div>
            <div class="panel-header-tip">
              点击柱子可查看对应组别、该类别的病例明细
            </div>
          </div>
          <div ref="chartRef" class="chart-container"></div>
        </div>

        <!-- 对比明细表 -->
        <div class="panel table-panel">
          <div class="panel-header">
            <div class="panel-title">对比明细</div>
            <div class="panel-header-tip">
              按两组合计记录数降序，最多展示前 10 个类别；点击表格行可下钻查看病例
            </div>
          </div>
          <div class="table-scroll">
            <table class="compare-table">
              <thead>
                <tr>
                  <th>类别</th>
                  <th>{{ groupLabel('A') }}记录数</th>
                  <th>{{ groupLabel('A') }}占比</th>
                  <th>{{ groupLabel('B') }}记录数</th>
                  <th>{{ groupLabel('B') }}占比</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in tableRows"
                  :key="row.name"
                  class="compare-row"
                  @click="openDrilldown('A', row.name)"
                >
                  <td class="cell-category">{{ row.name }}</td>
                  <td
                    class="cell-count accent-a"
                    :data-label="groupLabel('A') + ' 记录数'"
                    title="点击查看该组该类别病例明细"
                    @click.stop="openDrilldown('A', row.name)"
                  >
                    {{ row.countA }}
                  </td>
                  <td class="cell-share accent-a" :data-label="groupLabel('A') + ' 占比'">{{ formatShare(row.shareA) }}</td>
                  <td
                    class="cell-count accent-b"
                    :data-label="groupLabel('B') + ' 记录数'"
                    title="点击查看该组该类别病例明细"
                    @click.stop="openDrilldown('B', row.name)"
                  >
                    {{ row.countB }}
                  </td>
                  <td class="cell-share accent-b" :data-label="groupLabel('B') + ' 占比'">{{ formatShare(row.shareB) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="table-footnote">
            <span>
              {{
                (result.meta && result.meta.note) ||
                  '组内占比 = 该组该类别记录数 ÷ 该组记录总数'
              }}
            </span>
            <span>点击表格行默认查看 A 组明细，弹层内可切换 A / B 组。</span>
          </div>
        </div>
      </template>

      <div v-else-if="result && isEmpty" class="panel state-panel">
        <div class="empty-state">当前条件下没有记录，请调整筛选</div>
      </div>

      <div v-else class="panel state-panel">
        <div v-if="loading" class="loading-inline">
          <span class="spinner"></span>
          <span>正在加载对比数据...</span>
        </div>
        <div v-else class="empty-state">
          暂无对比结果，请设置筛选条件后点击“开始对比”。
        </div>
      </div>

      <div v-if="loading && result && !isEmpty" class="loading-mask">
        <span class="spinner"></span>
        <span>正在加载对比数据...</span>
      </div>
    </div>

    <!-- 下钻弹层：某组某类别下的病例列表 -->
    <el-dialog
      :visible.sync="drill.visible"
      width="980px"
      top="6vh"
      custom-class="drill-dialog"
      :append-to-body="true"
      :close-on-click-modal="true"
      @closed="handleDrillClosed"
    >
      <div slot="title" class="drill-title">
        <span>病例明细</span>
        <span class="drill-title-sub">
          {{ drillGroupLabel }} · {{ drill.name }}
        </span>
      </div>

      <div class="drill-summary">
        <div class="drill-switch">
          <span class="drill-switch-label">查看组别：</span>
          <button
            v-for="g in drillGroupOptions"
            :key="g.key"
            :class="[
              'drill-group-btn',
              'group-' + g.key.toLowerCase(),
              drill.groupKey === g.key ? 'active' : '',
            ]"
            @click="switchDrillGroup(g.key)"
          >
            {{ g.label }}
          </button>
        </div>
        <div class="drill-meta">
          <span>维度：{{ appliedDimensionLabel }}</span>
          <span>类别：{{ drill.name }}</span>
          <span>
            病例总数：<b>{{ drill.loading ? '…' : drill.total }}</b> 条
          </span>
        </div>
        <div class="drill-filter">
          筛选条件：{{ drill.loading ? '加载中...' : drill.filterText || '全部记录' }}
        </div>
      </div>

      <div v-if="drill.loading" class="drill-loading">
        <span class="spinner"></span>
        <span>正在加载病例明细...</span>
      </div>
      <template v-else>
        <div v-if="!drill.rows.length" class="drill-empty">
          当前条件下没有病例记录
        </div>
        <div v-else class="drill-table-wrap">
          <table class="drill-table">
            <thead>
              <tr>
                <th>编号</th>
                <th>病种</th>
                <th>性别</th>
                <th>年龄</th>
                <th>科室</th>
                <th>医院</th>
                <th>内容摘要</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in drill.rows" :key="row.id">
                <td>{{ displayValue(row.id, '-') }}</td>
                <td>{{ displayValue(row.type) }}</td>
                <td>{{ displayValue(row.gender) }}</td>
                <td>{{ displayValue(row.age) }}</td>
                <td>{{ displayValue(row.department) }}</td>
                <td :title="row.docHospital || ''">
                  {{ displayValue(row.docHospital) }}
                </td>
                <td class="drill-content" :title="row.content || ''">
                  {{ displayValue(row.content, '无内容摘要') }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="drill.rows.length" class="drill-note">
          共 {{ drill.total }} 条记录，当前展示 {{ drill.rows.length }} 条{{
            drill.rows.length >= 200 ? '（单次最多展示 200 条）' : ''
          }}。
        </div>
      </template>

      <span slot="footer">
        <button class="btn ghost" @click="drill.visible = false">关闭</button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import { observeCases } from "../api/caseUpdates";
export default {
  name: "GroupCompare",
  data() {
    return {
      // 对比维度：type | department | docHospital | gender
      dimension: "type",
      dimensionOptions: [
        { value: "type", label: "病种" },
        { value: "department", label: "科室" },
        { value: "docHospital", label: "医院" },
        { value: "gender", label: "性别" },
      ],
      // 与项目现有病种保持一致
      diseaseOptions: [
        "感冒",
        "腰椎间盘突出",
        "高血压",
        "骨折",
        "颈椎病",
        "胃炎",
        "抑郁症",
      ],
      // A / B 两组筛选条件（默认按年龄分段）
      groupForms: [
        {
          key: "A",
          label: "A 组",
          ageMin: 0,
          ageMax: 39,
          gender: "",
          disease: "",
          department: "",
        },
        {
          key: "B",
          label: "B 组",
          ageMin: 40,
          ageMax: 120,
          gender: "",
          disease: "",
          department: "",
        },
      ],
      loading: false,
      // 后端返回的对比结果
      result: null,
      // 本次结果对应的筛选条件快照，保证下钻与图表使用同一份条件
      appliedGroups: null,
      appliedDimension: "type",
      // 请求序号，避免快速切换筛选时旧响应覆盖新结果
      querySeq: 0,
      chart: null,
      // 下钻弹层状态
      drill: {
        visible: false,
        groupKey: "A",
        name: "",
        total: 0,
        filterText: "",
        rows: [],
        loading: false,
        seq: 0,
      },
    };
  },
  computed: {
    // 明细行：按类别合并两组数据，并按两组合计降序
    tableRows() {
      const result = this.result;
      if (!result) return [];
      const groups = Array.isArray(result.groups) ? result.groups : [];
      const groupA = groups.find((g) => g.key === "A") || groups[0] || null;
      const groupB = groups.find((g) => g.key === "B") || groups[1] || null;

      const buildMap = (group) => {
        const map = Object.create(null);
        if (group && Array.isArray(group.items)) {
          group.items.forEach((item) => {
            if (item && item.name != null) {
              map[item.name] = item;
            }
          });
        }
        return map;
      };
      const mapA = buildMap(groupA);
      const mapB = buildMap(groupB);

      const names = [];
      const seen = Object.create(null);
      const pushName = (name) => {
        if (name == null || seen[name]) return;
        seen[name] = true;
        names.push(name);
      };
      if (Array.isArray(result.categories)) {
        result.categories.forEach(pushName);
      }
      Object.keys(mapA).forEach(pushName);
      Object.keys(mapB).forEach(pushName);

      const totalA = groupA ? Number(groupA.total) || 0 : 0;
      const totalB = groupB ? Number(groupB.total) || 0 : 0;

      const rows = names.map((name) => {
        const itemA = mapA[name] || {};
        const itemB = mapB[name] || {};
        const countA = Number(itemA.count) || 0;
        const countB = Number(itemB.count) || 0;
        return {
          name,
          countA,
          countB,
          shareA:
            itemA.share != null
              ? Number(itemA.share)
              : totalA
              ? Math.round((countA / totalA) * 1000) / 10
              : 0,
          shareB:
            itemB.share != null
              ? Number(itemB.share)
              : totalB
              ? Math.round((countB / totalB) * 1000) / 10
              : 0,
        };
      });

      rows.sort((x, y) => y.countA + y.countB - (x.countA + x.countB));
      return rows;
    },
    isEmpty() {
      return !this.tableRows.length;
    },
    summaryGroups() {
      if (!this.result || !Array.isArray(this.result.groups)) return [];
      return this.result.groups;
    },
    appliedDimensionLabel() {
      const options = this.dimensionOptions;
      const matched = options.find((d) => d.value === this.appliedDimension);
      if (matched) return matched.label;
      if (this.result && this.result.dimensionLabel) {
        return this.result.dimensionLabel;
      }
      return this.dimensionText(this.appliedDimension);
    },
    drillGroupLabel() {
      return this.groupLabel(this.drill.groupKey);
    },
    drillGroupOptions() {
      return ["A", "B"].map((key) => ({
        key,
        label: this.groupLabel(key),
      }));
    },
  },
  created() {
    // 进入页面即用默认条件加载一次
    this.handleQuery();
  },
  mounted() {
    this.stopUpdates = observeCases(async () => {
      if (this.loading) {
        this.refreshAfterQuery = true;
      } else if (this.appliedGroups && this.appliedGroups.A) {
        await this.handleQuery(true);
        if (this.drill.visible) await this.fetchDrillCases();
      }
    });
    window.addEventListener("resize", this.handleResize);
    // created 中的请求若在挂载前返回，这里补一次图表渲染
    if (this.result && !this.isEmpty) {
      this.$nextTick(this.renderChart);
    }
  },
  beforeDestroy() {
    this.stopUpdates();
    window.removeEventListener("resize", this.handleResize);
    // 让仍在途的请求失效，避免销毁后写数据
    this.querySeq += 1;
    this.drill.seq += 1;
    this.destroyChart();
  },
  methods: {
    // —— 数据请求 ——
    buildGroupPayload(form) {
      return {
        label: form.label,
        ageMin: this.normalizeAge(form.ageMin),
        ageMax: this.normalizeAge(form.ageMax),
        gender: form.gender || "",
        disease: form.disease || "",
        department: (form.department || "").trim(),
        docHospital: "",
      };
    },
    normalizeAge(value) {
      if (value === "" || value === null || value === undefined) return "";
      const num = Number(value);
      return isNaN(num) ? "" : num;
    },
    validateGroups() {
      for (let i = 0; i < this.groupForms.length; i += 1) {
        const g = this.groupForms[i];
        const min = this.normalizeAge(g.ageMin);
        const max = this.normalizeAge(g.ageMax);
        if (min !== "" && Number(min) < 0) {
          this.$message && this.$message.error(`${g.label}：年龄下限不能小于 0`);
          return false;
        }
        if (max !== "" && Number(max) < 0) {
          this.$message && this.$message.error(`${g.label}：年龄上限不能小于 0`);
          return false;
        }
        if (min !== "" && max !== "" && Number(min) > Number(max)) {
          this.$message &&
            this.$message.error(`${g.label}：年龄下限不能大于年龄上限`);
          return false;
        }
      }
      return true;
    },
    async handleQuery(reuse = false) {
      if (reuse !== true && !this.validateGroups()) return;

      const payloadA = reuse === true ? this.appliedGroups.A : this.buildGroupPayload(this.groupForms[0]);
      const payloadB = reuse === true ? this.appliedGroups.B : this.buildGroupPayload(this.groupForms[1]);
      const seq = this.querySeq + 1;
      this.querySeq = seq;
      this.loading = true;

      try {
        const res = await this.$http.post("/stats/groupCompare", {
          groupA: payloadA,
          groupB: payloadB,
          dimension: reuse === true ? this.appliedDimension : this.dimension,
          limit: 10,
        });
        if (seq !== this.querySeq) return;

        const wrapper = res || {};
        if (wrapper.code && wrapper.code !== 200) {
          const err = new Error(
            this.pickWrapperMessage(wrapper, "分组对比查询失败")
          );
          err.handled = true;
          throw err;
        }

        const data = wrapper.data || {};
        const resolvedDimension = data.dimension || this.dimension;
        this.result = {
          dimension: resolvedDimension,
          dimensionLabel:
            data.dimensionLabel || this.dimensionText(resolvedDimension),
          categories: Array.isArray(data.categories) ? data.categories : [],
          groups: Array.isArray(data.groups) ? data.groups : [],
          meta: data.meta || {},
        };
        // 记录本次实际生效的条件，下钻时复用（不含图表明细等多余字段）
        this.appliedGroups = { A: payloadA, B: payloadB };
        this.appliedDimension = resolvedDimension;

        this.$nextTick(() => {
          this.renderChart();
        });
      } catch (e) {
        if (seq !== this.querySeq) return;
        console.error("分组对比查询失败", e);
        this.destroyChart();
        this.result = null;
        this.$message &&
          this.$message.error(
            this.extractError(e, "分组对比查询失败，请稍后重试")
          );
      } finally {
        if (seq === this.querySeq) {
          this.loading = false;
          if (this.refreshAfterQuery && this.appliedGroups && this.result) {
            this.refreshAfterQuery = false;
            await this.handleQuery(true);
            if (this.drill.visible) await this.fetchDrillCases();
          }
        }
      }
    },
    resetFilters() {
      const defaults = [
        { ageMin: 0, ageMax: 39, gender: "", disease: "", department: "" },
        { ageMin: 40, ageMax: 120, gender: "", disease: "", department: "" },
      ];
      this.groupForms.forEach((g, index) => {
        Object.assign(g, defaults[index]);
      });
      this.dimension = "type";
      this.handleQuery();
    },
    changeDimension(value) {
      if (this.dimension === value) return;
      this.dimension = value;
      // 维度变化后立即重新请求；请求序号保证只有最新一次响应会生效
      this.handleQuery();
    },

    // —— 图表 ——
    renderChart() {
      const dom = this.$refs.chartRef;
      if (!dom || this.isEmpty) {
        this.destroyChart();
        return;
      }
      // 先销毁旧实例，避免维度切换后残留旧 series / 旧点击事件
      this.destroyChart();
      const chart = this.$echarts.init(dom);
      this.chart = chart;
      chart.setOption(this.buildChartOption(), true);
      chart.off("click");
      chart.on("click", (params) => {
        if (!params || !params.name) return;
        const groupKey = params.seriesIndex === 1 ? "B" : "A";
        this.openDrilldown(groupKey, params.name);
      });
    },
    buildChartOption() {
      const rows = this.tableRows;
      const labels = { A: this.groupLabel("A"), B: this.groupLabel("B") };
      const series = [
        { key: "A", color: "#27d6ff", shadow: "rgba(39, 214, 255, 0.55)" },
        { key: "B", color: "#ffa64d", shadow: "rgba(255, 166, 77, 0.55)" },
      ].map((item) => ({
        name: labels[item.key],
        type: "bar",
        barMaxWidth: 24,
        itemStyle: {
          color: item.color,
          borderRadius: [4, 4, 0, 0],
          shadowBlur: 8,
          shadowColor: item.shadow,
        },
        emphasis: {
          itemStyle: { shadowBlur: 16, shadowColor: item.shadow },
        },
        data: rows.map((row) => ({
          value: item.key === "A" ? row.countA : row.countB,
          share: item.key === "A" ? row.shareA : row.shareB,
        })),
      }));

      return {
        backgroundColor: "transparent",
        animationDuration: 500,
        tooltip: {
          trigger: "axis",
          axisPointer: {
            type: "shadow",
            shadowStyle: { color: "rgba(39, 214, 255, 0.08)" },
          },
          backgroundColor: "rgba(5, 18, 49, 0.95)",
          borderColor: "#2b5f96",
          borderWidth: 1,
          padding: [8, 12],
          textStyle: { color: "#e5f1ff", fontSize: 12 },
          formatter: (params) => {
            if (!params || !params.length) return "";
            let html = `<div style="margin-bottom:4px;color:#8fd8ff;font-weight:bold;">${params[0].axisValue}</div>`;
            params.forEach((item) => {
              const value =
                item.data && item.data.value != null
                  ? item.data.value
                  : item.value || 0;
              const share =
                item.data && item.data.share != null ? item.data.share : 0;
              html += `<div style="line-height:20px;">${item.marker}${item.seriesName}：<b>${value}</b> 例（占本组 ${share}%）</div>`;
            });
            return html;
          },
        },
        legend: {
          top: 4,
          right: 8,
          icon: "roundRect",
          itemWidth: 12,
          itemHeight: 8,
          textStyle: { color: "#cfe6ff", fontSize: 12 },
          data: [labels.A, labels.B],
        },
        grid: { left: 12, right: 18, top: 46, bottom: 12, containLabel: true },
        xAxis: {
          type: "category",
          data: rows.map((row) => row.name),
          axisLine: { lineStyle: { color: "#2b4f80" } },
          axisTick: { show: false },
          axisLabel: {
            color: "#9fb6d8",
            interval: 0,
            rotate: rows.length > 6 ? 28 : 0,
            fontSize: 11,
            formatter: (value) =>
              value && value.length > 10 ? `${value.slice(0, 10)}…` : value,
          },
        },
        yAxis: {
          type: "value",
          name: "记录数",
          nameTextStyle: { color: "#8fb3d9", fontSize: 11 },
          minInterval: 1,
          axisLabel: { color: "#9fb6d8", fontSize: 11 },
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: {
            lineStyle: { color: "rgba(43, 79, 128, 0.35)", type: "dashed" },
          },
        },
        series,
      };
    },
    handleResize() {
      if (this.chart) {
        this.chart.resize();
      }
    },
    destroyChart() {
      if (this.chart) {
        this.chart.dispose();
        this.chart = null;
      }
    },

    // —— 下钻明细 ——
    buildDrillGroup(group) {
      // groupCases 只需要筛选条件，不需要 label / total / items
      return {
        ageMin: group.ageMin,
        ageMax: group.ageMax,
        gender: group.gender,
        disease: group.disease,
        department: group.department,
        docHospital: group.docHospital,
      };
    },
    openDrilldown(groupKey, name) {
      if (!name) return;
      if (!this.appliedGroups || !this.appliedGroups[groupKey]) {
        this.$message && this.$message.warning("请先完成一次分组对比查询");
        return;
      }
      this.drill.groupKey = groupKey;
      this.drill.name = name;
      this.drill.total = 0;
      this.drill.filterText = "";
      this.drill.rows = [];
      this.drill.visible = true;
      this.fetchDrillCases();
    },
    async fetchDrillCases() {
      const group = this.appliedGroups && this.appliedGroups[this.drill.groupKey];
      if (!group) return;
      const seq = this.drill.seq + 1;
      this.drill.seq = seq;
      this.drill.loading = true;
      try {
        // 只取前 200 条，避免弹层里全量渲染
        const res = await this.$http.post("/stats/groupCases", {
          group: this.buildDrillGroup(group),
          dimension: this.appliedDimension,
          name: this.drill.name,
          limit: 200,
          offset: 0,
        });
        if (seq !== this.drill.seq) return;

        const wrapper = res || {};
        if (wrapper.code && wrapper.code !== 200) {
          const err = new Error(
            this.pickWrapperMessage(wrapper, "病例明细加载失败")
          );
          err.handled = true;
          throw err;
        }

        const data = wrapper.data || {};
        this.drill.total = Number(data.total) || 0;
        this.drill.rows = Array.isArray(data.rows)
          ? data.rows.slice(0, 200)
          : [];
        this.drill.filterText = data.filterText || "";
      } catch (e) {
        if (seq !== this.drill.seq) return;
        console.error("加载分组病例明细失败", e);
        this.drill.rows = [];
        this.drill.total = 0;
        this.$message &&
          this.$message.error(
            this.extractError(e, "病例明细加载失败，请稍后重试")
          );
      } finally {
        if (seq === this.drill.seq) {
          this.drill.loading = false;
        }
      }
    },
    switchDrillGroup(groupKey) {
      if (this.drill.groupKey === groupKey) return;
      this.drill.groupKey = groupKey;
      this.fetchDrillCases();
    },
    handleDrillClosed() {
      // 弹层重新打开时，旧的 closed 事件不应清空新数据
      if (this.drill.visible) return;
      // 弹层关闭后清空状态，并让在途请求失效
      this.drill.seq += 1;
      this.drill.loading = false;
      this.drill.rows = [];
      this.drill.total = 0;
      this.drill.filterText = "";
    },

    // —— 展示辅助 ——
    groupLabel(key) {
      const applied = this.appliedGroups && this.appliedGroups[key];
      if (applied && applied.label) return applied.label;
      const form = this.groupForms.find((g) => g.key === key);
      return form ? form.label : `${key} 组`;
    },
    dimensionText(value) {
      const matched = this.dimensionOptions.find((d) => d.value === value);
      return matched ? matched.label : "病种";
    },
    ageText(group) {
      const min = this.normalizeAge(group.ageMin);
      const max = this.normalizeAge(group.ageMax);
      if (min === "" && max === "") return "不限";
      if (min === "") return `≤ ${max} 岁`;
      if (max === "") return `≥ ${min} 岁`;
      return `${min}–${max} 岁`;
    },
    formatShare(share) {
      const num = Number(share);
      if (isNaN(num)) return "0.0%";
      return `${num.toFixed(1)}%`;
    },
    displayValue(value, fallback) {
      const emptyText = fallback || "未填写";
      if (value === null || value === undefined) return emptyText;
      if (String(value).trim() === "") return emptyText;
      return value;
    },
    pickWrapperMessage(wrapper, fallback) {
      if (wrapper && wrapper.data && wrapper.data.error) {
        return wrapper.data.error;
      }
      if (wrapper && wrapper.message && wrapper.message !== "error") {
        return wrapper.message;
      }
      return fallback;
    },
    extractError(error, fallback) {
      if (!error) return fallback;
      const resp = error.response && error.response.data;
      if (resp && resp.data && resp.data.error) return resp.data.error;
      if (resp && resp.message && resp.message !== "error") return resp.message;
      if (error.handled && error.message) return error.message;
      if (
        error.message &&
        !/status code|network error|timeout/i.test(error.message)
      ) {
        return error.message;
      }
      return fallback;
    },
  },
};
</script>

<style scoped>
.group-compare-container {
  width: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-bottom: 20px;
  color: #e5f1ff;
}

/* —— 页头 —— */
.page-header {
  padding: 4px 2px 0;
}

.page-title {
  position: relative;
  padding-left: 14px;
  font-size: 24px;
  font-weight: bold;
  letter-spacing: 2px;
  color: #e8f4ff;
  text-shadow: 0 0 12px rgba(41, 225, 255, 0.35);
}

.page-title::before {
  content: "";
  position: absolute;
  left: 0;
  top: 4px;
  bottom: 4px;
  width: 4px;
  border-radius: 2px;
  background: linear-gradient(180deg, #29e1ff, #1b67ff);
  box-shadow: 0 0 8px rgba(41, 225, 255, 0.8);
}

.page-desc {
  margin-top: 6px;
  padding-left: 14px;
  font-size: 13px;
  color: #9fb6d8;
}

/* —— 通用面板 —— */
.panel {
  position: relative;
  box-sizing: border-box;
  padding: 14px 18px 16px;
  border: 1px solid rgba(63, 150, 165, 0.45);
  border-radius: 10px;
  background: linear-gradient(
    180deg,
    rgba(9, 28, 58, 0.92),
    rgba(5, 18, 43, 0.9)
  );
  box-shadow: 0 0 18px rgba(41, 225, 255, 0.08),
    inset 0 0 26px rgba(27, 103, 255, 0.06);
}

.panel::before,
.panel::after {
  content: "";
  position: absolute;
  width: 14px;
  height: 14px;
  pointer-events: none;
}

.panel::before {
  top: -1px;
  left: -1px;
  border-top: 2px solid #29e1ff;
  border-left: 2px solid #29e1ff;
  border-top-left-radius: 10px;
}

.panel::after {
  right: -1px;
  bottom: -1px;
  border-right: 2px solid #29e1ff;
  border-bottom: 2px solid #29e1ff;
  border-bottom-right-radius: 10px;
}

.panel-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.panel-title {
  position: relative;
  padding-left: 12px;
  font-size: 16px;
  font-weight: bold;
  color: #4fd2e8;
}

.panel-title::before {
  content: "";
  position: absolute;
  left: 0;
  top: 3px;
  bottom: 3px;
  width: 3px;
  border-radius: 2px;
  background: #29e1ff;
  box-shadow: 0 0 6px rgba(41, 225, 255, 0.9);
}

.panel-header-tip {
  font-size: 12px;
  color: #8fb3d9;
}

/* —— 筛选区 —— */
.group-filter-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.group-card {
  box-sizing: border-box;
  padding: 12px 14px;
  border: 1px solid rgba(43, 79, 128, 0.85);
  border-radius: 8px;
  background: rgba(7, 24, 49, 0.85);
}

.group-card.group-a {
  border-left: 3px solid #27d6ff;
  box-shadow: inset 0 0 18px rgba(39, 214, 255, 0.06);
}

.group-card.group-b {
  border-left: 3px solid #ffa64d;
  box-shadow: inset 0 0 18px rgba(255, 166, 77, 0.06);
}

.group-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.group-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: #27d6ff;
  color: #051231;
  font-size: 12px;
  font-weight: bold;
  box-shadow: 0 0 8px rgba(39, 214, 255, 0.7);
}

.group-b .group-badge {
  background: #ffa64d;
  box-shadow: 0 0 8px rgba(255, 166, 77, 0.65);
}

.group-name {
  font-size: 14px;
  font-weight: bold;
  color: #e8f4ff;
}

.group-age-tip {
  margin-left: auto;
  padding: 2px 8px;
  border: 1px solid rgba(63, 150, 165, 0.5);
  border-radius: 10px;
  font-size: 11px;
  color: #8fb3d9;
  white-space: nowrap;
}

.filter-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.field-wide {
  grid-column: 1 / -1;
}

.field label {
  font-size: 12px;
  color: #9fb6d8;
}

.field input,
.field select {
  width: 100%;
  box-sizing: border-box;
  height: 32px;
  padding: 0 10px;
  border: 1px solid #264b7f;
  border-radius: 6px;
  background: rgba(12, 32, 72, 0.9);
  color: #ffffff;
  font-size: 13px;
  outline: none;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.field input::placeholder {
  color: #5f7ea6;
}

.field input:focus,
.field select:focus {
  border-color: #29e1ff;
  box-shadow: 0 0 8px rgba(41, 225, 255, 0.35);
}

.field select option {
  background: #0a2141;
  color: #e5f1ff;
}

.dimension-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed rgba(43, 79, 128, 0.8);
}

.dimension-label {
  font-size: 13px;
  color: #cfe6ff;
}

.dimension-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.dim-chip {
  padding: 5px 16px;
  border: 1px solid #295a9b;
  border-radius: 999px;
  color: #9cb4ff;
  font-size: 12px;
  cursor: pointer;
  user-select: none;
  transition: all 0.2s;
}

.dim-chip:hover {
  border-color: #29e1ff;
  color: #d7f4ff;
}

.dim-chip.active {
  border-color: transparent;
  background: linear-gradient(90deg, #1b67ff, #29e1ff);
  color: #ffffff;
  box-shadow: 0 0 12px rgba(41, 225, 255, 0.5);
}

.filter-actions {
  margin-left: auto;
  display: flex;
  gap: 10px;
}

/* —— 按钮 —— */
.btn {
  min-width: 96px;
  padding: 7px 16px;
  border: 1px solid transparent;
  border-radius: 999px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn.primary {
  background: linear-gradient(90deg, #1b67ff, #29e1ff);
  color: #ffffff;
  box-shadow: 0 0 12px rgba(41, 225, 255, 0.35);
}

.btn.primary:hover:not(:disabled) {
  box-shadow: 0 0 18px rgba(41, 225, 255, 0.6);
}

.btn.ghost {
  background: transparent;
  border-color: #295a9b;
  color: #7da5ff;
}

.btn.ghost:hover:not(:disabled) {
  background: rgba(41, 225, 255, 0.1);
  border-color: #29e1ff;
  color: #d7f4ff;
}

/* —— 结果区 —— */
.result-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.group-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.group-summary {
  box-sizing: border-box;
  padding: 12px 16px;
  border: 1px solid rgba(43, 79, 128, 0.85);
  border-radius: 10px;
  background: linear-gradient(
    90deg,
    rgba(9, 28, 58, 0.95),
    rgba(7, 24, 49, 0.9)
  );
}

.group-summary.group-a {
  border-left: 3px solid #27d6ff;
}

.group-summary.group-b {
  border-left: 3px solid #ffa64d;
}

.summary-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.summary-name {
  font-size: 14px;
  font-weight: bold;
  color: #e8f4ff;
}

.summary-total {
  margin-left: auto;
  font-size: 13px;
  color: #9fb6d8;
}

.summary-total b {
  margin-right: 2px;
  font-size: 24px;
  color: #29e1ff;
  text-shadow: 0 0 10px rgba(41, 225, 255, 0.5);
}

.group-b .summary-total b {
  color: #ffa64d;
  text-shadow: 0 0 10px rgba(255, 166, 77, 0.45);
}

.summary-filter {
  margin-top: 6px;
  font-size: 12px;
  color: #8fb3d9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chart-container {
  width: 100%;
  height: 360px;
}

/* —— 对比明细表 —— */
.table-scroll {
  width: 100%;
  overflow-x: auto;
}

.compare-table {
  width: 100%;
  min-width: 640px;
  border-collapse: collapse;
  font-size: 13px;
}

.compare-table thead tr {
  background: rgba(21, 61, 116, 0.9);
}

.compare-table th {
  padding: 9px 10px;
  border-bottom: 1px solid rgba(63, 150, 165, 0.5);
  color: #cfe6ff;
  font-size: 13px;
  font-weight: bold;
  text-align: center;
}

.compare-table th:first-child {
  padding-left: 16px;
  text-align: left;
}

.compare-table td {
  padding: 8px 10px;
  border-bottom: 1px solid rgba(34, 74, 129, 0.55);
  color: #e5f1ff;
  text-align: center;
}

.compare-table td.cell-category {
  padding-left: 16px;
  text-align: left;
  font-weight: 500;
}

.compare-table td.cell-count {
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
}

.compare-table td.cell-count:hover {
  text-decoration: underline;
}

.compare-table td.accent-a,
.accent-a {
  color: #27d6ff;
}

.compare-table td.accent-b,
.accent-b {
  color: #ffa64d;
}

.compare-table tbody tr {
  cursor: pointer;
  transition: background 0.2s;
}

.compare-table tbody tr:nth-child(odd) {
  background: rgba(7, 24, 49, 0.75);
}

.compare-table tbody tr:nth-child(even) {
  background: rgba(10, 32, 63, 0.75);
}

.compare-table tbody tr:hover {
  background: rgba(27, 103, 255, 0.18);
}

.table-footnote {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.6;
  color: #7082a9;
}

/* —— 加载 / 空状态 —— */
.state-panel {
  min-height: 180px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.empty-state {
  padding: 36px 0;
  font-size: 14px;
  color: #7082a9;
  text-align: center;
}

.loading-inline {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: #29e1ff;
}

.loading-mask {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border-radius: 10px;
  background: rgba(5, 18, 49, 0.66);
  color: #8fe9ff;
  font-size: 13px;
  backdrop-filter: blur(2px);
}

.spinner {
  display: inline-block;
  width: 16px;
  height: 16px;
  border: 2px solid rgba(41, 225, 255, 0.25);
  border-top-color: #29e1ff;
  border-radius: 50%;
  animation: gc-spin 0.8s linear infinite;
}

@keyframes gc-spin {
  to {
    transform: rotate(360deg);
  }
}

/* —— 下钻弹层内容 —— */
.drill-title {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #e8f4ff;
  font-size: 16px;
  font-weight: bold;
}

.drill-title-sub {
  font-size: 13px;
  font-weight: normal;
  color: #8fb3d9;
}

.drill-summary {
  margin-bottom: 12px;
  padding: 10px 14px;
  border: 1px solid rgba(43, 79, 128, 0.8);
  border-radius: 8px;
  background: rgba(9, 28, 58, 0.75);
}

.drill-switch {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.drill-switch-label {
  font-size: 12px;
  color: #9fb6d8;
}

.drill-group-btn {
  padding: 4px 16px;
  border: 1px solid #295a9b;
  border-radius: 999px;
  background: transparent;
  color: #9cb4ff;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.drill-group-btn:hover {
  border-color: #29e1ff;
  color: #d7f4ff;
}

.drill-group-btn.active {
  border-color: transparent;
  background: linear-gradient(90deg, #1b67ff, #29e1ff);
  color: #ffffff;
  box-shadow: 0 0 10px rgba(41, 225, 255, 0.4);
}

.drill-group-btn.group-b.active {
  background: linear-gradient(90deg, #b25a12, #ffa64d);
  box-shadow: 0 0 10px rgba(255, 166, 77, 0.4);
}

.drill-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  margin-top: 8px;
  font-size: 12px;
  color: #9fb6d8;
}

.drill-meta b {
  font-size: 15px;
  color: #29e1ff;
}

.drill-filter {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: #8fb3d9;
}

.drill-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 0;
  font-size: 13px;
  color: #29e1ff;
}

.drill-empty {
  padding: 40px 0;
  font-size: 13px;
  color: #7082a9;
  text-align: center;
}

.drill-table-wrap {
  max-height: 46vh;
  overflow: auto;
  border: 1px solid rgba(43, 79, 128, 0.7);
  border-radius: 6px;
}

.drill-table {
  width: 100%;
  min-width: 820px;
  border-collapse: collapse;
  font-size: 12px;
}

.drill-table thead tr {
  background: rgba(21, 61, 116, 0.95);
}

.drill-table th {
  padding: 8px 10px;
  border-bottom: 1px solid rgba(63, 150, 165, 0.5);
  color: #cfe6ff;
  text-align: left;
  white-space: nowrap;
}

.drill-table td {
  padding: 7px 10px;
  border-bottom: 1px solid rgba(34, 74, 129, 0.5);
  color: #e5f1ff;
  vertical-align: top;
}

.drill-table tbody tr:nth-child(odd) {
  background: rgba(7, 24, 49, 0.7);
}

.drill-table tbody tr:nth-child(even) {
  background: rgba(10, 32, 63, 0.7);
}

.drill-table tbody tr:hover {
  background: rgba(27, 103, 255, 0.15);
}

.drill-table th:nth-child(1),
.drill-table td:nth-child(1) {
  width: 70px;
  color: #8fb3d9;
}

.drill-table td.drill-content {
  max-width: 320px;
  color: #b2c6de;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.drill-note {
  margin-top: 8px;
  font-size: 12px;
  color: #7082a9;
}

/* —— 响应式 —— */
@media (max-width: 1200px) {
  .group-filter-grid,
  .group-summary-grid {
    grid-template-columns: 1fr;
  }

  .filter-actions {
    width: 100%;
    margin-left: 0;
    justify-content: flex-end;
  }
}

@media (max-width: 768px) {
  .filter-grid {
    grid-template-columns: 1fr;
  }

  .page-title {
    font-size: 20px;
  }
}

/* 手机：对比明细改为卡片（每个类别一张，A/B 两组左右并列），无需横向滑动 */
@media (max-width: 640px) {
  .compare-table {
    min-width: 0;
  }
  .compare-table thead {
    display: none;
  }
  .compare-table,
  .compare-table tbody {
    display: block;
  }
  .compare-table tbody tr {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 12px;
    padding: 10px 12px;
    border-bottom: 1px solid rgba(60, 110, 180, 0.25);
  }
  .compare-table td {
    display: block;
    padding: 2px 0 !important;
    border: none !important;
    text-align: left !important;
  }
  .compare-table td.cell-category {
    grid-column: 1 / -1;
    font-size: 14px;
    font-weight: bold;
  }
  .compare-table td[data-label]::before {
    content: attr(data-label);
    display: block;
    font-size: 11px;
    color: #7f9cc0;
    font-weight: normal;
  }
  /* 网格顺序：A 记录数 | B 记录数 / A 占比 | B 占比 */
  .compare-table td:nth-child(2) { order: 1; }
  .compare-table td:nth-child(4) { order: 2; }
  .compare-table td:nth-child(3) { order: 3; }
  .compare-table td:nth-child(5) { order: 4; }
  .compare-table td.cell-category { order: 0; }
}
</style>

<style>
/* Element UI 弹层深色适配（append-to-body 后需要全局样式） */
/* 双重类名提升优先级，确保覆盖 Element UI 默认的白色弹窗背景 */
.el-dialog.drill-dialog {
  max-width: calc(100vw - 40px);
  border: 1px solid rgba(63, 150, 165, 0.55);
  border-radius: 10px;
  background: linear-gradient(
    180deg,
    rgba(9, 28, 58, 0.98),
    rgba(5, 18, 43, 0.98)
  );
  box-shadow: 0 0 30px rgba(41, 225, 255, 0.18);
}

.drill-dialog .el-dialog__header {
  padding: 16px 20px 12px;
  border-bottom: 1px solid rgba(63, 150, 165, 0.35);
}

.drill-dialog .el-dialog__headerbtn {
  top: 16px;
  right: 18px;
}

.drill-dialog .el-dialog__headerbtn .el-dialog__close {
  color: #8fb3d9;
  font-size: 18px;
}

.drill-dialog .el-dialog__headerbtn:hover .el-dialog__close {
  color: #29e1ff;
}

.drill-dialog .el-dialog__body {
  max-height: 64vh;
  padding: 14px 20px 8px;
  overflow-y: auto;
  color: #e5f1ff;
}

.drill-dialog .el-dialog__footer {
  padding: 10px 20px 16px;
  border-top: 1px solid rgba(63, 150, 165, 0.25);
}

.drill-dialog .el-dialog__body::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

.drill-dialog .el-dialog__body::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(63, 150, 165, 0.5);
}

.drill-dialog .el-dialog__body::-webkit-scrollbar-track {
  background: rgba(7, 24, 49, 0.6);
}
</style>
