<template>
  <div class="picker">
    <span class="ui-badge acc" :title="current.name">{{ current.name }}</span>
    <button type="button" class="ui-btn sm" :disabled="disabled" @click="open">切换预测模型</button>
    <el-dialog title="切换预测模型" :visible.sync="visible" append-to-body width="min(480px, 94vw)"
      :close-on-click-modal="false" :close-on-press-escape="!saving" :show-close="!saving">
      <div class="choices">
        <button v-for="m in models" :key="m.id" type="button" class="model"
          :disabled="saving" :aria-pressed="String(m.id === current.id)" @click="choose(m)">
          <span><strong>{{ m.name }}</strong><small>{{ m.layers }} 层 Transformer · {{ description(m) }}</small></span>
          <span v-if="m.id === current.id" class="ui-badge acc">使用中</span>
          <span v-else class="ui-sub">切换</span>
        </button>
      </div>
      <div class="import">
        <strong>导入模型</strong>
        <p class="ui-sub">七证分类 · config.json、vocab.txt、model.safetensors</p>
        <div class="actions">
          <button class="ui-btn sm" :disabled="saving" @click="$refs.folder.click()">选择文件夹</button>
          <button class="ui-btn sm" :disabled="saving" @click="$refs.zip.click()">选择 ZIP 包</button>
        </div>
        <input ref="folder" type="file" hidden webkitdirectory multiple @change="selectFiles($event, true)">
        <input ref="zip" type="file" hidden accept=".zip" @change="selectFiles($event, false)">
        <div v-if="files.length" class="actions naming">
          <input v-model.trim="name" class="ui-field" aria-label="模型名称" maxlength="40" placeholder="模型名称" :disabled="saving">
          <button class="ui-btn pri" :disabled="saving || !name" @click="upload">{{ saving ? progress : '导入并使用' }}</button>
        </div>
        <p v-if="error" role="alert">{{ error }}</p>
      </div>
    </el-dialog>
  </div>
</template>
<script>
import http from "@/api/axios";
import { get, errorText } from "@/api/tcm";

export default {
  props: { current: Object, disabled: Boolean },
  data: () => ({ models: [], visible: false, files: [], name: "", saving: false, progress: "", error: "" }),
  methods: {
    description(m) {
      if (m.imported) return "本地导入";
      return { "bge-top7-v1": "默认模型", zybert: "中医领域预训练", macbert: "中文预训练" }[m.id];
    },
    async open() {
      this.files = [];
      this.error = "";
      this.visible = true;
      try { this.models = await get("/syndrome-models"); }
      catch (e) { this.error = errorText(e); }
    },
    choose(m) {
      this.$emit("choose", m);
      this.visible = false;
    },
    selectFiles(event, folder) {
      const files = Array.from(event.target.files);
      event.target.value = "";
      if (!files.length) return;
      this.files = [];
      this.error = "";
      if (folder) {
        const required = ["config.json", "vocab.txt", "model.safetensors"];
        const root = files.filter(f => f.webkitRelativePath.split("/").length === 2);
        const missing = required.filter(key => !root.some(f => f.name === key));
        if (missing.length) {
          this.error = "文件夹根目录缺少 " + missing.join("、");
          return;
        }
        this.files = root.filter(f => required.includes(f.name));
        this.name = root[0].webkitRelativePath.split("/")[0];
      } else {
        this.files = files;
        this.name = files[0].name.replace(/\.zip$/i, "");
      }
      this.name = this.name.slice(0, 40);
    },
    async upload() {
      this.error = "";
      this.saving = true;
      this.progress = "上传中…";
      const data = new FormData();
      data.append("name", this.name);
      this.files.forEach(f => data.append("files", f, f.name));
      try {
        const response = await http.post("/syndrome-models", data, {
          headers: { "X-Model-Import": "1" }, timeout: 300000,
          onUploadProgress: ({ loaded, total }) => {
            if (total) this.progress = loaded === total ? "校验中…" : Math.floor(100 * loaded / total) + "%";
          },
        });
        this.choose(response.data);
        this.$message.success("已选用 " + response.data.name);
      } catch (e) {
        this.error = e.response?.status === 413 ? "模型包过大" : errorText(e);
      } finally {
        this.saving = false;
        this.files = [];
      }
    },
  },
};
</script>
<style scoped>
.picker, .actions, .model { display: flex; align-items: center; gap: 10px; }
.picker { margin-bottom: 12px; flex-wrap: wrap; }
.picker .ui-badge { max-width: 55%; display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.choices { display: grid; gap: 8px; max-height: 38vh; overflow: auto; }
.model { justify-content: space-between; text-align: left; cursor: pointer; font: inherit; color: var(--text); background: var(--inset); padding: 12px 14px; border: 1px solid var(--line2); border-radius: 10px; }
.model:hover, .model[aria-pressed=true] { background: var(--accent-soft); border-color: var(--accent-line); }
.model strong { overflow-wrap: anywhere; }
.model small { display: block; color: var(--muted); margin-top: 5px; }
.model > span:last-child { flex-shrink: 0; }
.import { border-top: 1px solid var(--line2); margin-top: 18px; padding-top: 16px; }
.import p { margin: 6px 0 12px; overflow-wrap: anywhere; }
.naming { margin-top: 12px; }
.naming input { flex: 1; min-width: 0; }
.import [role=alert] { color: var(--warn); margin-top: 12px; }
</style>
