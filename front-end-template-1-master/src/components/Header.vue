<template>
  <header id="header" :class="{ 'board-header': compact }">
    <div id="header-left">
      <h1 :title="title">{{ title }}</h1>
    </div>
    <nav id="header-nav" ref="nav">
      <!-- 整个胶囊都是 router-link，点击任意位置都会跳转（原先只有文字区域可跳转，点到边缘需要点两次） -->
      <router-link
        v-for="item in routerLink"
        :key="item.path"
        :to="item.path"
        :class="['header-nav-item', isActive(item.path) ? 'active' : '']"
      >
        <span class="nav-text">{{ item.meta.name }}</span>
        <template v-if="isActive(item.path)">
          <i class="corner top-left"></i>
          <i class="corner top-right"></i>
          <i class="corner bottom-left"></i>
          <i class="corner bottom-right"></i>
        </template>
      </router-link>
    </nav>
    <div id="header-time">{{ currentDateTime }}</div>
  </header>
</template>

<script>
export default {
  props: {
    title: { type: String, default: "中医医案数据观测台" },
    compact: { type: Boolean, default: false },
  },
  data() {
    return {
      routerLink: [],
      currentDateTime: this.getCurrentDateTime(),
    };
  },
  created() {
    this.routerLink = this.$router.options.routes.filter((r) => r.meta && r.meta.name);
    this.interval = setInterval(() => {
      this.currentDateTime = this.getCurrentDateTime();
    }, 1000);
  },
  mounted() {
    this.scrollActiveIntoView();
  },
  beforeDestroy() {
    clearInterval(this.interval);
  },
  watch: {
    // 高亮跟随真实路由（含浏览器前进/后退），而不是跟随点击事件
    "$route.path"() {
      this.$nextTick(this.scrollActiveIntoView);
    },
  },
  methods: {
    isActive(path) {
      return this.$route.path === path;
    },
    // 窄屏下导航可横向滑动，切换后把当前项滚到可见区域
    scrollActiveIntoView() {
      const nav = this.$refs.nav;
      if (!nav || nav.scrollWidth <= nav.clientWidth) return;
      const active = nav.querySelector(".header-nav-item.active");
      if (!active) return;
      const left = active.offsetLeft - (nav.clientWidth - active.offsetWidth) / 2;
      nav.scrollTo({ left, behavior: "smooth" });
    },
    getCurrentDateTime() {
      const now = new Date();
      const pad = (n) => n.toString().padStart(2, "0");
      return (
        `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ` +
        `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
      );
    },
  },
};
</script>

<style lang="less" scoped>
#header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px clamp(16px, 3vw, 48px) 4px;
  box-sizing: border-box;
  width: 100%;
  min-height: 64px;
}

#header-left {
  flex: 0 1 auto;
  min-width: 0;

  h1 {
    margin: 0;
    color: #fff;
    font-size: clamp(17px, 1.45vw, 24px);
    letter-spacing: 1px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-shadow: 0 0 12px rgba(82, 162, 228, 0.6);
  }
}

#header-nav {
  display: flex;
  align-items: center;
  gap: clamp(4px, 0.6vw, 12px);
  flex: 0 1 auto;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;

  &::-webkit-scrollbar {
    display: none;
  }
}

.header-nav-item {
  position: relative;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 9px clamp(12px, 1.6vw, 32px);
  border: 1px solid transparent;
  border-radius: 80px;
  color: #52a2e4;
  font-size: 15px;
  line-height: 1.2;
  white-space: nowrap;
  text-decoration: none;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s, color 0.2s, border-color 0.2s;

  &:hover {
    color: #8cc8ff;
    border-color: rgba(82, 162, 228, 0.35);
  }

  &.active {
    color: #fff;
    background: #1b2d4a;
    border-color: rgba(82, 162, 228, 0.45);
    box-shadow: 0 0 12px rgba(82, 162, 228, 0.35) inset;
  }
}

.corner {
  position: absolute;
  width: 0;
  height: 0;
  border: 5px solid transparent;
  pointer-events: none;
}
.top-left {
  top: 0;
  left: 0;
  border-top-color: #fff;
  border-left-color: #fff;
}
.top-right {
  top: 0;
  right: 0;
  border-top-color: #fff;
  border-right-color: #fff;
}
.bottom-left {
  bottom: 0;
  left: 0;
  border-bottom-color: #fff;
  border-left-color: #fff;
}
.bottom-right {
  bottom: 0;
  right: 0;
  border-bottom-color: #fff;
  border-right-color: #fff;
}

#header-time {
  flex: 0 0 auto;
  color: #52a2e4;
  font-size: 15px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

#header.board-header {
  gap: 10px;
  min-height: 52px;
  padding: 0 0 9px;

  .header-nav-item {
    color: var(--work-muted);
    padding-inline: clamp(8px, 1vw, 16px);
  }
  .header-nav-item.active {
    background: #245580;
    color: var(--work-text);
    border-color: var(--work-line);
  }
  #header-time {
    color: var(--work-muted);
  }
}

@media (max-width: 1440px) {
  .header-nav-item,
  #header-time {
    font-size: 14px;
  }
}

/* 宽度不足时隐藏时钟，把空间留给导航 */
@media (max-width: 1200px) {
  #header-time {
    display: none;
  }
}

/* 平板/手机：标题一行，导航独占一行并可横向滑动 */
@media (max-width: 960px) {
  #header {
    flex-wrap: wrap;
    gap: 8px;
    padding: 10px 12px 4px;
  }
  #header-left {
    flex: 1 1 100%;
    text-align: center;
  }
  #header-nav {
    flex: 1 1 100%;
    padding-bottom: 2px;
  }
  .header-nav-item {
    padding: 7px 14px;
  }
  #header.board-header {
    gap: 6px;
  }
}
</style>
