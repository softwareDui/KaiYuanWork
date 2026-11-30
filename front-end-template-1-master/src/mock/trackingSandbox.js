/**
 * 多批次归因演练沙盒（仅前端内存计算，不修改数据库）。
 * 用于在尚无真实多批次采集合并历史时，完整演示：
 *   - V100 -> V101 -> V102 -> V103 的跨批次构成比上升与分母稀释
 *   - 分页提交（批次 A 两页检查 50 条、未变 30 条、净增 20 条）
 *   - 病例字段修订（年龄 未知 -> 65 岁进入 60+ 筛选）与混合流入/流出
 *   - V104 文件导入与病例移除
 */

const TRIGGER_LABELS = {
  system: '系统初始化',
  manual: '手动定向采集',
  realtime: '实时自动采集',
  daily: '每日定时补采',
  file_upload: '文件导入',
  rollback: '版本回滚',
};

const OP_TYPE_LABELS = {
  init: '基线初始化',
  crawl: '爬虫采集',
  import: '文件导入',
  rollback: '版本回滚',
};

const CHANGE_TYPE_LABELS = {
  insert: '新增',
  update: '修订',
  delete: '移除',
  mixed: '多次变更',
};

const DIFF_LABELS = [
  ['type', '病种'],
  ['gender', '性别'],
  ['age', '年龄'],
  ['department', '科室'],
  ['docHospital', '医院'],
  ['time', '就诊时间'],
];

function pad2(n) {
  return String(n).padStart(2, '0');
}

function makeBaselineCases() {
  const rows = {};
  const specs = [
    ['感冒', 20, '呼吸内科', '北京协和医院'],
    ['高血压', 25, '心血管内科', '北京安贞医院'],
    ['肺炎', 15, '呼吸内科', '中日友好医院'],
    ['胃炎', 15, '消化内科', '北京友谊医院'],
    ['骨折', 15, '骨科', '北京积水潭医院'],
    ['抑郁症', 10, '精神心理科', '北京安定医院'],
  ];
  let idx = 1;
  specs.forEach(([disease, count, dept, hosp]) => {
    for (let i = 0; i < count; i++) {
      const uid = `sbx-base-${idx}`;
      let age = String(22 + ((idx * 7) % 45));
      if (disease === '感冒' && i === 0) age = '未知'; // V104 将被修订补全为 65 岁
      if (disease === '感冒' && i === 1) age = '68';
      rows[uid] = {
        uid,
        traceCode: `TRC-SBX${String(idx).padStart(5, '0')}`,
        type: disease,
        gender: idx % 2 === 0 ? '女' : '男',
        age,
        department: dept,
        docHospital: hosp,
        time: `01.${pad2(1 + (idx % 15))}`,
      };
      idx += 1;
    }
  });
  return rows;
}

function makeCommitEvents() {
  const base = makeBaselineCases();

  // V101: 批次 A 第 1 页（检查 30 条，未变 18 条，新增 12 条感冒）
  const v101Events = [];
  for (let i = 1; i <= 12; i++) {
    const uid = `sbx-a1-${i}`;
    v101Events.push({
      case_uid: uid,
      traceCode: `TRC-A1${String(i).padStart(6, '0')}`,
      change_type: 'insert',
      beforeRec: null,
      afterRec: {
        uid,
        type: '感冒',
        gender: i % 2 === 0 ? '女' : '男',
        age: String(18 + i * 3),
        department: '呼吸内科',
        docHospital: '北京协和医院',
        time: '02.01',
      },
    });
  }

  // V102: 批次 B 实时采集肺炎（检查 12 条，未变 7 条，新增 5 条肺炎 -> 稀释感冒占比）
  const v102Events = [];
  for (let i = 1; i <= 5; i++) {
    const uid = `sbx-b1-${i}`;
    v102Events.push({
      case_uid: uid,
      traceCode: `TRC-B1${String(i).padStart(6, '0')}`,
      change_type: 'insert',
      beforeRec: null,
      afterRec: {
        uid,
        type: '肺炎',
        gender: i % 2 === 1 ? '男' : '女',
        age: String(45 + i * 4),
        department: '呼吸内科',
        docHospital: '中日友好医院',
        time: '02.02',
      },
    });
  }

  // V103: 批次 A 第 2 页（检查 20 条，未变 12 条，新增 8 条感冒；批次 A 累计检查 50、未变 30、净增 20）
  const v103Events = [];
  for (let i = 1; i <= 8; i++) {
    const uid = `sbx-a2-${i}`;
    v103Events.push({
      case_uid: uid,
      traceCode: `TRC-A2${String(i).padStart(6, '0')}`,
      change_type: 'insert',
      beforeRec: null,
      afterRec: {
        uid,
        type: '感冒',
        gender: i % 2 === 0 ? '男' : '女',
        age: String(25 + i * 5),
        department: '呼吸内科',
        docHospital: '北京同仁医院',
        time: '02.03',
      },
    });
  }

  // V104: 导入 + 修订 + 移除（展示混合流入/流出与字段修订进入 60+）
  const revOld = base['sbx-base-1'];
  const v104Events = [
    {
      case_uid: revOld.uid,
      traceCode: revOld.traceCode,
      change_type: 'update',
      beforeRec: { ...revOld },
      afterRec: { ...revOld, age: '65' },
    },
    {
      case_uid: 'sbx-base-2',
      traceCode: base['sbx-base-2'].traceCode,
      change_type: 'delete',
      beforeRec: { ...base['sbx-base-2'] },
      afterRec: null,
    },
    {
      case_uid: 'sbx-imp-1',
      traceCode: 'TRC-IMP00001',
      change_type: 'insert',
      beforeRec: null,
      afterRec: {
        uid: 'sbx-imp-1',
        type: '感冒',
        gender: '女',
        age: '63',
        department: '全科医学科',
        docHospital: '北京医院',
        time: '02.04',
      },
    },
    {
      case_uid: 'sbx-imp-2',
      traceCode: 'TRC-IMP00002',
      change_type: 'insert',
      beforeRec: null,
      afterRec: {
        uid: 'sbx-imp-2',
        type: '高血压',
        gender: '男',
        age: '66',
        department: '心血管内科',
        docHospital: '北京安贞医院',
        time: '02.04',
      },
    },
  ];

  return {
    base,
    versions: [
      {
        id: 100,
        versionLabel: 'V100',
        createdAt: '2026-11-28 09:00:00',
        description: '基线版本（全库收录 100 条病例）',
        opType: 'init',
        triggerMode: 'system',
        operationKey: 'op:init',
        operationName: '初始基线快照',
        sourceCode: '初始病例库',
        targetDisease: null,
        pageNo: null,
        checkedCount: 100,
        unchangedCount: 0,
        insertedCount: 100,
        updatedCount: 0,
        removedCount: 0,
        events: [],
      },
      {
        id: 101,
        versionLabel: 'V101',
        createdAt: '2026-11-28 10:15:00',
        description: '批次 A（感冒手动定向采集 第 1 页）',
        opType: 'crawl',
        triggerMode: 'manual',
        operationKey: 'op:batchA',
        operationName: '批次 A · 感冒定向采集',
        sourceCode: '感冒',
        targetDisease: '感冒',
        pageNo: 1,
        checkedCount: 30,
        unchangedCount: 18,
        insertedCount: 12,
        updatedCount: 0,
        removedCount: 0,
        events: v101Events,
      },
      {
        id: 102,
        versionLabel: 'V102',
        createdAt: '2026-11-28 10:22:00',
        description: '批次 B（肺炎实时采集 第 1 页）',
        opType: 'crawl',
        triggerMode: 'realtime',
        operationKey: 'op:batchB',
        operationName: '批次 B · 肺炎实时采集',
        sourceCode: '肺炎',
        targetDisease: '肺炎',
        pageNo: 1,
        checkedCount: 12,
        unchangedCount: 7,
        insertedCount: 5,
        updatedCount: 0,
        removedCount: 0,
        events: v102Events,
      },
      {
        id: 103,
        versionLabel: 'V103',
        createdAt: '2026-11-28 10:30:00',
        description: '批次 A（感冒手动定向采集 第 2 页）',
        opType: 'crawl',
        triggerMode: 'manual',
        operationKey: 'op:batchA',
        operationName: '批次 A · 感冒定向采集',
        sourceCode: '感冒',
        targetDisease: '感冒',
        pageNo: 2,
        checkedCount: 20,
        unchangedCount: 12,
        insertedCount: 8,
        updatedCount: 0,
        removedCount: 0,
        events: v103Events,
      },
      {
        id: 104,
        versionLabel: 'V104',
        createdAt: '2026-11-28 11:05:00',
        description: '批量导入与患者年龄字段核验修订',
        opType: 'import',
        triggerMode: 'file_upload',
        operationKey: 'op:batchC',
        operationName: '文件导入 · supplement_2026.csv',
        sourceCode: 'supplement_2026.csv',
        targetDisease: null,
        pageNo: null,
        checkedCount: 4,
        unchangedCount: 0,
        insertedCount: 2,
        updatedCount: 1,
        removedCount: 1,
        events: v104Events,
      },
    ],
  };
}

function parseAgeInt(val) {
  if (val == null) return null;
  const s = String(val).trim();
  if (!/^\d+$/.test(s)) return null;
  return parseInt(s, 10);
}

function parseAgeBand(band) {
  const s = String(band || '').trim();
  if (s.endsWith('+')) {
    const n = parseInt(s.slice(0, -1), 10);
    return Number.isNaN(n) ? null : [n, 200];
  }
  const parts = s.split('-');
  if (parts.length === 2) {
    const l = parseInt(parts[0], 10);
    const r = parseInt(parts[1], 10);
    return Number.isNaN(l) || Number.isNaN(r) ? null : [l, r];
  }
  return null;
}

function matchDen(rec, filters) {
  if (!rec) return false;
  const f = filters || {};
  if (f.gender && f.gender.length && !f.gender.includes(rec.gender)) return false;
  if (f.disease && f.disease.length && !f.disease.includes(rec.type)) return false;
  if (f.time && f.time.length && !f.time.includes(rec.time)) return false;
  if (f.ageBand && f.ageBand.length) {
    const age = parseAgeInt(rec.age);
    if (age == null) return false;
    const hit = f.ageBand.some((b) => {
      const rng = parseAgeBand(b);
      return rng && age >= rng[0] && age < rng[1];
    });
    if (!hit) return false;
  }
  return true;
}

function matchNum(rec, filters, targetDisease) {
  if (!matchDen(rec, filters)) return false;
  if (targetDisease) return rec.type === targetDisease;
  return true;
}

function buildDiffs(b, a) {
  const prev = b || {};
  const next = a || {};
  const diffs = [];
  DIFF_LABELS.forEach(([key, label]) => {
    const bv = prev[key] || '未知';
    const av = next[key] || '未知';
    if (bv !== av) diffs.push({ field: key, label, before: bv, after: av });
  });
  return diffs;
}

function buildReason(ctype, b, a, dNum, dDen, targetDisease, diffs) {
  const tLabel = targetDisease || '目标病种';
  const dAfter = (a && a.type) || '未知病种';
  const dBefore = (b && b.type) || '未知病种';
  if (ctype === 'insert') {
    if (dNum > 0 && dDen > 0) return `新增【${dAfter}】病例且符合当前筛选条件，同时计入分母(+1)与【${tLabel}】分子(+1)`;
    if (dDen > 0) return `新增【${dAfter}】病例并符合当前筛选，计入总分母(+1)，因非【${tLabel}】而稀释其占比`;
    return `新增【${dAfter}】病例，但未命中当前筛选条件`;
  }
  if (ctype === 'delete') {
    if (dNum < 0 && dDen < 0) return `移除原【${dBefore}】病例，从分母(-1)及【${tLabel}】分子(-1)退出`;
    return `移除原【${dBefore}】病例，从总分母(-1)退出`;
  }
  const desc = diffs.map((d) => `${d.label}(${d.before}→${d.after})`).join('、');
  if (dNum > 0 && dDen > 0) return `字段修订（${desc}），新状态满足筛选与目标病种条件，进入分母(+1)与分子(+1)`;
  if (dNum < 0 && dDen < 0) return `字段修订（${desc}），修订后退出分母(-1)与分子(-1)`;
  if (dDen > 0) return `字段修订（${desc}），进入分母(+1)`;
  if (dDen < 0) return `字段修订（${desc}），退出分母(-1)`;
  return `字段修订（${desc}）`;
}

function buildSnapshotsByVersion() {
  const { base, versions } = makeCommitEvents();
  const snapshots = {};
  let current = { ...base };
  versions.forEach((v) => {
    v.events.forEach((ev) => {
      if (ev.change_type === 'delete') {
        delete current[ev.case_uid];
      } else {
        current[ev.case_uid] = { ...ev.afterRec };
      }
    });
    snapshots[v.id] = { ...current };
  });
  return { versions, snapshots };
}

export function getSandboxVersions(targetDisease, filters) {
  const { versions, snapshots } = buildSnapshotsByVersion();
  const diseases = ['感冒', '高血压', '肺炎', '胃炎', '骨折', '抑郁症'];
  let prevNum = null;
  let prevDen = null;
  let prevShare = null;

  const list = versions.map((v) => {
    const snap = Object.values(snapshots[v.id]);
    let den = 0;
    let num = 0;
    snap.forEach((r) => {
      if (matchDen(r, filters)) {
        den += 1;
        if (!targetDisease || r.type === targetDisease) num += 1;
      }
    });
    const share = den > 0 ? (100 * num) / den : null;
    const item = {
      id: v.id,
      versionLabel: v.versionLabel,
      createdAt: v.createdAt,
      description: v.description,
      opType: v.opType,
      opTypeLabel: OP_TYPE_LABELS[v.opType] || v.opType,
      triggerMode: v.triggerMode,
      triggerLabel: TRIGGER_LABELS[v.triggerMode] || v.triggerMode,
      sourceName: v.sourceCode,
      targetDisease: v.targetDisease,
      pageNo: v.pageNo,
      numerator: num,
      denominator: den,
      share: share != null ? Number(share.toFixed(2)) : null,
      shareCalculable: share != null,
      deltaNumerator: prevNum != null ? num - prevNum : null,
      deltaDenominator: prevDen != null ? den - prevDen : null,
      deltaSharePp: prevShare != null && share != null ? Number((share - prevShare).toFixed(2)) : null,
    };
    prevNum = num;
    prevDen = den;
    prevShare = share;
    return item;
  });

  return {
    versions: list,
    diseases,
    latestVersionId: 104,
    defaultFromId: 100,
    defaultToId: 103,
  };
}

function computeSandboxLedger(targetDisease, fromVersion, toVersion, filters) {
  const { versions, snapshots } = buildSnapshotsByVersion();
  const ids = versions.map((v) => v.id);
  let toId = ids.includes(Number(toVersion)) ? Number(toVersion) : 103;
  let fromId = ids.includes(Number(fromVersion)) ? Number(fromVersion) : 100;
  if (fromId > toId) [fromId, toId] = [toId, fromId];

  const fromVer = versions.find((v) => v.id === fromId);
  const toVer = versions.find((v) => v.id === toId);
  const countMetrics = (snap) => {
    let den = 0;
    let num = 0;
    Object.values(snap).forEach((r) => {
      if (matchDen(r, filters)) {
        den += 1;
        if (!targetDisease || r.type === targetDisease) num += 1;
      }
    });
    return { num, den, share: den > 0 ? (100 * num) / den : null };
  };

  const beforeM = countMetrics(snapshots[fromId]);
  const afterM = countMetrics(snapshots[toId]);
  const intervalVers = versions.filter((v) => v.id > fromId && v.id <= toId);

  const batchesMap = {};
  const flatEvents = [];
  let currNum = beforeM.num;
  let currDen = beforeM.den;

  intervalVers.forEach((v) => {
    if (!batchesMap[v.operationKey]) {
      batchesMap[v.operationKey] = {
        operationKey: v.operationKey,
        operationName: v.operationName,
        opType: v.opType,
        opTypeLabel: OP_TYPE_LABELS[v.opType] || v.opType,
        triggerMode: v.triggerMode,
        triggerLabel: TRIGGER_LABELS[v.triggerMode] || v.triggerMode,
        sourceCode: v.sourceCode,
        targetDisease: v.targetDisease,
        versionLabels: [],
        versionIds: [],
        firstCommittedAt: v.createdAt,
        lastCommittedAt: v.createdAt,
        lastCommitId: v.id,
        effectiveCheckedCount: 0,
        effectiveUnchangedCount: 0,
        numInflow: 0,
        numOutflow: 0,
        numNet: 0,
        denInflow: 0,
        denOutflow: 0,
        denNet: 0,
        shareImpactRaw: 0,
        shareCalculable: true,
        commits: [],
      };
    }
    const batch = batchesMap[v.operationKey];
    batch.versionLabels.push(v.versionLabel);
    batch.versionIds.push(v.id);
    batch.lastCommittedAt = v.createdAt;
    batch.lastCommitId = v.id;
    batch.effectiveCheckedCount += v.checkedCount;
    batch.effectiveUnchangedCount += v.unchangedCount;

    let sNumIn = 0;
    let sNumOut = 0;
    let sDenIn = 0;
    let sDenOut = 0;

    v.events.forEach((ev) => {
      const dDen = (matchDen(ev.afterRec, filters) ? 1 : 0) - (matchDen(ev.beforeRec, filters) ? 1 : 0);
      const dNum =
        (matchNum(ev.afterRec, filters, targetDisease) ? 1 : 0) -
        (matchNum(ev.beforeRec, filters, targetDisease) ? 1 : 0);
      if (dNum > 0) sNumIn += dNum;
      if (dNum < 0) sNumOut += -dNum;
      if (dDen > 0) sDenIn += dDen;
      if (dDen < 0) sDenOut += -dDen;

      if (dNum !== 0 || dDen !== 0) {
        const diffs = buildDiffs(ev.beforeRec, ev.afterRec);
        flatEvents.push({
          case_uid: ev.case_uid,
          traceCode: ev.traceCode,
          versionId: v.id,
          versionLabel: v.versionLabel,
          committedAt: v.createdAt,
          operationKey: v.operationKey,
          operationName: v.operationName,
          triggerMode: v.triggerMode,
          triggerLabel: TRIGGER_LABELS[v.triggerMode] || v.triggerMode,
          changeType: ev.change_type,
          changeTypeLabel: CHANGE_TYPE_LABELS[ev.change_type] || ev.change_type,
          beforeRec: ev.beforeRec,
          afterRec: ev.afterRec,
          deltaNum: dNum,
          deltaDen: dDen,
          fieldDiffs: diffs,
          reason: buildReason(ev.change_type, ev.beforeRec, ev.afterRec, dNum, dDen, targetDisease, diffs),
        });
      }
    });

    const stepNumNet = sNumIn - sNumOut;
    const stepDenNet = sDenIn - sDenOut;
    const nextNum = currNum + stepNumNet;
    const nextDen = currDen + stepDenNet;
    const pPrev = currDen > 0 ? (100 * currNum) / currDen : null;
    const pNext = nextDen > 0 ? (100 * nextNum) / nextDen : null;
    const stepImpact = pPrev != null && pNext != null ? pNext - pPrev : null;
    if (stepImpact != null) batch.shareImpactRaw += stepImpact;
    else batch.shareCalculable = false;

    batch.numInflow += sNumIn;
    batch.numOutflow += sNumOut;
    batch.numNet += stepNumNet;
    batch.denInflow += sDenIn;
    batch.denOutflow += sDenOut;
    batch.denNet += stepDenNet;
    batch.commits.push({
      versionId: v.id,
      versionLabel: v.versionLabel,
      pageNo: v.pageNo,
      committedAt: v.createdAt,
      description: v.description,
      checkedCount: v.checkedCount,
      unchangedCount: v.unchangedCount,
      numBefore: currNum,
      numAfter: nextNum,
      numNet: stepNumNet,
      denBefore: currDen,
      denAfter: nextDen,
      denNet: stepDenNet,
      shareBefore: pPrev != null ? Number(pPrev.toFixed(2)) : null,
      shareAfter: pNext != null ? Number(pNext.toFixed(2)) : null,
      shareImpactPp: stepImpact != null ? Number(stepImpact.toFixed(2)) : null,
      shareCalculable: stepImpact != null,
    });
    currNum = nextNum;
    currDen = nextDen;
  });

  const batches = Object.values(batchesMap).map((b) => ({
    ...b,
    shareImpactPp: b.shareCalculable ? Number(b.shareImpactRaw.toFixed(2)) : null,
    isCrossDiseaseDilution:
      b.opType === 'crawl' && !!b.targetDisease && b.targetDisease !== targetDisease && b.denNet !== 0 && b.numNet === 0,
  }));

  return { fromVer, toVer, beforeM, afterM, batches, flatEvents };
}

export function compareSandboxVersions(targetDisease, fromVersion, toVersion, filters, sortBy = 'impact_abs') {
  const { fromVer, toVer, beforeM, afterM, batches } = computeSandboxLedger(
    targetDisease,
    fromVersion,
    toVersion,
    filters
  );
  const sorted = [...batches];
  if (sortBy === 'numerator') sorted.sort((a, b) => Math.abs(b.numNet) - Math.abs(a.numNet));
  else if (sortBy === 'denominator') sorted.sort((a, b) => Math.abs(b.denNet) - Math.abs(a.denNet));
  else if (sortBy === 'time') sorted.sort((a, b) => a.lastCommitId - b.lastCommitId);
  else sorted.sort((a, b) => Math.abs(b.shareImpactRaw) - Math.abs(a.shareImpactRaw));

  const sb = beforeM.share;
  const sa = afterM.share;
  const shareDiff = sb != null && sa != null ? Number((sa - sb).toFixed(2)) : null;

  const chronological = [...batches].sort((a, b) => a.lastCommitId - b.lastCommitId);
  const waterfall = [];
  if (sb != null && sa != null) {
    let running = sb;
    waterfall.push({
      label: `起点 ${fromVer.versionLabel}`,
      kind: 'baseline',
      operationKey: null,
      start: 0,
      end: Number(sb.toFixed(2)),
      value: Number(sb.toFixed(2)),
      deltaPp: null,
    });
    chronological.forEach((b) => {
      if (!b.shareCalculable) return;
      const nxt = running + b.shareImpactRaw;
      waterfall.push({
        label: b.operationName,
        kind: b.shareImpactRaw >= 0 ? 'positive' : 'negative',
        operationKey: b.operationKey,
        start: Number(Math.min(running, nxt).toFixed(4)),
        end: Number(Math.max(running, nxt).toFixed(4)),
        value: Number(Math.abs(b.shareImpactRaw).toFixed(2)),
        deltaPp: b.shareImpactPp,
        numNet: b.numNet,
        denNet: b.denNet,
      });
      running = nxt;
    });
    waterfall.push({
      label: `终点 ${toVer.versionLabel}`,
      kind: 'total',
      operationKey: null,
      start: 0,
      end: Number(sa.toFixed(2)),
      value: Number(sa.toFixed(2)),
      deltaPp: shareDiff,
    });
  }

  const numNet = afterM.num - beforeM.num;
  const denNet = afterM.den - beforeM.den;
  const dLabel = targetDisease || '所选病例';
  let narrative = `【演练沙盒】自 ${fromVer.versionLabel} 至 ${toVer.versionLabel}，${dLabel}病例从 ${beforeM.num} 条变为 ${afterM.num} 条（${numNet >= 0 ? '+' : ''}${numNet} 条），总分母从 ${beforeM.den} 条变为 ${afterM.den} 条（${denNet >= 0 ? '+' : ''}${denNet} 条）`;
  if (shareDiff != null) {
    narrative += `，构成比由 ${sb.toFixed(2)}% 变为 ${sa.toFixed(2)}%（${shareDiff >= 0 ? '+' : ''}${shareDiff.toFixed(2)} 个百分点）。`;
  } else {
    narrative += '，因分母为 0 暂不可计算构成比。';
  }

  const directional = chronological.filter((b) => b.opType === 'crawl' && b.targetDisease).map((b) => b.targetDisease);
  let biasNote = '【演练沙盒 · 只读示例不改库】样本模拟在线问诊收录记录。';
  if (directional.length) {
    biasNote += ` 区间包含针对【${Array.from(new Set(directional)).join('、')}】的定向采集，用于演示分子增长与他病种分母稀释的共同作用。`;
  }

  const filterParts = [];
  if (filters && filters.ageBand && filters.ageBand.length) filterParts.push(`年龄段=${filters.ageBand.join('、')}`);
  if (filters && filters.gender && filters.gender.length) filterParts.push(`性别=${filters.gender.join('、')}`);
  if (filters && filters.disease && filters.disease.length) filterParts.push(`病种=${filters.disease.join('、')}`);

  return {
    empty: false,
    context: {
      targetDisease,
      filters: filters || {},
      filterText: filterParts.length ? filterParts.join('；') : '全部记录',
      fromVersion: { id: fromVer.id, versionLabel: fromVer.versionLabel, createdAt: fromVer.createdAt },
      toVersion: { id: toVer.id, versionLabel: toVer.versionLabel, createdAt: toVer.createdAt },
      latestVersionId: 104,
      latestVersionLabel: 'V104',
      biasNote,
    },
    narrative,
    summary: {
      numerator: {
        before: beforeM.num,
        after: afterM.num,
        net: numNet,
        inflow: batches.reduce((s, b) => s + b.numInflow, 0),
        outflow: batches.reduce((s, b) => s + b.numOutflow, 0),
        closureOk: true,
      },
      denominator: {
        before: beforeM.den,
        after: afterM.den,
        net: denNet,
        inflow: batches.reduce((s, b) => s + b.denInflow, 0),
        outflow: batches.reduce((s, b) => s + b.denOutflow, 0),
        closureOk: true,
      },
      share: {
        before: sb != null ? Number(sb.toFixed(2)) : null,
        after: sa != null ? Number(sa.toFixed(2)) : null,
        diffPp: shareDiff,
        calculable: sb != null && sa != null,
        zeroDenNote: beforeM.den === 0 || afterM.den === 0 ? '无可计算样本' : '',
      },
    },
    waterfall,
    batches: sorted,
    warnings: [],
  };
}

export function querySandboxCases({
  targetDisease,
  fromVersion,
  toVersion,
  filters,
  scope = 'all',
  direction = 'all',
  viewMode = 'merged',
  operationKey = null,
  commitVersionId = null,
  page = 1,
  pageSize = 20,
}) {
  const { flatEvents } = computeSandboxLedger(targetDisease, fromVersion, toVersion, filters);
  let events = flatEvents;
  if (operationKey) events = events.filter((e) => e.operationKey === operationKey);
  if (commitVersionId) events = events.filter((e) => e.versionId === Number(commitVersionId));

  let rowsAll;
  if (viewMode === 'commits') {
    rowsAll = events.map((ev) => ({
      traceCode: ev.traceCode,
      versionId: ev.versionId,
      versionLabel: ev.versionLabel,
      committedAt: ev.committedAt,
      commitCount: 1,
      operationKey: ev.operationKey,
      operationName: ev.operationName,
      triggerLabel: ev.triggerLabel,
      changeType: ev.changeType,
      changeTypeLabel: ev.changeTypeLabel,
      deltaNum: ev.deltaNum,
      deltaDen: ev.deltaDen,
      diseaseBefore: (ev.beforeRec && ev.beforeRec.type) || '—',
      diseaseAfter: (ev.afterRec && ev.afterRec.type) || '—',
      genderBefore: (ev.beforeRec && ev.beforeRec.gender) || '—',
      genderAfter: (ev.afterRec && ev.afterRec.gender) || '—',
      ageBefore: (ev.beforeRec && ev.beforeRec.age) || '—',
      ageAfter: (ev.afterRec && ev.afterRec.age) || '—',
      departmentBefore: (ev.beforeRec && ev.beforeRec.department) || '—',
      departmentAfter: (ev.afterRec && ev.afterRec.department) || '—',
      hospitalBefore: (ev.beforeRec && ev.beforeRec.docHospital) || '—',
      hospitalAfter: (ev.afterRec && ev.afterRec.docHospital) || '—',
      timeBefore: (ev.beforeRec && ev.beforeRec.time) || '—',
      timeAfter: (ev.afterRec && ev.afterRec.time) || '—',
      fieldDiffs: ev.fieldDiffs,
      reason: ev.reason,
    }));
  } else {
    const grouped = {};
    const order = [];
    events.forEach((ev) => {
      if (!grouped[ev.case_uid]) {
        grouped[ev.case_uid] = [];
        order.push(ev.case_uid);
      }
      grouped[ev.case_uid].push(ev);
    });
    rowsAll = [];
    order.forEach((uid) => {
      const evs = grouped[uid];
      const first = evs[0];
      const last = evs[evs.length - 1];
      const dDen = (matchDen(last.afterRec, filters) ? 1 : 0) - (matchDen(first.beforeRec, filters) ? 1 : 0);
      const dNum =
        (matchNum(last.afterRec, filters, targetDisease) ? 1 : 0) -
        (matchNum(first.beforeRec, filters, targetDisease) ? 1 : 0);
      if (dDen === 0 && dNum === 0) return;
      const diffs = buildDiffs(first.beforeRec, last.afterRec);
      const ctype = evs.length === 1 ? first.changeType : 'mixed';
      rowsAll.push({
        traceCode: first.traceCode,
        versionId: last.versionId,
        versionLabel: evs.length === 1 ? first.versionLabel : `${first.versionLabel}→${last.versionLabel}`,
        committedAt: last.committedAt,
        commitCount: evs.length,
        operationKey: last.operationKey,
        operationName: Array.from(new Set(evs.map((e) => e.operationName))).join('；'),
        triggerLabel: evs.length === 1 ? first.triggerLabel : '多批次累计',
        changeType: ctype,
        changeTypeLabel: CHANGE_TYPE_LABELS[ctype] || ctype,
        deltaNum: dNum,
        deltaDen: dDen,
        diseaseBefore: (first.beforeRec && first.beforeRec.type) || '—',
        diseaseAfter: (last.afterRec && last.afterRec.type) || '—',
        genderBefore: (first.beforeRec && first.beforeRec.gender) || '—',
        genderAfter: (last.afterRec && last.afterRec.gender) || '—',
        ageBefore: (first.beforeRec && first.beforeRec.age) || '—',
        ageAfter: (last.afterRec && last.afterRec.age) || '—',
        departmentBefore: (first.beforeRec && first.beforeRec.department) || '—',
        departmentAfter: (last.afterRec && last.afterRec.department) || '—',
        hospitalBefore: (first.beforeRec && first.beforeRec.docHospital) || '—',
        hospitalAfter: (last.afterRec && last.afterRec.docHospital) || '—',
        timeBefore: (first.beforeRec && first.beforeRec.time) || '—',
        timeAfter: (last.afterRec && last.afterRec.time) || '—',
        fieldDiffs: diffs,
        reason: buildReason(ctype === 'mixed' ? 'update' : ctype, first.beforeRec, last.afterRec, dNum, dDen, targetDisease, diffs),
      });
    });
  }

  const scopeCounts = {
    all: rowsAll.length,
    numerator: rowsAll.filter((r) => r.deltaNum !== 0).length,
    denominator: rowsAll.filter((r) => r.deltaDen !== 0).length,
    other_disease: rowsAll.filter((r) => r.deltaDen !== 0 && r.deltaNum === 0).length,
  };

  let filtered = rowsAll;
  if (scope === 'numerator') filtered = filtered.filter((r) => r.deltaNum !== 0);
  else if (scope === 'denominator') filtered = filtered.filter((r) => r.deltaDen !== 0);
  else if (scope === 'other_disease') filtered = filtered.filter((r) => r.deltaDen !== 0 && r.deltaNum === 0);

  if (direction === 'inflow') {
    filtered = filtered.filter((r) => (scope === 'numerator' ? r.deltaNum > 0 : r.deltaNum > 0 || r.deltaDen > 0));
  } else if (direction === 'outflow') {
    filtered = filtered.filter((r) => (scope === 'numerator' ? r.deltaNum < 0 : r.deltaNum < 0 || r.deltaDen < 0));
  }

  const start = (page - 1) * pageSize;
  return {
    total: filtered.length,
    page,
    pageSize,
    scopeCounts,
    rows: filtered.slice(start, start + pageSize),
  };
}
