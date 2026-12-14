import { io } from "socket.io-client";
import http from "./axios";
import { createVersionQueue } from "./versionQueue.mjs";

// Socket.IO 负责通知，HTTP 在断线或刷新失败时补查已提交的版本。
export function observeCases(refresh) {
  const socket = io("/cases", { path: "/case-events/socket.io", autoConnect: false });
  const queue = createVersionQueue(refresh, error => console.warn("刷新病例视图失败", error));
  socket.on("cases-version", queue.change);
  socket.connect();
  const timer = setInterval(async () => {
    if (!socket.connected || queue.needsSync()) {
      try { queue.change((await http.get("/tcm/collection")).data.versionId); }
      catch (e) { /* 服务恢复后再次读取。 */ }
    }
  }, 3500);
  return () => {
    queue.close();
    clearInterval(timer);
    socket.off("cases-version", queue.change);
    socket.disconnect();
  };
}
