import Vue from "vue";
import io from "socket.io-client";
import http from "./axios";

// 整个应用共享连接和会话；侧栏关闭、页面切换不会清除分析状态。
export const assistantState = Vue.observable({
  conversations: [],
  currentId: null,
  connected: false,
  error: "",
  ready: false,
  latestVersionId: null,
  drawerOpen: false,
  opening: false,
  drawerContext: null,
  demoEvidence: null,
});
let socket;
let initialization;
const refreshing = new Set();
const chartQueue = [];
let chartConversationId = null;
let chartOpening = Promise.resolve();
function drainChartQueue() {
  if (!assistantState.connected || !chartQueue.length) return;
  const next = chartQueue[0];
  if (sendQuestion(next.question, undefined, next.id, null, next.context))
    chartQueue.shift();
}
const uuid = () =>
  window.crypto.randomUUID
    ? window.crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;

function upsert(conversation) {
  const existing = assistantState.conversations.find(
    (item) => item.id === conversation.id
  );
  if (existing) {
    // 不让较早发出的轮询响应覆盖刚从 Socket 收到的已完成回答。
    const unconfirmed = (existing.messages || []).some(
      (item) =>
        item.role === "assistant" &&
        !item.time &&
        !(conversation.messages || []).some(
          (remote) =>
            remote.role === "assistant" && remote.requestId === item.requestId
        )
    );
    if (unconfirmed) {
      setTimeout(
        () => refreshConversation(conversation.id).catch(() => {}),
        250
      );
      return;
    }
    // 网络请求发出后又有新消息到达时，保留尚未入库的待发送消息。
    const local = (existing.messages || []).filter(
      (item) =>
        item.role === "user" &&
        item.status === "sending" &&
        !(conversation.messages || []).some(
          (remote) => remote.requestId === item.requestId
        )
    );
    Object.assign(existing, conversation, {
      messages: [
        ...(conversation.messages || existing.messages || []),
        ...local,
      ],
    });
  } else
    assistantState.conversations.unshift({ messages: [], ...conversation });
}

export async function refreshConversation(id = assistantState.currentId) {
  if (!id || refreshing.has(id)) return;
  refreshing.add(id);
  try {
    upsert((await http.get(`/assistant/conversations/${id}`)).data);
  } finally {
    refreshing.delete(id);
    drainChartQueue();
  }
}

function connect() {
  if (socket) return;
  socket = io(`http://${window.location.hostname}:5001/ws/chat`, {
    transports: ["websocket"],
    withCredentials: true,
  });
  socket.on("connect", () => {
    assistantState.connected = true;
    assistantState.error = "";
    drainChartQueue();
    refreshConversation().catch(() => {});
  });
  socket.on("disconnect", () => {
    assistantState.connected = false;
  });
  socket.on("connect_error", () => {
    assistantState.connected = false;
    assistantState.error = "对话服务连接中，请稍候";
  });
  socket.on("response", (data) => {
    if (!data.conversationId || !data.requestId) return;
    const conversation = assistantState.conversations.find(
      (item) => item.id === data.conversationId
    );
    if (!conversation) return;
    if (data.type === "error") {
      if (data.errorType === "CONVERSATION_BUSY") return;
      const question = conversation.messages.find(
        (item) => item.role === "user" && item.requestId === data.requestId
      );
      if (question) Vue.set(question, "status", "failed");
      Vue.set(conversation, "error", data.message);
    } else {
      const question = conversation.messages.find(
        (item) => item.role === "user" && item.requestId === data.requestId
      );
      if (question) Vue.set(question, "status", "complete");
      if (
        !conversation.messages.some(
          (item) =>
            item.role === "assistant" && item.requestId === data.requestId
        )
      ) {
        conversation.messages.push({ role: "assistant", ...data });
      }
      Vue.set(conversation, "context", data.context);
      Vue.set(conversation, "error", "");
      refreshConversation(data.conversationId).catch(() => {});
    }
    drainChartQueue();
  });
  // 回答完成时若恰好断线，从持久化记录恢复，无需重新调用模型。
  setInterval(() => {
    assistantState.conversations
      .filter((item) =>
        (item.messages || []).some(
          (m) => m.status === "pending" || m.status === "sending"
        )
      )
      .forEach((item) => refreshConversation(item.id).catch(() => {}));
  }, 5000);
}

export async function initializeAssistant() {
  if (initialization) return initialization;
  initialization = (async () => {
    assistantState.conversations = (
      await http.get("/assistant/conversations")
    ).data.map((item) => ({ ...item, messages: [] }));
    if (
      !assistantState.conversations.length &&
      !localStorage.getItem("assistant_legacy_imported")
    ) {
      let legacy = [];
      try {
        legacy = JSON.parse(
          localStorage.getItem("ai_chat_conversations") || "[]"
        );
      } catch (_) {
        /* 不覆盖损坏的旧存储 */
      }
      if (Array.isArray(legacy)) {
        for (const item of legacy.slice(0, 20).reverse()) {
          if (!Array.isArray(item.messages) || !item.messages.length) continue;
          const imported = (
            await http.post("/assistant/conversations", {
              history: item.messages.slice(-100).map((message) => ({
                role: message.role,
                content: message.content,
              })),
              title: item.title || "历史对话",
            })
          ).data;
          upsert(imported);
        }
      }
      localStorage.setItem("assistant_legacy_imported", "1");
    }
    const saved = localStorage.getItem("assistant_current_id");
    assistantState.currentId = assistantState.conversations.some(
      (item) => item.id === saved
    )
      ? saved
      : (assistantState.conversations[0] || {}).id;
    if (!assistantState.currentId) await createConversation();
    else await refreshConversation();
    assistantState.ready = true;
    connect();
  })().catch((error) => {
    initialization = null;
    assistantState.error =
      (error.response && error.response.data.message) || "助手加载失败，请重试";
    throw error;
  });
  return initialization;
}

export async function selectConversation(id) {
  assistantState.currentId = id;
  localStorage.setItem("assistant_current_id", id);
  await refreshConversation(id);
}

export async function createConversation(context = {}) {
  const conversation = (
    await http.post("/assistant/conversations", { context })
  ).data;
  upsert(conversation);
  assistantState.currentId = conversation.id;
  localStorage.setItem("assistant_current_id", conversation.id);
  return conversation;
}

export async function renameConversation(id, title) {
  await http.patch(`/assistant/conversations/${id}`, { title });
  const item = assistantState.conversations.find(
    (conversation) => conversation.id === id
  );
  if (item) item.title = title;
}

export async function deleteConversation(id) {
  await http.delete(`/assistant/conversations/${id}`);
  assistantState.conversations = assistantState.conversations.filter(
    (item) => item.id !== id
  );
  if (assistantState.currentId === id) {
    if (assistantState.conversations.length)
      await selectConversation(assistantState.conversations[0].id);
    else await createConversation();
  }
}

export function sendQuestion(
  content,
  retryId,
  conversationId = assistantState.currentId,
  replyTo = null,
  entryContext = null
) {
  const conversation = assistantState.conversations.find(
    (item) => item.id === conversationId
  );
  if (!conversation || !content.trim() || !assistantState.connected)
    return false;
  if (
    conversation.messages.some(
      (item) => item.status === "sending" || item.status === "pending"
    )
  )
    return false;
  const requestId = retryId || uuid();
  let question = conversation.messages.find(
    (item) => item.role === "user" && item.requestId === requestId
  );
  if (question) Vue.set(question, "status", "sending");
  else {
    question = {
      role: "user",
      content,
      requestId,
      status: "sending",
      time: new Date().toISOString(),
      replyTo,
      entryContext,
    };
    conversation.messages.push(question);
  }
  Vue.set(conversation, "error", "");
  socket.emit("message", {
    content,
    requestId,
    conversationId: conversation.id,
    replyTo: question.replyTo || null,
    entryContext: question.entryContext || null,
  });
  return true;
}

export function startChartAnalysis(context, question) {
  const frozen = JSON.parse(JSON.stringify(context));
  chartOpening = chartOpening
    .catch(() => {})
    .then(() => openChartAnalysis(frozen, question));
  return chartOpening;
}

async function openChartAnalysis(context, question) {
  assistantState.drawerOpen = true;
  assistantState.drawerContext = JSON.parse(JSON.stringify(context));
  assistantState.demoEvidence = null;
  assistantState.opening = true;
  try {
    await initializeAssistant();
    let conversation =
      assistantState.conversations.find(
        (item) => item.id === chartConversationId
      ) ||
      assistantState.conversations.find(
        (item) => item.id === assistantState.currentId && !item.messages.length
      );
    if (!conversation) {
      conversation = await createConversation(context);
    } else await selectConversation(conversation.id);
    chartConversationId = conversation.id;
    chartQueue.push({
      id: conversation.id,
      context: JSON.parse(JSON.stringify(context)),
      question,
    });
    drainChartQueue();
  } finally {
    assistantState.opening = false;
  }
}

export function openDemoAnalysis(evidence) {
  assistantState.demoEvidence = JSON.parse(JSON.stringify(evidence));
  assistantState.drawerContext = assistantState.demoEvidence.context;
  assistantState.opening = false;
  assistantState.drawerOpen = true;
}

export async function checkLatestVersion() {
  const data = (await http.get("/assistant/versions")).data;
  assistantState.latestVersionId = data.latestVersionId;
}
