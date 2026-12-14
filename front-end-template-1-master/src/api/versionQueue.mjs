// 每个订阅者独立维护已完成版本。刷新期间只保留最大版本，避免旧响应覆盖新页面。
export function createVersionQueue(refresh, onError) {
  let completed = -1;
  let newest = -1;
  let retry = false;
  let busy = false;
  let closed = false;

  async function change(next) {
    if (closed || !Number.isSafeInteger(next) || next <= newest) return;
    newest = next;
    if (busy) return;
    busy = true;
    try {
      while (!closed && completed < newest) {
        const target = newest;
        try {
          await refresh(target);
          completed = target;
          retry = false;
        } catch (error) {
          onError(error);
          // 失败时若已有更新通知，立即处理它。否则交给下一次轮询重试。
          if (target === newest) {
            newest = completed;
            retry = true;
            break;
          }
        }
      }
    } finally {
      busy = false;
    }
  }

  return {
    change,
    needsSync: () => !busy && !closed && (completed < 0 || retry),
    close() { closed = true; },
  };
}
