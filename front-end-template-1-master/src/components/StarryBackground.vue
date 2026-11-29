<template>

  <div id="background-container">
    <vue-particles
        class="login-bg"
      color="#39AFFD"
      :particleOpacity="0.2"
      :particlesNumber="100"
      shapeType="circle"
      :particleSize="5"
      linesColor="#8DD1FE"
      :linesWidth="1"
      :lineLinked="true"
      :lineOpacity="0.4"
      :linesDistance="150"
      :moveSpeed="3"
      :hoverEffect="true"
      hoverMode="grab"
      :clickEffect="true"
      clickMode="push"
      >
      </vue-particles>
  </div>
</template>

<script>
export default {
  data(){
    return {

    }
  },
  components: {
  },
};
</script>


<style>
/* 背景固定铺满视口，不随内容宽度/滚动变化，也不会撑出滚动条 */
#particles-js{
  width: 100%;
  height: 100%;
  position: absolute;
  inset: 0;
}
#background-container{
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: -1;
  background: #051231;
  overflow: hidden;
}
</style>