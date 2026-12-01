<template>
  <section class="analysis-card">
    <div class="analysis-scope">
      {{ evidence.context.filterText }} · V{{ evidence.context.versionId }}
    </div>
    <template v-if="result.summary">
      <table>
        <thead>
          <tr>
            <th>指标</th>
            <th>起点</th>
            <th>终点</th>
            <th>变化</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in changeRows" :key="item.label">
            <td>{{ item.label }}</td>
            <td>{{ item.before }}</td>
            <td>{{ item.after }}</td>
            <td>{{ item.delta }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="!result.hasComparison">
        当前只有所选基线版本，暂不能比较前后变化。
      </p>
      <p v-for="warning in result.warnings" :key="warning">{{ warning }}</p>
    </template>
    <template v-else-if="result.groups">
      <div
        class="analysis-scope"
        v-for="group in result.groups"
        :key="group.key"
      >
        {{ group.label }}：{{ group.total }} 条 · {{ group.filterText }}
      </div>
      <table>
        <thead>
          <tr>
            <th>类别</th>
            <th>{{ result.groups[0].label }}</th>
            <th>{{ result.groups[1].label }}</th>
            <th>占比差</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in result.groups[0].items" :key="row.name">
            <td>{{ row.name }}</td>
            <td>{{ row.count }} 条 / {{ percent(row.sharePct) }}</td>
            <td>
              {{ result.groups[1].items[index].count }} 条 /
              {{ percent(result.groups[1].items[index].sharePct) }}
            </td>
            <td>
              {{ number(result.differences[index].shareDeltaPp) }} 个百分点
            </td>
          </tr>
        </tbody>
      </table>
    </template>
    <template v-else-if="result.topic === 'body'">
      <table>
        <thead>
          <tr>
            <th>病种</th>
            <th>平均身高 / 有效数</th>
            <th>平均体重 / 有效数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in result.items" :key="row.name">
            <td>{{ row.name }}</td>
            <td>{{ number(row.height) }} cm / {{ row.heightValid }}</td>
            <td>{{ number(row.weight) }} kg / {{ row.weightValid }}</td>
          </tr>
        </tbody>
      </table>
    </template>
    <template v-else-if="result.items">
      <div class="analysis-scope">
        样本 {{ result.total }} 条 · 占比分母 {{ result.denominator }} 条<span
          v-if="result.missing"
        >
          · 缺失 {{ result.missing }} 条</span
        >
      </div>
      <table>
        <thead>
          <tr>
            <th>类别</th>
            <th>记录数</th>
            <th>占比</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in result.items" :key="row.name">
            <td>{{ row.name }}</td>
            <td>{{ row.count }}</td>
            <td>{{ percent(row.sharePct) }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="result.isTruncated">展示所选类别，分母仍为完整筛选范围。</p>
    </template>
    <template v-else>
      <div>共 {{ result.total }} 条病例</div>
      <div v-if="result.gender">
        男性 {{ result.gender.male }} 条 · 女性 {{ result.gender.female }} 条
      </div>
      <div v-if="result.age">
        有效年龄 {{ result.age.valid }} 条 · 缺失 {{ result.age.missing }} 条
      </div>
    </template>
    <div
      v-if="evidence.actions && evidence.actions.length"
      class="analysis-actions"
    >
      <button
        v-for="(action, index) in evidence.actions.slice(0, 6)"
        :key="index"
        @click="$emit('navigate', action)"
      >
        {{ action.label }} ↗
      </button>
    </div>
  </section>
</template>

<script>
export default {
  props: { evidence: { type: Object, required: true } },
  computed: {
    result() {
      return this.evidence.result;
    },
    changeRows() {
      const value = this.result.summary;
      if (!value) return [];
      return [
        {
          label: "目标病例数",
          before: value.numerator.before,
          after: value.numerator.after,
          delta: value.numerator.net,
        },
        {
          label: "全部病例数",
          before: value.denominator.before,
          after: value.denominator.after,
          delta: value.denominator.net,
        },
        {
          label: "构成比",
          before: this.percent(value.share.before),
          after: this.percent(value.share.after),
          delta: `${this.number(value.share.diffPp)} 个百分点`,
        },
      ];
    },
  },
  methods: {
    number(value) {
      return value == null
        ? "—"
        : Number(value).toLocaleString("zh-CN", { maximumFractionDigits: 2 });
    },
    percent(value) {
      return value == null ? "不可计算" : `${this.number(value)}%`;
    },
  },
};
</script>

<style scoped>
.analysis-card {
  margin-top: 12px;
  padding: 12px;
  border: 1px solid rgba(82, 162, 228, 0.35);
  border-radius: 8px;
  background: rgba(5, 18, 49, 0.65);
  overflow-x: auto;
  color: #dce9fa;
  font-size: 13px;
}
.analysis-scope {
  color: #92bddf;
  margin-bottom: 8px;
  line-height: 1.6;
}
.analysis-card table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
}
.analysis-card th,
.analysis-card td {
  padding: 8px;
  text-align: left;
  border-bottom: 1px solid rgba(82, 162, 228, 0.2);
}
.analysis-card th {
  color: #52d8eb;
}
.analysis-card p {
  color: #a8c0d8;
  line-height: 1.6;
}
.analysis-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.analysis-actions button {
  color: #64d9ef;
  background: rgba(44, 90, 160, 0.25);
  border: 1px solid #30669b;
  border-radius: 5px;
  padding: 6px 9px;
  cursor: pointer;
}
</style>
