import Vue from 'vue'
import App from './App.vue'
import router from './router'
// 必须在 Vue.use(dataV) 之前加载：让 DataV 边框随容器尺寸自动重绘
import '@/utils/dataVResize'
import dataV from '@jiaminghi/data-view'
import VueParticles from 'vue-particles'
import axios from '@/api/axios'
import "@/course.css"

import Dialog from 'element-ui/lib/dialog'
import Message from 'element-ui/lib/message'
import 'element-ui/lib/theme-chalk/base.css'
import 'element-ui/lib/theme-chalk/icon.css'
import 'element-ui/lib/theme-chalk/dialog.css'
import 'element-ui/lib/theme-chalk/message.css'

Vue.use(VueParticles)
Vue.use(dataV)
Vue.use(Dialog)
Vue.prototype.$message = Message
Vue.config.productionTip = false
Vue.prototype.$http = axios
new Vue({
    router,
    render: h => h(App)
}).$mount('#app')
