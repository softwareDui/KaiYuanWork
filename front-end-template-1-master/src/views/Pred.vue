<template>
  <main class="course">
    <h2>疾病预测</h2>
    <p class="muted space">仅用于课程展示，支持 19 类病名。模型分数不代表患病概率，不能用于诊断或用药。</p>
    <div class="grid">
      <section class="box">
        <h3>主诉与现病史</h3>
        <textarea
          class="space"
          v-model="text"
          maxlength="2000"
          aria-label="症状描述"
          placeholder="描述症状、持续时间和变化，请勿填写姓名、电话等信息。"
        />
        <div class="split">
          <small>{{ text.length }} / 2000</small>
          <button class="primary" :disabled="busy || text.trim().length < 4" @click="run">
            {{ busy ? "正在分析…" : "分析描述" }}
          </button>
        </div>
        <p class="muted space">首次使用需要准备本地模型。描述不足或匹配程度低时，不显示候选病名。</p>
      </section>
      <section class="box">
        <h3>候选病名</h3>
        <p v-if="!result" class="empty">输入描述后查看分类结果</p>
        <template v-else>
          <p class="muted space">{{ submitted }}</p>
          <p class="space" v-if="!result.candidates.length">无法可靠分类，请咨询专业医生。</p>
          <div v-for="item in result.candidates" :key="item.name" class="space">
            <div class="split">
              <b>{{ item.name }}</b
              ><span>模型分数 {{ item.score.toFixed(3) }}</span>
            </div>
            <div class="meter"><i :style="{ width: pct(item.score, 1) }" /></div>
          </div>
          <small>{{ result.advice }}</small>
        </template>
      </section>
    </div>
    <section class="box" v-if="result && result.candidates.length">
      <h3>相似参考医案</h3>
      <p class="muted space">按文本相似度排序，独立于采集统计。</p>
      <div class="grid">
        <article class="box" v-for="r in result.similarCases" :key="r.id">
          <b>{{ r.label }}</b>
          <p class="space">{{ r.summary }}</p>
          <small>相似度 {{ r.similarity.toFixed(3) }}</small>
        </article>
      </div>
    </section>
  </main>
</template>
<script>
import { post, errorText, pct } from "../api/tcm";
export default {
  data: () => ({ text: "", submitted: "", busy: false, result: null }),
  methods: {
    pct,
    async run() {
      this.busy = true;
      this.result = null;
      this.submitted = this.text.trim();
      try {
        this.result = await post("/submitModel", { content: this.submitted });
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>
