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
          <strong>{{ selected ? selected.label : "选择图表" }}</strong>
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
  color: var(--text);
  background: var(--popover);
  border: 1px solid var(--line2);
  border-radius: 50%;
  box-shadow: none;
  cursor: pointer;
  transition: background 160ms ease, border-color 160ms ease;
}
.floating-assistant svg { width: 23px; height: 23px; }
.floating-assistant:hover { background: var(--inset); border-color: var(--line2); }
.floating-assistant:focus-visible { outline: 2px solid var(--line2); outline-offset: 3px; }
@media (prefers-reduced-motion: reduce) { .floating-assistant { transition: none; } }
.floating-assistant:disabled {
  opacity: 0.5;
  cursor: wait;
}
.selection-layer {
  user-select: none;
  position: fixed;
  inset: 0;
  background: var(--overlay);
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
  background: var(--popover);
  border: 1px solid var(--line2);
  border-radius: 12px;
  color: var(--text);
  box-shadow: none;
  cursor: default;
  max-width: calc(100vw - 24px);
  box-sizing: border-box;
}
.selection-tool-icon { width: 24px; height: 24px; flex: none; color: var(--accent-text); }
.selection-instructions { min-width: 0; flex: 1; }
.selection-toolbar strong { font-size: 16px; font-weight: 600; line-height: 1.5; color: var(--text); }
.selection-toolbar strong,
.selection-toolbar span {
  display: block;
  white-space: nowrap;
}
.selection-toolbar span {
  font-size: 11px;
  font-weight: 400;
  line-height: 1.5;
  color: var(--muted);
  margin-top: 3px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.selection-toolbar button {
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.5;
  border: 1px solid var(--line2);
  background: var(--inset);
  color: var(--text);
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
  border: 1px solid var(--line2);
  border-radius: 6px;
  background: var(--glass);
  box-shadow: none;
  color: var(--text);
  font-size: 12px;
  font-weight: 500;
}
.analyze-selection svg { width: 15px; height: 15px; flex: none; }
.selection-toolbar .analyze-selection:hover:enabled { background: var(--info); border-color: var(--line2); }
.selection-toolbar .analyze-selection:active:enabled { background: var(--inset); box-shadow: none; }
.selection-toolbar .analyze-selection:disabled { background: var(--inset); border-color: var(--line2); color: var(--muted); opacity: 1; box-shadow: none; }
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
  color: var(--text2);
  font-size: 26px;
  line-height: 1;
}
.selection-toolbar .selection-close:hover {
  background: var(--inset);
  color: var(--text);
}
.selection-toolbar button:focus-visible {
  outline: 2px solid var(--line2);
  outline-offset: 3px;
}
.chart-target {
  position: absolute;
  background: var(--info-soft);
  border: 2px dashed var(--line2);
  border-radius: 8px;
  cursor: pointer;
  box-sizing: border-box;
}
.chart-target span {
  position: absolute;
  top: 6px;
  left: 8px;
  background: var(--popover);
  color: var(--text);
  padding: 6px 10px;
  border-radius: 5px;
  font-size: 12px;
}
.chart-target.selected {
  border: 3px solid var(--line2);
  background: var(--info-soft);
}
.selection-rect {
  position: absolute;
  border: 1px solid var(--line2);
  background: var(--info-soft);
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
