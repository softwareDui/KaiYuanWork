<template>
  <aside class="conversation-sidebar" aria-label="对话管理">
    <div class="sidebar-title">
      <strong>对话管理</strong
      ><button
        class="mobile-close"
        @click="$emit('close')"
        aria-label="关闭对话列表"
      >
        ×
      </button>
    </div>
    <button class="new-conversation" @click="$emit('new')">＋ 新建对话</button>
    <button class="search-trigger" @click="$emit('search')">
      <span>⌕</span> 搜索对话 <small>⌘ K</small>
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
            <span>{{ chat.pinned ? "⌖ " : "" }}{{ chat.title }}</span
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
            <button @click="rename(chat)">重命名</button
            ><button @click="change(chat, { pinned: !chat.pinned })">
              {{ chat.pinned ? "取消置顶" : "置顶对话" }}</button
            ><button @click="change(chat, { favorite: !chat.favorite })">
              {{ chat.favorite ? "取消收藏" : "收藏对话" }}</button
            ><button
              class="danger"
              @click="
                menu = null;
                $emit('remove', [chat.id]);
              "
            >
              删除对话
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
    <div class="sidebar-footer">DeepSeek <span>医疗数据助手</span></div>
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
