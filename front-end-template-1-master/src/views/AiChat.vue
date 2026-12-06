<template>
  <main class="course">
    <div class="split">
      <h2>医案分析助手</h2>
      <button v-if="cards.length" @click="cards = []">清空记录</button>
    </div>
    <section class="box">
      <h3>想了解哪一项分布？</h3>
      <p class="muted space">
        {{ scope ? "分析范围沿用当前明细。" : "每次提问使用最新版本。" }} 历史回答保留原版本。
      </p>
      <Filters v-if="!scope" v-model="filters" />
      <form class="row space" @submit.prevent="question">
        <input
          v-model="prompt"
          aria-label="统计问题"
          maxlength="80"
          style="flex: 1"
          placeholder="试问「有多少条医案」或「最常见的证型是什么」"
        />
        <button class="primary" :disabled="busy || !prompt.trim()">提问</button>
      </form>
      <div class="row space">
        <button v-for="(name, k) in labels" :key="k" :disabled="busy" @click="ask(k)">{{ name }}</button>
      </div>
      <small>统计在本机完成。可选的在线解读只发送样本总数和各字段覆盖条数。</small>
      <p v-if="busy" role="status">正在分析…</p>
    </section>
    <section v-for="card in cards" :key="card.id" class="box">
      <div class="split">
        <h3>{{ card.question || labels[card.dimension] + "分布" }}</h3>
        <span class="pill">版本 {{ card.versionId }}</span>
      </div>
      <p class="muted space">{{ card.scope }}</p>
      <p>{{ card.text }}</p>
      <div class="row space">
        <span class="pill" v-for="item in card.items" :key="item.name"
          >{{ item.name }} · {{ item.count }} 条 · {{ pct(item.count, card.total) }}</span
        >
      </div>
      <p class="muted">显示前 8 项，分母为所选医案总数。主诉关键词和药味可能重叠。</p>
      <p class="space" v-if="card.note">{{ card.note }}</p>
      <button class="link" v-else :disabled="card.waiting" @click="explain(card)">
        {{ card.waiting ? "正在解读…" : "用 DeepSeek 解读字段覆盖率 ↗" }}
      </button>
    </section>
  </main>
</template>
<script>
import Filters from "../components/Filters.vue";
import { labels, post, pct, errorText } from "../api/tcm";
export default {
  components: { Filters },
  props: ["scope"],
  data: () => ({ labels, prompt: "", filters: {}, cards: [], busy: false, seq: 0 }),
  mounted() {
    this.ask("syndrome");
  },
  methods: {
    pct,
    question() {
      const text = this.prompt.trim().replace(/[?？。\s]/g, "");
      const dimension = Object.keys(labels).find((k) =>
        [labels[k] + "分布", "最常见的" + labels[k] + "是什么", labels[k] + "排行"].includes(text)
      );
      if (!dimension && !["有多少条医案", "医案总数"].includes(text)) {
        this.$message.info("目前支持医案总数和下方各项排行，请先用筛选框设定范围。");
        return;
      }
      this.ask(dimension || "sex", this.prompt);
      this.prompt = "";
    },
    async ask(dimension, question = "") {
      this.busy = true;
      try {
        const spec = { ...(this.scope || { filters: this.filters }), dimension };
        const result = await post("/assistant/statistics", spec);
        this.cards.unshift({
          ...result,
          question,
          id: ++this.seq,
          spec: { ...spec, versionId: result.versionId },
          note: "",
          waiting: false,
        });
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
    async explain(card) {
      card.waiting = true;
      try {
        card.note = "AI 解读（仅供参考）　" + (await post("/assistant/explain", card.spec));
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        card.waiting = false;
      }
    },
  },
};
</script>
