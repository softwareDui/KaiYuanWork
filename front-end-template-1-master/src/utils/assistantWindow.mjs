// Keep the complete window reachable after dragging or viewport changes.
export function fitAssistantWindow(viewport, position) {
  const gap = viewport.width < 600 ? 8 : 24;
  const width = Math.min(960, Math.max(0, viewport.width - gap * 2));
  const height = Math.min(760, Math.max(0, viewport.height - gap * 2));
  const clamp = (value, max) => Math.max(gap, Math.min(value, max));
  return {
    width,
    height,
    left: clamp(position?.left ?? (viewport.width - width) / 2, viewport.width - width - gap),
    top: clamp(position?.top ?? (viewport.height - height) / 2, viewport.height - height - gap),
  };
}
