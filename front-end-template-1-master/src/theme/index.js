import Vue from "vue";

// 日间为默认；夜间用于投屏和暗环境。首页全屏时由页面自己局部切到夜间，不改这里的选择。
const KEY = "tcm-theme";

function stored() {
  try {
    return localStorage.getItem(KEY) === "night" ? "night" : "day";
  } catch (error) {
    return "day";
  }
}

export const theme = Vue.observable({ mode: stored() });

export function applyTheme() {
  const root = document.documentElement;
  root.classList.toggle("theme-night", theme.mode === "night");
  root.classList.toggle("theme-day", theme.mode !== "night");
}

export function setTheme(mode) {
  theme.mode = mode === "night" ? "night" : "day";
  try {
    localStorage.setItem(KEY, theme.mode);
  } catch (error) {
    /* 无痕模式等不可写时只在本次会话生效 */
  }
  applyTheme();
}
