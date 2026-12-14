import Vue from 'vue'
import VueRouter from 'vue-router'

Vue.use(VueRouter)

// 各页面独立打包，访问预测页时才加载人体模型相关依赖。
const routes = [{
    path: '/',
    name: 'Index',
    component: () => import(/* webpackChunkName: "index" */ "../views/Index.vue"),
    meta: { name: '首页' }
}, {
    path: '/pred',
    name: 'Pred',
    component: () => import(/* webpackChunkName: "pred" */ "../views/Pred.vue"),
    meta: { name: "中医证型预测" }
},
{
    path: '/tableData',
    name: 'TableData',
    component: () => import(/* webpackChunkName: "tabledata" */ "../views/TableData.vue"),
    meta: { name: "医案管理" }
},
{
    path: '/report',
    name: 'Report',
    component: () => import(/* webpackChunkName: "report" */ "../views/Report.vue"),
    meta: { name: "报告生成" }
},
{
    path: '/ai-chat',
    name: 'AiChat',
    component: () => import(/* webpackChunkName: "aichat" */ "../views/AiChat.vue"),
    meta: { name: "分析助手" }
},
{
    path: '/group-compare',
    name: 'GroupCompare',
    component: () => import(/* webpackChunkName: "groupcompare" */ "../views/GroupCompare.vue"),
    meta: { name: "分组对比" }
},
{
    path: '/change-trace',
    redirect: { name: 'GroupCompare', query: { mode: 'batches' } }
}]

const router = new VueRouter({
    mode: 'history',
    base: process.env.BASE_URL,
    routes
})

export default router
