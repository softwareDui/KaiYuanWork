// 只从成功响应与其请求参数构建范围，避免新筛选配上旧图表。
export function freezeDashboardScope(response,params) {
  const filters=params.get("sex") ? {sex:params.get("sex")} : {};
  if(params.has("filter")) filters.chart={kind:params.get("filter"),parts:params.getAll("value")};
  return JSON.parse(JSON.stringify({versionId:response.progress.versionId,filters}));
}

// 首页统计图表注册表，框选入口与分析范围共用，避免只接入部分图表。
export const dashboardCharts = [
 [".age-panel","age","ageBand","年龄与性别"],
 [".flow-chart","flow","syndrome","证型—方剂—药味"],
 [".diagnosis-panel","diagnosis","western","诊断记录结构"],
 [".radar-panel","radar","symptom","主诉对比雷达"],
 [".formula-panel","formula","formula","方剂构成"],
 [".symptoms-panel","symptom","symptom","主诉热点"],
 [".age-heat-panel","heat","symptom","年龄段主诉画像"],
 [".herb-panel","herbs","herb","中药共现"],
 [".syndrome-panel","syndrome","syndrome","证型频次"],
 [".coverage-panel","pairs","herb","常见药对"],
 [".body-panel","body","ageBand","各年龄段平均身高 / 体重"],
].map(([selector,chartId,dimension,label])=>({selector,chartId,dimension,label}));
