<template>
  <header id="header" class="app-top">
    <div class="top-in">
      <router-link to="/" class="brand" aria-label="中医医案数据观测台 · 返回首页">
        <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
          <defs>
            <linearGradient id="brand-grad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" style="stop-color: var(--accent-hi)" />
              <stop offset="1" style="stop-color: var(--p1)" />
            </linearGradient>
          </defs>
          <path d="M17 2.5l12.5 7.2v14.6L17 31.5 4.5 24.3V9.7z" fill="none" stroke="url(#brand-grad)" stroke-width="1.6" />
          <path d="M17 7.5l8.2 4.7v9.6L17 26.5l-8.2-4.7v-9.6z" style="fill: var(--accent-soft)" />
          <path d="M9 18h4l2-5 3.2 9 2.2-5H25" fill="none" style="stroke: var(--accent-hi)" stroke-width="1.7"
            stroke-linejoin="round" stroke-linecap="round" />
        </svg>
        <span><b>中医医案数据观测台</b><span class="ui-tag">TCM CASE OBSERVATORY</span></span>
      </router-link>

      <nav class="nav" aria-label="主导航">
        <router-link v-for="(item, i) in routerLink" :key="item.path" :to="item.path"
          :class="{ on: isActive(item.path) }" :aria-current="isActive(item.path) ? 'page' : null">
          <i>{{ String(i + 1).padStart(2, "0") }}</i>{{ item.meta.name }}
        </router-link>
      </nav>

      <div class="sys">
        <div class="ui-seg sm plain" role="group" aria-label="显示模式">
          <button type="button" :aria-pressed="String(theme.mode === 'day')" title="日间（默认）" @click="setTheme('day')">
            <svg width="13" height="13" viewBox="0 0 14 14" fill="none" aria-hidden="true"><circle cx="7" cy="7" r="2.8" stroke="currentColor" stroke-width="1.4" /><path d="M7 1v1.6M7 11.4V13M1 7h1.6M11.4 7H13M2.8 2.8l1.1 1.1M10.1 10.1l1.1 1.1M2.8 11.2l1.1-1.1M10.1 3.9l1.1-1.1" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" /></svg>日间
          </button>
          <button type="button" :aria-pressed="String(theme.mode === 'night')" title="夜间（投屏 / 暗环境）" @click="setTheme('night')">
            <svg width="13" height="13" viewBox="0 0 14 14" fill="none" aria-hidden="true"><path d="M11.8 8.6A5 5 0 0 1 5.4 2.2a5 5 0 1 0 6.4 6.4z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" /></svg>夜间
          </button>
        </div>
        <template v-if="collection">
          <span class="ui-pill live" :title="collection.online ? '采集服务在线' : '采集服务离线'">
            <i :class="['ui-dot', { off: !collecting }]"></i>{{ collecting ? "自动采集中" : "采集已暂停" }}
          </span>
          <span class="ui-pill ui-mono ver" title="当前数据版本">V{{ collection.versionId }}</span>
        </template>
        <span class="clock">{{ date }}<b>{{ time }}</b></span>
      </div>
    </div>
  </header>
</template>

<script>
import http from "@/api/axios";
import { theme, setTheme } from "@/theme";

const pad = (n) => String(n).padStart(2, "0");

export default {
  data() {
    return { routerLink: [], theme, now: new Date(), collection: null };
  },
  computed: {
    date() {
      const d = this.now;
      return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
    },
    time() {
      const d = this.now;
      return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
    },
    collecting() {
      return !!(this.collection && this.collection.online && this.collection.enabled);
    },
  },
  created() {
    this.routerLink = this.$router.options.routes.filter((r) => r.meta && r.meta.name);
    this.clock = setInterval(() => (this.now = new Date()), 1000);
    this.loadCollection();
    this.poll = setInterval(this.loadCollection, 30000);
  },
  beforeDestroy() {
    clearInterval(this.clock);
    clearInterval(this.poll);
  },
  methods: {
    setTheme,
    isActive(path) {
      return this.$route.path === path;
    },
    async loadCollection() {
      try {
        const { data } = await http.get("/tcm/collection");
        if (!this._isDestroyed) this.collection = data && typeof data.versionId === "number" ? data : null;
      } catch (error) {
        this.collection = null;
      }
    },
  },
};
</script>

<style scoped>
.app-top {
  position: sticky; top: 0; z-index: 40;
  background: var(--topbar);
  backdrop-filter: blur(18px) saturate(160%); -webkit-backdrop-filter: blur(18px) saturate(160%);
  border-bottom: 1px solid var(--line);
}
.app-top::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 1px; pointer-events: none;
  background: linear-gradient(90deg, transparent, var(--accent-line) 30%, var(--accent-line) 70%, transparent);
}
.top-in {
  max-width: var(--page-max, 1680px); margin: 0 auto; padding: 0 24px; height: 60px;
  display: flex; align-items: center; gap: 24px;
}
.brand { display: flex; align-items: center; gap: 11px; flex: none; color: var(--text); text-decoration: none; }
.brand b { display: block; font-size: 17px; letter-spacing: .06em; font-weight: 700; }
.brand .ui-tag { display: block; font-size: 9.5px; letter-spacing: .22em; }
.nav { display: flex; gap: 2px; height: 100%; align-items: center; min-width: 0; overflow-x: auto; scrollbar-width: none; }
.nav::-webkit-scrollbar { display: none; }
.nav a {
  position: relative; flex: none; display: flex; align-items: center; gap: 7px; height: 36px; padding: 0 13px;
  border-radius: 9px; color: var(--text2); font-size: 13.5px; text-decoration: none; transition: background .2s, color .2s;
}
.nav a i { font: 500 10px var(--mono); font-style: normal; color: var(--muted); }
.nav a:hover { background: var(--btn); color: var(--text); }
.nav a.on {
  background: var(--seg-on); color: var(--text); font-weight: 600;
  box-shadow: inset 0 1px 0 var(--hi2), 0 0 0 1px var(--line);
}
.nav a.on i { color: var(--accent-text); }
.nav a.on::after {
  content: ""; position: absolute; left: 12px; right: 12px; bottom: -12px; height: 2px; border-radius: 2px;
  background: var(--accent); box-shadow: 0 0 calc(12px * var(--glowk)) var(--accent);
}
.sys { margin-left: auto; display: flex; align-items: center; gap: 10px; flex: none; }
.sys .ui-seg > * { gap: 5px; }
.clock { font: 500 12px var(--mono); color: var(--muted); white-space: nowrap; }
.clock b { color: var(--text); font-weight: 600; margin-left: 6px; }
@media (max-width: 1480px) { .ver { display: none; } }
@media (max-width: 1400px) { .clock { display: none; } .top-in { gap: 18px; } }
@media (max-width: 1280px) { .live, .brand .ui-tag { display: none; } .nav a { padding: 0 10px; } }
@media (max-width: 1160px) { .nav a i { display: none; } .brand b { font-size: 15px; } }
@media print { .app-top { display: none; } }
</style>
