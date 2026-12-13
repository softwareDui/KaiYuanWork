<template>
  <main class="prediction-page">
    <div class="columns" :class="{showing: result && !body}">
      <div class="entry">
        <header class="row">
          <h2><svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="18" fill="none" stroke="currentColor" opacity=".55"/><path d="M2 21h10l4-11 7 21 4-14 3 4h8" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round"/></svg>中医证型预测</h2>
        </header>
        <section class="form panel">
          <div class="row">
            <label for="symptoms">症状描述</label>
            <button class="link" :disabled="busy" @click="loadDemo(null)">清空输入</button>
          </div>
          <div class="editor">
            <textarea ref="complaint" id="symptoms" v-model="text" maxlength="2000" aria-label="症状描述"
              :disabled="busy" @input="reset" placeholder="请输入症状"></textarea>
            <small>{{ text.length }} / 2000</small>
          </div>
          <div class="line">
            <b>常见症状</b>
            <div class="chips">
              <button v-for="word in common" :key="word" :disabled="busy || text.includes(word)" @click="append(word)">{{ word }}</button>
            </div>
          </div>
          <div class="line">
            <b>示例</b>
            <div class="chips demos">
              <button v-for="d in demos" :key="d.title" :disabled="busy" :aria-pressed="demo===d" @click="loadDemo(d)">{{ d.title }}</button>
            </div>
          </div>
          <button class="submit" :disabled="busy || text.trim().length<2" @click="run">
            {{ busy ? "正在分析…" : "提交预测" }}
          </button>
        </section>
        <section class="panel history">
          <div class="row"><h3>预测历史记录</h3><button v-if="history.length" class="link" @click="history=[]">清除记录</button></div>
          <div class="record"><span>时间</span><span>症状摘要</span><span>首选证型</span><span>置信度</span></div>
          <p v-if="!history.length" class="placeholder">暂无记录</p>
          <button v-for="(h,i) in history" :key="i" class="record" :disabled="busy" :title="h.content" @click="restore(h)">
            <span>{{ h.time }}</span><span>{{ h.content }}</span><span>{{ h.result.resultData }}</span><span>{{ percent(h.result.confidence) }}</span>
          </button>
        </section>
      </div>
      <div class="output" ref="output">
        <div v-if="result" class="tabs chips">
          <button :aria-pressed="!body" @click="body=false">预测结果</button>
          <button :aria-pressed="body" @click="body=true">人体选位</button>
        </div>
        <BodyPicker v-if="!result || body" @insert="insertLocation" />
        <template v-else>
          <section class="panel results" aria-live="polite">
            <div class="row"><h3>候选证型</h3></div>
            <div class="tiles">
              <button v-for="(item,i) in candidates" :key="item.name" class="choice" :aria-pressed="reference===item" @click="selected=item">
                <small>{{ i===0 ? "首选" : "候选 "+(i+1) }}</small>
                <strong>{{ item.name }}</strong>
                <small>置信度 {{ percent(item.score) }}</small>
                <span class="bar"><i :style="{width:100*item.score+'%'}"></i></span>
              </button>
            </div>
            <small v-if="previous">上次首选 {{ previous }} → 当前首选 {{ result.resultData }}</small>
            <small v-if="result.truncated">输入已截断</small>
            <div class="row reveal" v-if="demo">
              <button class="link" @click="revealed=!revealed">{{ revealed ? '隐藏标注' : '揭晓原案证型' }}</button>
              <b v-if="revealed">{{ demo.label }} · {{ match }}</b>
            </div>
          </section>
          <section class="panel cases">
            <div class="row"><h3>相似病例</h3><b>{{ reference.name }}</b></div>
            <div class="case-row"><span>原案证型</span><span>病历摘词</span><span>相似度</span></div>
            <div class="case-row" v-for="(c,i) in reference.cases" :key="i"><b>{{ c.label }}</b><span>{{ c.terms.join('、') }}</span><strong>{{ c.similarity.toFixed(3) }}</strong></div>
            <p v-if="!reference.cases.length" class="placeholder">{{ result.casesReady ? '暂无相似病例' : '病例暂不可用' }}</p>
          </section>
          <section class="panel formula">
            <div class="row"><h3>同证相似医案用方</h3><small>{{ reference.name }}</small></div>
            <div class="tiles" v-if="reference.formulas.length"><div v-for="f in reference.formulas" :key="f.name">{{ f.name }} <small>{{ f.count }} 条</small></div></div>
            <small v-if="!reference.formulas.length">暂无匹配方剂</small>
          </section>

        </template>
      </div>
    </div>
  </main>
</template>
<script>
import { post, errorText } from "../api/tcm";
import BodyPicker from "./prediction/BodyPicker.vue";

export default {
  components: { BodyPicker },
  data: () => ({ text: "", busy: false, result: null, selected: null,
    body:false, history:[],
    common:"咳嗽 发热 头痛 乏力 鼻塞 咽痛 口干 失眠 胸闷 腹痛".split(" "),
    previous: "", demo: null, revealed: false,
    demos: [
      {title:"腹痛腹泻",text:"腹痛，腹泻，下腹痛，大便次数多，腹胀，口臭，心烦，胃胀，畏寒，便溏，易醒",label:"寒热错杂证"},
      {title:"便秘口苦",text:"便秘，口干，口苦，心烦，失眠，入睡困难，小便正常，手麻",label:"肝郁腑实证"},
      {title:"咳嗽发热",text:"咳嗽，发热，干咳，流涕，打喷嚏，食欲差，口干",label:"少阳证"},
      {title:"口渴水肿",text:"口渴，水肿，疲倦，便溏，咳嗽，汗多",label:"水湿内停证"},
      {title:"咳嗽咽痒",text:"咳嗽，咽痒，失眠，便秘，小便正常，咳痰",label:"痰气互结证"},
      {title:"经期腰酸",text:"月经不调，腰酸，大便正常，小便正常，失眠",label:"血瘀证"},
      {title:"食欲差怕冷",text:"食欲差，便秘，痛经，乏力，头晕，疲倦，怕冷，口干",label:"中焦虚寒证"}
    ] }),
  computed: {
    candidates() { return this.result.candidates; },
    reference() { return this.selected || this.candidates[0]; },
    match() {
      const i=this.candidates.findIndex(c=>c.name===this.demo.label);
      return i<0 ? "未进入前三" : "排在第"+(i+1)+"位";
    }
  },
  methods: {
    append(word) {
      this.$refs.complaint.setSelectionRange(this.text.length,this.text.length);
      this.insertLocation(word);
    },
    restore(h) {
      this.reset();
      this.text=h.text;
      this.demo=h.demo;
      this.result=h.result;
      this.showResults();
    },
    showResults() {
      this.body=false;
      this.$nextTick(()=>{
        if (window.innerWidth<=980) this.$refs.output.scrollIntoView({block:"start"});
      });
    },
    percent(score) { return (100*score).toFixed(1)+"%"; },
    reset() {
      this.result=null;
      this.selected=this.demo=null;
      this.revealed=false;
      this.previous="";
    },
    loadDemo(d) {
      this.reset();
      this.demo=d;
      this.text=d ? d.text : "";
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
        if (window.innerWidth<=980) input.scrollIntoView({block:"center"});
        input.setSelectionRange(cursor, cursor);
      });
    },
    async run() {
      const content=this.text.trim();
      this.busy = true;
      try {
        const result = await post("/submitModel", { task: "syndrome", content });
        this.selected = null;
        this.previous=this.result ? this.result.resultData : "";
        this.result=result;
        this.history.unshift({time:new Date().toTimeString().slice(0,8),text:this.text,content,result,demo:this.demo});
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
.prediction-page {
  --accent:#59f5e7; --muted:#aac9e3; --edge:#4bbfd954; --ink:#0b2443;
  color:#f1f9ff; font-size:14px; line-height:1.55;
  padding:12px clamp(14px,2.5vw,44px) 32px; max-width:1660px; margin:auto;
}
.prediction-page * {box-sizing:border-box}
.columns {display:grid; grid-template-columns:minmax(0,56fr) minmax(0,44fr); gap:clamp(18px,2vw,32px)}
.entry,.output {min-width:0}
@media(min-width:981px){
  .output {grid-column:1;grid-row:1}
  .entry {grid-column:2;grid-row:1}
  .entry,.output {display:flex;flex-direction:column;gap:16px}
  .columns .panel,.prediction-page .columns .picker,.columns header,.columns .tabs {margin:0}
  .columns .cases,.columns .history,.columns .picker {flex:1}
  .columns .history {min-height:172px;overflow:auto}
  .columns.showing .history {max-height:240px}
  .columns.showing {grid-template-rows:56px auto auto auto;row-gap:16px}
  .columns.showing .entry,.columns.showing .output {display:grid;grid-row:1/-1;grid-template-rows:subgrid}
  .showing .form {grid-row:2/4}
  .showing .formula .tiles {margin-top:20px}
  .showing .formula .tiles>div {padding:18px 6px}
  .columns .picker ::v-deep canvas {position:absolute;inset:0;height:100%}
  .columns .picker ::v-deep .stage {flex:1;min-height:clamp(360px,51vh,620px)}
}
.row,.tabs,header h2 {display:flex; align-items:center; gap:10px; flex-wrap:wrap}
.row {justify-content:space-between}
header {min-height:56px; margin-bottom:16px}
.prediction-page header h2 {color:var(--accent);font-size:clamp(22px,2vw,30px);margin:0}
small,.placeholder {font-size:13px;color:var(--muted)}
button,textarea {font:inherit;color:inherit;background:none;border:0;padding:0}
button {cursor:pointer}
button:disabled {opacity:.55;cursor:default}
button:focus-visible,textarea:focus-visible {outline:2px solid var(--accent);outline-offset:2px}
.link,.case-row strong,.cases .row b {color:var(--accent)}
.link:hover:not(:disabled) {text-decoration:underline}
label,h3 {font-size:17px;font-weight:600;margin:0}
h3 {display:flex;align-items:center;gap:10px}
h3:before {content:"";width:4px;height:16px;background:var(--accent);box-shadow:0 0 10px #26fffd66}
.editor {position:relative;margin:10px 0 18px}
.prediction-page .editor textarea {width:100%; display:block; min-height:clamp(126px,16vh,180px); padding:14px 16px 32px;resize:vertical;
  border:1px solid #53c6d990; background:#071e38a8; border-radius:8px; font-size:15px;line-height:1.8}
textarea::placeholder {color:#9ab7cf}
.editor small {position:absolute;right:16px;bottom:8px;pointer-events:none}
.line {display:grid;grid-template-columns:72px 1fr;gap:8px;margin:16px 0}
.line b {padding-top:5px;font-weight:500}
.chips {display:flex;flex-wrap:wrap;gap:8px}
.chips button {border:1px solid #45c7db77;background:#0b2846aa;border-radius:18px;padding:4px 13px;color:#89eeef;font-size:13px}
.demos button {color:#e0efff;border-color:#79a1cb70;border-radius:5px}
.chips button:hover:enabled,.tiles button:hover,.prediction-page button[aria-pressed=true] {border-color:var(--accent);background:#14616c88;color:#aefff7}
.submit {display:block;width:100%;padding:11px 0;background:linear-gradient(105deg,#3ee2d8,#63d4f8);color:#042b44;letter-spacing:2px;
  font-size:16px;font-weight:700;border-radius:7px}
.submit:hover:enabled {filter:brightness(1.12)}
.panel,.prediction-page .picker {position:relative; padding:18px 20px; margin:0 0 16px; background:linear-gradient(120deg,#103557c9,#071b35c9);
 border:1px solid var(--edge); border-radius:8px;box-shadow:inset 0 0 22px #257fb411}
.panel:before,.picker:before {content:"";position:absolute;left:18px;top:-1px;width:52px;height:2px;background:var(--accent);box-shadow:0 0 9px #3ef8ff77}

.record,.case-row {display:grid;align-items:center;gap:12px;grid-template-columns:62px minmax(0,1fr) 7em 56px;width:100%;padding:10px;text-align:left;border-bottom:1px solid #648fb533;font-size:13px}
.case-row {grid-template-columns:8em minmax(0,1fr) 54px;font-size:14px}
.record span {overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row + .record,.row + .case-row {background:#21638a55;color:#b9e5f7;margin-top:14px;font-size:13px}
button.record:hover {background:#28819755}
.placeholder {text-align:center;padding:18px 0}
.tabs {min-height:56px;margin-bottom:16px;justify-content:center}
.tabs button {font-size:15px;padding:6px 26px}
.tiles {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px}
.tiles + .row {margin-top:18px}
.tiles button,.tiles>div {border:1px solid #67aed45c;background:#0b2746;border-radius:7px;padding:10px 6px;text-align:center}
.tiles small {display:inline-block}
.choice strong {display:block;font-size:18px;margin:4px 0}
.choice {overflow-wrap:anywhere}
.bar {display:block;margin:12px 10px 2px;height:3px;background:#325678}
.bar i {display:block;background:#5beadc;height:100%}
.panel>small {display:block;margin-top:12px}

@media(max-width:980px){
.columns {grid-template-columns:1fr}
.entry {display:contents}
.output {grid-row:3}
header {margin:0}
.tabs {min-height:0;margin-bottom:14px}
.entry .panel {margin:0}
}
@media(max-width:600px){
.prediction-page {padding:8px}
.panel,.prediction-page .picker {padding:14px 10px}
.tiles {gap:5px}
.tiles button {font-size:13px}
.choice strong {font-size:15px}
.case-row {grid-template-columns:5em 1fr 44px;font-size:12px}
.record {grid-template-columns:50px 1fr 6em 46px;gap:5px;padding:8px 3px;font-size:12px}
.line {grid-template-columns:1fr}
}
</style>
