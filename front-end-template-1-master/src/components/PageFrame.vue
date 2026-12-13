<template>
  <dv-border-box-10 class="page-frame" :color="['#366ab4', '#4796e8']">
    <div class="page-frame-content" :class="{ 'workspace-frame': workspace }">
      <slot />
    </div>
  </dv-border-box-10>
</template>

<script>
export default {
  props: { workspace: Boolean },
};
</script>

<style scoped>
.page-frame {
  --work-surface: #153659;
  --work-raised: #1f4974;
  --work-input: #102e50;
  --work-line: #73a9d1;
  --work-text: #f1f8ff;
  --work-muted: #c7e0f6;
  --work-accent: #84e8e2;
  --work-panel: linear-gradient(150deg, #1c4673, #14355a 75%);
  --work-heading: linear-gradient(110deg, #26648d, #1b416e 72%);
  --work-glint: inset 0 1px 0 #b5e4ff45;
  height: auto;
  background: radial-gradient(ellipse at 18% 0%, #317ab242, transparent 52%),
    linear-gradient(150deg, #13365bd9, #0c2343d9 75%);
}

.page-frame-content {
  min-width: 0;
  padding: 14px clamp(12px, 1.45vw, 23px) 18px;
}

@media (max-width: 560px) {
  .page-frame-content {
    padding: 10px;
  }
}

@media print {
  .page-frame {
    min-height: 0 !important;
    background: none !important;
  }

  .page-frame ::v-deep .dv-border-svg-container {
    display: none !important;
  }

  .page-frame-content {
    padding: 0;
  }
}
</style>
