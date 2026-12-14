<template>
  <section v-if="!scope" class="assistant-route" aria-label="分析助手">
    <AssistantPanel class="assistant-page" :compact="false" :scope="scope" />
  </section>
  <AssistantPanel v-else :compact="true" :scope="scope" />
</template>
<script>
import AssistantPanel from "../components/assistant/AssistantPanel.vue";
import "./AiChatModern.css";
export default {components:{AssistantPanel},props:["scope"]};
</script>
