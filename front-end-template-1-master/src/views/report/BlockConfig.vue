<template>
  <div class="rp-config">
    <label v-if="value.type !== 'note' || !compact" class="rp-field rp-field--wide">
      <span>{{ value.type === "note" ? "标题（可留空）" : "模块标题" }}</span>
      <input :value="value.title" maxlength="60" placeholder="显示在报告中的小节标题" @input="set('title', $event.target.value)" />
    </label>

    <!-- 文字 / 说明 -->
    <template v-if="!compact && (value.type === 'text' || value.type === 'note')">
      <label class="rp-field rp-field--wide">
        <span>内容</span>
        <textarea
          ref="content"
          :value="value.content"
          rows="4"
          maxlength="5000"
          placeholder="支持插入变量，生成报告时替换为实际数值"
          @input="set('content', $event.target.value)"
        ></textarea>
      </label>
      <div v-if="value.type === 'text'" class="rp-vars rp-field--wide">
        <span class="rp-hint">插入变量：</span>
        <button v-for="v in variables" :key="v[0]" type="button" class="rp-chip" :title="v[1]" @click="insertVar(v[0])">
          {{ v[0] }}
        </button>
      </div>
    </template>

    <!-- 指标卡 -->
    <div v-if="!compact && value.type === 'kpi'" class="rp-field rp-field--wide">
      <span>展示的字段（医案总数始终显示）</span>
      <div class="rp-checks">
        <label v-for="(name, k) in coverageFields" :key="k" class="rp-check">
          <input type="checkbox" :checked="value.fields.includes(k)" @change="toggleField(k)" />{{ name }}
        </label>
      </div>
    </div>

    <!-- 维度类 -->
    <template v-if="['ranking', 'compare', 'change'].includes(value.type)">
      <label class="rp-field">
        <span>统计维度</span>
        <select :value="value.dimension" @change="set('dimension', $event.target.value)">
          <option v-for="(name, k) in dimensions" :key="k" :value="k">{{ name }}</option>
        </select>
      </label>
      <label v-if="!natural" class="rp-field">
        <span>显示前几项</span>
        <input type="number" min="1" max="30" :value="value.limit" @change="setLimit($event.target.value)" />
      </label>
    </template>

    <template v-if="!compact && value.type === 'ranking'">
      <label class="rp-field">
        <span>图表</span>
        <select :value="value.chart" @change="set('chart', $event.target.value)">
          <option v-for="(name, k) in chartTypes" :key="k" :value="k">{{ name }}</option>
        </select>
      </label>
      <label class="rp-check rp-check--inline">
        <input type="checkbox" :checked="value.showTable" :disabled="value.chart === 'none'" @change="set('showTable', $event.target.checked)" />
        同时显示数据表
      </label>
    </template>

    <label v-if="!compact && value.type === 'coverage'" class="rp-field">
      <span>图表</span>
      <select :value="value.chart" @change="set('chart', $event.target.value)">
        <option value="bar">条形图 + 表格</option>
        <option value="none">仅表格</option>
      </select>
    </label>

    <!-- 两组对比 -->
    <template v-if="value.type === 'compare'">
      <div v-for="side in ['groupA', 'groupB']" :key="side" class="rp-group rp-field--wide" :class="side">
        <div class="rp-group-tag">{{ side === "groupA" ? "A 组" : "B 组" }}</div>
        <input
          class="rp-group-name"
          :value="value[side].name"
          maxlength="30"
          placeholder="组名"
          :aria-label="(side === 'groupA' ? 'A' : 'B') + ' 组名称'"
          @input="setGroup(side, 'name', $event.target.value)"
        />
        <select :value="value[side].filters.sex || ''" aria-label="性别" @change="setGroupFilter(side, 'sex', $event.target.value)">
          <option value="">不限性别</option>
          <option>女</option>
          <option>男</option>
        </select>
        <select
          :value="value[side].filters.ageBand == null ? '' : value[side].filters.ageBand"
          aria-label="年龄段"
          @change="setGroupFilter(side, 'ageBand', $event.target.value)"
        >
          <option value="">不限年龄</option>
          <option v-for="(age, i) in ages" :key="age" :value="i">{{ age }}</option>
        </select>
      </div>
      <p class="rp-hint rp-field--wide">两组都在报告的医案范围内再细分；组内占比以各组医案数为分母，差值为 A 减 B。</p>
    </template>

    <!-- 跨版本 -->
    <label v-if="!compact && value.type === 'change'" class="rp-field">
      <span>默认对比起点</span>
      <select :value="value.base" @change="set('base', $event.target.value)">
        <option value="previous">上一个版本</option>
        <option value="first">首个版本</option>
      </select>
    </label>

    <p v-if="!compact && value.type === 'trend'" class="rp-hint rp-field--wide">
      按采集批次统计报告范围内的新增与累计医案数，无需配置。
    </p>
  </div>
</template>

<script>
import { ages } from "../../api/tcm";
import { CHART_TYPES, COVERAGE_FIELDS, DIMENSIONS, VARIABLES } from "./templateStore";

export default {
  name: "BlockConfig",
  props: {
    value: { type: Object, required: true },
    compact: { type: Boolean, default: false },
  },
  data: () => ({
    ages,
    dimensions: DIMENSIONS,
    coverageFields: COVERAGE_FIELDS,
    chartTypes: CHART_TYPES,
    variables: VARIABLES,
  }),
  computed: {
    natural() {
      return this.value.type === "ranking" && ["sex", "ageBand"].includes(this.value.dimension);
    },
  },
  methods: {
    emit(patch) {
      this.$emit("input", { ...this.value, ...patch });
    },
    set(key, val) {
      this.emit({ [key]: val });
    },
    setLimit(val) {
      const n = Math.max(1, Math.min(30, parseInt(val, 10) || 10));
      this.emit({ limit: n });
    },
    toggleField(k) {
      const fields = this.value.fields.includes(k) ? this.value.fields.filter((x) => x !== k) : [...this.value.fields, k];
      this.emit({ fields });
    },
    setGroup(side, key, val) {
      this.emit({ [side]: { ...this.value[side], [key]: val } });
    },
    setGroupFilter(side, key, val) {
      const filters = { ...this.value[side].filters };
      if (val === "") delete filters[key];
      else filters[key] = key === "ageBand" ? Number(val) : val;
      this.setGroup(side, "filters", filters);
    },
    insertVar(name) {
      const el = this.$refs.content;
      const token = `{{${name}}}`;
      const text = this.value.content || "";
      const start = el ? el.selectionStart : text.length;
      const end = el ? el.selectionEnd : text.length;
      this.set("content", text.slice(0, start) + token + text.slice(end));
      this.$nextTick(() => {
        if (!el) return;
        el.focus();
        el.selectionStart = el.selectionEnd = start + token.length;
      });
    },
  },
};
</script>
