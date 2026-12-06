<template>
  <div class="row">
    <select aria-label="性别" :value="value.sex || ''" @change="set('sex', $event.target.value)">
      <option value="">全部性别</option>
      <option>女</option>
      <option>男</option>
    </select>
    <select
      aria-label="年龄"
      :value="value.ageBand == null ? '' : value.ageBand"
      @change="set('ageBand', $event.target.value)"
    >
      <option value="">全部年龄</option>
      <option v-for="(age, i) in ages" :key="age" :value="i">{{ age }}</option>
    </select>
    <select aria-label="筛选维度" v-model="key" @change="reset">
      <option value="keyword">主诉与现病史</option>
      <option v-for="k in categories" :key="k" :value="k">{{ labels[k] }}</option>
      <option value="missingField">未记录字段</option>
    </select>
    <select v-if="key === 'missingField'" aria-label="未记录字段" @change="set(key, $event.target.value)">
      <option value="">选择字段</option>
      <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
    </select>
    <input
      v-else
      aria-label="筛选文本"
      :value="value[key] || ''"
      :list="'opts' + _uid"
      @focus="suggest"
      @input="
        set(key, $event.target.value);
        suggest();
      "
      :placeholder="key === 'keyword' ? '输入关键词' : '输入或选择完整名称'"
    />
    <datalist :id="'opts' + _uid"><option v-for="o in options" :key="o.value" :value="o.value" /></datalist>
  </div>
</template>
<script>
import { ages, labels, post } from "../api/tcm";
export default {
  props: ["value", "version"],
  data: () => ({
    ages,
    labels,
    key: "keyword",
    categories: ["syndrome", "formula", "western", "symptom", "herb"],
    options: [],
  }),
  beforeDestroy() {
    clearTimeout(this.timer);
  },
  methods: {
    set(k, val) {
      const next = { ...this.value };
      if (val.trim()) next[k] = k === "ageBand" ? Number(val) : val;
      else delete next[k];
      this.$emit("input", next);
    },
    reset() {
      const next = { ...this.value };
      for (const k of [...this.categories, "keyword", "missingField"]) delete next[k];
      this.options = [];
      this.$emit("input", next);
    },
    suggest() {
      clearTimeout(this.timer);
      this.timer = setTimeout(async () => {
        const dimension = this.key,
          q = this.value[dimension] || "";
        if (!this.categories.includes(dimension)) return;
        try {
          const opts = await post("/tcm/options", { versionId: this.version, dimension, q });
          if (this.key === dimension && q === (this.value[dimension] || "")) this.options = opts;
        } catch (e) {
          this.options = [];
        }
      }, 250);
    },
  },
};
</script>
