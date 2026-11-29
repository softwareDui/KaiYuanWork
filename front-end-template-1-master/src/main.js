import Vue from 'vue'
import App from './App.vue'
import router from './router'
// 必须在 Vue.use(dataV) 之前加载：让 DataV 边框随容器尺寸自动重绘
import '@/utils/dataVResize'
import dataV from '@jiaminghi/data-view'
import VueParticles from 'vue-particles'
import axios from '@/api/axios'
import * as echarts from 'echarts';
import "@/utils/echarts-wordcloud.min.js"

// Element UI 按需引入：项目只用到 Dialog（分组对比下钻）、Message（操作提示）、MessageBox（$confirm）。
// 新用到其他 Element 组件时，在这里补充对应的 lib/xxx 与 theme-chalk/xxx.css。
import Dialog from 'element-ui/lib/dialog'
import Message from 'element-ui/lib/message'
import MessageBox from 'element-ui/lib/message-box'
import 'element-ui/lib/theme-chalk/base.css'
import 'element-ui/lib/theme-chalk/icon.css'
import 'element-ui/lib/theme-chalk/dialog.css'
import 'element-ui/lib/theme-chalk/message.css'
import 'element-ui/lib/theme-chalk/message-box.css'
import 'element-ui/lib/theme-chalk/button.css'

Vue.use(VueParticles)
Vue.use(dataV)
Vue.use(Dialog)
Vue.prototype.$message = Message
Vue.prototype.$msgbox = MessageBox
Vue.prototype.$alert = MessageBox.alert
Vue.prototype.$confirm = MessageBox.confirm
Vue.config.productionTip = false
Vue.prototype.$http = axios
Vue.prototype.$echarts = echarts
new Vue({
    router,
    render: h => h(App)
}).$mount('#app')
