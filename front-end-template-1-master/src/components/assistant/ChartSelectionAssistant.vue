<template>
  <div class="chart-assistant">
    <button
      v-if="!active"
      class="floating-assistant"
      :disabled="loading"
      @click="open"
      aria-label="打开助手并框选图表"
      title="图表助手"
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 18 3 21V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3H7Z"/><path d="M8 13V9m4 4V7m4 6v-3"/></svg>
    </button>
    <div
      v-if="active"
      class="selection-layer"
      @pointerdown.prevent="begin"
      @dragstart.prevent
      @pointermove="move"
      @pointerup="finish"
      @pointercancel="dragging = false"
    >
      <div class="selection-toolbar" @pointerdown.stop>
        <svg class="selection-tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5M8 8h8v8H8Z"/></svg>
        <div class="selection-instructions">
          <strong>选择要分析的图表</strong
          ><span>{{
            selected ? selected.label : "拖动框选，或点击高亮图表"
          }}</span>
        </div>
        <button class="analyze-selection" :disabled="!selected || loading" @click="analyze">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M4 15V9m6 6V4m6 11V7"/></svg>
          分析所选图表</button
        ><button class="selection-close" @click="close" aria-label="退出图表框选" title="退出图表框选">×</button>
      </div>
      <button
        v-for="(target, index) in boxes"
        :key="target.topic + index"
        class="chart-target"
        :class="{ selected: selected === target }"
        :style="rectStyle(target.rect)"
        @click.stop="selected = target"
      >
        <span>{{ target.label }}</span>
      </button>
      <div
        v-if="dragging"
        class="selection-rect"
        :style="rectStyle(selection)"
      ></div>
    </div>
  </div>
</template>
<script>
import { pickChart } from "../../utils/chartSelection.mjs";
export default {
  props: { loading: Boolean, getTargets: { type: Function, required: true } },
  data: () => ({
    active: false,
    boxes: [],
    selected: null,
    dragging: false,
    start: null,
    end: null,
  }),
  computed: {
    selection() {
      return {
        left: Math.min(this.start.x, this.end.x),
        top: Math.min(this.start.y, this.end.y),
        width: Math.abs(this.start.x - this.end.x),
        height: Math.abs(this.start.y - this.end.y),
      };
    },
  },
  mounted() {
    window.addEventListener("keydown", this.key);
    window.addEventListener("resize", this.onViewportResize);
    window.addEventListener("scroll", this.onPageScroll, true);
  },
  beforeDestroy() {
    window.removeEventListener("keydown", this.key);
    window.removeEventListener("resize", this.onViewportResize);
    window.removeEventListener("scroll", this.onPageScroll, true);
  },
  watch: {
    loading(value) {
      if (value) this.close();
    },
  },
  methods: {
    open() {
      this.active = true;
      this.selected = null;
      this.refreshTargets();
    },
    onPageScroll(event) {
      if (this.active && (event.target === document || event.target === window)) this.refreshTargets();
    },
    onViewportResize() {
      if (this.active) {
        this.dragging = false;
        this.refreshTargets();
      }
    },
    refreshTargets() {
      const selectedTopic = this.selected && this.selected.topic;
      this.boxes = this.getTargets()
        .filter((t) => t.element)
        .map((t) => {
          const original = t.element.getBoundingClientRect();
          const left = Math.max(0, original.left), top = Math.max(0, original.top);
          const right = Math.min(window.innerWidth, original.right), bottom = Math.min(window.innerHeight, original.bottom);
          return {...t, rect:{left,top,right,bottom,width:right-left,height:bottom-top}};
        })
        .filter(
          (t) =>
            t.rect.width > 0 && t.rect.height > 0 &&
            t.rect.bottom > 0 &&
            t.rect.top < window.innerHeight
        );
      this.selected = this.boxes.find(target=>target.topic===selectedTopic) || null;
    },
    close() {
      this.active = false;
      this.dragging = false;
    },
    key(event) {
      if (event.key === "Escape") this.close();
    },
    rectStyle(r) {
      return {
        left: r.left + "px",
        top: r.top + "px",
        width: r.width + "px",
        height: r.height + "px",
      };
    },
    begin(event) {
      if (event.button !== 0) return;
      this.start = this.end = { x: event.clientX, y: event.clientY };
      this.dragging = true;
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    move(event) {
      if (this.dragging) this.end = { x: event.clientX, y: event.clientY };
    },
    finish(event) {
      if (!this.dragging) return;
      this.move(event);
      this.selected = pickChart(this.selection, this.boxes);
      this.dragging = false;
    },
    analyze() {
      if (this.selected && !this.loading) {
        const topic = this.selected.topic;
        this.close();
        this.$emit("analyze", topic);
      }
    },
  },
};
</script>
<style scoped>
.floating-assistant {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 1900;
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  padding: 0;
  color: #d9ecff;
  background: #17447b;
  border: 1px solid #5794d9;
  border-radius: 50%;
  box-shadow: 0 4px 16px #020b2280;
  cursor: pointer;
  transition: background 160ms ease, border-color 160ms ease;
}
.floating-assistant svg { width: 23px; height: 23px; }
.floating-assistant:hover { background: #245e9f; border-color: #93c5ff; }
.floating-assistant:focus-visible { outline: 2px solid #a4d1ff; outline-offset: 3px; }
@media (prefers-reduced-motion: reduce) { .floating-assistant { transition: none; } }
.floating-assistant:disabled {
  opacity: 0.5;
  cursor: wait;
}
.selection-layer {
  user-select: none;
  position: fixed;
  inset: 0;
  background: #020a1e99;
  z-index: 2000;
  touch-action: none;
  cursor: crosshair;
}
.selection-toolbar {
  position: absolute;
  top: 20px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  background: #10233e;
  border: 1px solid #547798;
  border-radius: 12px;
  color: #f0f8ff;
  box-shadow: 0 8px 30px #0007;
  cursor: default;
  max-width: calc(100vw - 24px);
  box-sizing: border-box;
}
.selection-tool-icon { width: 24px; height: 24px; flex: none; color: #8ebfff; }
.selection-instructions { min-width: 0; flex: 1; }
.selection-toolbar strong { font-size: 16px; font-weight: 600; line-height: 1.5; color: #edf5ff; }
.selection-toolbar strong,
.selection-toolbar span {
  display: block;
  white-space: nowrap;
}
.selection-toolbar span {
  font-size: 11px;
  font-weight: 400;
  line-height: 1.5;
  color: #92acc8;
  margin-top: 3px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.selection-toolbar button {
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.5;
  border: 1px solid #537897;
  background: #193c56;
  color: #cceff5;
  border-radius: 7px;
  white-space: nowrap;
  cursor: pointer;
}
.selection-toolbar button:disabled {
  opacity: 0.4;
  cursor: default;
}
.selection-toolbar .analyze-selection {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 34px;
  padding: 7px 12px;
  border: 1px solid #4d86c9;
  border-radius: 6px;
  background: linear-gradient(180deg, #3275bf, #265d9e);
  box-shadow: inset 0 1px #b1d7ff26;
  color: #f0f7ff;
  font-size: 12px;
  font-weight: 500;
}
.analyze-selection svg { width: 15px; height: 15px; flex: none; }
.selection-toolbar .analyze-selection:hover:enabled { background: #367fcd; border-color: #79b5f4; }
.selection-toolbar .analyze-selection:active:enabled { background: #24558e; box-shadow: none; }
.selection-toolbar .analyze-selection:disabled { background: #1c3658; border-color: #314e70; color: #839ab6; opacity: 1; box-shadow: none; }
.selection-toolbar .selection-close {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 0;
  background: transparent;
  color: #acc7dd;
  font-size: 26px;
  line-height: 1;
}
.selection-toolbar .selection-close:hover {
  background: #193c56;
  color: #f0f8ff;
}
.selection-toolbar button:focus-visible {
  outline: 2px solid #8fc4ff;
  outline-offset: 3px;
}
.chart-target {
  position: absolute;
  background: #68a6ff10;
  border: 2px dashed #7ba7c8;
  border-radius: 8px;
  cursor: pointer;
  box-sizing: border-box;
}
.chart-target span {
  position: absolute;
  top: 6px;
  left: 8px;
  background: #10233e;
  color: #e1f7ff;
  padding: 6px 10px;
  border-radius: 5px;
  font-size: 12px;
}
.chart-target.selected {
  border: 3px solid #6caeff;
  background: #6caeff20;
}
.selection-rect {
  position: absolute;
  border: 1px solid #acd3ff;
  background: #6caeff22;
  pointer-events: none;
}
@media (max-width: 600px) {
  .selection-toolbar {
    flex-wrap: wrap;
    gap: 8px;
    width: calc(100vw - 24px);
    top: 12px;
  }
  .selection-instructions { flex-basis: calc(100% - 40px); }
  .selection-toolbar strong { font-size: 14px; }
  .floating-assistant {
    right: 16px;
    bottom: 16px;
    padding: 0;
  }
}
</style>
