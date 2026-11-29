import io
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _build_top_disease_chart_bytes(filtered_cases):
    """生成疾病分布 Top5 柱状图的 PNG 字节，用于 PDF / Word 报告导出。"""
    if not filtered_cases:
        return None

    counts = Counter()
    for r in filtered_cases:
        if len(r) > 1:
            t = r[1] or "未知"
            counts[t] += 1

    if not counts:
        return None

    top_items = counts.most_common(5)
    labels = [item[0] for item in top_items]
    values = [item[1] for item in top_items]

    try:
        plt.rcParams["font.sans-serif"] = ["SimSun", "Microsoft YaHei", "Arial Unicode MS"]
        plt.rcParams["axes.unicode_minus"] = False
        fig, ax = plt.subplots(figsize=(4, 3), dpi=120)
        ax.bar(labels, values, color="#4e79a7")
        ax.set_title("疾病分布 Top5")
        ax.set_ylabel("病例数")
        ax.set_xlabel("疾病类型")
        for i, v in enumerate(values):
            ax.text(i, v, str(v), ha="center", va="bottom", fontsize=9)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        return buf.getvalue()
    except Exception as e:
        print("生成疾病分布图失败：", e)
        return None


def _build_dimension_chart_for_export(filtered_cases, params):
    """根据前端选择的维度（age / gender / department）生成一组统计图。

    返回列表 charts：[{"title": ..., "bytes": ...}, ...]
    - 如果未选择维度或都没有数据，则退回到一张“疾病分布（Top 5）”。
    """
    dims = []
    try:
        dims = params.get('dimensions') or []
        if not isinstance(dims, list):
            dims = []
    except Exception:
        dims = []

    charts = []

    def _build_bar(labels, values, title, xlabel):
        try:
            plt.rcParams["font.sans-serif"] = ["SimSun", "Microsoft YaHei", "Arial Unicode MS"]
            plt.rcParams["axes.unicode_minus"] = False
            fig, ax = plt.subplots(figsize=(4, 3), dpi=120)
            ax.bar(labels, values, color="#4e79a7")
            ax.set_title(title)
            ax.set_ylabel("病例数")
            ax.set_xlabel(xlabel)
            for i, v in enumerate(values):
                ax.text(i, v, str(v), ha="center", va="bottom", fontsize=9)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png")
            plt.close(fig)
            buf.seek(0)
            return buf.getvalue()
        except Exception as e:
            print("生成维度统计图失败：", e)
            return None

    # 年龄段维度（优先）
    if 'age' in dims:
        bins = {
            "<18": 0,
            "18-30": 0,
            "31-45": 0,
            "46-60": 0,
            ">60": 0,
        }
        for r in filtered_cases:
            if len(r) > 3:
                try:
                    age = float(r[3])
                except Exception:
                    continue
                if age < 18:
                    bins["<18"] += 1
                elif age <= 30:
                    bins["18-30"] += 1
                elif age <= 45:
                    bins["31-45"] += 1
                elif age <= 60:
                    bins["46-60"] += 1
                else:
                    bins[">60"] += 1
        labels = [k for k, v in bins.items() if v > 0]
        values = [v for v in bins.values() if v > 0]
        if labels:
            img_bytes = _build_bar(labels, values, "按年龄段分布", "年龄段")
            if img_bytes:
                charts.append({"title": "按年龄段分布", "bytes": img_bytes})

    # 性别维度（其次）
    if 'gender' in dims:
        counts = Counter()
        for r in filtered_cases:
            if len(r) > 2:
                g = (r[2] or "未知").strip() or "未知"
                counts[g] += 1
        if counts:
            labels = list(counts.keys())
            values = [counts[k] for k in labels]
            img_bytes = _build_bar(labels, values, "按性别分布", "性别")
            if img_bytes:
                charts.append({"title": "按性别分布", "bytes": img_bytes})

    # 科室维度（最后）
    if 'department' in dims:
        counts = Counter()
        for r in filtered_cases:
            if len(r) > 8:
                d = (r[8] or "未知").strip() or "未知"
                counts[d] += 1
        if counts:
            top_items = counts.most_common(5)
            labels = [item[0] for item in top_items]
            values = [item[1] for item in top_items]
            img_bytes = _build_bar(labels, values, "按科室分布 Top5", "科室")
            if img_bytes:
                charts.append({"title": "按科室分布（Top 5）", "bytes": img_bytes})

    # 如果完全没有选择维度或都没有数据，则退回疾病分布 Top5
    if not charts:
        fallback = _build_top_disease_chart_bytes(filtered_cases)
        if fallback:
            charts.append({"title": "疾病分布（Top 5）", "bytes": fallback})

    return charts
