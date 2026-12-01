<template>
  <div class="trace-page">
    <!-- Zone 0: 新版本锁定提醒条（仅真实库模式且后台有新提交时出现） -->
    <transition name="slide-down">
      <div v-if="newVersionAlert && !sandboxMode" class="new-version-banner">
        <div class="banner-left">
          <span class="pulse-dot"></span>
          <span>
            后台已提交新版本 <b>{{ newVersionAlert.label }}</b>（{{ newVersionAlert.time || "刚刚" }}），
            当前核对区间仍锁定在 <b>V{{ lockedFromId }} → V{{ lockedToId }}</b>，避免核对过程中数字跳变。
          </span>
        </div>
        <div class="banner-actions">
          <button class="btn-pill btn-cyan" @click="switchToLatestVersion">
            切换至最新区间
          </button>
          <button class="btn-pill btn-ghost" @click="newVersionAlert = null">
            保持当前锁定
          </button>
        </div>
      </div>
    </transition>

    <!-- Zone 1: 顶部控制与叙事栏 -->
    <section class="glass-panel control-panel">
      <div class="top-bar">
        <div class="top-left">
          <button class="btn-pill btn-back" @click="backToDashboard">
            ← 返回大屏（恢复原筛选）
          </button>
          <div class="title-block">
            <h2>
              数据变化追踪与批次归因
              <span v-if="sandboxMode" class="mode-badge mode-badge--sandbox">
                演练沙盒 · 只读示例不改库
              </span>
              <span v-else class="mode-badge mode-badge--live">
                真实数据库快照
              </span>
            </h2>
            <p class="subtitle">
              追查指标更新前后的分子、分母、批次贡献及脱敏病例明细，严格保持统计口径一致
            </p>
          </div>
        </div>

        <div class="top-right">
          <div class="segmented-switch" title="切换真实库与多批次演练沙盒">
            <button
              :class="['seg-btn', { active: !sandboxMode }]"
              @click="setSandboxMode(false)"
            >
              真实库版本
            </button>
            <button
              :class="['seg-btn seg-btn--amber', { active: sandboxMode }]"
              @click="setSandboxMode(true)"
            >
              多批次演练沙盒
            </button>
          </div>

          <div class="segmented-switch">
            <button
              :class="['seg-btn', { active: metric === 'share' }]"
              @click="metric = 'share'"
            >
              构成比（百分点）
            </button>
            <button
              :class="['seg-btn', { active: metric === 'count' }]"
              @click="metric = 'count'"
            >
              病例数（条）
            </button>
          </div>
        </div>
      </div>

      <!-- 参数控制行 -->
      <div class="controls-grid">
        <div class="control-item">
          <label>待解释病种（仅作用于分子）</label>
          <select v-model="targetDisease" @change="onTargetOrFilterChange">
            <option v-for="d in diseaseOptions" :key="d" :value="d">{{ d }}</option>
          </select>
        </div>

        <div class="control-item">
          <label>比较起点版本</label>
          <select v-model.number="fromVersionId" @change="onVersionRangeChange">
            <option v-for="v in versions" :key="'f-' + v.id" :value="v.id">
              {{ v.versionLabel }} · {{ v.createdAt }}（{{ v.opTypeLabel }}）
            </option>
          </select>
        </div>

        <div class="control-item">
          <label>比较终点版本</label>
          <select v-model.number="toVersionId" @change="onVersionRangeChange">
            <option v-for="v in versions" :key="'t-' + v.id" :value="v.id">
              {{ v.versionLabel }} · {{ v.createdAt }}（{{ v.opTypeLabel }}）
            </option>
          </select>
        </div>

        <div class="control-item control-item--presets">
          <label>快捷区间</label>
          <div class="preset-row">
            <button
              class="btn-chip"
              :disabled="versions.length < 2"
              @click="applyPreset('adjacent')"
            >
              相邻最新版本
            </button>
            <button
              class="btn-chip"
              :disabled="versions.length < 2"
              @click="applyPreset('full')"
            >
              首尾全区间
            </button>
            <button
              v-if="sandboxMode"
              class="btn-chip btn-chip--amber"
              @click="applyPreset('sandbox_demo')"
            >
              V100→V103 典型归因
            </button>
          </div>
        </div>
      </div>

      <!-- 沿用筛选条件条 -->
      <div class="inherited-filters-bar">
        <div class="filter-chips-wrap">
          <span class="bar-label">分母筛选口径：</span>
          <span v-if="!activeFilterTags.length" class="filter-chip filter-chip--all">
            全部收录病例（未设额外过滤）
          </span>
          <span
            v-for="tag in activeFilterTags"
            :key="tag.key + ':' + tag.value"
            class="filter-chip"
          >
            {{ tag.label }}：<b>{{ tag.display }}</b>
            <button class="chip-close" title="移除此筛选" @click="removeFilterTag(tag)">×</button>
          </span>

          <div class="quick-filter-inline">
            <select v-model="quickAgeBand" class="mini-select" @change="onQuickAgeChange">
              <option value="">+ 年龄段筛选</option>
              <option v-for="o in ageOptions" :key="o.value" :value="o.value">
                {{ o.label }}
              </option>
            </select>
            <select v-model="quickGender" class="mini-select" @change="onQuickGenderChange">
              <option value="">+ 性别筛选</option>
              <option value="男">男</option>
              <option value="女">女</option>
            </select>
            <button
              v-if="activeFilterTags.length"
              class="btn-text"
              @click="clearAllFilters"
            >
              清空筛选
            </button>
          </div>
        </div>
        <div class="isolation-note">
          待解释病种 <b>{{ targetDisease || "—" }}</b> 与分母病种筛选独立传递，避免分母缩水
        </div>
      </div>

      <!-- 数据叙事与偏倚提醒 -->
      <div v-if="compareData && !compareData.empty" class="narrative-box">
        <div class="narrative-main">
          <span class="narrative-tag">变化结论</span>
          <span class="narrative-text">{{ compareData.narrative }}</span>
        </div>
        <div class="narrative-bias">
          <span class="bias-icon">ⓘ</span>
          <span>{{ compareData.context.biasNote }}</span>
        </div>
        <div v-if="compareData.warnings && compareData.warnings.length" class="narrative-warnings">
          <div v-for="(w, i) in compareData.warnings" :key="i" class="warning-line">
            ⚠ {{ w }}
          </div>
        </div>
      </div>

      <!-- 真实库仅单版本引导 -->
      <div
        v-if="!sandboxMode && versions.length <= 1 && !loadingCompare"
        class="single-version-hint"
      >
        <div>
          当前真实库共有 <b>{{ versions.length }}</b> 个已提交版本（基线快照）。在「数据管理」执行一次采集、导入或回滚后即可生成新版本对比；
          也可以先切换至「多批次演练沙盒」立即体验跨批次归因与脱敏明细核对。
        </div>
        <button class="btn-pill btn-amber" @click="setSandboxMode(true)">
          体验多批次演练沙盒 →
        </button>
      </div>
    </section>

    <!-- Zone 2: 前后对照 KPI 卡与数学闭合核对条 -->
    <section v-if="summary" class="reconcile-section">
      <button
        class="btn-pill btn-cyan"
        :disabled="loadingCompare"
        @click="askAssistant()"
      >
        解释这次变化
      </button>
      <div class="kpi-trio">
        <!-- 分子卡 -->
        <div
          :class="['reconcile-card', { 'reconcile-card--active': detailScope === 'numerator' },
          ]"
          @click="focusScope('numerator')"
        >
          <div class="rc-head">
            <span class="rc-title">目标病种病例数（分子）</span>
            <span class="rc-action">点击查看明细 ↗</span>
          </div>
          <div class="rc-values">
            <span class="val-before">{{ summary.numerator.before }}</span>
            <span class="val-arrow">→</span>
            <span class="val-after">{{ summary.numerator.after }}</span>
            <span class="val-unit">条</span>
            <span :class="['delta-pill', deltaClass(summary.numerator.net)]">
              {{ formatSignedInt(summary.numerator.net) }} 条
            </span>
          </div>
          <div class="rc-sub">
            <span class="text-inflow">进入 +{{ summary.numerator.inflow }}</span>
            <span class="sep">·</span>
            <span class="text-outflow">离开 -{{ summary.numerator.outflow }}</span>
            <span class="sep">·</span>
            <span>仅统计满足当前分母筛选的【{{ targetDisease }}】</span>
          </div>
        </div>

        <!-- 分母卡 -->
        <div
          :class="['reconcile-card', { 'reconcile-card--active': detailScope === 'denominator' },
          ]"
          @click="focusScope('denominator')"
        >
          <div class="rc-head">
            <span class="rc-title">筛选口径总病例数（分母）</span>
            <span class="rc-action">点击查看明细 ↗</span>
          </div>
          <div class="rc-values">
            <span class="val-before">{{ summary.denominator.before }}</span>
            <span class="val-arrow">→</span>
            <span class="val-after">{{ summary.denominator.after }}</span>
            <span class="val-unit">条</span>
            <span :class="['delta-pill', deltaClass(summary.denominator.net)]">
              {{ formatSignedInt(summary.denominator.net) }} 条
            </span>
          </div>
          <div class="rc-sub">
            <span class="text-inflow">进入 +{{ summary.denominator.inflow }}</span>
            <span class="sep">·</span>
            <span class="text-outflow">离开 -{{ summary.denominator.outflow }}</span>
            <span class="sep">·</span>
            <span>含其他病种增量（分母扩容会稀释目标病种占比）</span>
          </div>
        </div>

        <!-- 构成比卡 -->
        <div
          :class="['reconcile-card reconcile-card--share', { 'reconcile-card--active': detailScope === 'all' },
          ]"
          @click="focusScope('all')"
        >
          <div class="rc-head">
            <span class="rc-title">
              {{ metric === "share"
                  ? "病种构成比（分子 ÷ 分母）"
                  : "病例占比对照（辅助参考）"
              }}
            </span>
            <span class="rc-action">查看全部变动 ↗</span>
          </div>
          <div v-if="summary.share.calculable" class="rc-values">
            <span class="val-before">{{ summary.share.before.toFixed(2) }}%</span>
            <span class="val-arrow">→</span>
            <span class="val-after">{{ summary.share.after.toFixed(2) }}%</span>
            <span :class="['delta-pill', deltaClass(summary.share.diffPp)]">
              {{ formatSignedPp(summary.share.diffPp) }}
            </span>
          </div>
          <div v-else class="rc-values rc-values--uncalc">
            <span>{{ summary.share.zeroDenNote || "无可计算样本" }}</span>
          </div>
          <div class="rc-sub">
            <span>分母为零时仍可点击左侧卡片核对数量变化明细；计算保留全精度，展示保留 2 位小数</span>
          </div>
        </div>
      </div>

      <!-- 数学闭合核对条 -->
      <div class="closure-strip">
        <span class="closure-badge">✔ 区间闭合校验</span>
        <span class="closure-eq">
          分子：<b>{{ summary.numerator.before }}</b> + (<b>{{ formatSignedInt(summary.numerator.net) }}</b>) =
          <b>{{ summary.numerator.after }}</b>
        </span>
        <span class="closure-sep">|</span>
        <span class="closure-eq">
          分母：<b>{{ summary.denominator.before }}</b> + (<b>{{ formatSignedInt(summary.denominator.net) }}</b>) =
          <b>{{ summary.denominator.after }}</b>
        </span>
        <span class="closure-tip">
          更新前数值加上区间内全部批次净变化，与更新后快照复算结果完全一致
        </span>
      </div>
    </section>

    <!-- Zone 3: 双图表联动区 -->
    <section class="charts-grid">
      <div class="glass-panel chart-card">
        <div class="panel-header">
          <div>
            <h3>版本演化趋势（按提交时间顺序）</h3>
            <p class="panel-tip">
              阴影区域为当前对比区间；点击任意版本节点可快速切换对比终点（或按相邻版本对比）
            </p>
          </div>
        </div>
        <div ref="trendChart" class="chart-box"></div>
      </div>

      <div class="glass-panel chart-card">
        <div class="panel-header">
          <div>
            <h3>批次占比影响瀑布桥（百分点 pp）</h3>
            <p class="panel-tip">
              按实际提交顺序累加各批次净影响；点击某个批次柱可筛选下方病例明细
            </p>
          </div>
        </div>
        <div ref="waterfallChart" class="chart-box"></div>
      </div>
    </section>

    <!-- Zone 4: 批次贡献表 -->
    <section class="glass-panel">
      <div class="panel-header panel-header--row">
        <div>
          <h3>批次与来源操作贡献</h3>
          <p class="panel-tip">
            逐提交按顺序计算百分点变化再按批次归集；即使两批次时间交错，仍能精确拆解分子与分母贡献
          </p>
        </div>
        <div class="sort-controls">
          <span class="sort-label">排序：</span>
          <button
            v-for="s in sortOptions"
            :key="s.value"
            :class="['btn-chip', { active: sortBy === s.value }]"
            @click="changeSort(s.value)"
          >
            {{ s.label }}
          </button>
        </div>
      </div>

      <div v-if="!batches.length" class="empty-box">
        所选版本区间内暂无变更批次（可调整起止版本或筛选条件）。
      </div>

      <div v-else class="table-wrap">
        <table class="trace-table">
          <thead>
            <tr>
              <th style="width: 36px"></th>
              <th>操作 / 批次名称</th>
              <th>触发方式</th>
              <th>涉及提交版本</th>
              <th class="num-col">分子净变化（进入/离开）</th>
              <th class="num-col">分母净变化（进入/离开）</th>
              <th class="num-col">占比影响</th>
              <th>检查 / 未变说明</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="b in batches">
              <tr
                :key="b.operationKey"
                :class="[
                  'batch-row',
                  { 'batch-row--selected': selectedOperationKey === b.operationKey,
                  },
                ]"
              >
                <td>
                  <button
                    v-if="b.commits && b.commits.length"
                    class="expand-btn"
                    :title="expandedBatches[b.operationKey] ? '收起逐次提交' : '展开逐次提交'"
                    @click="toggleBatchExpand(b.operationKey)"
                  >
                    {{ expandedBatches[b.operationKey] ? "▼" : "▶" }}
                  </button>
                </td>
                <td>
                  <div class="op-name-cell">
                    <span class="op-name">{{ b.operationName }}</span>
                    <button
                      class="btn-pill btn-cyan"
                      :disabled="loadingCompare"
                      @click="askAssistant(b.operationKey)"
                    >
                      解释这次变化
                    </button>
                    <span v-if="b.isCrossDiseaseDilution" class="tag-amber">
                      跨病种分母稀释
                    </span>
                    <span
                      v-else-if="b.opType === 'crawl' && b.targetDisease === targetDisease"
                      class="tag-cyan"
                    >
                      同病种定向采集
                    </span>
                  </div>
                  <div class="op-sub-time">{{ b.lastCommittedAt }}</div>
                </td>
                <td>
                  <span :class="['trigger-badge', 'trigger-' + b.triggerMode]">
                    {{ b.triggerLabel }}
                  </span>
                </td>
                <td>
                  <span class="version-tags">
                    {{ (b.versionLabels || []).join("、") || "—" }}
                  </span>
                </td>
                <td class="num-col">
                  <button
                    class="metric-link"
                    title="点击只看此批次对分子的贡献明细"
                    @click="drillBatch(b.operationKey, 'numerator')"
                  >
                    <span :class="deltaTextClass(b.numNet)">
                      {{ formatSignedInt(b.numNet) }}
                    </span>
                    <span class="io-sub">
                      (+{{ b.numInflow }} / -{{ b.numOutflow }})
                    </span>
                  </button>
                </td>
                <td class="num-col">
                  <button
                    class="metric-link"
                    title="点击只看此批次对分母的贡献明细"
                    @click="drillBatch(b.operationKey, 'denominator')"
                  >
                    <span :class="deltaTextClass(b.denNet)">
                      {{ formatSignedInt(b.denNet) }}
                    </span>
                    <span class="io-sub">
                      (+{{ b.denInflow }} / -{{ b.denOutflow }})
                    </span>
                  </button>
                </td>
                <td class="num-col">
                  <span
                    v-if="b.shareCalculable && b.shareImpactPp != null"
                    :class="['impact-val', deltaTextClass(b.shareImpactPp)]"
                  >
                    {{ formatSignedPp(b.shareImpactPp) }}
                  </span>
                  <span v-else class="text-muted">不可计算</span>
                </td>
                <td class="check-note">
                  <span v-if="b.effectiveCheckedCount">
                    检查 {{ b.effectiveCheckedCount }} 条 · 未变 {{ b.effectiveUnchangedCount }} 条
                  </span>
                  <span v-else class="text-muted">—</span>
                </td>
              </tr>

              <!-- 展开后的逐页/逐次提交行 -->
              <template v-if="expandedBatches[b.operationKey]">
                <tr
                  v-for="cm in b.commits"
                  :key="b.operationKey + '-' + cm.versionId"
                  class="commit-subrow"
                >
                  <td></td>
                  <td colspan="2">
                    <span class="subrow-indent">↳</span>
                    <b>{{ cm.versionLabel }}</b>
                    <span v-if="cm.pageNo != null" class="subrow-page">第 {{ cm.pageNo }} 页</span>
                    <span class="subrow-desc">{{ cm.description }}</span>
                  </td>
                  <td class="subrow-time">{{ cm.committedAt }}</td>
                  <td class="num-col">
                    {{ cm.numBefore }} → {{ cm.numAfter }}
                    <span :class="deltaTextClass(cm.numNet)">({{ formatSignedInt(cm.numNet) }})</span>
                  </td>
                  <td class="num-col">
                    {{ cm.denBefore }} → {{ cm.denAfter }}
                    <span :class="deltaTextClass(cm.denNet)">({{ formatSignedInt(cm.denNet) }})</span>
                  </td>
                  <td class="num-col">
                    <span v-if="cm.shareCalculable && cm.shareImpactPp != null" :class="deltaTextClass(cm.shareImpactPp)">
                      {{ formatSignedPp(cm.shareImpactPp) }}
                    </span>
                    <span v-else class="text-muted">不可计算</span>
                  </td>
                  <td>
                    <button
                      class="btn-text"
                      @click="drillCommit(b.operationKey, cm.versionId)"
                    >
                      查看此提交明细
                    </button>
                  </td>
                </tr>
              </template>
            </template>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Zone 5: 脱敏病例明细核对表 -->
    <section ref="detailSection" class="glass-panel">
      <div class="panel-header panel-header--row">
        <div>
          <h3>
            脱敏病例变更明细
            <span class="privacy-pill">隐私脱敏已启用 · 隐藏姓名/联系方式/详情链接/原文</span>
          </h3>
          <p class="panel-tip">
            重复检查且内容未变的记录不占明细行；单条病例编号在版本与回滚间保持稳定，支持跨提交合并首尾状态或逐次展开
          </p>
        </div>

        <div v-if="selectedOperationKey || selectedCommitVersionId" class="active-filter-banner">
          <span>
            当前限定：{{ selectedBatchName }}
            <template v-if="selectedCommitVersionId">（提交 V{{ selectedCommitVersionId }}）</template>
          </span>
          <button class="btn-chip" @click="clearBatchFilter">查看全部批次</button>
        </div>
      </div>

      <!-- 明细工具栏 -->
      <div class="detail-toolbar">
        <div class="scope-tabs">
          <button
            v-for="tab in scopeTabs"
            :key="tab.value"
            :class="['tab-pill', { active: detailScope === tab.value }]"
            @click="changeScope(tab.value)"
          >
            {{ tab.label }}
            <span class="tab-count">{{ scopeCounts[tab.value] != null ? scopeCounts[tab.value] : 0 }}</span>
          </button>
        </div>

        <div class="toolbar-right">
          <div class="dir-pills">
            <button
              v-for="d in directionOptions"
              :key="d.value"
              :class="['btn-chip', { active: detailDirection === d.value }]"
              @click="changeDirection(d.value)"
            >
              {{ d.label }}
            </button>
          </div>

          <div class="segmented-switch">
            <button
              :class="['seg-btn', { active: viewMode === 'merged' }]"
              @click="changeViewMode('merged')"
            >
              按病例合并首尾
            </button>
            <button
              :class="['seg-btn', { active: viewMode === 'commits' }]"
              @click="changeViewMode('commits')"
            >
              按逐次提交展开
            </button>
          </div>
        </div>
      </div>

      <div v-if="loadingCases" class="empty-box">正在加载脱敏变更明细...</div>
      <div v-else-if="!caseRows.length" class="empty-box">
        当前筛选维度与方向下没有产生指标变动的病例记录。
      </div>
      <template v-else>
        <div class="table-wrap">
          <table class="trace-table cases-detail-table">
            <thead>
              <tr>
                <th>追踪编号</th>
                <th>提交版本</th>
                <th>来源批次</th>
                <th>变更类型</th>
                <th>关键字段前后对照</th>
                <th class="num-col">分子贡献</th>
                <th class="num-col">分母贡献</th>
                <th>计入 / 退出原因</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, idx) in caseRows" :key="row.traceCode + '-' + row.versionId + '-' + idx">
                <td data-label="追踪编号">
                  <span class="trace-code">{{ row.traceCode }}</span>
                </td>
                <td data-label="提交版本">
                  <span class="ver-badge">{{ row.versionLabel }}</span>
                  <div v-if="row.commitCount > 1" class="sub-mini">涉及 {{ row.commitCount }} 次提交</div>
                </td>
                <td data-label="来源批次">
                  <div>{{ row.operationName }}</div>
                  <div class="sub-mini">{{ row.triggerLabel }}</div>
                </td>
                <td data-label="变更类型">
                  <span :class="['ctype-badge', 'ctype-' + row.changeType]">
                    {{ row.changeTypeLabel }}
                  </span>
                </td>
                <td data-label="关键字段对照">
                  <div v-if="row.changeType === 'insert'" class="snap-summary">
                    <span>{{ row.diseaseAfter }}</span>
                    <span>{{ row.genderAfter }} · {{ row.ageAfter }}岁</span>
                    <span>{{ row.departmentAfter }}</span>
                  </div>
                  <div v-else-if="row.changeType === 'delete'" class="snap-summary snap-summary--del">
                    <span>原：{{ row.diseaseBefore }}</span>
                    <span>{{ row.genderBefore }} · {{ row.ageBefore }}岁</span>
                    <span>{{ row.departmentBefore }}</span>
                  </div>
                  <div v-else class="diff-chips">
                    <span v-for="df in row.fieldDiffs" :key="df.field" class="diff-chip">
                      {{ df.label }}：<s>{{ df.before }}</s> → <b>{{ df.after }}</b>
                    </span>
                    <span v-if="!row.fieldDiffs.length" class="text-muted">状态未变</span>
                  </div>
                </td>
                <td data-label="分子贡献" class="num-col">
                  <span :class="['contrib-pill', deltaClass(row.deltaNum)]">
                    {{ formatSignedInt(row.deltaNum) }}
                  </span>
                </td>
                <td data-label="分母贡献" class="num-col">
                  <span :class="['contrib-pill', deltaClass(row.deltaDen)]">
                    {{ formatSignedInt(row.deltaDen) }}
                  </span>
                </td>
                <td data-label="计入/退出原因" class="reason-cell">
                  {{ row.reason }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pagination-bar">
          <span class="page-meta">
            共 <b>{{ caseTotal }}</b> 条变动记录 · 第 {{ casePage }} / {{ totalPages }} 页
          </span>
          <div class="page-btns">
            <button class="btn-chip" :disabled="casePage <= 1" @click="goPage(casePage - 1)">
              上一页
            </button>
            <button class="btn-chip" :disabled="casePage >= totalPages" @click="goPage(casePage + 1)">
              下一页
            </button>
          </div>
        </div>
      </template>
    </section>
  </div>
</template>

<script>
import { observeCases } from "../api/caseUpdates";
import {
  PALETTE,
  TOOLTIP,
  AXIS_LABEL,
  AXIS_LINE,
  SPLIT_LINE,
  LEGEND_TEXT,
  tipRow,
} from "@/utils/chartTheme";
import {
  getSandboxVersions,
  compareSandboxVersions,
  querySandboxCases,
} from "@/mock/trackingSandbox";
import { startChartAnalysis, openDemoAnalysis } from "../api/assistant";
import { demoEvidence } from "../utils/assistantPresentation.mjs";

export default {
  name: "DataChangeTrace",
  data() {
    return {
      sandboxMode: false,
      metric: "share",
      targetDisease: "",
      diseaseOptions: [],
      versions: [],
      fromVersionId: null,
      toVersionId: null,
      lockedFromId: null,
      lockedToId: null,
      lockedLatestId: null,
      newVersionAlert: null,
      filters: {
        ageBand: [],
        gender: [],
        disease: [],
        time: [],
      },
      originalDashboardQuery: {},
      quickAgeBand: "",
      quickGender: "",
      ageOptions: [
        { value: "0-10", label: "0-9岁" },
        { value: "10-20", label: "10-19岁" },
        { value: "20-30", label: "20-29岁" },
        { value: "30-40", label: "30-39岁" },
        { value: "40-50", label: "40-49岁" },
        { value: "50-60", label: "50-59岁" },
        { value: "60+", label: "60岁以上" },
      ],
      sortBy: "impact_abs",
      sortOptions: [
        { value: "impact_abs", label: "按 |占比影响|" },
        { value: "numerator", label: "按分子变化" },
        { value: "denominator", label: "按分母变化" },
        { value: "time", label: "按提交顺序" },
      ],
      expandedBatches: {},
      selectedOperationKey: null,
      selectedCommitVersionId: null,
      detailScope: "all",
      detailDirection: "all",
      viewMode: "merged",
      directionOptions: [
        { value: "all", label: "全部方向" },
        { value: "inflow", label: "只看进入 (+1)" },
        { value: "outflow", label: "只看离开 (-1)" },
      ],
      casePage: 1,
      casePageSize: 20,
      caseTotal: 0,
      scopeCounts: { all: 0, numerator: 0, denominator: 0, other_disease: 0 },
      caseRows: [],
      compareData: null,
      loadingCompare: false,
      loadingCases: false,
      charts: {},
    };
  },
  computed: {
    summary() {
      return this.compareData && this.compareData.summary ? this.compareData.summary : null;
    },
    batches() {
      return this.compareData && Array.isArray(this.compareData.batches)
        ? this.compareData.batches
        : [];
    },
    selectedBatchName() {
      if (!this.selectedOperationKey) return "";
      const found = this.batches.find((b) => b.operationKey === this.selectedOperationKey);
      return found ? found.operationName : this.selectedOperationKey;
    },
    scopeTabs() {
      return [
        { value: "all", label: "全部变化" },
        { value: "numerator", label: "分子变化" },
        { value: "denominator", label: "分母变化" },
        { value: "other_disease", label: "其他病种干扰" },
      ];
    },
    totalPages() {
      return Math.max(1, Math.ceil((this.caseTotal || 0) / this.casePageSize));
    },
    activeFilterTags() {
      const tags = [];
      const ageMap = {};
      this.ageOptions.forEach((o) => {
        ageMap[o.value] = o.label;
      });
      (this.filters.ageBand || []).forEach((v) =>
        tags.push({ key: "ageBand", value: v, label: "年龄段", display: ageMap[v] || v,
        })
      );
      (this.filters.gender || []).forEach((v) =>
        tags.push({ key: "gender", value: v, label: "性别", display: v })
      );
      (this.filters.disease || []).forEach((v) =>
        tags.push({ key: "disease", value: v, label: "分母病种", display: v })
      );
      (this.filters.time || []).forEach((v) =>
        tags.push({ key: "time", value: v, label: "就诊时间", display: v })
      );
      return tags;
    },
  },
  watch: {
    "$route.query"() {
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.detailScope = "all";
      this.casePage = 1;
      this.initFromRoute();
      this.bootstrap();
    },
  },
  created() {
    this.initFromRoute();
  },
  mounted() {
    if (window.ResizeObserver) {
      this.resizeObserver = new window.ResizeObserver(() => {
        Object.values(this.charts).forEach((c) => c && c.resize());
      });
    } else {
      this.onWinResize = () => Object.values(this.charts).forEach((c) => c && c.resize());
      window.addEventListener("resize", this.onWinResize);
    }
    this.stopUpdates = observeCases(() => this.checkLiveUpdates());
    this.bootstrap();
  },
  beforeDestroy() {
    if (this.stopUpdates) this.stopUpdates();
    if (this.resizeObserver) this.resizeObserver.disconnect();
    if (this.onWinResize) window.removeEventListener("resize", this.onWinResize);
    Object.values(this.charts).forEach((c) => c && c.dispose());
    this.charts = {};
  },
  methods: {
    async askAssistant(operationKey = null) {
      if (this.loadingCompare || !this.compareData || this.compareData.empty) return;
      if (this.sandboxMode) {
        openDemoAnalysis(
          demoEvidence(this.compareData, { metric: this.metric, operationKey })
        );
        return;
      }
      const data = this.compareData.context;
      const context = { source: "live", topic: "disease", mode: "changes", metric:this.metric,
        targetDisease:data.targetDisease, filters:JSON.parse(JSON.stringify(data.filters || {})),
        fromVersionId:data.fromVersion.id, toVersionId:data.toVersion.id, versionId:data.toVersion.id,
        operationKey: operationKey || null,
      };
      try { await startChartAnalysis(context, `请解释${context.targetDisease || "所选病例"}在V${context.fromVersionId}到V${context.toVersionId}之间的${this.metric === "share" ? "构成比" : "数量"
          }变化${context.operationKey ? "，重点分析所选批次" : ""}。`); }
      catch(error) { this.$message.error(
          (error.response && error.response.data.message) || "读取变化数据失败"
        ); }
    },
    initFromRoute() {
      const q = this.$route.query || {};
      const split = (val) =>
        val ? String(val).split(",").filter(Boolean) : [];
      this.filters = {
        ageBand: split(q.f_age),
        gender: split(q.f_gender),
        disease: split(q.f_disease),
        time: split(q.f_time),
      };
      if (q.analysisFilters) {
        try { Object.assign(this.filters, JSON.parse(String(q.analysisFilters))); } catch (_) { /* 保留标准路由筛选 */ }
      }
      if (q.operation) this.selectedOperationKey = String(q.operation);
      if (["all", "numerator", "denominator", "other_disease"].includes(q.scope)) this.detailScope = q.scope;
      if (q.commit) this.selectedCommitVersionId = Number(q.commit);
      if (q.operation) this.$set(this.expandedBatches, String(q.operation), true);
      this.originalDashboardQuery = {
        ...(q.f_age ? { f_age: q.f_age } : {}),
        ...(q.f_gender ? { f_gender: q.f_gender } : {}),
        ...(q.f_disease ? { f_disease: q.f_disease } : {}),
        ...(q.f_time ? { f_time: q.f_time } : {}),
      };
      if (q.target) this.targetDisease = String(q.target);
      if (q.metric === "count" || q.metric === "share") this.metric = q.metric;
      if (q.from) this.fromVersionId = Number(q.from);
      if (q.to) this.toVersionId = Number(q.to);
      if (q.sandbox === "1") this.sandboxMode = true;
    },
    backToDashboard() {
      this.$router.push({ path: "/", query: this.originalDashboardQuery });
    },
    setSandboxMode(flag) {
      if (this.sandboxMode === flag) return;
      this.sandboxMode = flag;
      this.fromVersionId = null;
      this.toVersionId = null;
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.newVersionAlert = null;
      this.casePage = 1;
      this.bootstrap();
    },
    buildCleanFilters() {
      const f = {};
      if (this.filters.ageBand && this.filters.ageBand.length) f.ageBand = [...this.filters.ageBand];
      if (this.filters.gender && this.filters.gender.length) f.gender = [...this.filters.gender];
      if (this.filters.disease && this.filters.disease.length) f.disease = [...this.filters.disease];
      if (this.filters.time && this.filters.time.length) f.time = [...this.filters.time];
      for (const key of ["department", "hospital"]) if (this.filters[key] && this.filters[key].length) f[key]=[...this.filters[key]];
      for (const key of ["ageMin", "ageMax"]) if (this.filters[key]!=null) f[key]=this.filters[key];
      return f;
    },
    async bootstrap() {
      await this.loadVersions(!(this.$route.query.from && this.$route.query.to));
      await Promise.all([this.loadCompare(), this.loadCases()]);
    },
    async loadVersions(useDefaultRange = false) {
      const cleanFilters = this.buildCleanFilters();
      let payload;
      if (this.sandboxMode) {
        payload = getSandboxVersions(this.targetDisease || "感冒", cleanFilters);
      } else {
        const res = await this.$http.post("/stats/tracking/versions", {
          disease: this.targetDisease || null,
          filters: cleanFilters,
        });
        payload = (res && res.data) || {};
      }
      this.versions = payload.versions || [];
      this.diseaseOptions = payload.diseases || [];
      if (!this.targetDisease || !this.diseaseOptions.includes(this.targetDisease)) {
        this.targetDisease = this.diseaseOptions.includes("感冒")
          ? "感冒"
          : this.diseaseOptions[0] || "";
        if (this.targetDisease) {
          if (this.sandboxMode) {
            payload = getSandboxVersions(this.targetDisease, cleanFilters);
          } else {
            const res2 = await this.$http.post("/stats/tracking/versions", {
              disease: this.targetDisease,
              filters: cleanFilters,
            });
            payload = (res2 && res2.data) || payload;
          }
          this.versions = payload.versions || [];
        }
      }

      const ids = this.versions.map((v) => v.id);
      if (useDefaultRange || !ids.includes(this.toVersionId) || !ids.includes(this.fromVersionId)) {
        this.fromVersionId = payload.defaultFromId || ids[0] || null;
        this.toVersionId = payload.defaultToId || ids[ids.length - 1] || null;
      }
      if (this.fromVersionId != null && this.toVersionId != null && this.fromVersionId > this.toVersionId) {
        const tmp = this.fromVersionId;
        this.fromVersionId = this.toVersionId;
        this.toVersionId = tmp;
      }
      this.lockedFromId = this.fromVersionId;
      this.lockedToId = this.toVersionId;
      this.lockedLatestId = payload.latestVersionId || (ids.length ? ids[ids.length - 1] : null);
      this.$nextTick(() => this.renderTrendChart());
    },
    async loadCompare() {
      this.loadingCompare = true;
      try {
        const cleanFilters = this.buildCleanFilters();
        if (this.sandboxMode) {
          this.compareData = compareSandboxVersions(
            this.targetDisease,
            this.fromVersionId,
            this.toVersionId,
            cleanFilters,
            this.sortBy
          );
        } else {
          const res = await this.$http.post("/stats/tracking/compare", {
            disease: this.targetDisease,
            fromVersion: this.fromVersionId,
            toVersion: this.toVersionId,
            filters: cleanFilters,
            sortBy: this.sortBy,
          });
          this.compareData = (res && res.data) || null;
        }
        this.$nextTick(() => {
          this.renderTrendChart();
          this.renderWaterfallChart();
        });
      } catch (e) {
        console.error("加载版本对照失败：", e);
      } finally {
        this.loadingCompare = false;
      }
    },
    async loadCases() {
      this.loadingCases = true;
      try {
        const cleanFilters = this.buildCleanFilters();
        let data;
        if (this.sandboxMode) {
          data = querySandboxCases({
            targetDisease: this.targetDisease,
            fromVersion: this.fromVersionId,
            toVersion: this.toVersionId,
            filters: cleanFilters,
            scope: this.detailScope,
            direction: this.detailDirection,
            viewMode: this.viewMode,
            operationKey: this.selectedOperationKey,
            commitVersionId: this.selectedCommitVersionId,
            page: this.casePage,
            pageSize: this.casePageSize,
          });
        } else {
          const res = await this.$http.post("/stats/tracking/cases", {
            disease: this.targetDisease,
            fromVersion: this.fromVersionId,
            toVersion: this.toVersionId,
            filters: cleanFilters,
            scope: this.detailScope,
            direction: this.detailDirection,
            viewMode: this.viewMode,
            operationKey: this.selectedOperationKey,
            commitVersionId: this.selectedCommitVersionId,
            page: this.casePage,
            pageSize: this.casePageSize,
          });
          data = (res && res.data) || {};
        }
        this.caseRows = data.rows || [];
        this.caseTotal = data.total || 0;
        this.scopeCounts = data.scopeCounts || {
          all: 0,
          numerator: 0,
          denominator: 0,
          other_disease: 0,
        };
      } catch (e) {
        console.error("加载脱敏病例明细失败：", e);
      } finally {
        this.loadingCases = false;
      }
    },
    async checkLiveUpdates() {
      if (this.sandboxMode) return;
      try {
        const res = await this.$http.post("/stats/tracking/versions", {
          disease: this.targetDisease || null,
          filters: this.buildCleanFilters(),
        });
        const data = (res && res.data) || {};
        const latestId = data.latestVersionId;
        if (latestId && this.lockedLatestId && latestId > this.lockedLatestId) {
          const latestVer = (data.versions || []).find((v) => v.id === latestId);
          this.newVersionAlert = {
            id: latestId,
            label: latestVer ? latestVer.versionLabel : `V${latestId}`,
            time: latestVer ? latestVer.createdAt : "",
          };
        }
      } catch (e) {
        // 静默等待下次通知
      }
    },
    async switchToLatestVersion() {
      this.newVersionAlert = null;
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.casePage = 1;
      await this.loadVersions(true);
      await Promise.all([this.loadCompare(), this.loadCases()]);
    },
    async onTargetOrFilterChange() {
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.casePage = 1;
      await this.loadVersions(false);
      await Promise.all([this.loadCompare(), this.loadCases()]);
    },
    async onVersionRangeChange() {
      if (this.fromVersionId > this.toVersionId) {
        const tmp = this.fromVersionId;
        this.fromVersionId = this.toVersionId;
        this.toVersionId = tmp;
      }
      this.lockedFromId = this.fromVersionId;
      this.lockedToId = this.toVersionId;
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.casePage = 1;
      await Promise.all([this.loadCompare(), this.loadCases()]);
    },
    applyPreset(mode) {
      if (!this.versions.length) return;
      const ids = this.versions.map((v) => v.id);
      if (mode === "adjacent") {
        this.toVersionId = ids[ids.length - 1];
        this.fromVersionId = ids.length >= 2 ? ids[ids.length - 2] : ids[0];
      } else if (mode === "full") {
        this.fromVersionId = ids[0];
        this.toVersionId = ids[ids.length - 1];
      } else if (mode === "sandbox_demo") {
        this.fromVersionId = 100;
        this.toVersionId = 103;
      }
      this.onVersionRangeChange();
    },
    onQuickAgeChange() {
      if (this.quickAgeBand && !this.filters.ageBand.includes(this.quickAgeBand)) {
        this.filters.ageBand = [...this.filters.ageBand, this.quickAgeBand];
        this.onTargetOrFilterChange();
      }
      this.quickAgeBand = "";
    },
    onQuickGenderChange() {
      if (this.quickGender && !this.filters.gender.includes(this.quickGender)) {
        this.filters.gender = [...this.filters.gender, this.quickGender];
        this.onTargetOrFilterChange();
      }
      this.quickGender = "";
    },
    removeFilterTag(tag) {
      this.filters[tag.key] = (this.filters[tag.key] || []).filter((v) => v !== tag.value);
      this.onTargetOrFilterChange();
    },
    clearAllFilters() {
      this.filters = { ageBand: [], gender: [], disease: [], time: [] };
      this.onTargetOrFilterChange();
    },
    changeSort(val) {
      this.sortBy = val;
      this.loadCompare();
    },
    toggleBatchExpand(key) {
      this.$set(this.expandedBatches, key, !this.expandedBatches[key]);
    },
    focusScope(scope) {
      this.detailScope = scope;
      this.casePage = 1;
      this.loadCases();
      this.scrollToDetails();
    },
    drillBatch(operationKey, scope) {
      this.selectedOperationKey = operationKey;
      this.selectedCommitVersionId = null;
      this.detailScope = scope;
      this.casePage = 1;
      this.loadCases();
      this.scrollToDetails();
    },
    drillCommit(operationKey, commitVersionId) {
      this.selectedOperationKey = operationKey;
      this.selectedCommitVersionId = commitVersionId;
      this.viewMode = "commits";
      this.detailScope = "all";
      this.casePage = 1;
      this.loadCases();
      this.scrollToDetails();
    },
    clearBatchFilter() {
      this.selectedOperationKey = null;
      this.selectedCommitVersionId = null;
      this.casePage = 1;
      this.loadCases();
    },
    changeScope(val) {
      this.detailScope = val;
      this.casePage = 1;
      this.loadCases();
    },
    changeDirection(val) {
      this.detailDirection = val;
      this.casePage = 1;
      this.loadCases();
    },
    changeViewMode(val) {
      this.viewMode = val;
      this.casePage = 1;
      this.loadCases();
    },
    goPage(p) {
      this.casePage = p;
      this.loadCases();
    },
    scrollToDetails() {
      const el = this.$refs.detailSection;
      if (el && el.scrollIntoView) {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
    formatSignedInt(v) {
      if (v == null) return "—";
      const n = Number(v);
      return n > 0 ? `+${n}` : String(n);
    },
    formatSignedPp(v) {
      if (v == null) return "—";
      const n = Number(v);
      const sign = n > 0 ? "+" : n < 0 ? "-" : "";
      return `${sign}${Math.abs(n).toFixed(2)} 个百分点`;
    },
    deltaClass(v) {
      const n = Number(v || 0);
      if (n > 0) return "pill-inflow";
      if (n < 0) return "pill-outflow";
      return "pill-flat";
    },
    deltaTextClass(v) {
      const n = Number(v || 0);
      if (n > 0) return "text-inflow";
      if (n < 0) return "text-outflow";
      return "text-muted";
    },
    getChart(key) {
      const dom = this.$refs[key];
      if (!dom || !dom.clientWidth || !dom.clientHeight) return null;
      let chart = this.charts[key];
      if (chart && chart.getDom() !== dom) {
        chart.dispose();
        chart = null;
      }
      if (!chart) {
        chart = this.$echarts.init(dom);
        this.charts[key] = chart;
        if (this.resizeObserver) this.resizeObserver.observe(dom);
      }
      return chart;
    },
    renderTrendChart() {
      const chart = this.getChart("trendChart");
      if (!chart) return;
      if (!this.versions.length) {
        chart.clear();
        return;
      }
      const xLabels = this.versions.map((v) => `${v.versionLabel}\n${(v.createdAt || "").slice(5, 16)}`);
      const numData = this.versions.map((v) => v.numerator);
      const denData = this.versions.map((v) => v.denominator);
      const shareData = this.versions.map((v) => v.share);

      const fromIdx = this.versions.findIndex((v) => v.id === this.fromVersionId);
      const toIdx = this.versions.findIndex((v) => v.id === this.toVersionId);
      const markAreaData =
        fromIdx >= 0 && toIdx >= 0
          ? [[{ xAxis: Math.min(fromIdx, toIdx) }, { xAxis: Math.max(fromIdx, toIdx) },
              ],
            ]
          : [];

      chart.setOption(
        {
          color: [PALETTE[1], PALETTE[0], PALETTE[2]],
          tooltip: {
            ...TOOLTIP,
            trigger: "axis",
            formatter: (params) => {
              if (!params || !params.length) return "";
              const idx = params[0].dataIndex;
              const v = this.versions[idx];
              if (!v) return "";
              return (
                `<b>${v.versionLabel} · ${v.opTypeLabel}</b>` +
                `<div style="font-size:12px;color:#8fb3d9;margin-bottom:4px;">${v.createdAt || ""}</div>` +
                tipRow("", `${this.targetDisease || "分子"}病例`, `${v.numerator} 条`) +
                tipRow("", "筛选总分母", `${v.denominator} 条`) +
                tipRow("", "构成比", v.share != null ? `${v.share.toFixed(2)}%` : "不可计算") +
                (v.description
                  ? `<div style="margin-top:4px;font-size:12px;color:#cfe3ff;max-width:260px;white-space:normal;">${v.description}</div>`
                  : "")
              );
            },
          },
          legend: {
            top: 0,
            textStyle: LEGEND_TEXT,
            data: [`${this.targetDisease || "目标病种"}病例`, "筛选总分母", "构成比 (%)",
            ],
          },
          grid: { left: 10, right: 12, top: 40, bottom: 10, containLabel: true,
          },
          xAxis: {
            type: "category",
            data: xLabels,
            axisLine: AXIS_LINE,
            axisTick: { show: false },
            axisLabel: { ...AXIS_LABEL, lineHeight: 15 },
          },
          yAxis: [
            {
              type: "value",
              name: "病例数 (条)",
              nameTextStyle: { color: "#8fb3d9", fontSize: 12 },
              axisLine: { show: false },
              axisLabel: AXIS_LABEL,
              splitLine: SPLIT_LINE,
            },
            {
              type: "value",
              name: "构成比 (%)",
              nameTextStyle: { color: "#8fb3d9", fontSize: 12 },
              axisLine: { show: false },
              axisLabel: { ...AXIS_LABEL, formatter: "{value}%" },
              splitLine: { show: false },
            },
          ],
          series: [
            {
              name: "筛选总分母",
              type: "bar",
              barMaxWidth: 26,
              itemStyle: { color: "rgba(91, 143, 249, 0.35)", borderRadius: [4, 4, 0, 0],
              },
              data: denData,
              markArea: markAreaData.length
                ? {
                    silent: true,
                    itemStyle: { color: "rgba(38, 255, 253, 0.08)", borderColor: "rgba(38, 255, 253, 0.35)", borderWidth: 1,
                    },
                    data: markAreaData,
                  }
                : undefined,
            },
            {
              name: `${this.targetDisease || "目标病种"}病例`,
              type: "bar",
              barMaxWidth: 22,
              itemStyle: { color: "#26fffd", borderRadius: [4, 4, 0, 0] },
              data: numData,
            },
            {
              name: "构成比 (%)",
              type: "line",
              yAxisIndex: 1,
              smooth: false,
              symbol: "circle",
              symbolSize: 8,
              lineStyle: { color: "#f6bd16", width: 2.5 },
              itemStyle: { color: "#f6bd16", borderColor: "#051231", borderWidth: 2,
              },
              data: shareData,
            },
          ],
        },
        true
      );

      chart.off("click");
      chart.on("click", (params) => {
        const v = this.versions[params.dataIndex];
        if (!v) return;
        const idx = params.dataIndex;
        if (idx > 0) {
          this.fromVersionId = this.versions[idx - 1].id;
          this.toVersionId = v.id;
        } else {
          this.fromVersionId = v.id;
          this.toVersionId = this.versions[this.versions.length - 1].id;
        }
        this.onVersionRangeChange();
      });
    },
    renderWaterfallChart() {
      const chart = this.getChart("waterfallChart");
      if (!chart) return;
      const wf = (this.compareData && this.compareData.waterfall) || [];
      if (!wf.length) {
        chart.clear();
        return;
      }

      const categories = wf.map((w) => w.label);
      const baseData = wf.map((w) =>
        w.kind === "baseline" || w.kind === "total" ? 0 : w.start
      );
      const barData = wf.map((w) => {
        let color = "#26fffd";
        if (w.kind === "positive") color = "#22c55e";
        else if (w.kind === "negative") color = "#ff6b81";
        else if (w.kind === "total") color = "#5b8ff9";
        return {
          value: w.value,
          raw: w,
          itemStyle: { color, borderRadius: 4 },
        };
      });

      chart.setOption(
        {
          tooltip: {
            ...TOOLTIP,
            trigger: "axis",
            axisPointer: { type: "shadow" },
            formatter: (params) => {
              const barParam = params.find((p) => p.seriesIndex === 1) || params[0];
              if (!barParam) return "";
              const w = wf[barParam.dataIndex];
              if (!w) return "";
              if (w.kind === "baseline" || w.kind === "total") {
                return (
                  `<b>${w.label}</b>` + tipRow("", "构成比", `${w.end.toFixed(2)}%`)
                );
              }
              return (
                `<b>${w.label}</b>` +
                tipRow("", "占比影响", this.formatSignedPp(w.deltaPp)) +
                tipRow("", "分子净变化", `${this.formatSignedInt(w.numNet)} 条`) +
                tipRow("", "分母净变化", `${this.formatSignedInt(w.denNet)} 条`)
              );
            },
          },
          grid: { left: 10, right: 12, top: 28, bottom: 10, containLabel: true,
          },
          xAxis: {
            type: "category",
            data: categories,
            axisLine: AXIS_LINE,
            axisTick: { show: false },
            axisLabel: {
              ...AXIS_LABEL,
              interval: 0,
              formatter: (v) => (v.length > 9 ? v.slice(0, 8) + "…" : v),
            },
          },
          yAxis: {
            type: "value",
            name: "构成比 (%)",
            nameTextStyle: { color: "#8fb3d9", fontSize: 12 },
            axisLine: { show: false },
            axisLabel: { ...AXIS_LABEL, formatter: "{value}%" },
            splitLine: SPLIT_LINE,
          },
          series: [
            {
              name: "辅助基准",
              type: "bar",
              stack: "bridge",
              silent: true,
              itemStyle: { color: "transparent", borderColor: "transparent" },
              emphasis: { itemStyle: { color: "transparent", borderColor: "transparent" },
              },
              data: baseData,
            },
            {
              name: "构成比影响",
              type: "bar",
              stack: "bridge",
              barMaxWidth: 36,
              label: {
                show: true,
                position: "top",
                color: "#e8f3ff",
                fontSize: 12,
                formatter: (p) => {
                  const w = wf[p.dataIndex];
                  if (!w) return "";
                  if (w.kind === "baseline" || w.kind === "total") return `${w.end.toFixed(2)}%`;
                  return `${w.deltaPp > 0 ? "+" : ""}${w.deltaPp.toFixed(2)}pp`;
                },
              },
              data: barData,
            },
          ],
        },
        true
      );

      chart.off("click");
      chart.on("click", (params) => {
        const w = wf[params.dataIndex];
        if (w && w.operationKey) {
          this.drillBatch(w.operationKey, "all");
        }
      });
    },
  },
};
</script>

<style scoped>
.trace-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 6px clamp(12px, 2vw, 32px) 28px;
  color: #e5f1ff;
  font-variant-numeric: tabular-nums;
}

.glass-panel {
  border: 1px solid rgba(63, 150, 165, 0.36);
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(9, 28, 62, 0.92), rgba(5, 18, 43, 0.94));
  padding: 16px 18px;
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.28), inset 0 0 18px rgba(38, 255, 253, 0.04);
}

/* Zone 0: 新版本提醒条 */
.new-version-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 16px;
  border-radius: 10px;
  border: 1px solid rgba(246, 189, 22, 0.55);
  background: linear-gradient(90deg, rgba(246, 189, 22, 0.14), rgba(38, 255, 253, 0.1));
  color: #ffeab3;
  font-size: 13px;
}

.banner-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.pulse-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #f6bd16;
  box-shadow: 0 0 8px #f6bd16;
  flex-shrink: 0;
}

.banner-actions {
  display: flex;
  gap: 8px;
}

/* 顶部控制台 */
.top-bar {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(82, 162, 228, 0.22);
}

.top-left {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  flex-wrap: wrap;
}

.title-block h2 {
  margin: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 20px;
  color: #ffffff;
}

.subtitle {
  margin: 4px 0 0;
  font-size: 12px;
  color: #8fb3d9;
}

.mode-badge {
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.mode-badge--live {
  background: rgba(34, 197, 94, 0.15);
  border: 1px solid rgba(34, 197, 94, 0.45);
  color: #6ee7b7;
}

.mode-badge--sandbox {
  background: rgba(246, 189, 22, 0.16);
  border: 1px solid rgba(246, 189, 22, 0.5);
  color: #fde68a;
}

.top-right {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.segmented-switch {
  display: inline-flex;
  padding: 3px;
  border-radius: 999px;
  background: rgba(6, 20, 48, 0.85);
  border: 1px solid rgba(82, 162, 228, 0.35);
}

.seg-btn {
  border: none;
  background: transparent;
  color: #9fb8d8;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.seg-btn.active {
  background: linear-gradient(90deg, #1b67ff, #26d6ff);
  color: #ffffff;
  font-weight: 600;
}

.seg-btn--amber.active {
  background: linear-gradient(90deg, #c27803, #f6bd16);
  color: #051231;
}

.btn-pill {
  padding: 7px 14px;
  border-radius: 999px;
  font-size: 12px;
  cursor: pointer;
  border: 1px solid rgba(82, 162, 228, 0.45);
  background: rgba(18, 48, 90, 0.7);
  color: #cfe6ff;
  transition: all 0.2s;
}

.btn-pill:hover {
  border-color: #26fffd;
  color: #ffffff;
}

.btn-cyan {
  background: linear-gradient(90deg, #1b67ff, #26d6ff);
  border-color: transparent;
  color: #ffffff;
  font-weight: 600;
}

.btn-amber {
  background: rgba(246, 189, 22, 0.2);
  border-color: rgba(246, 189, 22, 0.65);
  color: #fde68a;
}

.btn-ghost {
  background: transparent;
}

.controls-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.control-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.control-item label {
  font-size: 12px;
  color: #9fb8d8;
}

.control-item select {
  height: 36px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid rgba(82, 162, 228, 0.45);
  background: rgba(5, 19, 46, 0.92);
  color: #e5f1ff;
  font-size: 13px;
  outline: none;
}

.control-item select:focus {
  border-color: #26fffd;
}

.preset-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.btn-chip {
  padding: 6px 11px;
  border-radius: 999px;
  border: 1px solid rgba(82, 162, 228, 0.4);
  background: rgba(11, 32, 68, 0.8);
  color: #b8d3f2;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.18s;
}

.btn-chip:hover:not(:disabled),
.btn-chip.active {
  border-color: #26fffd;
  color: #ffffff;
  background: rgba(27, 103, 255, 0.28);
}

.btn-chip:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-chip--amber {
  border-color: rgba(246, 189, 22, 0.5);
  color: #fde68a;
}

/* 筛选条 */
.inherited-filters-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed rgba(82, 162, 228, 0.2);
}

.filter-chips-wrap {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.bar-label {
  font-size: 12px;
  color: #8fb3d9;
}

.filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(38, 255, 253, 0.1);
  border: 1px solid rgba(38, 255, 253, 0.35);
  font-size: 12px;
  color: #d8f8ff;
}

.filter-chip--all {
  background: rgba(82, 162, 228, 0.12);
  border-color: rgba(82, 162, 228, 0.3);
  color: #a9c4e4;
}

.chip-close {
  border: none;
  background: transparent;
  color: #9fb8d8;
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
  padding: 0 2px;
}

.chip-close:hover {
  color: #ff6b81;
}

.quick-filter-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.mini-select {
  height: 28px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid rgba(82, 162, 228, 0.35);
  background: rgba(5, 19, 46, 0.9);
  color: #cfe6ff;
  font-size: 12px;
}

.btn-text {
  border: none;
  background: transparent;
  color: #52a2e4;
  font-size: 12px;
  cursor: pointer;
  padding: 2px 6px;
}

.btn-text:hover {
  color: #26fffd;
  text-decoration: underline;
}

.isolation-note {
  font-size: 12px;
  color: #7f9cc0;
}

.isolation-note b {
  color: #26fffd;
}

/* 叙事区 */
.narrative-box {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid rgba(38, 255, 253, 0.25);
  background: linear-gradient(90deg, rgba(16, 48, 96, 0.6), rgba(8, 25, 60, 0.55));
}

.narrative-main {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.narrative-tag {
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(38, 255, 253, 0.16);
  color: #26fffd;
  font-size: 11px;
  font-weight: 600;
  flex-shrink: 0;
}

.narrative-text {
  font-size: 14px;
  line-height: 1.65;
  color: #f0f7ff;
}

.narrative-bias {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  font-size: 12px;
  color: #9fb8d8;
}

.bias-icon {
  color: #f6bd16;
}

.narrative-warnings {
  margin-top: 6px;
  font-size: 12px;
  color: #fde68a;
}

.single-version-hint {
  margin-top: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px dashed rgba(246, 189, 22, 0.45);
  background: rgba(246, 189, 22, 0.08);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 13px;
  color: #fde68a;
}

/* Zone 2: 对照 KPI 卡 */
.reconcile-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kpi-trio {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.reconcile-card {
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid rgba(82, 162, 228, 0.35);
  background: linear-gradient(180deg, rgba(12, 36, 76, 0.88), rgba(6, 20, 48, 0.92));
  cursor: pointer;
  transition: border-color 0.2s, transform 0.15s, box-shadow 0.2s;
}

.reconcile-card:hover {
  border-color: rgba(38, 255, 253, 0.7);
  transform: translateY(-1px);
}

.reconcile-card--active {
  border-color: #26fffd;
  box-shadow: 0 0 18px rgba(38, 255, 253, 0.18);
}

.rc-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
}

.rc-title {
  color: #9fb8d8;
  font-weight: 600;
}

.rc-action {
  color: #52a2e4;
}

.rc-values {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  margin: 10px 0 8px;
}

.val-before {
  font-size: 20px;
  color: #9fb8d8;
}

.val-arrow {
  color: #52a2e4;
  font-size: 16px;
}

.val-after {
  font-size: 26px;
  font-weight: 700;
  color: #ffffff;
}

.val-unit {
  font-size: 12px;
  color: #8fb3d9;
}

.rc-values--uncalc {
  font-size: 18px;
  color: #f6bd16;
  font-weight: 600;
}

.delta-pill {
  margin-left: auto;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
}

.pill-inflow {
  background: rgba(34, 197, 94, 0.16);
  color: #4ade80;
  border: 1px solid rgba(34, 197, 94, 0.35);
}

.pill-outflow {
  background: rgba(255, 107, 129, 0.16);
  color: #ff8598;
  border: 1px solid rgba(255, 107, 129, 0.35);
}

.pill-flat {
  background: rgba(148, 163, 184, 0.16);
  color: #cbd5e1;
  border: 1px solid rgba(148, 163, 184, 0.3);
}

.rc-sub {
  font-size: 12px;
  color: #8fb3d9;
  line-height: 1.5;
}

.sep {
  margin: 0 6px;
  color: #4f6d94;
}

.text-inflow {
  color: #4ade80;
  font-weight: 600;
}

.text-outflow {
  color: #ff8598;
  font-weight: 600;
}

.text-muted {
  color: #7082a9;
}

/* 数学闭合核对条 */
.closure-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 8px 14px;
  border-radius: 8px;
  background: rgba(10, 32, 68, 0.72);
  border: 1px solid rgba(34, 197, 94, 0.32);
  font-size: 12px;
  color: #cfe6ff;
}

.closure-badge {
  color: #4ade80;
  font-weight: 700;
}

.closure-eq b {
  color: #26fffd;
}

.closure-sep {
  color: #3d5b82;
}

.closure-tip {
  margin-left: auto;
  color: #7f9cc0;
}

/* Zone 3: 图表区 */
.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.panel-header {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}

.panel-header--row {
  flex-direction: row;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 10px;
}

.panel-header h3 {
  margin: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 16px;
  color: #49b6c9;
}

.panel-tip {
  margin: 4px 0 0;
  font-size: 12px;
  color: #7f9cc0;
}

.chart-box {
  width: 100%;
  height: 300px;
}

/* Zone 4 & 5: 表格 */
.sort-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.sort-label {
  font-size: 12px;
  color: #8fb3d9;
}

.table-wrap {
  width: 100%;
  overflow-x: auto;
  border-radius: 8px;
  border: 1px solid rgba(63, 150, 165, 0.25);
}

.trace-table {
  width: 100%;
  min-width: 780px;
  border-collapse: collapse;
  font-size: 13px;
}

.trace-table thead tr {
  background: rgba(18, 52, 102, 0.9);
}

.trace-table th {
  padding: 10px 10px;
  text-align: left;
  color: #cfe6ff;
  font-weight: 600;
  border-bottom: 1px solid rgba(63, 150, 165, 0.45);
  white-space: nowrap;
}

.trace-table td {
  padding: 10px 10px;
  border-bottom: 1px solid rgba(43, 79, 128, 0.4);
  vertical-align: middle;
}

.trace-table th.num-col,
.trace-table td.num-col {
  text-align: right;
}

.batch-row:hover {
  background: rgba(27, 103, 255, 0.14);
}

.batch-row--selected {
  background: rgba(38, 255, 253, 0.08);
}

.expand-btn {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  border: 1px solid rgba(82, 162, 228, 0.4);
  background: rgba(8, 26, 58, 0.8);
  color: #9fb8d8;
  cursor: pointer;
  font-size: 11px;
}

.op-name-cell {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.op-name {
  font-weight: 600;
  color: #f0f7ff;
}

.op-sub-time {
  margin-top: 2px;
  font-size: 11px;
  color: #7f9cc0;
}

.tag-amber {
  padding: 1px 7px;
  border-radius: 4px;
  background: rgba(246, 189, 22, 0.16);
  border: 1px solid rgba(246, 189, 22, 0.45);
  color: #fde68a;
  font-size: 11px;
}

.tag-cyan {
  padding: 1px 7px;
  border-radius: 4px;
  background: rgba(38, 255, 253, 0.12);
  border: 1px solid rgba(38, 255, 253, 0.35);
  color: #7ef9f7;
  font-size: 11px;
}

.trigger-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  border: 1px solid rgba(82, 162, 228, 0.4);
  background: rgba(18, 48, 90, 0.65);
  color: #cfe6ff;
}

.trigger-manual {
  border-color: rgba(38, 255, 253, 0.45);
  color: #7ef9f7;
}

.trigger-realtime {
  border-color: rgba(34, 197, 94, 0.45);
  color: #6ee7b7;
}

.trigger-file_upload {
  border-color: rgba(167, 139, 250, 0.5);
  color: #ddd6fe;
}

.trigger-rollback {
  border-color: rgba(255, 107, 129, 0.5);
  color: #fecdd3;
}

.metric-link {
  border: none;
  background: transparent;
  cursor: pointer;
  text-align: right;
  padding: 2px 4px;
  border-radius: 4px;
  color: inherit;
  font: inherit;
}

.metric-link:hover {
  background: rgba(38, 255, 253, 0.12);
  text-decoration: underline;
}

.io-sub {
  display: block;
  font-size: 11px;
  color: #7f9cc0;
}

.impact-val {
  font-weight: 700;
}

.check-note {
  font-size: 12px;
  color: #9fb8d8;
}

.commit-subrow {
  background: rgba(5, 16, 40, 0.72);
  font-size: 12px;
  color: #b2c6de;
}

.subrow-indent {
  color: #52a2e4;
  margin-right: 6px;
}

.subrow-page {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(82, 162, 228, 0.16);
  color: #9ad6ff;
}

.subrow-desc {
  margin-left: 8px;
  color: #8fb3d9;
}

.privacy-pill {
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(34, 197, 94, 0.14);
  border: 1px solid rgba(34, 197, 94, 0.35);
  color: #6ee7b7;
  font-size: 11px;
  font-weight: 500;
}

.active-filter-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 5px 12px;
  border-radius: 999px;
  background: rgba(38, 255, 253, 0.1);
  border: 1px solid rgba(38, 255, 253, 0.35);
  font-size: 12px;
}

.detail-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.scope-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tab-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid rgba(82, 162, 228, 0.38);
  background: rgba(8, 25, 56, 0.8);
  color: #9fb8d8;
  font-size: 12px;
  cursor: pointer;
}

.tab-pill.active {
  border-color: #26fffd;
  background: rgba(27, 103, 255, 0.3);
  color: #ffffff;
  font-weight: 600;
}

.tab-count {
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(5, 18, 49, 0.85);
  color: #26fffd;
  font-size: 11px;
}

.toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.dir-pills {
  display: flex;
  gap: 6px;
}

.trace-code {
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  color: #26fffd;
  background: rgba(38, 255, 253, 0.08);
  padding: 2px 7px;
  border-radius: 4px;
}

.ver-badge {
  padding: 2px 7px;
  border-radius: 4px;
  background: rgba(91, 143, 249, 0.18);
  color: #a8c7ff;
  font-size: 12px;
  font-weight: 600;
}

.sub-mini {
  margin-top: 2px;
  font-size: 11px;
  color: #7f9cc0;
}

.ctype-badge {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.ctype-insert {
  background: rgba(34, 197, 94, 0.16);
  color: #4ade80;
}

.ctype-update,
.ctype-mixed {
  background: rgba(246, 189, 22, 0.16);
  color: #fde68a;
}

.ctype-delete {
  background: rgba(255, 107, 129, 0.16);
  color: #ff8598;
}

.snap-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  color: #d8ebff;
}

.snap-summary--del {
  color: #fca5a5;
}

.diff-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.diff-chip {
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(246, 189, 22, 0.12);
  border: 1px solid rgba(246, 189, 22, 0.35);
  font-size: 12px;
}

.diff-chip s {
  color: #94a3b8;
  margin-right: 3px;
}

.diff-chip b {
  color: #fde68a;
}

.contrib-pill {
  display: inline-block;
  min-width: 34px;
  text-align: center;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.reason-cell {
  max-width: 320px;
  font-size: 12px;
  line-height: 1.5;
  color: #cfe6ff;
}

.pagination-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
  font-size: 12px;
  color: #9fb8d8;
}

.page-btns {
  display: flex;
  gap: 8px;
}

.empty-box {
  padding: 34px 12px;
  text-align: center;
  font-size: 13px;
  color: #7f9cc0;
}

/* 响应式 */
@media (max-width: 1200px) {
  .controls-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .kpi-trio,
  .charts-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .controls-grid {
    grid-template-columns: 1fr;
  }
  .closure-tip {
    margin-left: 0;
  }
  .cases-detail-table {
    min-width: 0;
  }
  .cases-detail-table thead {
    display: none;
  }
  .cases-detail-table,
  .cases-detail-table tbody,
  .cases-detail-table tr,
  .cases-detail-table td {
    display: block;
    width: 100%;
  }
  .cases-detail-table tr {
    padding: 10px 12px;
    border-bottom: 1px solid rgba(63, 150, 165, 0.35);
  }
  .cases-detail-table td {
    padding: 4px 0;
    border: none;
    text-align: left !important;
  }
  .cases-detail-table td[data-label]::before {
    content: attr(data-label) "：";
    color: #7f9cc0;
    font-size: 11px;
  }
  .reason-cell {
    max-width: none;
  }
}
</style>
