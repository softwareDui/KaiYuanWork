import {dashboardCharts} from "./tcmAssistantScope.mjs";
import {labels, scopeName} from "../api/tcm";
export function analysisTitle(context={}) {
  const chartLabel = context.chartId === "pairs" ? "常见药对" : dashboardCharts.find(item => item.chartId === context.chartId)?.label;
  return "分析" + (context.label || chartLabel || labels[context.dimension] || "医案数据");
}
export function analysisScope(context={}) { return scopeName(context.filters || {})+" · "+(context.afterVersionId ? `V${context.afterVersionId} → V${context.versionId}` : `V${context.versionId || "—"}`); }
export function activeAnalysisContext(conversation) {
  if (!conversation) return null;
  const messages = conversation.messages || [];
  const pending = [...messages]
    .reverse()
    .find(
      (item) =>
        item.role === "user" && ["sending", "pending"].includes(item.status)
    );
  if (pending?.entryContext) return pending.entryContext;
  if (pending?.replyTo) {
    const original = messages.find(
      (item) =>
        item.role === "assistant" &&
        item.requestId === pending.replyTo.requestId
    );
    const evidence = original?.evidence?.[pending.replyTo.evidenceIndex];
    if (evidence) return evidence.context;
  }
  return conversation.context;
}
