<template>
  <section class="ui-card picker">
    <header class="ui-ch">
      <h2>选择不适部位</h2>
      <div class="r">
        <label class="boundary"><input type="checkbox" v-model="borders" @change="toggleBorders">分区虚线</label>
        <button type="button" class="ui-btn ghost sm" @click="reset">重置视角</button>
        <slot />
      </div>
    </header>
    <div class="stage">
      <canvas ref="body" aria-label="人体模型，拖动旋转，滚轮缩放。也可使用下方部位菜单。" />
      <div v-if="ready && !group" class="shortcuts">
        <button v-for="name in shortcuts" :key="name" type="button" @click="choose(name)">{{ name }}</button>
      </div>
      <button v-if="ready && group" type="button" class="back" @click="reset">‹ 全身</button>
      <div class="angles" v-if="ready">
        <button v-for="(name, index) in angles" :key="name" type="button" @click="rotate(index)">{{ name }}</button>
      </div>
      <div v-if="!ready" class="loading">{{ failed ? "人体加载失败" : "正在加载人体…" }}</div>
      <span v-if="hint" class="pin" :style="{ left: hint.x + 'px', top: hint.y + 'px' }">
        <span class="hint" :class="{ flip: hint.flip, below: hint.y < 42 }">{{ hint.name }}</span>
      </span>
    </div>
    <div class="selectors">
      <select class="ui-field" aria-label="选择部位" :value="group" @change="choose($event.target.value)">
        <option value="">全身</option>
        <option v-for="name in groups" :key="name">{{ name }}</option>
      </select>
      <div v-if="side" class="ui-seg">
        <button v-for="s in ['左','右']" :key="s" type="button" :aria-pressed="String(s === side)" @click="choose(group, s)">{{ s }}侧</button>
      </div>
    </div>
    <div class="ui-chips parts" v-if="group">
      <button type="button" class="ui-chip" @click="insert(side + group)">整个{{ side + group }}</button>
      <button v-for="name in details" :key="name" type="button" class="ui-chip" @click="insert(name)"
        @mouseenter="mark(name)" @mouseleave="mark('')" :aria-pressed="String(selected === name)">{{ name }}</button>
    </div>
    <p class="ui-note tip">拖动旋转、滚轮缩放；点击身体部位会把部位名插入症状描述。</p>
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
/* 舞台是 3D 视窗：日间/夜间都保持深色，用主题的青灰色替代原来的深蓝。 */
.picker { display: flex; flex-direction: column; gap: 12px; }
.picker .ui-ch { margin-bottom: 0; }
.boundary { display: inline-flex; align-items: center; gap: 6px; color: var(--text2); font-size: 12.5px; cursor: pointer; }
.boundary input { accent-color: var(--accent); margin: 0; }
.stage {
  --stage-ink: #E6EEF2; --stage-chip: #0F1A21B8; --stage-line: #FFFFFF2E; --stage-accent: #5FD3E0;
  position: relative; flex: 1; min-height: clamp(360px, 51vh, 620px); border-radius: 12px; overflow: hidden;
  background: radial-gradient(ellipse at 50% 42%, #24414F, #101B22 76%);
  box-shadow: inset 0 0 0 1px var(--line2);
}
canvas { position: absolute; inset: 0; display: block; width: 100%; height: 100%; cursor: grab; touch-action: none; }
.angles, .shortcuts { position: absolute; top: 12px; right: 12px; display: grid; gap: 6px; }
.shortcuts { left: 12px; right: auto; top: 50%; transform: translateY(-50%); }
.stage button {
  padding: 5px 11px; border: 1px solid var(--stage-line); border-radius: 8px; background: var(--stage-chip);
  color: var(--stage-ink); font: 500 13px var(--sans); cursor: pointer; backdrop-filter: blur(6px);
}
.stage button:hover { border-color: var(--stage-accent); color: #fff; }
.back { position: absolute; left: 12px; top: 12px; }
.hint, .loading {
  position: absolute; top: 12px; left: 12px; padding: 6px 12px; border-radius: 8px; pointer-events: none;
  background: #0B1418EB; color: var(--stage-accent); font-size: 13px;
}
.pin {
  position: absolute; pointer-events: none; width: 7px; height: 7px; border: 2px solid white;
  border-radius: 50%; background: #109594; transform: translate(-50%, -50%);
}
.hint { white-space: nowrap; left: 20px; top: -34px; padding: 4px 9px; border: 1px solid #86E6F2; font-size: 14px; }
.hint::before {
  content: ""; position: absolute; width: 20px; height: 1px; background: #BDFAFF;
  right: 100%; top: 100%; transform: rotate(-32deg); transform-origin: right;
}
.hint.flip { left: auto; right: 20px; }
.hint.flip::before { right: auto; left: 100%; transform: rotate(32deg); transform-origin: left; }
.hint.below { top: 14px; }
.hint.below::before { top: 0; transform: rotate(32deg); }
.hint.flip.below::before { transform: rotate(-32deg); }
.loading { top: 45%; left: 10%; right: 10%; text-align: center; }
.selectors { display: flex; align-items: center; gap: 10px; }
.selectors select { flex: 1; }
.parts { gap: 6px; }
.tip { margin-top: auto; }
@media (max-width: 500px) {
  .stage button { padding: 5px; font-size: 12px; }
  .angles { right: 4px; }
  .shortcuts { left: 4px; }
}
</style>
