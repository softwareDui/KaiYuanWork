<template>
  <div class="evidence-distribution">
    <div class="distribution-head"><span>{{ label }}<template v-if="ordered.length>6 && !expanded"> · 前6项</template></span><span>医案条数 / 组内占比</span></div>
    <div v-for="item in visible" :key="String(item.value)" class="distribution-row">
      <span class="distribution-label" :title="item.name">{{ item.name }}</span>
      <div class="distribution-track" aria-hidden="true" title="条形长度比较医案条数"><i :style="{width:width(item.count)}"></i></div>
      <span class="distribution-value"><strong>{{ item.count.toLocaleString() }}</strong><span>{{ pct(item.count,total) }}</span></span>
    </div>
    <button v-if="ordered.length>6" class="distribution-expand" :aria-expanded="expanded" @click="expanded=!expanded">{{ expanded ? '收起列表' : '查看全部 '+ordered.length+' 项' }}</button>
  </div>
</template>
<script>
import {pct} from '../../api/tcm';
export default {
  props:{items:{type:Array,required:true},total:{type:Number,required:true},label:String,dimension:String},
  data:()=>({expanded:false}),
  computed:{ordered(){return this.dimension==='ageBand' ? [...this.items].sort((a,b)=>a.value-b.value) : this.items;},visible(){return this.expanded ? this.ordered : this.ordered.slice(0,6);}},
  methods:{pct,width(count){const maximum=Math.max(1,...this.ordered.map(item=>item.count));return (100*count/maximum)+'%';}}
};
</script>
<style scoped>
.distribution-head{display:flex;justify-content:space-between;gap:12px;color: var(--muted);font-size:11px;margin-bottom:8px}
.distribution-row{display:grid;grid-template-columns:minmax(72px,1.1fr) minmax(48px,2fr) 102px;align-items:center;gap:16px;min-height:36px}
.distribution-label{font-size:12px;color: var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.distribution-track{height:5px;border-radius:4px;background: var(--inset);overflow:hidden}
.distribution-track i{display:block;height:100%;border-radius:4px;background: linear-gradient(180deg, var(--accent-hi), var(--accent))}
.distribution-value{display:flex;justify-content:flex-end;align-items:baseline;gap:12px;font-variant-numeric:tabular-nums}
.distribution-value strong{font-size:13px;font-weight:500;color: var(--text)}.distribution-value>span{width:48px;text-align:right;font-size:11px;color: var(--muted)}
.distribution-expand{display:block;margin:6px auto 0;border:0;background:none;padding:4px 8px;color: var(--muted);font-size:11px;cursor:pointer}
@media(max-width:600px){.distribution-row{grid-template-columns:minmax(68px,1fr) minmax(32px,1fr) 86px;gap:8px}.distribution-value{gap:6px}}
</style>
