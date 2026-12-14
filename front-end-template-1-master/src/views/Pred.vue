<template>
  <main class="prediction-page" aria-label="中医证型预测">
    <div class="columns ui-eq" :class="{ showing: result && !body }">
      <div class="ui-col entry">
        <section class="ui-card form">
          <header class="ui-ch"><h2><label for="symptoms">症状描述</label></h2>
            <div class="r"><button type="button" class="ui-btn ghost sm" :disabled="busy" @click="clearInput">清空输入</button></div></header>
          <ModelPicker :current="model" :disabled="busy" @choose="chooseModel" />
          <textarea ref="complaint" id="symptoms" v-model="text" class="ui-field" maxlength="2000" rows="5"
            :disabled="busy" placeholder="输入主诉与伴随症状" @input="reset" @keydown.ctrl.enter.prevent="submit"
            @keydown.meta.enter.prevent="submit"></textarea>
          <div class="meta"><span v-if="cleanLength > 94" class="over">本次仅分析前 94 字</span><span class="ui-mono count">{{ text.length }} / 2000</span></div>
          <span class="ui-lbl">常见症状</span>
          <div class="ui-chips line">
            <button v-for="word in common" :key="word" type="button" class="ui-chip" :disabled="busy || text.includes(word)" @click="append(word)">{{ word }}</button>
          </div>
          <button type="button" class="ui-btn pri lg blk submit" :disabled="!canSubmit" @click="run">
            {{ busy ? "正在分析…" : "提交预测" }} <span class="ui-kbd">Ctrl ↵</span>
          </button>
        </section>

        <section class="ui-card history">
          <header class="ui-ch"><h2>预测历史记录</h2>
            <div class="r"><button v-if="history.length" type="button" class="ui-btn ghost sm" @click="history = []">清除记录</button></div></header>
          <table class="ui-tbl">
            <thead><tr><th scope="col">时间</th><th scope="col">症状摘要</th><th scope="col">首选证型</th><th scope="col" class="r">置信度</th></tr></thead>
            <tbody>
              <tr v-for="(h, i) in history" :key="i" tabindex="0" :title="h.content + ' · 点击恢复'" @click="restoreIf(h)" @keydown.enter="restoreIf(h)">
                <td class="ui-mono">{{ h.time.slice(0, 5) }}</td><td class="summary">{{ h.content }}<small class="ui-sub">{{ h.model.name }}</small></td>
                <td><span class="ui-badge syn"><i class="ui-sw" :style="{ '--c': synVar(h.result.resultData) }"></i>{{ h.result.resultData }}</span></td>
                <td class="r"><span class="conf"><span class="ui-rail"><em class="ui-fill" :style="{ width: 100 * h.result.confidence + '%' }"></em></span><span class="ui-mono">{{ percent(h.result.confidence) }}</span></span></td>
              </tr>
            </tbody>
          </table>
          <p v-if="!history.length" class="placeholder">暂无预测记录</p>
        </section>
      </div>

      <div ref="output" class="ui-col output">
        <BodyPicker v-if="!result || body" @insert="insertLocation">
          <div v-if="result" class="ui-seg sm" role="group" aria-label="右侧显示">
            <button type="button" aria-pressed="false" @click="body = false">预测结果</button>
            <button type="button" aria-pressed="true">人体选位</button>
          </div>
        </BodyPicker>
        <template v-else>
          <section class="ui-card key results" aria-live="polite">
            <header class="ui-ch"><h2>预测结果</h2><span class="ui-sub model-name">{{ model.name }}</span>
              <div class="r"><div class="ui-seg sm" role="group" aria-label="右侧显示">
                <button type="button" aria-pressed="true">预测结果</button>
                <button type="button" aria-pressed="false" @click="body = true">人体选位</button>
              </div></div></header>
            <div class="hero">
              <button v-for="(item, i) in candidates" :key="item.name" type="button" :class="['cand', { top: i === 0 }]"
                :aria-pressed="String(reference === item)" :title="'查看「' + item.name + '」的相似病例与用方'" @click="selected = item">
                <UiDonut :value="100 * item.score" :color="synVar(item.name)" :size="i === 0 ? 92 : 58" :width="i === 0 ? 8 : 5"
                  :label="(100 * item.score).toFixed(i === 0 ? 1 : 0)" :sub="i === 0 ? '置信度 %' : ''" />
                <span class="cand-text">
                  <span :class="['ui-badge', { acc: i === 0 }]">{{ i === 0 ? "首选" : "候选 " + (i + 1) }}</span>
                  <span class="cand-name"><i class="ui-sw" :style="{ '--c': synVar(item.name) }"></i>{{ item.name }}</span>
                  <span v-if="i !== 0 || previous" class="ui-sub">{{ i === 0 ? "上次首选 " + previous : percent(item.score) }}</span>
                </span>
              </button>
            </div>
            <div class="dist-head"><h3>候选证型概率</h3></div>
            <div class="ui-bars dist" style="--lw: 6.4em; --vw: 4.4em">
              <div v-for="row in distribution" :key="row.name" class="ui-bar" :title="row.name + ' ' + row.value.toFixed(1) + '%'">
                <span>{{ row.name }}</span>
                <span class="ui-rail"><em class="ui-fill" :style="{ width: row.value + '%', '--c': row.color, '--c2': row.color2 }"></em></span>
                <span class="ui-v">{{ row.value.toFixed(1) }}<small>%</small></span>
              </div>
            </div>
            <p v-if="result.truncated" class="warn-line">输入超过 94 字，超出部分未被模型读取。</p>
          </section>

          <div class="fillrow">
            <section class="ui-card cases">
              <header class="ui-ch"><h2>相似病例 <span class="ui-badge syn head-badge"><i class="ui-sw" :style="{ '--c': synVar(reference.name) }"></i>{{ reference.name }}</span></h2>
                <span class="r ui-sub">前 {{ reference.cases.length }} 位</span></header>
              <table v-if="reference.cases.length" class="ui-tbl">
                <thead><tr><th scope="col">原案证型</th><th scope="col">病历摘词</th><th scope="col" class="r">相似度</th></tr></thead>
                <tbody>
                  <tr v-for="(c, i) in reference.cases" :key="i">
                    <td><span class="ui-badge syn"><i class="ui-sw" :style="{ '--c': synVar(c.label) }"></i>{{ c.label }}</span></td>
                    <td><span class="ui-chips terms"><span v-for="w in c.terms" :key="w" class="ui-badge">{{ w }}</span></span></td>
                    <td class="r"><span class="conf"><span class="ui-rail"><em class="ui-fill" :style="{ width: 100 * c.similarity + '%' }"></em></span><span class="ui-mono">{{ c.similarity.toFixed(3) }}</span></span></td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="placeholder">{{ result.casesReady ? "暂无相似病例" : "病例暂不可用" }}</p>
            </section>
            <section class="ui-card formula">
              <header class="ui-ch"><h2>同证相似医案用方</h2><span class="r ui-sub">医案数</span></header>
              <div v-if="reference.formulas.length" class="ui-bars" style="--lw: 5.6em; --vw: 3.8em">
                <div v-for="f in reference.formulas" :key="f.name" class="ui-bar" :title="f.name + ' ' + f.count + ' 条'">
                  <span>{{ f.name }}</span>
                  <span class="ui-rail"><em class="ui-fill" :style="{ width: (100 * f.count) / formulaMax + '%' }"></em></span>
                  <span class="ui-v">{{ f.count }}<small>条</small></span>
                </div>
              </div>
              <p v-else class="placeholder">暂无匹配方剂</p>
            </section>
          </div>
        </template>
      </div>
    </div>
  </main>
</template>
<script>
import { post, errorText } from "../api/tcm";
import BodyPicker from "./prediction/BodyPicker.vue";
import ModelPicker from "./prediction/ModelPicker.vue";
import UiDonut from "@/components/UiDonut.vue";
import { syndromeVar, syndromeSlot } from "@/theme/syndrome";

export default {
  components: { BodyPicker, ModelPicker, UiDonut },
  data: () => ({ text: "", busy: false, result: null, selected: null,
    body: false, history: [],
    model: { id: "bge-top7-v1", name: "BGE-small" },
    common: "咳嗽 发热 头痛 乏力 鼻塞 咽痛 口干 失眠 胸闷 腹痛".split(" "),
    previous: "",
  }),
  computed: {
    candidates() { return this.result.candidates; },
    reference() { return this.selected || this.candidates[0]; },
    canSubmit() { return !this.busy && this.text.trim().length >= 2; },
    // 后端按去掉空白和标点后的长度判断截断，这里只做近似提示。
    cleanLength() { return this.text.replace(/[\s，。；、！？,.;!?]/g, "").length; },
    distribution() {
      const rows = this.candidates.map((c) => ({
        name: c.name, value: 100 * c.score, color: syndromeVar(c.name), color2: syndromeVar(c.name, "a"),
      }));
      const rest = 100 - rows.reduce((a, r) => a + r.value, 0);
      const labels = this.result.labels || [];
      const others = labels.length > rows.length ? "其余" + "一二三四五六七八九"[labels.length - rows.length - 1] + "证" : "其余证型";
      if (rest > 0.05) rows.push({ name: others, value: rest, color: "var(--n2)", color2: "var(--n2a)" });
      return rows;
    },
    formulaMax() { return Math.max(1, ...this.reference.formulas.map((f) => f.count)); },
  },
  methods: {
    chooseModel(model) {
      if (this.model.id !== model.id) this.reset();
      this.model = model;
    },
    synVar(name) { return syndromeSlot(name) ? syndromeVar(name) : "var(--n2)"; },
    submit() { if (this.canSubmit) this.run(); },
    append(word) {
      this.$refs.complaint.setSelectionRange(this.text.length, this.text.length);
      this.insertLocation(word);
    },
    restoreIf(h) { if (!this.busy) this.restore(h); },
    restore(h) {
      this.reset();
      this.model = h.model;
      this.text = h.text;
      this.result = h.result;
      this.showResults();
    },
    showResults() {
      this.body = false;
      this.$nextTick(() => {
        if (window.innerWidth <= 980) this.$refs.output.scrollIntoView({ block: "start" });
      });
    },
    percent(score) { return (100 * score).toFixed(1) + "%"; },
    reset() {
      this.result = null;
      this.selected = null;
      this.previous = "";
    },
    clearInput() {
      this.reset();
      this.text = "";
    },
    insertLocation(name) {
      if (this.busy) return;
      const input = this.$refs.complaint;
      const start = input.selectionStart;
      const end = input.selectionEnd;
      const before = this.text.slice(0, start);
      const prefix = before && !/[，。；、！？\s]$/.test(before) ? "，" : "";
      const value = before + prefix + name + this.text.slice(end);
      if (value.length > 2000) return this.$message.warning("主诉最多 2000 字，请先缩短描述");
      this.text = value;
      this.reset();
      this.$nextTick(() => {
        const cursor = start + prefix.length + name.length;
        input.focus({ preventScroll: true });
        if (window.innerWidth <= 980) input.scrollIntoView({ block: "center" });
        input.setSelectionRange(cursor, cursor);
      });
    },
    async run() {
      const content = this.text.trim();
      this.busy = true;
      try {
        const result = await post("/submitModel", { task: "syndrome", content, modelId: this.model.id });
        this.selected = null;
        this.previous = this.result ? this.result.resultData : "";
        this.result = result;
        this.history.unshift({ time: new Date().toTimeString().slice(0, 8), text: this.text, content, result, model: this.model });
        this.history.splice(10);
        this.showResults();
      } catch (e) {
        this.$message.error(errorText(e));
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>

<style scoped>
.prediction-page { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.columns { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 14px; }

/* 输入 */
.form .ui-ch label { cursor: text; }
.form textarea { min-height: 140px; font-size: 14px; }
.meta { display: flex; align-items: center; gap: 8px; margin: 8px 0 14px; font-size: 12px; color: var(--muted); }
.meta .over { color: var(--warn); }
.meta .count { margin-left: auto; }
.line { margin-bottom: 14px; }
.submit { margin-top: 2px; }

/* 历史 */
.history tbody tr { cursor: pointer; }
.summary small, .model-name { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.model-name { max-width: 32%; }
.history .summary { max-width: 0; width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.conf { display: inline-flex; align-items: center; gap: 8px; color: var(--text); }
.conf .ui-rail { width: 52px; }
.placeholder { margin: 0; padding: 18px 0; text-align: center; font-size: 12.5px; color: var(--muted); }

/* 结果 */
.hero { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1fr); gap: 12px; }
.cand {
  display: flex; align-items: center; gap: 12px; margin: 0; padding: 14px; border-radius: 12px; min-width: 0;
  border: 1px solid var(--line2); background: var(--inset); color: var(--text); font: inherit; text-align: left; cursor: pointer;
  transition: border-color .18s, box-shadow .18s;
}
.cand:hover { border-color: var(--accent-line); }
.cand.top {
  gap: 16px; padding: 16px; border-color: var(--accent-line);
  background: linear-gradient(135deg, var(--accent-soft), transparent);
  box-shadow: 0 0 0 1px var(--accent-soft), 0 10px 30px -18px var(--accent-glow);
}
.cand[aria-pressed="true"] { box-shadow: 0 0 0 2px var(--accent-ring); }
.cand.top[aria-pressed="true"] { box-shadow: 0 0 0 2px var(--accent-ring), 0 10px 30px -18px var(--accent-glow); }
.cand-text { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; }
.cand-name { display: flex; align-items: center; gap: 7px; font-size: 16px; font-weight: 650; letter-spacing: .02em; }
.top .cand-name { font-size: 22px; font-weight: 700; letter-spacing: .04em; }
.dist-head { display: flex; align-items: center; gap: 10px; margin: 18px 0 10px; }
.dist-head h3 { margin: 0; font-size: 14px; font-weight: 650; }
.warn-line { margin: 12px 0 0; font-size: 12.5px; color: var(--warn); }
.head-badge { margin-left: 6px; vertical-align: 1px; }
.terms { gap: 4px; }

/* 等高：右列下半行填满剩余高度 */
.fillrow { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 14px; align-items: stretch; }
.ui-eq > .ui-col > .fillrow { flex: 1; }
.fillrow > .ui-card { display: flex; flex-direction: column; }

@media (max-width: 980px) {
  .columns { grid-template-columns: 1fr; }
  .hero { grid-template-columns: 1fr; }
  .fillrow { grid-template-columns: 1fr; }
}
</style>
