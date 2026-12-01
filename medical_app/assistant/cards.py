"""变化解释卡片的数据投影，不参与统计或会话管理。"""
from math import fsum


def change_card(context, summary, batches, warnings):
    target = context.get('targetDisease') or '所选病例'
    metric = context.get('metric', 'share')
    before, after = summary['share']['before'], summary['share']['after']
    if context['fromVersionId'] == context['toVersionId']:
        headline = f"当前为单一基线：{target} {summary['numerator']['after']} 条，筛选范围共 {summary['denominator']['after']} 条。"
    elif metric == 'share' and before is not None and after is not None:
        headline = f"{target}构成比由 {before:.2f}% 变为 {after:.2f}%，变化 {summary['share']['diffPp']:+.2f} 个百分点。"
    else:
        headline = f"{target}由 {summary['numerator']['before']} 条变为 {summary['numerator']['after']} 条，净变化 {summary['numerator']['net']:+d} 条。"
    known = [b for b in batches if b['opType'] != 'unrecorded']
    ordered = sorted(known, key=lambda b: abs(b.get('shareImpactExact', b.get('shareImpactPp')) or 0)
                     if metric == 'share' else abs(b['numNet']), reverse=True)
    selected = context.get('operationKey')
    if selected:
        ordered.sort(key=lambda b: b['operationKey'] != selected)
    shown, rest = ordered[:3], ordered[3:]
    impacts = [b.get('shareImpactExact', b.get('shareImpactPp')) for b in rest]
    limitations = list(warnings)
    if any(b['opType'] == 'unrecorded' for b in batches):
        limitations.append('存在历史来源未记录的变更，不能全部归到已知批次。')
    if not summary['share']['calculable']:
        limitations.append('至少一个版本没有可计算分母，构成比变化不可计算。')
    return {'headline': headline, 'batches': shown, 'others': {
        'count': len(rest), 'numNet': sum(b['numNet'] for b in rest),
        'denNet': sum(b['denNet'] for b in rest),
        'shareImpactPp': fsum(impacts) if all(value is not None for value in impacts) else None},
        'limitations': list(dict.fromkeys(limitations)),
        'focusOperationKey': selected}
