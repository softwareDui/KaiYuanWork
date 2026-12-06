import http from "./axios";

export const labels = {
  syndrome: "证型",
  formula: "方剂",
  western: "西医诊断",
  symptom: "主诉关键词",
  herb: "药味",
  sex: "性别",
  ageBand: "年龄段",
};
export const ages = ["0–17岁", "18–29岁", "30–44岁", "45–59岁", "60–74岁", "75岁及以上"];
export function scopeName(filters) {
  return (
    Object.entries(filters)
      .map(([k, v]) =>
        k === "chart"
          ? v.label
          : k === "missingField"
          ? "未记录" + labels[v]
          : (labels[k] || "文本含") + " " + (k === "ageBand" ? ages[v] : v)
      )
      .join(" · ") || "全部医案"
  );
}
export const pct = (a, b) => (b ? ((100 * a) / b).toFixed(2) + "%" : "—");
export const errorText = (e) => e.response?.data?.message || "服务暂时不可用，请稍后重试";
export const get = async (url) => (await http.get(url)).data;
export const post = async (url, data) => (await http.post(url, data, { timeout: 90000 })).data;
export async function download(url, data, name) {
  const blob = await http.post(url, data, { responseType: "blob", timeout: 180000 });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
