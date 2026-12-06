import { io } from "socket.io-client";
import http from "./axios";

// Vue 组件按生命周期订阅。重连时读取已提交的版本以补上错过的通知。
export function observeCases(refresh) {
  const socket = io("/cases", { path: "/case-events/socket.io", autoConnect: false });
  let version = -1;
  let pending = false;
  let busy = false;
  let closed = false;
  async function change(next) {
    if (closed || typeof next !== "number" || next <= version) return;
    version = next;
    pending = true;
    if (busy) return;
    busy = true;
    try {
      while (pending && !closed) {
        pending = false;
        await refresh(version);
      }
    } catch (error) {
      version = -1;
      console.warn("刷新病例视图失败", error);
    } finally { busy = false; }
  }
  socket.on("cases-version", change);
  socket.connect();
  const timer = setInterval(async () => {
    if (!socket.connected || version < 0) {
      try { change((await http.get("/tcm/collection")).data.versionId); }
      catch (e) { /* 服务恢复后再次读取。 */ }
    }
  }, 3500);
  return () => { closed = true; clearInterval(timer); socket.disconnect(); };
}
