<template><AssistantPanel :class="{ 'assistant-page': !scope }" :compact="!!scope" :scope="scope" /></template>
<script>
import AssistantPanel from "../components/assistant/AssistantPanel.vue";
import "./AiChatModern.css";
export default {components:{AssistantPanel},props:["scope"]};
</script>
