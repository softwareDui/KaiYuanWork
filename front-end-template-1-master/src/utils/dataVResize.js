/**
 * DataV 的边框/装饰组件只在「窗口 resize」或「自身 style 属性变化」时重新测量尺寸。
 * 当内容异步加载、栅格换列、侧栏折叠等导致容器尺寸变化时，SVG 边框不会跟着更新，
 * 就会出现边框比内容小、内容"超出框框"的情况。
 *
 * 这里在组件注册（Vue.use(dataV)）之前给共享的 autoResize mixin 补一个 ResizeObserver，
 * 让所有 DataV 组件在任意尺寸变化时都能自动重绘。必须在 Vue.use(dataV) 之前 import。
 */
import autoResize from '@jiaminghi/data-view/lib/mixin/autoResize'

const methods = autoResize.methods
const originalBind = methods.bindDomResizeCallback
const originalUnbind = methods.unbindDomResizeCallback

methods.bindDomResizeCallback = function bindDomResizeCallback () {
  originalBind.call(this)
  if (typeof window === 'undefined' || !window.ResizeObserver || !this.dom) return

  let lastW = this.dom.clientWidth
  let lastH = this.dom.clientHeight
  this.__resizeObserver = new window.ResizeObserver(() => {
    const dom = this.dom
    if (!dom) return
    const w = dom.clientWidth
    const h = dom.clientHeight
    // 只有尺寸真的变化才重绘，避免无意义的循环
    if (w === lastW && h === lastH) return
    lastW = w
    lastH = h
    if (typeof this.debounceInitWHFun === 'function') this.debounceInitWHFun()
  })
  this.__resizeObserver.observe(this.dom)
}

methods.unbindDomResizeCallback = function unbindDomResizeCallback () {
  if (this.__resizeObserver) {
    this.__resizeObserver.disconnect()
    this.__resizeObserver = null
  }
  originalUnbind.call(this)
}
