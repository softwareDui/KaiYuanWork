<template>
  <div class="rp-mgr">
    <!-- ================= 左：模板库 ================= -->
    <aside class="rp-mgr-side rp-card">
      <div class="rp-card-head">
        <h3>模板库 <small class="rp-count">{{ templates.length }}</small></h3>
      </div>
      <div class="rp-mgr-actions">
        <button type="button" class="rp-btn rp-btn--primary rp-btn--sm" @click="create">＋ 新建模板</button>
        <button type="button" class="rp-btn rp-btn--sm" @click="$refs.file.click()">导入模板</button>
        <button type="button" class="rp-btn rp-btn--sm rp-btn--ghost" :disabled="!userTemplates.length" @click="exportAll">导出全部</button>
        <input ref="file" type="file" accept=".json,application/json" hidden @change="onImport" />
      </div>
      <input v-model.trim="keyword" class="rp-search" placeholder="搜索名称或用途" aria-label="搜索模板" />
      <div class="rp-filter-row">
        <select v-model="typeFilter" aria-label="模板类型">
          <option value="">全部类型</option>
          <option v-for="t in types" :key="t">{{ t }}</option>
        </select>
        <select v-model="statusFilter" aria-label="模板状态">
          <option value="">全部状态</option>
          <option v-for="(s, k) in status" :key="k" :value="k">{{ s.label }}</option>
        </select>
      </div>

      <ul class="rp-mgr-list">
        <li v-for="tpl in filtered" :key="tpl.id">
          <button type="button" class="rp-mgr-item" :class="{ active: draft && draft.id === tpl.id }" @click="select(tpl)">
            <div class="rp-mgr-item-top">
              <span class="rp-mgr-name">{{ tpl.name }}</span>
              <span class="rp-status" :class="status[tpl.status].tone">{{ status[tpl.status].label }}</span>
            </div>
            <div class="rp-mgr-item-meta">
              <span class="rp-badge" :class="'type-' + tpl.type">{{ tpl.type }}</span>
              <span>{{ tpl.builtin ? "内置" : "V" + tpl.version }}</span>
              <span>{{ tpl.blocks.length }} 个模块</span>
            </div>
          </button>
        </li>
        <li v-if="!filtered.length" class="rp-empty">没有符合条件的模板</li>
      </ul>
      <p class="rp-hint rp-store-note">
        自建模板保存在<b>当前浏览器</b>。换电脑或清缓存前请「导出」为 JSON 备份，组员可「导入」后使用。
      </p>
    </aside>

    <!-- ================= 右：编辑器 ================= -->
    <section v-if="draft" class="rp-mgr-main">
      <div class="rp-card rp-editor-head">
        <div v-if="draft.builtin" class="rp-alert rp-alert--info">
          系统内置模板为只读。点击「复制为我的模板」后即可修改模块、保存版本和发布。
        </div>
        <div class="rp-meta-grid">
          <label class="rp-field rp-field--wide">
            <span>模板名称</span>
            <input v-model.trim="draft.name" maxlength="40" :disabled="draft.builtin" />
          </label>
          <label class="rp-field">
            <span>模板类型</span>
            <select v-model="draft.type" :disabled="draft.builtin">
              <option v-for="t in types" :key="t">{{ t }}</option>
            </select>
          </label>
          <div class="rp-field">
            <span>状态 / 版本</span>
            <div class="rp-state-line">
              <span class="rp-status" :class="status[draft.status].tone">{{ status[draft.status].label }}</span>
              <span>{{ draft.builtin ? "内置" : `V${draft.version}` }}</span>
              <span v-if="dirty" class="rp-dirty">● 有未保存的修改</span>
            </div>
          </div>
          <label class="rp-field rp-field--full">
            <span>用途说明</span>
            <input v-model.trim="draft.scene" maxlength="200" placeholder="这份报告给谁看、用在什么场景" :disabled="draft.builtin" />
          </label>
        </div>
      </div>

      <div class="rp-editor-body">
        <!-- 模块面板 -->
        <div class="rp-card rp-palette" v-if="!draft.builtin">
          <div class="rp-card-head"><h3>添加模块</h3></div>
          <div class="rp-palette-grid">
            <button v-for="(b, type) in catalog" :key="type" type="button" class="rp-palette-item" @click="addBlock(type)">
              <span class="rp-mini rp-mini--lg">{{ b.icon }}</span>
              <span class="rp-palette-text">
                <strong>{{ b.name }}</strong>
                <small>{{ b.desc }}</small>
              </span>
            </button>
          </div>
          <p class="rp-hint">拖动右侧模块左边的 ⋮⋮ 可调整顺序。</p>
        </div>

        <!-- 模块列表 -->
        <div class="rp-card rp-blocks">
          <div class="rp-card-head">
            <h3>报告结构 <small class="rp-count">{{ draft.blocks.length }}</small></h3>
            <div class="rp-inline-actions">
              <button type="button" class="rp-link" @click="expandAll(true)">全部展开</button>
              <button type="button" class="rp-link" @click="expandAll(false)">全部收起</button>
            </div>
          </div>
          <ol class="rp-block-list">
            <li
              v-for="(b, i) in draft.blocks"
              :key="b.id"
              class="rp-block"
              :class="{ open: open[b.id], dragging: dragId === b.id, over: overIndex === i && dragId && dragId !== b.id }"
              @dragover.prevent="onDragOver(i)"
              @drop.prevent="onDrop(i)"
            >
              <div class="rp-block-head">
                <span
                  v-if="!draft.builtin"
                  class="rp-drag"
                  draggable="true"
                  title="拖动调整顺序"
                  @dragstart="onDragStart($event, b.id)"
                  @dragend="dragId = null; overIndex = null"
                >⋮⋮</span>
                <span class="rp-mini">{{ catalog[b.type].icon }}</span>
                <button type="button" class="rp-block-title" @click="toggle(b.id)">
                  <strong>{{ b.title || catalog[b.type].name }}</strong>
                  <small>{{ catalog[b.type].name }}</small>
                </button>
                <div v-if="!draft.builtin" class="rp-block-actions">
                  <button type="button" class="rp-icon" :disabled="i === 0" title="上移" @click="move(i, -1)">↑</button>
                  <button type="button" class="rp-icon" :disabled="i === draft.blocks.length - 1" title="下移" @click="move(i, 1)">↓</button>
                  <button type="button" class="rp-icon" title="复制模块" @click="copyBlock(i)">⧉</button>
                  <button type="button" class="rp-icon danger" :disabled="draft.blocks.length === 1" title="删除模块" @click="removeBlock(i)">✕</button>
                </div>
                <button type="button" class="rp-icon" :title="open[b.id] ? '收起' : '展开'" @click="toggle(b.id)">{{ open[b.id] ? "▴" : "▾" }}</button>
              </div>
              <div v-if="open[b.id]" class="rp-block-body">
                <fieldset :disabled="draft.builtin">
                  <BlockConfig :value="b" @input="updateBlock(i, $event)" />
                </fieldset>
              </div>
            </li>
          </ol>
        </div>

        <!-- 操作与版本 -->
        <div class="rp-card rp-side-actions">
          <div class="rp-card-head"><h3>操作</h3></div>
          <template v-if="!draft.builtin">
            <label class="rp-field rp-field--wide">
              <span>本次修改说明</span>
              <input v-model.trim="note" maxlength="60" placeholder="如：增加药味排行" />
            </label>
            <button type="button" class="rp-btn rp-btn--primary rp-btn--block" :disabled="!dirty && draft.version > 0" @click="saveVersion">
              保存为新版本
            </button>
            <button v-if="draft.status !== 'published'" type="button" class="rp-btn rp-btn--block rp-btn--ok" @click="publish">
              {{ dirty || !draft.version ? "保存并发布" : "发布模板" }}
            </button>
            <button v-else type="button" class="rp-btn rp-btn--block rp-btn--warn" @click="offline">下架模板</button>
            <button type="button" class="rp-btn rp-btn--block" :disabled="draft.status !== 'published' || dirty" @click="$emit('use', draft.id)">
              用此模板生成报告
            </button>
            <div class="rp-btn-row">
              <button type="button" class="rp-btn rp-btn--sm" @click="duplicate">复制</button>
              <button type="button" class="rp-btn rp-btn--sm" @click="exportOne">导出 JSON</button>
              <button type="button" class="rp-btn rp-btn--sm" :disabled="!dirty" @click="discard">放弃修改</button>
            </div>
            <button type="button" class="rp-btn rp-btn--block rp-btn--danger" @click="askDelete">删除模板</button>
          </template>
          <template v-else>
            <button type="button" class="rp-btn rp-btn--primary rp-btn--block" @click="duplicate">复制为我的模板</button>
            <button type="button" class="rp-btn rp-btn--block" @click="$emit('use', draft.id)">用此模板生成报告</button>
            <button type="button" class="rp-btn rp-btn--block" @click="exportOne">导出 JSON</button>
          </template>

          <div class="rp-history">
            <h4>版本记录</h4>
            <ol v-if="draft.history && draft.history.length">
              <li v-for="h in draft.history" :key="h.version + h.time">
                <div class="rp-history-top">
                  <b>V{{ h.version }}</b><span>{{ h.time }}</span>
                </div>
                <div class="rp-history-note">{{ h.note }} · {{ h.blocks.length }} 个模块</div>
                <button
                  v-if="!draft.builtin && h.version !== draft.version"
                  type="button"
                  class="rp-link"
                  @click="restore(h)"
                >恢复到此版本</button>
              </li>
            </ol>
            <p v-else class="rp-hint">尚未保存过版本。</p>
          </div>
        </div>
      </div>
    </section>

    <section v-else class="rp-mgr-main rp-card rp-placeholder">
      <p>在左侧选择一个模板，或新建 / 导入模板。</p>
    </section>

    <!-- 确认对话框 -->
    <el-dialog :visible.sync="confirm.visible" :title="confirm.title" width="420px" custom-class="rp-dialog" append-to-body>
      <p class="rp-dialog-text">{{ confirm.text }}</p>
      <span slot="footer">
        <button type="button" class="rp-btn" @click="confirm.visible = false">取消</button>
        <button type="button" class="rp-btn" :class="confirm.danger ? 'rp-btn--danger' : 'rp-btn--primary'" @click="runConfirm">
          {{ confirm.ok }}
        </button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import BlockConfig from "./BlockConfig.vue";
import {
  BLOCKS,
  STATUS,
  TEMPLATE_TYPES,
  clone,
  commitVersion,
  downloadJson,
  duplicateTemplate,
  exportPayload,
  makeBlock,
  newTemplate,
  parseImport,
  uid,
} from "./templateStore";

export default {
  name: "TemplateManager",
  components: { BlockConfig },
  props: {
    templates: { type: Array, required: true },
    focus: { type: String, default: null },
  },
  data: () => ({
    catalog: BLOCKS,
    status: STATUS,
    types: TEMPLATE_TYPES,
    keyword: "",
    typeFilter: "",
    statusFilter: "",
    draft: null,
    original: "",
    open: {},
    note: "",
    dragId: null,
    overIndex: null,
    confirm: { visible: false, title: "", text: "", ok: "确定", danger: false, action: null },
  }),
  computed: {
    userTemplates() {
      return this.templates.filter((t) => !t.builtin);
    },
    filtered() {
      const k = this.keyword.toLowerCase();
      return this.templates.filter(
        (t) =>
          (!this.typeFilter || t.type === this.typeFilter) &&
          (!this.statusFilter || t.status === this.statusFilter) &&
          (!k || t.name.toLowerCase().includes(k) || (t.scene || "").toLowerCase().includes(k))
      );
    },
    dirty() {
      return !!this.draft && JSON.stringify(this.editable(this.draft)) !== this.original;
    },
  },
  watch: {
    focus: {
      immediate: true,
      handler(id) {
        const tpl = id && this.templates.find((t) => t.id === id);
        if (tpl) this.load(tpl);
      },
    },
  },
  created() {
    if (!this.draft && this.templates.length) this.load(this.userTemplates[0] || this.templates[0]);
    this.beforeUnload = (e) => {
      if (this.dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", this.beforeUnload);
  },
  beforeDestroy() {
    window.removeEventListener("beforeunload", this.beforeUnload);
  },
  methods: {
    editable(t) {
      return { name: t.name, type: t.type, scene: t.scene, blocks: t.blocks };
    },
    load(tpl) {
      this.draft = clone(tpl);
      this.original = JSON.stringify(this.editable(this.draft));
      this.note = "";
      this.open = this.draft.blocks.length <= 3 ? Object.fromEntries(this.draft.blocks.map((b) => [b.id, true])) : {};
    },
    ask({ title, text, ok = "确定", danger = false, action }) {
      this.confirm = { visible: true, title, text, ok, danger, action };
    },
    runConfirm() {
      const action = this.confirm.action;
      this.confirm.visible = false;
      if (action) action();
    },
    guard(next) {
      if (!this.dirty) return next();
      this.ask({ title: "放弃未保存的修改？", text: `「${this.draft.name}」有未保存的修改，离开后将丢失。`, ok: "放弃修改", danger: true, action: next });
    },
    /** 离开模板库页签前由父组件调用 */
    confirmLeave(next) {
      this.guard(next);
    },
    select(tpl) {
      if (this.draft && this.draft.id === tpl.id) return;
      this.guard(() => this.load(tpl));
    },
    create() {
      this.guard(() => {
        const names = new Set(this.templates.map((t) => t.name));
        let name = "未命名模板";
        let i = 2;
        while (names.has(name)) name = `未命名模板 ${i++}`;
        const tpl = newTemplate(name);
        this.$emit("upsert", tpl);
        this.load(tpl);
        this.open = Object.fromEntries(tpl.blocks.map((b) => [b.id, true]));
        this.$message.success("已新建草稿，添加模块后保存并发布即可使用");
      });
    },
    toggle(id) {
      this.$set(this.open, id, !this.open[id]);
    },
    expandAll(v) {
      this.open = v ? Object.fromEntries(this.draft.blocks.map((b) => [b.id, true])) : {};
    },
    addBlock(type) {
      if (this.draft.blocks.length >= 30) return this.$message.warning("一个模板最多 30 个模块");
      const b = makeBlock(type);
      this.draft.blocks.push(b);
      this.$set(this.open, b.id, true);
      this.$nextTick(() => {
        const items = this.$el.querySelectorAll(".rp-block");
        const last = items[items.length - 1];
        if (last) last.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    },
    updateBlock(i, next) {
      this.draft.blocks.splice(i, 1, next);
    },
    move(i, d) {
      const list = this.draft.blocks;
      const [b] = list.splice(i, 1);
      list.splice(i + d, 0, b);
    },
    copyBlock(i) {
      if (this.draft.blocks.length >= 30) return this.$message.warning("一个模板最多 30 个模块");
      const copy = { ...clone(this.draft.blocks[i]), id: uid("b") };
      this.draft.blocks.splice(i + 1, 0, copy);
    },
    removeBlock(i) {
      this.draft.blocks.splice(i, 1);
    },
    onDragStart(e, id) {
      this.dragId = id;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", id);
    },
    onDragOver(i) {
      if (this.dragId) this.overIndex = i;
    },
    onDrop(i) {
      const from = this.draft.blocks.findIndex((b) => b.id === this.dragId);
      if (from >= 0 && from !== i) {
        const [b] = this.draft.blocks.splice(from, 1);
        this.draft.blocks.splice(i, 0, b);
      }
      this.dragId = null;
      this.overIndex = null;
    },
    validate() {
      if (!this.draft.name) {
        this.$message.warning("请填写模板名称");
        return false;
      }
      if (this.templates.some((t) => t.id !== this.draft.id && t.name === this.draft.name)) {
        this.$message.warning("已有同名模板，请换一个名称");
        return false;
      }
      const kpi = this.draft.blocks.find((b) => b.type === "kpi" && !b.fields.length);
      if (kpi) {
        this.$message.warning(`「${kpi.title || "核心指标"}」至少选择一个字段`);
        return false;
      }
      return true;
    },
    saveVersion(silent) {
      if (!this.validate()) return false;
      const saved = commitVersion(this.draft, this.note);
      this.$emit("upsert", saved);
      this.load(saved);
      if (silent !== true) this.$message.success(`已保存为 V${saved.version}`);
      return true;
    },
    publish() {
      if (this.dirty || !this.draft.version) {
        if (!this.saveVersion(true)) return;
      }
      const next = { ...clone(this.draft), status: "published" };
      this.$emit("upsert", next);
      this.load(next);
      this.$message.success(`「${next.name}」V${next.version} 已发布，可在「生成报告」中使用`);
    },
    offline() {
      this.ask({
        title: "下架模板？",
        text: `下架后「${this.draft.name}」不再出现在生成报告的模板列表中，可随时重新发布。`,
        ok: "下架",
        action: () => {
          const next = { ...clone(this.draft), status: "offline" };
          this.$emit("upsert", next);
          this.load(next);
          this.$message.success("模板已下架");
        },
      });
    },
    duplicate() {
      this.guard(() => {
        const copy = duplicateTemplate(this.draft.builtin ? this.templates.find((t) => t.id === this.draft.id) : this.draft);
        const names = new Set(this.templates.map((t) => t.name));
        let i = 2;
        const base = copy.name;
        while (names.has(copy.name)) copy.name = `${base} ${i++}`;
        this.$emit("upsert", copy);
        this.load(copy);
        this.$message.success("已复制为草稿，可自由修改");
      });
    },
    discard() {
      const tpl = this.templates.find((t) => t.id === this.draft.id);
      if (tpl) this.load(tpl);
    },
    restore(h) {
      this.ask({
        title: `恢复到 V${h.version}？`,
        text: "将用该版本的模块替换当前编辑内容（尚未保存）。确认后可检查，再「保存为新版本」。",
        ok: "恢复",
        action: () => {
          this.draft.blocks = clone(h.blocks);
          if (h.meta) Object.assign(this.draft, { name: h.meta.name, type: h.meta.type, scene: h.meta.scene });
          this.note = `恢复自 V${h.version}`;
          this.open = {};
        },
      });
    },
    askDelete() {
      this.ask({
        title: "删除模板？",
        text: `「${this.draft.name}」及其版本记录将从本浏览器删除，无法恢复。如需保留，请先「导出 JSON」。`,
        ok: "删除",
        danger: true,
        action: () => {
          const id = this.draft.id;
          this.$emit("remove", id);
          this.draft = null;
          this.$nextTick(() => {
            const next = this.userTemplates[0] || this.templates[0];
            if (next) this.load(next);
          });
          this.$message.success("模板已删除");
        },
      });
    },
    exportOne() {
      const tpl = this.dirty ? this.draft : this.templates.find((t) => t.id === this.draft.id) || this.draft;
      downloadJson(exportPayload([tpl]), `报告模板-${tpl.name}.json`);
    },
    exportAll() {
      downloadJson(exportPayload(this.userTemplates), `报告模板-全部-${this.userTemplates.length}个.json`);
    },
    onImport(e) {
      const file = e.target.files && e.target.files[0];
      e.target.value = "";
      if (!file) return;
      if (file.size > 2 * 1024 * 1024) return this.$message.error("模板文件不能超过 2 MB");
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const list = parseImport(String(reader.result), this.templates.map((t) => t.name));
          this.$emit("import", list);
          this.guard(() => this.load(list[0]));
          this.$message.success(`已导入 ${list.length} 个模板${list.some((t) => t.status !== "published") ? "（草稿需发布后才能用于生成）" : ""}`);
        } catch (err) {
          this.$message.error(`导入失败：${err.message}`);
        }
      };
      reader.onerror = () => this.$message.error("读取文件失败");
      reader.readAsText(file, "utf-8");
    },
  },
};
</script>
