export function conversationGroups(conversations, now = new Date()) {
  const start = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  ).getTime();
  const day = 86400000;
  const ordered = [...conversations].sort(
    (a, b) =>
      Number(!!b.pinned) - Number(!!a.pinned) ||
      (a.pinned && b.pinned
        ? new Date(b.pinnedAt) - new Date(a.pinnedAt)
        : new Date(b.updatedAt) - new Date(a.updatedAt))
  );
  const groups = new Map();
  for (const item of ordered) {
    const date = new Date(item.updatedAt);
    const age =
      (start -
        new Date(
          date.getFullYear(),
          date.getMonth(),
          date.getDate()
        ).getTime()) /
      day;
    const label = item.pinned
      ? "置顶"
      : age <= 0
      ? "今天"
      : age === 1
      ? "昨天"
      : age < 7
      ? "7天内"
      : age < 30
      ? "30天内"
      : Number.isNaN(date.getTime())
      ? "更早"
      : `${date.getFullYear()}年${date.getMonth() + 1}月`;
    if (!groups.has(label)) groups.set(label, []);
    groups.get(label).push(item);
  }
  return [...groups].map(([label, items]) => ({ label, items }));
}
