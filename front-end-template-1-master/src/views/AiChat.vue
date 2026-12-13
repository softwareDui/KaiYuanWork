<template>
  <!-- 独立页面：带页头；嵌入弹窗（传入 scope）时只渲染助手面板 -->
  <div v-if="!scope" class="assistant-route">
    <div class="ui-ph">
      <div><div class="ui-crumb"><b>05</b> / ASSISTANT</div><h1>分析助手</h1></div>
      <div class="ui-act"><span class="ui-sub">基于本地统计结果回答 · 不上传原始病历</span></div>
    </div>
    <AssistantPanel class="assistant-page" :compact="false" :scope="scope" />
  </div>
  <AssistantPanel v-else :compact="true" :scope="scope" />
</template>
<script>
import AssistantPanel from "../components/assistant/AssistantPanel.vue";
import "./AiChatModern.css";
export default {components:{AssistantPanel},props:["scope"]};
</script>
