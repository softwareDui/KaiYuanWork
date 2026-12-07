<template>
  <div class="chart-assistant">
    <button
      v-if="!active"
      class="floating-assistant"
      :disabled="loading"
      @click="open"
      aria-label="打开助手并框选图表"
    >
      <span class="assistant-symbol">✦</span
      ><span>图表助手<small>框选 · 分析</small></span>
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
        <div>
          <strong>选择要分析的图表</strong
          ><span>{{
            selected ? selected.label : "拖动框选，或点击高亮图表"
          }}</span>
        </div>
        <button :disabled="!selected || loading" @click="analyze">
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
    window.addEventListener("resize", this.close);
    window.addEventListener("scroll", this.close, true);
  },
  beforeDestroy() {
    window.removeEventListener("keydown", this.key);
    window.removeEventListener("resize", this.close);
    window.removeEventListener("scroll", this.close, true);
  },
  watch: {
    loading(value) {
      if (value) this.close();
    },
  },
  methods: {
    open() {
      this.boxes = this.getTargets()
        .filter((t) => t.element)
        .map((t) => ({ ...t, rect: t.element.getBoundingClientRect() }))
        .filter(
          (t) =>
            t.rect.width > 0 &&
            t.rect.bottom > 0 &&
            t.rect.top < window.innerHeight
        );
      this.active = true;
      this.selected = null;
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
  right: 28px;
  bottom: 28px;
  z-index: 1900;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 20px;
  color: #effaff;
  background: #143756;
  border: 1px solid #57d4df;
  border-radius: 16px;
  box-shadow: 0 8px 28px #0008;
  cursor: pointer;
  text-align: left;
  font-weight: 600;
}
.floating-assistant small {
  display: block;
  font-size: 11px;
  color: #9bc3d9;
  margin-top: 4px;
  font-weight: 400;
}
.assistant-symbol {
  font-size: 30px;
  color: #80e3e6;
}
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
  gap: 16px;
  padding: 16px 20px;
  background: #10233e;
  border: 1px solid #547798;
  border-radius: 12px;
  color: #f0f8ff;
  box-shadow: 0 8px 30px #0007;
  cursor: default;
  max-width: calc(100vw - 24px);
  box-sizing: border-box;
}
.selection-toolbar strong,
.selection-toolbar span {
  display: block;
  white-space: nowrap;
}
.selection-toolbar span {
  font-size: 12px;
  color: #acc7dd;
  margin-top: 5px;
}
.selection-toolbar button {
  padding: 10px 14px;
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
  outline: 2px solid #80e3e6;
  outline-offset: 3px;
}
.chart-target {
  position: absolute;
  background: #6ccddc10;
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
  border: 3px solid #6ce3da;
  background: #6ce3da20;
}
.selection-rect {
  position: absolute;
  border: 1px solid #9ef9ef;
  background: #6ce3da22;
  pointer-events: none;
}
@media (max-width: 600px) {
  .selection-toolbar {
    flex-wrap: wrap;
    gap: 8px;
    width: calc(100vw - 24px);
    top: 12px;
  }
  .selection-toolbar > div {
    width: 100%;
  }
  .floating-assistant {
    right: 16px;
    bottom: 16px;
    padding: 10px 14px;
  }
}
</style>
