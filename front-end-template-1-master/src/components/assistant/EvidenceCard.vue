<template>
  <section class="tcm-evidence">
    <header><strong>{{ context.dimension === 'ageBand' && result.mode !== 'chart' ? '年龄分布' : result.label || '统计证据' }}</strong><span>{{ version }}</span></header>
    <p class="evidence-scope">{{ evidence.scope || '全部医案' }}<template v-if="context.item"> · {{ context.item.value }}</template></p>
    <div v-if="!compared" class="evidence-metrics"><span><strong>{{ result.total.toLocaleString() }}</strong> 条医案</span><span v-if="coverage != null" class="evidence-valid">有效记录 <b>{{ coverage.toLocaleString() }}</b> 条</span></div>
    <div v-else class="evidence-metrics"><span>{{ result.mode === 'changes' ? '前' : 'A组' }} <strong>{{ result.a.total.toLocaleString() }}</strong> 条</span><span>{{ result.mode === 'changes' ? '后' : 'B组' }} <strong>{{ result.b.total.toLocaleString() }}</strong> 条</span><span v-if="result.added">新增 {{ result.added.total }} 条</span></div>
    <EvidenceDistribution v-if="!compared && result.mode !== 'chart'" :items="result.items" :total="result.total" :label="result.label" :dimension="context.dimension" />
    <div v-else class="evidence-table-scroll">
      <table v-if="result.mode === 'chart'"><thead><tr><th v-for="column in result.columns" :key="column">{{ column }}</th></tr></thead><tbody><tr v-for="(row,index) in result.rows" :key="index"><td v-for="(cell,col) in row" :key="col">{{ cell == null ? '—' : cell }}</td></tr></tbody></table>
      <table v-else>
        <thead><tr><th>{{ result.label }}</th><template v-if="compared"><th>{{ result.mode === 'changes' ? '前' : 'A组' }}条数 / 占比</th><th>{{ result.mode === 'changes' ? '后' : 'B组' }}条数 / 占比</th></template><template v-else><th>医案条数</th><th>组内占比</th></template></tr></thead>
        <tbody><tr v-for="item in result.items" :key="String(item.value)"><th>{{ item.name }}</th><template v-if="compared"><td>{{ item.a }} / {{ pct(item.a,result.a.total) }}</td><td>{{ item.b }} / {{ pct(item.b,result.b.total) }}</td></template><template v-else><td>{{ item.count }}</td><td>{{ pct(item.count,result.total) }}</td></template></tr></tbody>
      </table>
    </div>
    <p v-if="result.mode === 'chart' ? !result.rows.length : !result.items.length" class="evidence-scope">当前范围没有可统计的分类记录。</p>
    <p class="evidence-note">{{ note }}</p>
    <footer><button @click="$emit('followup')" :disabled="busy">追问这张卡片</button><template v-if="result.mode === 'compare'"><button @click="openDetails('groupA')">核对A组医案</button><button @click="openDetails('groupB')">核对B组医案</button></template><button v-else @click="openDetails(null)">{{ result.mode === 'changes' ? '核对区间新增' : '核对医案' }}</button><button v-if="latestVersionId > context.versionId" @click="$emit('refresh')" :disabled="busy">已有新版本，重新分析</button></footer>
    <el-dialog v-if="detailsOpen" :visible.sync="detailsOpen" title="对应医案" custom-class="course-dialog" append-to-body>
      <CaseList :scope="detailScope" />
    </el-dialog>
  </section>
</template>
<script>
import {pct} from '../../api/tcm';
import EvidenceDistribution from './EvidenceDistribution.vue';
export default {
  name:'EvidenceCard',
  components:{EvidenceDistribution,CaseList:()=>import('../CaseList.vue')},
  props:{evidence:{type:Object,required:true},latestVersionId:Number,busy:Boolean},
  data:()=>({detailsOpen:false,detailGroup:null}),
  computed:{
    result(){return this.evidence.result;},context(){return this.evidence.context;},
    compared(){return !!this.result.a;},
    coverage(){return this.result.coverage?.[this.context.dimension==='ageBand'?'age':this.context.dimension];},
    note(){
      if(this.result.note) return this.result.note;
      if(this.compared) return '前后版本或两组分别以各自全部医案为分母，未记录项目不纳入排行。';
      if(['symptom','herb'].includes(this.context.dimension)) return '分母为各组全部医案；同案可命中多项，占比合计可能超过100%。';
      if(this.context.dimension==='ageBand' && this.coverage!=null) return '占比以全部所选医案为分母；'+(this.result.total-this.coverage)+'条年龄缺失记录未进入年龄段。';
      return '占比以各组全部医案为分母，未记录的项目不纳入分类排行。';
    },
    version(){return this.context.afterVersionId ? `V${this.context.afterVersionId} → V${this.context.versionId}` : `V${this.context.versionId}`;},
    detailScope(){const {versionId,afterVersionId,filters,item}=this.context;return {versionId,afterVersionId,filters:{...filters,...(this.context[this.detailGroup] || {})},item};}
  },methods:{pct,openDetails(group){this.detailGroup=group;this.detailsOpen=true;}}
};
</script>
<style scoped>
.tcm-evidence { margin-top:20px; padding:18px 20px 12px; border:1px solid #274565; border-radius:10px; background:#0c203b; font-size:12px; color:#cfdfec; line-height:1.65; }
.tcm-evidence header { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.tcm-evidence header strong { font-size:14px; font-weight:600; color:#e0edfc; }
.tcm-evidence header>span { color:#8aaed5; font-size:10px; background:#152e4f; border-radius:4px; padding:2px 6px; }
.evidence-scope { margin:5px 0 0; color:#879fba; font-size:11px; }
.evidence-metrics { display:flex; align-items:baseline; flex-wrap:wrap; gap:20px; margin:16px 0 18px; color:#97b0cd; font-size:11px; }
.evidence-metrics strong { color:#e9f3ff; font-size:21px; font-weight:500; margin-right:4px; line-height:1.2; font-variant-numeric:tabular-nums; }
.evidence-valid { margin-left:auto; }.evidence-valid b { font-weight:500; color:#b9cee5; }
.evidence-table-scroll { overflow:auto; max-width:100%; margin:8px 0 12px; }
table { width:100%; border-collapse:collapse; text-align:left; font-variant-numeric:tabular-nums; }
th,td { padding:9px 10px; border-bottom:1px solid #223c59; font-size:12px; }
thead { color:#8db5e2; background:#102947; }thead th { font-size:11px; font-weight:500; }tbody th {font-weight:400}td {white-space:nowrap}
.evidence-note { margin:14px 0 0; font-size:10px; line-height:1.6; color:#8ca5c0; }
.tcm-evidence footer { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-top:10px; padding-top:8px; border-top:1px solid #213b57; }
.tcm-evidence button { background:none; color:#a6c9f0; border:0; border-radius:5px; padding:5px 7px; min-height:28px; cursor:pointer; font-size:11px; }
.tcm-evidence button:first-child { padding-left:0; }.tcm-evidence button:hover:enabled { color:#d5e9ff; background:#17385a; }.tcm-evidence button:disabled { opacity:.5; }
@media(max-width:600px){.tcm-evidence{padding:14px 12px 10px}.evidence-metrics{gap:10px}.evidence-valid{margin-left:0}}
</style>
