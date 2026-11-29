<template>
  <section class="collection-settings">
    <div class="controls">
      <label><input type="checkbox" v-model="draft.realtime" @change="dirty = true"> 实时采集</label>
      <label>检查间隔
        <select v-model.number="draft.minutes" @change="dirty = true">
          <option v-for="n in [5,10,30]" :key="n" :value="n">{{ n }} 分钟</option>
        </select>
      </label>
      <label><input type="checkbox" v-model="draft.daily" @change="dirty = true"> 每日 01:00 补采</label>
      <button :disabled="!loaded || !dirty || saving" @click="save">保存设置</button>
      <span role="status">{{ feedback }}</span>
    </div>
    <fieldset>
      <legend>实时采集病种</legend>
      <label v-for="source in sources" :key="source.code">
        <input type="checkbox" :value="source.code" v-model="draft.selected"
          :disabled="!source.enabled" @change="dirty = true">{{ source.disease }}
      </label>
    </fieldset>
    <span role="status">{{ connection }}</span>
  </section>
</template>

<script>
export default {
  props: { sources: { type: Array, required: true } },
  data() {
    return {
      draft: { realtime: false, daily: false, minutes: 10, selected: [] },
      loaded: false, online: false, dirty: false, saving: false, feedback: "", fault: false,
    };
  },
  computed: {
    connection() {
      if (this.fault) return "无法读取调度状态，正在重试";
      if (!this.loaded) return "正在读取调度状态…";
      return this.online ? "调度器在线" : "调度器离线 · 自动任务等待后台启动，手动采集可用";
    },
  },
  mounted() { this.poll(); },
  beforeDestroy() { clearTimeout(this.timer); this.closed = true; },
  methods: {
    apply(state) {
      this.loaded = true;
      this.online = state.online;
      this.fault = false;
      if (!this.dirty) {
        this.draft = { realtime: state.realtime, daily: state.daily, minutes: state.minutes,
          selected: state.sources.filter(s => s.selected).map(s => s.code) };
      }
      this.$emit("status", state.sources);
    },
    async poll() {
      try {
        const res = await this.$http.get("/data/collection/settings");
        if (!this.closed && !this.saving) this.apply(res.data);
      } catch (e) { this.fault = true; }
      finally { if (!this.closed) this.timer = setTimeout(this.poll, 3500); }
    },
    async save() {
      if (this.draft.realtime && !this.draft.selected.length) {
        this.feedback = "请至少勾选一个病种"; return;
      }
      this.saving = true;
      try {
        const res = await this.$http.put("/data/collection/settings", this.draft);
        this.dirty = false;
        this.apply(res.data);
        this.feedback = "已保存";
      } catch (e) {
        const data = e.response && e.response.data;
        this.feedback = (data && data.data && data.data.error) || "保存失败，请重试";
      } finally { this.saving = false; }
    },
  },
};
</script>

<style scoped>
.collection-settings { color:#cce1f7; font-size:14px; margin:6px 0 12px; }
.controls, fieldset { display:flex; flex-wrap:wrap; align-items:center; gap:8px 16px; }
fieldset { border:1px solid #314c70; padding:6px 10px; margin:8px 0; }
label { cursor:pointer; white-space:nowrap; }
select, button { color:#eaf6ff; background:#173765; border:1px solid #4974a6; border-radius:4px; padding:4px 8px; }
button:disabled { opacity:.55; }
</style>
