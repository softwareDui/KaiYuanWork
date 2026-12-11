<template>
  <aside class="conversation-sidebar" aria-label="对话管理">
    <div class="sidebar-title">
      <strong>对话管理</strong
      ><button class="new-conversation" @click="$emit('new')" aria-label="新建对话" title="新建对话"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M10 4v12M4 10h12"/></svg>新建</button><button
        class="mobile-close"
        @click="$emit('close')"
        aria-label="关闭对话列表"
      >
        ×
      </button>
    </div>
    <button class="search-trigger" @click="$emit('search')">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></svg> 搜索对话 <small>Ctrl K</small>
    </button>
    <div class="sidebar-filters">
      <button :class="{ active: !favorites }" @click="favorites = false">
        全部</button
      ><button :class="{ active: favorites }" @click="favorites = true">
        收藏</button
      ><button
        class="manage-trigger"
        @click="
          managing = !managing;
          selected = [];
        "
      >
        {{ managing ? "完成" : "管理" }}
      </button>
    </div>
    <div class="conversation-list">
      <section v-for="group in groups" :key="group.label">
        <h3>
          {{ group.label }} <span>{{ group.items.length }}</span>
        </h3>
        <div
          v-for="chat in group.items"
          :key="chat.id"
          class="conversation-row"
          :class="{ active: currentId === chat.id }"
        >
          <input
            v-if="managing"
            type="checkbox"
            v-model="selected"
            :value="chat.id"
            :aria-label="'选择' + chat.title"
          />
          <div class="conversation-main" v-if="editingId === chat.id">
            <input
              ref="titleInput"
              v-model="editingTitle"
              maxlength="100"
              @keydown.enter="save(chat)"
              @keydown.esc="editingId = null"
              aria-label="对话标题"
            />
            <div class="rename-actions">
              <button @click="save(chat)">保存</button
              ><button @click="editingId = null">取消</button>
            </div>
          </div>
          <button
            v-else
            class="conversation-main"
            @click="$emit('select', chat.id)"
          >
            <span class="conversation-title-line"><svg class="conversation-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path v-if="chat.pinned" d="m9 3 6 2-1 5 3 3-1 2-5-1-4 5m0-6-3-3 2-1 3-6"/><path v-else d="M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8l-5 3V6a2 2 0 0 1 2-2Z"/></svg><span class="conversation-title-text">{{ chat.title }}</span></span
            ><small
              >{{ time(chat.updatedAt)
              }}{{ chat.favorite ? " · 已收藏" : "" }}</small
            >
          </button>
          <button
            v-if="!managing && !chat.id.startsWith('draft-')"
            class="conversation-more"
            :aria-label="'管理' + chat.title"
            :aria-expanded="menu === chat.id"
            @click.stop="menu = menu === chat.id ? null : chat.id"
          >
            ···
          </button>
          <div v-if="menu === chat.id" class="conversation-menu" role="menu">
            <button @click="rename(chat)"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12 4 4 4M4 12 13 3a2.1 2.1 0 0 1 3 3l-9 9-4 1 1-4ZM10 17h7"/></svg><span>重命名</span></button
            ><button @click="change(chat, { pinned: !chat.pinned })">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m7 3 6 0-1 5 3 3v2H5v-2l3-3-1-5ZM10 13v5"/></svg><span>{{ chat.pinned ? "取消置顶" : "置顶对话" }}</span></button
            ><button @click="change(chat, { favorite: !chat.favorite })">
              <svg viewBox="0 0 20 20" :fill="chat.favorite ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" aria-hidden="true"><path d="m10 2 2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.5-4.8 2.5.9-5.4L2.2 7.7l5.4-.8Z"/></svg><span>{{ chat.favorite ? "取消收藏" : "收藏对话" }}</span></button>
            <div class="conversation-menu-divider" role="separator"></div><button
              class="danger"
              @click="
                menu = null;
                $emit('remove', [chat.id]);
              "
            >
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 5h14M7 5V3h6v2M5 5l1 12h8l1-12M8 8v6m4-6v6"/></svg><span>删除对话</span>
            </button>
          </div>
        </div>
      </section>
      <p v-if="!groups.length" class="empty-list">
        {{ favorites ? "暂无收藏对话" : "暂无对话" }}
      </p>
      <button
        v-if="hasMore"
        class="load-more"
        :disabled="loading"
        @click="$emit('more')"
      >
        {{ loading ? "加载中…" : "加载更多对话" }}
      </button>
    </div>
    <div v-if="managing" class="bulk-actions">
      <span>已选 {{ selected.length }} 项</span
      ><button
        class="danger"
        :disabled="!selected.length"
        @click="$emit('remove', selected.slice())"
      >
        删除所选
      </button>
    </div>
  </aside>
</template>
<script>
import { conversationGroups } from "../../utils/conversationPresentation.mjs";
export default {
  props: {
    conversations: Array,
    currentId: String,
    hasMore: Boolean,
    loading: Boolean,
  },
  data: () => ({
    favorites: false,
    managing: false,
    selected: [],
    menu: null,
    editingId: null,
    editingTitle: "",
  }),
  computed: {
    groups() {
      return conversationGroups(
        this.conversations.filter((c) => !this.favorites || c.favorite)
      );
    },
  },
  methods: {
    time(value) {
      return new Date(value).toLocaleDateString("zh-CN", {
        month: "numeric",
        day: "numeric",
      });
    },
    rename(chat) {
      this.menu = null;
      this.editingId = chat.id;
      this.editingTitle = chat.title;
      this.$nextTick(() => {
        const input = this.$refs.titleInput?.[0];
        if (input) {
          input.focus();
          input.select();
        }
      });
    },
    save(chat) {
      if (!this.editingTitle.trim()) return;
      this.$emit("rename", {
        id: chat.id,
        title: this.editingTitle.trim(),
        done: () => (this.editingId = null),
      });
    },
    change(chat, values) {
      this.menu = null;
      this.$emit("update", { id: chat.id, values });
    },
  },
};
</script>
