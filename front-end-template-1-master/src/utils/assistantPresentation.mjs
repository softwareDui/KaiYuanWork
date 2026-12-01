const clone = (value) => JSON.parse(JSON.stringify(value));

export function analysisTitle(context = {}) {
  if (!context.targetDisease && context.metric === "count")
    return "解释病例总数";
  if (context.targetDisease)
    return `解释${context.targetDisease}病例${
      context.metric === "count" ? "数" : "构成比"
    }`;
  return `解释${
    {
      age: "年龄分布",
      disease: "病种构成",
      gender: "性别分布",
      department: "科室构成",
      hospital: "医院构成",
      body: "身高体重",
    }[context.topic] || "当前数据"
  }`;
}

export function analysisScope(context = {}) {
  const version =
    context.fromVersionId != null
      ? `V${context.fromVersionId} → V${context.toVersionId}`
      : `V${context.versionId || "—"}`;
  return `${context.source === "sandbox" ? "演示数据 · " : ""}${
    context.filterText || "全部记录"
  } · ${version}`;
}

export function buildChartContext(
  overview,
  tracking,
  { topic, targetDisease = null, changes = false, metric = "share" }
) {
  const context = clone(overview.analysisContext);
  Object.assign(context, { topic, targetDisease, metric });
  if (changes)
    Object.assign(context, {
      mode: "changes",
      fromVersionId: (tracking.previousVersion || tracking.currentVersion).id,
      toVersionId: tracking.currentVersion.id,
    });
  return context;
}

export function demoEvidence(
  comparison,
  { metric = "share", operationKey = null } = {}
) {
  const original = clone(comparison);
  const context = {
    source: "sandbox",
    topic: "disease",
    metric,
    targetDisease: original.context.targetDisease,
    filters: original.context.filters || {},
    filterText: original.context.filterText,
    fromVersionId: original.context.fromVersion.id,
    toVersionId: original.context.toVersion.id,
    versionId: original.context.toVersion.id,
    operationKey,
  };
  const batches = original.batches.filter(
    (item) => item.opType !== "unrecorded"
  );
  batches.sort(
    (a, b) =>
      Math.abs(metric === "share" ? b.shareImpactPp || 0 : b.numNet) -
      Math.abs(metric === "share" ? a.shareImpactPp || 0 : a.numNet)
  );
  if (operationKey)
    batches.sort(
      (a, b) =>
        Number(a.operationKey !== operationKey) -
        Number(b.operationKey !== operationKey)
    );
  const rest = batches.slice(3);
  const query = (operation, scope) => ({
    sandbox: "1",
    target: context.targetDisease,
    from: context.fromVersionId,
    to: context.toVersionId,
    ...(operation ? { operation } : {}),
    scope,
    analysisFilters: JSON.stringify(context.filters),
  });
  const actions = batches.flatMap((item) =>
    ["all", "denominator"].map((scope) => ({
      operationKey: item.operationKey,
      scope,
      label: scope === "all" ? "查看对应批次" : "核对分母",
      path: "/change-trace",
      query: query(item.operationKey, scope),
    }))
  );
  actions.push({
    label: "查看完整批次列表",
    scope: "all",
    path: "/change-trace",
    query: query(null, "all"),
  });
  return {
    context,
    result: {
      topic: "changes",
      metric,
      summary: original.summary,
      hasComparison: context.fromVersionId !== context.toVersionId,
      card: {
        headline: original.narrative,
        batches: batches.slice(0, 3),
        others: {
          count: rest.length,
          numNet: rest.reduce((n, b) => n + b.numNet, 0),
          denNet: rest.reduce((n, b) => n + b.denNet, 0),
          shareImpactPp: rest.every((b) => b.shareImpactPp != null)
            ? rest.reduce((n, b) => n + b.shareImpactPp, 0)
            : null,
        },
        limitations: [
          "演示数据，本地说明；不进入真实数据会话。",
          ...(original.warnings || []),
        ],
        focusOperationKey: operationKey,
      },
    },
    actions,
  };
}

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
