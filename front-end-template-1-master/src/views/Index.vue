<template>
  <main ref="board" class="tcm-home insights" aria-label="中医医案数据观测台">
    <PageFrame>
      <div class="board-shell">
        <Header v-if="$route.name === 'Index'" title="中医医案数据观测台" compact />

        <div class="toolbar" aria-label="医案筛选与收录概况">
          <div class="filter-group" aria-label="性别筛选">
            <button v-for="item in sexes" :key="item[0]" type="button" :aria-pressed="sex === item[0]"
              @click="setSex(item[0])">{{ item[1] }}</button>
          </div>
          <button v-if="active" type="button" class="active-filter" @click="choose(null)">
            {{ active.label }} {{ data ? " · "+format(data.count)+" 条 · 清除" : "×" }}
          </button>
          <div class="batch-controls">
            <span v-if="progress" class="batch-status">累计收录 <b>{{ format(progress.total) }} 条医案</b><span v-if="data && !active && sex"> · 筛选 {{ format(data.count) }} 条</span></span>
            <button v-if="data" type="button" class="fullscreen" :disabled="loading" @click="openList">查看明细</button>
            <button type="button" class="fullscreen" @click="$router.push('/tableData')">采集管理</button>
            <button type="button" class="fullscreen" @click="toggleFullscreen">{{ fullscreen ? "退出全屏" : "全屏" }}</button>
          </div>
        </div>
        <div v-if="error" role="alert" class="notice">
          {{ error }} <button type="button" @click="refresh">重试</button>
        </div>
        <p v-if="loading && !data" class="notice" role="status">正在读取医案…</p>

        <div v-if="data" class="board-grid" :aria-busy="loading">
          <dv-border-box-8 class="flow-panel board-panel" :color="['#5397eb', '#74e1ff']" :dur="9">
            <section class="flow-content">
              <div class="findings">
                <button v-for="f in findings" :key="f.title" type="button" :aria-pressed="isActive(f.type,f.values)" :title="f.note" @click="select(f.type,f.values,f.name)">
                  <b>{{ f.title }}</b>
                  <strong>{{ f.stat }}</strong>
                  <template v-if="f.bars">
                    <span v-for="[label,value] in f.bars" :key="label" class="compare">{{ label }}<i><em :style="{width:value}"></em></i>{{ value }}</span>
                  </template>
                  <span v-else>{{ f.note }}</span>
                  <small>{{ isActive(f.type,f.values) ? "取消筛选" : active ? "切换筛选" : "查看 "+format(f.count)+" 条医案" }}</small>
                </button>
              </div>
              <header><h2>证型 — 方剂 — 药味 <small>{{ data.flow.cases }} 条医案</small></h2></header>
              <div class="flow-head" aria-hidden="true"><span>证型</span><span>方剂</span><span>药味</span></div>
              <BoardChart class="flow-chart" :options="charts.flow" label="证型方剂药味桑基图" @choose="choose" />
              <div v-if="data.flow.links.length" class="link-list">
                <div><span>证型</span><span>方剂</span><span>图中医案</span><span>药味关联</span></div>
                <button v-for="link in data.flow.links.filter(l=>l[0]===0).slice(0,3)" :key="JSON.stringify(link)" @click="choose(flowChoice(0,link[1],link[2]))">
                  <span>{{link[1]}}</span><span>{{link[2]}}</span><span>{{data.flow.support[data.flow.links.indexOf(link)]}} 条</span><span>{{link[3]}} 次</span>
                </button>
              </div>
              <section class="herb-panel">
                <header><h2>{{ herbTable.title }} <small>{{ herbTable.hint }}</small></h2></header>
                <BoardMatrix :table="herbTable" :heat-levels="heatLevels" :is-active="isActive" @select="select" />
              </section>
            </section>
          </dv-border-box-8>

          <BoardPanel class="radar-panel" frame="dv-border-box-13" title="主诉对比雷达"
            hint="组内占比" symbol="◎">
            <BoardChart :options="charts.radar" label="主诉关键词分性别命中率雷达图" />
          </BoardPanel>

          <BoardPanel class="formula-panel" frame="dv-border-box-13" title="方剂构成"
            symbol="▦">
            <BoardChart :options="charts.formulas" label="方剂构成矩形图" @choose="choose" />
          </BoardPanel>

          <BoardPanel class="symptoms-panel" frame="dv-border-box-9" title="主诉热点"
            symbol="⌁">
            <BoardRanks type="symptom" :items="symptomRanks" :ceiling="maxRank(symptomRanks)"
              :active="activeValue('symptom')" @choose="choose" />
          </BoardPanel>

          <dv-border-box-3 class="details-panel board-panel" :color="['#4e80ce', '#77c8f3']">
            <details open>
              <summary>医案明细 <small>已加载 {{ format(data.details.length) }} / {{ format(data.count) }} 条</small></summary>
              <p v-if="!data.details.length" class="heat-empty">当前筛选没有匹配医案</p>
              <div v-else ref="records" class="detail-scroll" tabindex="0" @scroll="onScroll">
                <div class="record-list">
                  <details v-for="r in data.details" :key="r.id">
                    <summary><b>{{r.id}}</b> {{r.age===null?"—":r.age+"岁"}} {{r.sex}}
                      <span>{{r.symptoms.join("、") || "—"}} · {{r.syndrome || "—"}}</span>
                    </summary>方剂 {{r.formula || "—"}}
                  </details>
                </div>
                <table aria-label="当前筛选的病例明细">
                  <thead><tr><th scope="col">编号</th><th scope="col">年龄</th><th scope="col">性别</th>
                    <th scope="col">主诉关键词</th><th scope="col">证型</th><th scope="col">方剂</th></tr></thead>
                  <tbody><tr v-for="row in data.details" :key="row.id">
                    <th scope="row" :title="row.id">{{ row.id.split('-').pop() }}</th>
                    <td>{{ row.age === null ? "—" : row.age }}</td><td>{{ row.sex || "—" }}</td>
                    <td>{{ row.symptoms.join("、") || "—" }}</td><td>{{ row.syndrome || "—" }}</td><td>{{ row.formula || "—" }}</td>
                  </tr></tbody>
                </table>
                <button v-if="data.before && data.details.length < data.count" type="button"
                  :disabled="paging || loading" @click="moreRecords">{{ paging ? "正在加载…" : pageError ? "加载失败，点击重试" : "加载更多" }}</button>
              </div>
            </details>
          </dv-border-box-3>

          <BoardPanel class="syndrome-panel" frame="dv-border-box-9" title="证型频次"
            symbol="≡">
            <BoardRanks type="syndrome" :items="syndromeRanks" :ceiling="maxRank(syndromeRanks)"
              :active="activeValue('syndrome')" @choose="choose" />
          </BoardPanel>
          <BoardPanel class="coverage-panel" frame="dv-border-box-9" title="常见药对"
            hint="占所选医案比例" symbol="▤">
            <BoardRanks type="herbs" :items="pairs" :ceiling="maxRank(pairs)"
              @choose="select('herbs', JSON.parse($event.values[0]), $event.label)" />
          </BoardPanel>

        </div>
      </div>
    </PageFrame>
    <ChartSelectionAssistant :loading="loading || !data" :get-targets="assistantTargets" @analyze="analyzeChart" />
    <el-dialog :visible.sync="showList" title="当前医案明细" custom-class="course-dialog" append-to-body>
      <CaseList v-if="showList" :scope="selection"/>
    </el-dialog>
  </main>
</template>

<script>
import CaseList from "../components/CaseList.vue";
import ChartSelectionAssistant from "../components/assistant/ChartSelectionAssistant.vue";
import {startChartAnalysis} from "../api/assistant";
import {freezeDashboardScope, dashboardCharts} from "../utils/tcmAssistantScope.mjs";
import http from "@/api/axios";
import { observeCases } from "@/api/caseUpdates";
import Header from "@/components/Header.vue";
import PageFrame from "@/components/PageFrame.vue";
import BoardChart from "./tcm/BoardChart.vue";
import BoardPanel from "./tcm/BoardPanel.vue";
import BoardMatrix from "./tcm/BoardMatrix.vue";
import BoardRanks from "./tcm/BoardRanks.vue";
import { ages, chartOptions, flowChoice } from "./tcm/charts";

const heatLevels = ["zero", "low", "medium", "high", "peak"];
const level = (value, limits) => value === 0 ? "zero" :
  heatLevels[1 + limits.filter(limit => value >= limit).length];

export default {
  components: { ChartSelectionAssistant, CaseList, Header, PageFrame, BoardChart, BoardPanel, BoardRanks, BoardMatrix },
  data() {
    return {
      showList:false, selection:null, paging:false, pageError:false, heatLevels, sexes: [["", "全部"], ["女", "女性"], ["男", "男性"]],
      sex: "", active: null, data: null, progress: null, loading: true,
      fullscreen: false, error: "",
    };
  },
  computed: {
    charts() { return this.data ? chartOptions(this.data) : {}; },
    pairs() {
      const {counts, words} = this.data.herbs;
      return counts.flatMap((row,i) => row.slice(0,i).map((count,j) => ({
        key: JSON.stringify([words[i],words[j]]), label: words[i]+"·"+words[j], count,
        display: (100*count/this.data.count).toFixed(1)+"%"
      }))).filter(x=>x.count).sort((a,b)=>b.count-a.count).slice(0,6);
    },
    findings() {
      const d=this.data, out=[];
      const sum=a=>a.reduce((x,y)=>x+y,0);
      const rate=(n,t)=>(100*n/t).toFixed(1)+"%";
      const add=(title,type,values,name,note,stat,count,bars)=>out.push({title,type,values,name,note,stat,count,bars});
      const bands=d.ages.map(sum), total=sum(bands), peak=Math.max(...bands), i=bands.indexOf(peak);
      if(peak) add(ages[i]+" 岁医案最多","age",[i],ages[i]+" 岁","占年龄已知的 "+this.format(total)+" 条医案",rate(peak,total),peak);
      let best=null;
      d.heat.words.forEach((word,j)=>{
        const hits=d.heat.counts.map(row=>row[j]), all=sum(hits);
        bands.forEach((n,k)=>{
          const h=hits[k], rest=total-n;
          if(n<30 || rest<30 || h<10) return;
          const gap=h/n-(all-h)/rest;
          if(gap>0.01 && (!best || gap>best.gap)) best={gap,k,word,h,n,other:(100*(all-h)/rest).toFixed(2)+"%"};
        });
      });
      if(best) {
        const {k,word,h,n,other}=best;
        add(ages[k]+" 岁更常提到"+word,"ageSymptom",[k,word],ages[k]+" 岁 · "+word,(100*h/n).toFixed(2)+"%"+"（"+h+"/"+n+"） · 其他年龄 "+other,"高 "+(100*best.gap).toFixed(1)+" 个百分点",h,[[ages[k]+" 岁",(100*h/n).toFixed(2)+"%"],["其他年龄",other]]);
      } else if(d.count && this.active && this.active.type==="ageSymptom") {
        add("正在查看","ageSymptom",this.active.values,this.active.label,this.active.label,this.format(d.count)+" 条",d.count);
      } else if(d.symptoms.length) {
        const [word,n]=d.symptoms[0];
        add("最常见的主诉关键词","symptom",[word],word,word,rate(n,d.count),n);
      }
      const pair=this.pairs[0];
      if(pair) add(pair.label+" 最常同见","herbs",JSON.parse(pair.key),pair.label,"比较前五味高频药的组合",pair.display,pair.count);
      return out;
    },
    symptomRanks() { return this.ranks(this.data.symptoms); },
    syndromeRanks() { return this.ranks(this.data.syndromes); },
    herbTable() {
      const { herbs } = this.data;
      const maximum = Math.max(1, ...herbs.counts.flat());
      return {
        key: "herbs", title: "中药共现", corner: "药味",
        hint: "同案共现次数", rows: herbs.words, columns: herbs.words,
        legend: ["0 次", "低于最高值 25%", "25–<50%", "50–<75%", "≥75%"],
        cells: herbs.counts.map((row, i) => row.map((count, j) => {
          const label = herbs.words[i] + " ＋ " + herbs.words[j];
          if (j >= i) return { count: 0, text: "—", level: "missing", tip: "对角线及重复组合不适用" };
          return { count, label, values: [herbs.words[i], herbs.words[j]], text: count,
            level: level(count / maximum, [.25, .5, .75]), tip: label + " · " + count + " 条" };
        })),
      };
    },
  },
  mounted() {
    this.sequence = 0;
    this.refresh();
    this.stopObserving = observeCases(() => this.refresh());
    this.statusTimer = setInterval(this.refreshStatus, 15000);
    document.addEventListener("fullscreenchange", this.syncFullscreen);
  },
  beforeDestroy() {
    this.sequence++;
    this.stopObserving();
    clearInterval(this.statusTimer);
    document.removeEventListener("fullscreenchange", this.syncFullscreen);
  },
  methods: {
    assistantTargets() {
      return dashboardCharts.map(({selector,chartId,label})=>({element:this.$el.querySelector(selector),topic:chartId,label}));
    },
    async analyzeChart(chartId) {
      if (this.loading || !this.data || !this.assistantScope) return;
      const chart=dashboardCharts.find(item=>item.chartId===chartId);
      if (!chart) return;
      const context=JSON.parse(JSON.stringify({...this.assistantScope,chartId,dimension:chart.dimension}));
      if (this.fullscreen) await document.exitFullscreen();
      try { await startChartAnalysis(context, "分析「" + chart.label + "」"); }
      catch(error) { this.$message.error(this.errorMessage(error,"助手暂不可用，请重试")); }
    },
    flowChoice,
    format(value) { return value.toLocaleString("zh-CN"); },
    ranks(rows) { return rows.map(([label, count]) => ({ key: label, label, count, display: this.format(count) + " 条" })); },
    maxRank(rows) { return rows.length ? Math.max(1, rows[0].count) : 1; },
    activeValue(type) { return this.active && this.active.type === type ? this.active.values[0] : ""; },
    isActive(type, values) {
      return !!this.active && this.active.type === type && values.map(String).every((value, i) => value === this.active.values[i]);
    },
    async openList(){
      const filters = this.sex ? {sex:this.sex} : {};
      if(this.active) filters.chart={kind:this.active.type,parts:this.active.values.map(String),label:this.active.label};
      this.selection={versionId:this.data.progress.versionId, filters};
      if(this.fullscreen) await document.exitFullscreen();
      this.showList=true;
    },
    choose(item) {
      this.active = !item || this.isActive(item.type, item.values) ? null : item;
      this.refresh();
    },
    select(type, values, label) { this.choose({ type, values: values.map(String), label }); },
    setSex(sex) {
      if (sex === this.sex) return;
      this.sex = sex;
      this.refresh();
    },
    onScroll({target}) {
      if (!this.pageError && target.scrollHeight-target.scrollTop-target.clientHeight < 140) this.moreRecords();
    },
    async moreRecords() {
      const current = this.data, sequence = this.sequence;
      if (this.loading || this.paging || !current || !current.before || current.details.length >= current.count) return;
      this.paging = true;
      this.pageError = false;
      const params = new URLSearchParams(this.recordParams);
      params.set("before",current.before.join(","));
      try {
        const {data} = await http.get("/tcm/dashboard",{params,timeout:45000});
        if (sequence !== this.sequence) return;
        current.details.push(...data.details);
        current.before = data.before;
      } catch {
        if (sequence === this.sequence) this.pageError = true;
      } finally {
        if (sequence === this.sequence) this.paging = false;
      }
    },
    async refresh() {
      this.paging = this.pageError = false;
      const sequence = ++this.sequence;
      this.loading = true;
      const params = new URLSearchParams({ sex: this.sex });
      params.set("scroll","1");
      if (this.active) {
        params.set("filter", this.active.type);
        this.active.values.forEach(value => params.append("value", value));
      }
      try {
        const { data } = await http.get("/tcm/dashboard", { params, timeout: 45000 });
        if (sequence !== this.sequence) return;
        this.recordParams = params;
        this.assistantScope=freezeDashboardScope(data,params);
        if (this.$refs.records) this.$refs.records.scrollTop = 0;
        this.data = data;
        this.progress = data.progress;
        this.error = "";
      } catch (error) {
        if (sequence === this.sequence) {
          this.data = null;
          this.error = this.errorMessage(error, "暂时无法读取医案数据。");
        }
      } finally {
        if (sequence === this.sequence) this.loading = false;
      }
    },
    async refreshStatus() {
      try {
        const { data } = await http.get("/tcm/collection");
        if (this._isDestroyed) return;
        if (!this.progress || data.versionId !== this.progress.versionId) {
          if (!this.loading) this.refresh();
        } else this.progress = data;
      } catch (error) { /* Full dashboard requests show actionable errors. */ }
    },
    errorMessage(error, fallback) {
      return error.response && error.response.data && error.response.data.message || fallback;
    },
    syncFullscreen() { this.fullscreen = document.fullscreenElement === this.$refs.board; },
    async toggleFullscreen() {
      try {
        if (this.fullscreen) await document.exitFullscreen();
        else await this.$refs.board.requestFullscreen();
      } catch (error) { this.error = "当前浏览器无法进入全屏。"; }
    },
  },
};
</script>

<style scoped src="./tcm/board.css"></style>

<style scoped>
.insights .detail-scroll {max-height:clamp(228px,27vh,300px);scrollbar-width:thin;scrollbar-color:#539cd5 #102441}
.insights .detail-scroll thead th {position:sticky;top:0;background:var(--work-raised);z-index:1}
.insights .detail-scroll th:first-child {width:max(49px,16%)}
.insights .detail-scroll button {width:100%;padding:6px;color:var(--work-accent);background:var(--work-surface);border:none;cursor:pointer}
.findings {display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:6px}
.findings button {text-align:left;padding:9px;background:var(--work-raised);border:1px solid var(--work-line);border-radius:4px;color:var(--work-text);font-size:12px;cursor:pointer;box-shadow:var(--work-glint)}
.findings button:hover {border-color:#69edff}
.findings strong {display:block;color:var(--work-accent);font-size:clamp(15px,1.35vw,25px);margin:4px 0}
.insights .coverage-panel ::v-deep .ranks button {grid-template-columns: minmax(6em,auto) 1fr auto}
@media(max-width:560px){.findings{grid-template-columns:1fr}.insights .flow-panel{min-height:800px}}

.insights ::v-deep .panel-content header>span,.record-list{display:none}
.insights .toolbar {position:sticky;top:0;z-index:12;background:#173b60f5}
.insights .filter-group button[aria-pressed=true],.insights .active-filter{background:var(--work-accent);color:#102e50;border-color:var(--work-accent)}
.findings button[aria-pressed=true]{background:#236080;border-color:var(--work-accent)}
.findings button{display:flex;flex-direction:column;align-items:stretch;gap:3px}
.findings strong{font-size:clamp(16px,1.4vw,24px)}
.findings small{margin-top:auto;padding-top:5px;color:#88d9ff}
.compare{display:grid;grid-template-columns:5em 1fr 4em;align-items:center;font-size:11px}
.compare i{background:#304669;margin-right:4px}
.compare em{display:block;height:5px;background:#6af0df}
.compare+.compare em{background:#bfaaff}
.flow-content h2 small{display:inline-block;font-size:13px;color:#83e5ed}
.link-list>*{width:100%;display:grid;grid-template-columns:1.3fr 1.6fr 1fr 1fr;text-align:left;color:#b5d4ed;padding:5px;font-size:12px}
.link-list button{border:0;border-top:1px solid #305174;background:transparent;color:#edf6ff;cursor:pointer;overflow-wrap:anywhere}
.record-list b{color:#80dfed}
.insights .details-panel summary{list-style:none;position:relative;padding-right:16px}
.insights .details-panel summary::-webkit-details-marker{display:none}
.insights .details-panel summary:after{content:"";position:absolute;right:3px;top:7px;width:6px;height:6px;border:solid #83cdee;border-width:0 2px 2px 0;transform:rotate(45deg)}
.insights details[open]>summary:after{transform:rotate(225deg);top:10px}
.insights .details-panel summary small,.record-list span{display:block;color:#bfd5eb;margin-top:3px;font-weight:400}
.insights .detail-scroll{container-type:inline-size}
.insights .details-panel > .border-box-content > details{padding-inline:23px}
.insights .details-panel > .border-box-content > details > summary{font-size:clamp(17px,1.18vw,22px);border-bottom:1px solid var(--work-line);margin-bottom:6px}
.insights .details-panel > .border-box-content > details > summary small{display:inline-block;margin-left:8px}
.record-list details{padding:5px 2px;border-bottom:1px solid #325273;font-size:12px;overflow-wrap:anywhere}
.insights .detail-scroll tbody th{white-space:nowrap}
@media(max-width:480px){.record-list{display:block}.record-list+table{display:none}}
@container(max-width:300px){.record-list{display:block}.record-list+table{display:none}}
.insights ::v-deep button:focus-visible,.insights summary:focus-visible{outline:2px solid #8eefff;outline-offset:-2px}

.insights {--reading:clamp(13px,.87vw,16px);--caption:clamp(12px,.76vw,14px)}
.insights ::v-deep .panel-content{display:flex;flex-direction:column}
.insights ::v-deep .panel-content header{flex:none}
.insights ::v-deep .panel-content h2{font-size:clamp(17px,1.18vw,22px)}
.insights ::v-deep .panel-content header p,.insights .flow-content p,.insights .findings small,.insights .compare{font-size:var(--caption)}
.insights .findings button,.insights .link-list>*,.insights .details-panel summary{font-size:var(--reading)}
.insights .detail-scroll table,.insights .details-panel small{font-size:var(--caption)}
.insights .detail-scroll th:first-child{width:max(4.5em,16%)}
.insights .formula-panel .chart-root,.insights .radar-panel .chart-root{
  flex:1 0 210px;contain:size
}
.insights ::v-deep .ranks{display:flex;flex-direction:column;flex:1}
.insights ::v-deep .ranks button{flex:1;min-height:38px;max-height:62px;font-size:var(--reading)}
.insights ::v-deep .ranks strong{font-size:var(--caption)}
.insights ::v-deep .ranks .track{height:8px}
.insights .matrix-scroll{flex:1;display:grid}
.insights .heat-table,.insights .heat-table button{font-size:var(--reading)}
.insights .heat-table td,.insights .heat-table button{min-height:34px;height:100%}
.insights .heat-table td{height:auto}
.insights .heat-table th{height:32px}
@media(min-width:1081px) and (min-height:640px) {
  .board-shell {height:calc(100dvh - 60px);display:flex;flex-direction:column}
  .tcm-home:fullscreen .board-shell {height:calc(100dvh - 32px)}
  .board-grid {flex:1;min-height:0;grid-template-rows:repeat(3,minmax(0,1fr));gap:var(--gap)}
  .insights {--gap:clamp(6px,1vh,12px);--pad:clamp(10px,1.45vh,16px)}
  .insights ::v-deep .panel-content {padding:var(--pad)}
  .insights ::v-deep .panel-content header {align-items:center;padding:4px 7px}
  .insights ::v-deep .panel-content header div {display:flex;align-items:baseline;gap:8px}
  .insights ::v-deep .panel-content h2,.insights .details-panel > .border-box-content > details > summary {font-size:clamp(15px,1.9vh,21px)}
  .insights ::v-deep .ranks {min-height:0;margin-top:4px}
  .insights ::v-deep .ranks button {min-height:0;padding:0}
  .insights .formula-panel .chart-root,.insights .radar-panel .chart-root {flex:1;min-height:0}
  .insights .details-panel > .border-box-content > details {height:100%;padding:var(--pad) 18px 16px}
  .insights .details-panel > .border-box-content > details {position:relative}
  .insights .detail-scroll {position:absolute;inset:calc(var(--pad) + 38px) 18px 16px;max-height:none;overscroll-behavior:contain}
  .insights .coverage-panel ::v-deep .ranks {padding-right:20px}
  .insights .details-panel summary small {white-space:nowrap}
  .insights .flow-content {padding:var(--pad);gap:0}
  .insights .flow-chart {min-height:0;flex:1;contain:size;margin:0}
  .insights .flow-content header {margin-top:var(--gap);padding:0 0 4px}
  .insights .flow-content h2 {font-size:clamp(16px,2.15vh,24px)}
  .insights .flow-head {padding-top:3px}
  .insights .link-list>* {min-height:0;padding:2px 4px;font-size:var(--caption)}
  .insights .herb-panel {height:calc((100% - var(--pad) - 2 * var(--gap)) / 3);display:flex;flex-direction:column;margin-top:var(--gap)}
  .insights .herb-panel header {margin-top:0}
  .insights .findings button {padding:clamp(4px,.7vh,9px) 8px;gap:1px;font-size:var(--caption)}
  .insights .findings strong {font-size:clamp(16px,2.15vh,24px);margin:1px 0}
  .insights .findings small {padding-top:2px}
}
@media(min-width:1081px) and (min-height:640px) and (max-height:800px) {
  .insights .toolbar {padding:3px 0 5px}
  .insights .findings small {display:none}
  .insights .radar-panel .chart-root {margin-top:2px}
  .insights .herb-panel {min-height:162px}
  .insights .findings button {font-size:12px}
  .insights .details-panel > .border-box-content > details > summary small {font-size:11px}
  .insights .link-list>* {padding:1px 4px}
  .insights .compare {grid-template-columns:4.5em 1fr 4em}
}
@media(min-width:1081px) and (min-height:640px) and (max-height:700px) {
  .insights .findings button {padding:3px 5px}
  .insights .flow-head {display:none}
  .insights .flow-content header {padding-bottom:2px}
}
@media(max-width:560px){.insights .flow-panel{min-height:0}}
</style>
