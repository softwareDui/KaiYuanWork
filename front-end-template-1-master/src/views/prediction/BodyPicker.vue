<template>
  <section class="box picker">
    <div class="split">
      <h3>选择不适部位</h3>
      <label class="boundary"><input type="checkbox" v-model="borders" @change="toggleBorders">分区虚线</label>
      <button class="link" @click="reset">重置视角</button>
    </div>
    <div class="stage">
      <canvas ref="body" aria-label="人体模型，拖动旋转，滚轮缩放。也可使用下方部位菜单。" />
      <div v-if="ready && !group" class="shortcuts">
        <button v-for="name in shortcuts" :key="name" @click="choose(name)">{{ name }}</button>
      </div>
      <button v-if="ready && group" class="back" @click="reset">‹ 全身</button>
      <div class="angles" v-if="ready">
        <button v-for="(name, index) in angles" :key="name" @click="rotate(index)">{{ name }}</button>
      </div>
      <div v-if="!ready" class="loading">{{ failed ? "人体加载失败" : "正在加载人体…" }}</div>
      <span v-if="hint" class="pin" :style="{ left: hint.x + 'px', top: hint.y + 'px' }">
        <span class="hint" :class="{ flip: hint.flip, below: hint.y < 42 }">{{ hint.name }}</span>
      </span>
    </div>
    <div class="split selectors">
      <select aria-label="选择部位" :value="group" @change="choose($event.target.value)">
        <option value="">全身</option>
        <option v-for="name in groups" :key="name">{{ name }}</option>
      </select>
      <template v-if="side">
        <button v-for="s in ['左','右']" :key="s" :aria-pressed="s === side" @click="choose(group, s)">{{ s }}侧</button>
      </template>
    </div>
    <div class="parts" v-if="group">
      <button @click="insert(side + group)">整个{{ side + group }}</button>
      <button v-for="name in details" :key="name" @click="insert(name)"
        @mouseenter="mark(name)" @mouseleave="mark('')" :aria-pressed="selected === name">{{ name }}</button>
    </div>
  </section>
</template>
<script>
import { regions, paired, choices } from "./regions";
export default {
  data: () => ({
    group: "", side: "", selected: "", hint: null, ready: false, failed: false, borders: true,
    groups: Object.keys(regions), angles: ["正面", "左侧", "背面", "右侧"],
    shortcuts: ["头面", "颈部", "胸部", "腹部", "腰臀", "膝部"],
  }),
  computed: {
    details() { return choices(this.group, this.side); },
  },
  async mounted() {
    try {
      const { createViewer } = await import("./viewer");
      if (!this.$refs.body) return;
      this.viewer = await createViewer(this.$refs.body, this.pick, hint => {
        this.hint = hint && { ...hint, flip: hint.x > this.$refs.body.clientWidth / 2 };
      });
      this.ready = !!this.viewer;
      this.toggleBorders();
      if (this.ready && this.group) this.choose(this.group, this.side);
    } catch (error) {
      this.failed = true;
      console.warn("人体模型加载失败", error);
    }
  },
  beforeDestroy() { if (this.viewer) this.viewer.dispose(); },
  methods: {
    toggleBorders() { if (this.viewer) this.viewer.showBorders(this.borders); },
    mark(name) { if (this.viewer) this.viewer.mark(name); },
    reset() { this.choose(""); },
    rotate(index) { this.viewer.frame(this.side + this.group, index * Math.PI / 2); },
    choose(group, side, preserveAngle = false) {
      this.group = group;
      this.side = paired.has(group) ? side || "左" : "";
      this.hint = null;
      this.selected = "";
      const angle = ["腰臀", "背部"].includes(group) ? Math.PI : 0;
      if (this.viewer) this.viewer.frame(this.side + group, preserveAngle ? undefined : angle);
    },
    pick(zone) {
      if (zone.area === this.side + this.group) this.insert(zone.detail, zone.point);
      else {
        this.choose(zone.group, zone.side, true);
        this.viewer.mark(zone.area, zone.point, true);
      }
    },
    insert(name, point) {
      this.selected = name;
      if (this.viewer) this.viewer.mark(name, point, true);
      this.$emit("insert", name);
    },
  },
};
</script>
<style scoped>
.picker .split {display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.picker h3 {margin:0;font-size:17px}
.picker .boundary {color:var(--muted);font-size:13px;margin-block:0}
.picker .link {color:var(--accent);border:none;background:none;cursor:pointer}
.picker button:not(.link), .picker select {background:#0a2744d9;color:#d4f3ff;border:1px solid #5fbed266;border-radius:6px;cursor:pointer}
.picker button:hover {border-color:var(--accent)}
.picker { display:flex; flex-direction:column; gap:14px; }
.stage { position:relative; background:radial-gradient(ellipse at center,#215583,#102e50 75%); border-radius:10px; overflow:hidden; }
canvas { display:block; width:100%; height:clamp(370px,53vh,600px); cursor:grab; touch-action:none; }
.angles, .shortcuts { position:absolute; top:12px; right:12px; display:grid; gap:6px; }
.shortcuts { left:12px; right:auto; top:50%; transform:translateY(-50%); }
.picker .shortcuts button { padding:5px 9px; background:#123859b8; color:var(--muted); }
.back { position:absolute; left:12px; top:12px; }
.picker button:not(.link), .picker select { font-size:14px; padding:6px 12px; }
.picker button[aria-pressed=true] { background:#135165; border-color:var(--accent); }
.hint,.loading { position:absolute; top:12px; left:12px; background:#092945ed; padding:6px 12px; border-radius:6px; color:var(--accent); pointer-events:none; }
.boundary { margin-left:auto; cursor:pointer; }
.boundary input { accent-color:var(--accent); }
.pin { position:absolute; pointer-events:none; width:7px; height:7px; border:2px solid white;
  border-radius:50%; background:#109594; transform:translate(-50%,-50%); }
.hint { white-space:nowrap; left:20px; top:-34px; padding:4px 9px; border:1px solid #86e6f2; font-size:14px; }
.hint::before { content:""; position:absolute; width:20px; height:1px; background:#bdfaff;
  right:100%; top:100%; transform:rotate(-32deg); transform-origin:right; }
.hint.flip { left:auto; right:20px; }
.hint.flip::before { right:auto; left:100%; transform:rotate(32deg); transform-origin:left; }
.hint.below { top:14px; }
.hint.below::before { top:0; transform:rotate(32deg); }
.hint.flip.below::before { transform:rotate(-32deg); }
.loading { top:45%; left:10%; right:10%; text-align:center; }
@media (max-width: 500px) {
  .picker .angles button, .picker .shortcuts button { padding:5px; font-size:12px; }
  .angles { right:4px; }
  .shortcuts { left:4px; }
}
.selectors { justify-content:flex-start; }
.selectors select { flex:1; }
.parts { display:flex; gap:6px; flex-wrap:wrap; }
</style>
