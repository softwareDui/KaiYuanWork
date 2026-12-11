<template>
  <main class="gc-stage">
    <!-- 顶部观测控制条（单行 52px，对齐首页深海科技质感） -->
    <header class="cmd-bar corner-box">
      <div class="bar-left">
        <div class="mode-pill" role="tablist" aria-label="对比模式">
          <button :aria-pressed="mode === 'groups'" @click="switchMode('groups')">群体</button>
          <button :aria-pressed="mode === 'batches'" @click="switchMode('batches')">批次</button>
        </div>

        <label class="mini-select" title="主分析维度">
          <span>维度</span>
          <select v-model="dimension" @change="onManualDimensionChange">
            <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
          </select>
        </label>

        <label v-if="mode === 'groups'" class="mini-select" title="采集数据版本">
          <span>版本</span>
          <select v-model="versionId" @change="analyze(false)">
            <option v-for="v in versions" :key="v.versionId" :value="v.versionId">{{ shortCaption(v) }}</option>
          </select>
        </label>

        <template v-else>
          <label class="mini-select">
            <span>性别</span>
            <select v-model="batchSex" @change="analyze(false)">
              <option value="">全部</option>
              <option>女</option>
              <option>男</option>
            </select>
          </label>
          <label class="mini-select">
            <span>年龄</span>
            <select v-model="batchAge" @change="analyze(false)">
              <option value="">全部</option>
              <option v-for="(age, i) in ages" :key="age" :value="i">{{ age }}</option>
            </select>
          </label>
        </template>
      </div>

      <!-- 中部：对比组交互胶囊 -->
      <div class="bar-chips" v-if="appliedUnits.length">
        <div
          v-for="(u, i) in appliedUnits"
          :key="u.key"
          :class="['gchip', { focused: focusedIdx === i, dimmed: focusedIdx !== null && focusedIdx !== i }]"
          :style="{ '--c': u.color }"
          :title="u.scope + '（点击聚焦该组，再次点击取消）'"
          @click="toggleFocus(i)"
        >
          <i class="gchip-dot"></i>
          <span class="gchip-name">{{ u.label }}</span>
          <em class="gchip-num">{{ result && result.groups[i] ? result.groups[i].total.toLocaleString() : 0 }}</em>
          <button
            class="gchip-star"
            :class="{ on: baselineIdx === i }"
            :title="baselineIdx === i ? '当前基准组' : '设为差值基准组'"
            @click.stop="setBaseline(i)"
          >
            {{ baselineIdx === i ? "基准" : "基" }}
          </button>
        </div>
        <button class="gchip-edit" @click="openDrawer" title="配置对比组与筛选条件">
          ＋ 编辑分组 ({{ activeCount }}/5)
        </button>
      </div>

      <div class="bar-right">
        <button class="act-btn" :disabled="busy" @click="loadVersions">刷新</button>
        <button class="act-btn" :disabled="busy" @click="reset">重置</button>
        <button class="primary-btn" :disabled="busy || !canAnalyze" @click="analyze(false)">
          {{ busy ? "计算中…" : "重新对比" }}
        </button>
      </div>
    </header>

    <div v-if="error" class="toast-err">
      <span>{{ error }}</span>
      <button @click="error = ''">×</button>
    </div>

    <!-- 单屏双栏主工作台（零整页滚动，保留动态星空透出） -->
    <section v-if="result" class="bento">
      <!-- 左栏：主对比舞台 -->
      <article class="tcm-panel corner-box main-stage">
        <header class="panel-strip">
          <div class="strip-left">
            <h2>{{ labels[applied.dimension] }}差异对比</h2>
            <span v-if="autoSwitchReason" class="auto-pill" :title="autoSwitchReason">
              ✦ {{ autoSwitchReason }}
            </span>
          </div>
          <div class="strip-right">
            <div class="view-switch" role="tablist">
              <button :aria-pressed="mainView === 'chart'" @click="setMainView('chart')">可视化图表</button>
              <button :aria-pressed="mainView === 'table'" @click="setMainView('table')">
                明细全表 ({{ rows.length }})
              </button>
            </div>
            <span class="strip-sym" aria-hidden="true">◈</span>
          </div>
        </header>

        <!-- 紧凑工具行 -->
        <div class="sub-toolbar">
          <template v-if="mainView === 'chart'">
            <div class="seg-mini">
              <button
                v-for="t in availableChartTypes"
                :key="t.key"
                :disabled="t.disabled"
                :aria-pressed="chartType === t.key"
                :title="t.title"
                @click="setChartType(t.key)"
              >
                {{ t.label }}
              </button>
            </div>
            <div class="seg-mini">
              <button :aria-pressed="denominator === 'total'" @click="setDenominator('total')">全组分母</button>
              <button :aria-pressed="denominator === 'valid'" @click="setDenominator('valid')">有效分母</button>
            </div>
            <div class="seg-mini">
              <button :aria-pressed="sortKey === 'range'" @click="setSort('range')">按差异</button>
              <button :aria-pressed="sortKey === 'total'" @click="setSort('total')">按总量</button>
            </div>
            <label class="chk-mini" title="过滤极差小于 1.5 个百分点的平滑条目">
              <input type="checkbox" v-model="onlyDiff" @change="renderMain" />
              <span>去噪(≥1.5pp)</span>
            </label>
            <span class="sub-hint">{{ mainSubtitle }}</span>
          </template>

          <template v-else>
            <input
              v-model.trim="tableSearch"
              class="tbl-search"
              type="search"
              :placeholder="'搜索' + labels[applied.dimension] + '名称…'"
            />
            <div class="seg-mini">
              <button :aria-pressed="denominator === 'total'" @click="setDenominator('total')">全组分母</button>
              <button :aria-pressed="denominator === 'valid'" @click="setDenominator('valid')">有效分母</button>
            </div>
            <span class="sub-hint">
              共 {{ result.totalItems || rows.length }} 种 · 差值相对【{{ appliedUnits[baselineIdx]?.label }}】· 点击数字下钻
            </span>
          </template>
        </div>

        <!-- 主图表视图 -->
        <div v-show="mainView === 'chart'" class="stage-body">
          <div v-if="chartRows.length" ref="main" class="chart-fill"></div>
          <div v-else class="empty-state">
            {{ onlyDiff ? "当前维度没有极差 ≥ 1.5pp 的条目，可取消“去噪”查看全部。" : "当前条件下该维度无有效记录。" }}
          </div>
        </div>

        <!-- 明细全表视图（内部滚动） -->
        <div v-show="mainView === 'table'" class="stage-body table-scroll">
          <table class="data-tbl">
            <thead>
              <tr>
                <th class="col-name">{{ labels[applied.dimension] }}</th>
                <th v-for="(u, i) in appliedUnits" :key="u.key">
                  <div class="th-flex">
                    <i class="dot" :style="{ background: u.color }"></i>
                    <span>{{ u.label }}</span>
                    <em v-if="baselineIdx === i" class="base-tag">基准</em>
                  </div>
                  <small>{{ denominator === "valid" ? "有效 " + denomOf(i).toLocaleString() : "共 " + result.groups[i].total.toLocaleString() }}</small>
                </th>
                <th class="col-range">极差</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in filteredRows" :key="r.value">
                <td class="td-name" :title="r.name">{{ r.name }}</td>
                <td v-for="(u, i) in appliedUnits" :key="u.key">
                  <div class="cell-line">
                    <button class="drill-num" :style="{ color: u.color }" @click="drill(i, r)">
                      {{ r.counts[i].toLocaleString() }}
                    </button>
                    <span class="cell-pct">{{ shareText(r.shares[i], denomOf(i)) }}</span>
                    <span
                      v-if="i !== baselineIdx && denomOf(i) && denomOf(baselineIdx)"
                      :class="['cell-diff', deltaClass(r.shares[i] - r.shares[baselineIdx])]"
                    >
                      {{ formatDelta(r.shares[i] - r.shares[baselineIdx]) }}
                    </span>
                  </div>
                  <div class="bar-track"><i :style="{ width: Math.min(100, r.shares[i]) + '%', background: u.color }"></i></div>
                </td>
                <td class="col-range"><span class="spread-tag">{{ r.range.toFixed(1) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <!-- 右栏：首页质感双指标卡 + 高价值差异画像 + 显著差异速览 -->
      <aside class="side-col">
        <!-- 1. 首页风格双指标卡 -->
        <div class="metric-pair">
          <div class="metric-card">
            <span class="metric-k">最大差异特征</span>
            <strong class="metric-v cyan" :title="topRange ? topRange.name : ''">
              {{ topRange ? topRange.name : "—" }}
            </strong>
            <span class="metric-s" v-if="topRange">
              极差 <b>{{ topRange.range.toFixed(1) }}pp</b> ·
              {{ appliedUnits[topRange.maxIdx].short }} {{ topRange.shares[topRange.maxIdx].toFixed(1) }}% vs
              {{ appliedUnits[topRange.minIdx].short }} {{ topRange.shares[topRange.minIdx].toFixed(1) }}%
            </span>
          </div>

          <div :class="['metric-card', { warn: coverageWarning }]">
            <span class="metric-k">
              {{ coverageWarning ? "覆盖率偏差预警" : "处方与队列摘要" }}
              <button
                v-if="coverageWarning && denominator === 'total'"
                class="fix-btn"
                @click="setDenominator('valid')"
              >
                切有效分母
              </button>
            </span>
            <strong class="metric-v blue">{{ herbSummaryTitle }}</strong>
            <span class="metric-s">{{ coverageWarning ? coverageDiagnosis : overlapShortText }}</span>
          </div>
        </div>

        <!-- 2. 动态高价值辅助画像（自动过滤零差异图表） -->
        <article class="tcm-panel corner-box portrait-card">
          <header class="panel-strip compact">
            <div class="strip-left">
              <h3>{{ activePortrait ? activePortrait.label : "辅助画像" }}</h3>
              <span class="sub-tag" v-if="hiddenPortraitCount > 0" :title="hiddenPortraitTooltip">
                已隐藏 {{ hiddenPortraitCount }} 个无差异图
              </span>
            </div>
            <span class="strip-sym" aria-hidden="true">◫</span>
          </header>

          <div class="portrait-tabs" v-if="valuablePortraits.length">
            <button
              v-for="tab in valuablePortraits"
              :key="tab.key"
              :class="['ptab', { active: secondaryTab === tab.key }]"
              @click="selectSecondaryTab(tab.key)"
            >
              <span>{{ tab.short }}</span>
              <em v-if="tab.diffLabel">{{ tab.diffLabel }}</em>
            </button>
            <div v-if="secondaryTab === 'batchScale' && versions.length > 12" class="zoom-presets">
              <button :class="{ on: batchZoomMode === 'selected' }" @click="setBatchZoom('selected')">已选区间</button>
              <button :class="{ on: batchZoomMode === 'recent' }" @click="setBatchZoom('recent')">近20批</button>
              <button :class="{ on: batchZoomMode === 'all' }" @click="setBatchZoom('all')">全部</button>
            </div>
          </div>

          <div class="portrait-body">
            <div v-if="valuablePortraits.length" ref="secondary" class="chart-fill"></div>
            <div v-else class="empty-state">当前各组在年龄、性别、药味数等辅助维度上无显著差异。</div>
          </div>
        </article>

        <!-- 3. 显著差异 Top 5 速览与一键下钻 -->
        <article class="tcm-panel corner-box topdiff-card">
          <header class="panel-strip compact">
            <div class="strip-left">
              <h3>显著差异速览 · 点击下钻医案</h3>
            </div>
            <div class="strip-right">
              <button class="more-link" @click="setMainView('table')">全部 {{ rows.length }} 项 →</button>
              <span class="strip-sym" aria-hidden="true">⌁</span>
            </div>
          </header>
          <div class="topdiff-list" v-if="topDiffList.length">
            <div v-for="r in topDiffList" :key="r.value" class="td-row">
              <div class="td-head">
                <span class="td-title" :title="r.name">{{ r.name }}</span>
                <span class="spread-tag">Δ {{ r.range.toFixed(1) }}pp</span>
              </div>
              <div class="td-bars">
                <button
                  v-for="(u, i) in appliedUnits"
                  :key="u.key"
                  class="td-pill"
                  :style="{ '--c': u.color, opacity: opacityFor(i) }"
                  :title="`${u.label}：${r.counts[i]} 条（${r.shares[i].toFixed(1)}%），点击查看医案`"
                  @click="drill(i, r)"
                >
                  <i class="td-dot"></i>
                  <span>{{ u.short }}</span>
                  <b>{{ r.shares[i].toFixed(1) }}%</b>
                </button>
              </div>
            </div>
          </div>
          <div v-else class="empty-state">暂无可展示条目</div>
        </article>
      </aside>
    </section>

    <!-- 首次加载空态 -->
    <section v-else class="tcm-panel corner-box empty-stage">
      <p>{{ busy ? "正在加载分组对比数据…" : "请配置至少 2 个对比组开始分析" }}</p>
      <button v-if="!busy" class="primary-btn" @click="openDrawer">配置对比组</button>
    </section>

    <!-- 右侧科技风悬浮配置抽屉（内置深色可搜索下拉 + 0数据实时拦截） -->
    <transition name="drawer-fade">
      <div v-if="drawerOpen" class="drawer-mask" @click.self="closeDrawer">
        <aside class="drawer-panel" @click="closeCombo">
          <header class="drawer-head">
            <div>
              <h2>{{ mode === "groups" ? "配置对比人群" : "配置对比批次" }}</h2>
              <p>{{ mode === "groups" ? "支持 2~5 组独立筛选 · 自动校验匹配条数，0 条数据不可提交" : "选择 2~5 个采集批次进行横向对比" }}</p>
            </div>
            <button class="close-x" @click="closeDrawer">×</button>
          </header>

          <!-- 群体模式快捷预设 -->
          <div v-if="mode === 'groups'" class="presets">
            <span class="preset-label">快捷预设</span>
            <button v-for="p in presets" :key="p.name" class="preset-btn" @click="applyPreset(p)">
              {{ p.name }}
            </button>
          </div>

          <!-- 批次模式快捷划分策略（适配 5~300+ 批） -->
          <div v-else class="batch-presets">
            <div class="bp-row">
              <span class="preset-label">快捷组数</span>
              <div class="seg-mini">
                <button
                  v-for="n in [2, 3, 4, 5]"
                  :key="n"
                  :disabled="versions.length < n"
                  :aria-pressed="quickBatchCount === n"
                  @click="quickBatchCount = n"
                >
                  {{ n }} 组
                </button>
              </div>
              <span class="bp-total">共 {{ versions.length }} 批</span>
            </div>
            <div class="bp-row">
              <button class="preset-btn" :disabled="versions.length < 2" @click="applyBatchStrategy('split')">
                全周期均分 {{ Math.min(quickBatchCount, versions.length) }} 段
              </button>
              <button class="preset-btn" :disabled="versions.length < 2" @click="applyBatchStrategy('recent')">
                最近 {{ Math.min(quickBatchCount, versions.length) }} 批
              </button>
              <button class="preset-btn" :disabled="versions.length < 2" @click="applyBatchStrategy('sample')">
                等距抽样 {{ Math.min(quickBatchCount, versions.length) }} 批
              </button>
            </div>
          </div>

          <div class="drawer-body">
            <!-- 群体卡片（专属深色筛选控件，告别原生白底 datalist） -->
            <template v-if="mode === 'groups'">
              <article
                v-for="(g, i) in groups"
                :key="g.id"
                :class="['dcard', { off: !g.enabled, zero: g.enabled && g.previewTotal === 0 }]"
                :style="{ '--c': colorOf(i) }"
              >
                <div class="dcard-head">
                  <button class="sw" :aria-pressed="g.enabled" @click="toggleGroupEnabled(g)"><i></i></button>
                  <span class="dbadge">{{ letter(i) }}</span>
                  <input
                    v-model.trim="g.customName"
                    class="dname"
                    :placeholder="autoGroupName(g)"
                    aria-label="自定义组名"
                  />
                  <span
                    :class="[
                      'dstat',
                      { zero: g.previewTotal === 0, checking: g.previewBusy }
                    ]"
                  >
                    {{
                      g.previewBusy
                        ? "校验中…"
                        : g.previewTotal === null
                        ? "—"
                        : g.previewTotal === 0
                        ? "0 条 · 无数据"
                        : g.previewTotal.toLocaleString() + " 条"
                    }}
                  </span>
                  <button v-if="groups.length > 2" class="del-btn" title="删除此组" @click="removeGroup(g.id)">×</button>
                </div>

                <!-- 专属深色筛选行 -->
                <div class="dfilter-grid">
                  <select
                    class="df-ctl"
                    aria-label="性别"
                    :value="g.filters.sex || ''"
                    @change="setGroupFilter(g, 'sex', $event.target.value)"
                  >
                    <option value="">全部性别</option>
                    <option>女</option>
                    <option>男</option>
                  </select>

                  <select
                    class="df-ctl"
                    aria-label="年龄"
                    :value="g.filters.ageBand == null ? '' : g.filters.ageBand"
                    @change="setGroupFilter(g, 'ageBand', $event.target.value)"
                  >
                    <option value="">全部年龄</option>
                    <option v-for="(age, idx) in ages" :key="age" :value="idx">{{ age }}</option>
                  </select>

                  <select
                    class="df-ctl"
                    aria-label="筛选维度"
                    v-model="g.filterKey"
                    @change="onGroupFilterKeyChange(g)"
                  >
                    <option value="keyword">主诉与现病史</option>
                    <option v-for="k in filterCategories" :key="k" :value="k">{{ labels[k] }}</option>
                    <option value="missingField">未记录字段</option>
                  </select>

                  <!-- 未记录字段选择 -->
                  <select
                    v-if="g.filterKey === 'missingField'"
                    class="df-ctl span-all"
                    aria-label="未记录字段"
                    :value="g.filters.missingField || ''"
                    @change="setGroupFilter(g, 'missingField', $event.target.value)"
                  >
                    <option value="">选择未记录字段</option>
                    <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
                  </select>

                  <!-- 自定义深色可搜索下拉框（完全替代原生白底 datalist） -->
                  <div v-else class="combo-wrap span-all" @click.stop>
                    <input
                      class="df-ctl combo-input"
                      :value="g.filters[g.filterKey] || ''"
                      :placeholder="g.filterKey === 'keyword' ? '输入主诉/现病史关键词…' : '输入或从下方选择' + labels[g.filterKey] + '…'"
                      @focus="openCombo(g)"
                      @input="onComboInput(g, $event.target.value)"
                      @keydown.esc="closeCombo"
                    />
                    <button
                      v-if="g.filters[g.filterKey]"
                      class="combo-clear"
                      title="清空"
                      @click="clearComboValue(g)"
                    >
                      ×
                    </button>
                    <span
                      v-if="filterCategories.includes(g.filterKey)"
                      class="combo-arrow"
                      @click="toggleCombo(g)"
                    >
                      ▾
                    </span>

                    <!-- 深海蓝毛玻璃候选下拉菜单 -->
                    <ul
                      v-if="activeComboId === g.id && filterCategories.includes(g.filterKey)"
                      class="combo-menu"
                    >
                      <li v-if="comboLoading" class="combo-empty">检索候选项中…</li>
                      <template v-else-if="comboOptions.length">
                        <li
                          v-for="opt in comboOptions"
                          :key="opt.value"
                          :class="['combo-item', { selected: g.filters[g.filterKey] === opt.value }]"
                          @mousedown.prevent="pickComboOption(g, opt.value)"
                        >
                          {{ opt.name }}
                        </li>
                      </template>
                      <li v-else class="combo-empty">无匹配候选，请尝试更换关键词</li>
                    </ul>
                  </div>
                </div>

                <p v-if="g.enabled && g.previewTotal === 0" class="zero-tip">
                  当前条件匹配 0 条医案，请修改筛选条件或关闭此组后再提交。
                </p>
              </article>

              <button v-if="groups.length < 5" class="add-card" @click="addGroup">
                ＋ 添加对比组（{{ groups.length }}/5）
              </button>
            </template>

            <!-- 批次卡片（支持任意非连续多批次自由勾选） -->
            <template v-else>
              <article
                v-for="(b, i) in batches"
                :key="b.id"
                :class="[
                  'dcard',
                  { off: !b.enabled, zero: b.enabled && (b.previewTotal === 0 || !b.batchIds.length) }
                ]"
                :style="{ '--c': colorOf(i) }"
              >
                <div class="dcard-head">
                  <button class="sw" :aria-pressed="b.enabled" @click="toggleBatchEnabled(b)"><i></i></button>
                  <span class="dbadge">{{ letter(i) }}</span>
                  <input
                    v-model.trim="b.customName"
                    class="dname"
                    :placeholder="autoBatchName(b)"
                    aria-label="自定义批次组名"
                  />
                  <span
                    :class="[
                      'dstat',
                      { zero: b.previewTotal === 0 || !b.batchIds.length, checking: b.previewBusy }
                    ]"
                  >
                    {{
                      !b.batchIds.length
                        ? "未选批次"
                        : b.previewBusy
                        ? "校验中…"
                        : b.previewTotal === null
                        ? "—"
                        : b.previewTotal === 0
                        ? "0 条"
                        : b.previewTotal.toLocaleString() + " 条"
                    }}
                  </span>
                  <button v-if="batches.length > 2" class="del-btn" @click="removeBatch(b.id)">×</button>
                </div>

                <!-- 任意多选批次标签池 -->
                <div class="batch-picker">
                  <div class="bp-tools">
                    <span class="span-pill">已选 {{ b.batchIds.length }} 批</span>
                    <input
                      v-if="versions.length > 8"
                      v-model.trim="b.search"
                      class="bp-search"
                      type="search"
                      placeholder="搜批次号/日期…"
                    />
                    <div class="bp-ops">
                      <button type="button" @click="selectAllBatches(b)">全选</button>
                      <button type="button" @click="clearBatches(b)">清空</button>
                    </div>
                  </div>
                  <div class="bp-pool">
                    <button
                      v-for="v in filteredVersionsFor(b)"
                      :key="v.versionId"
                      type="button"
                      :class="['bp-chip', { on: b.batchIds.includes(v.versionId) }]"
                      :title="`批次 ${v.versionId} · 新增 ${v.inserted.toLocaleString()} 条（${shortTime(v)}）`"
                      @click="toggleBatchId(b, v.versionId)"
                    >
                      批{{ v.versionId }}
                    </button>
                  </div>
                </div>

                <p v-if="b.enabled && !b.batchIds.length" class="zero-tip">
                  请至少勾选 1 个批次，或关闭此组。
                </p>
                <p v-else-if="b.enabled && b.previewTotal === 0" class="zero-tip">
                  所选批次在当前性别/年龄筛选下为 0 条医案，无法参与对比。
                </p>
              </article>

              <button
                v-if="batches.length < 5"
                class="add-card"
                @click="addBatch"
              >
                ＋ 添加批次对比组（{{ batches.length }}/5）
              </button>
            </template>
          </div>

          <footer class="drawer-foot">
            <span v-if="drawerBlockReason" class="foot-warn">{{ drawerBlockReason }}</span>
            <div class="foot-btns">
              <button class="act-btn" @click="closeDrawer">取消</button>
              <button
                class="primary-btn wide"
                :disabled="busy || !canAnalyze || !!drawerBlockReason || anyPreviewBusy"
                @click="applyFromDrawer"
              >
                {{ busy ? "计算中…" : anyPreviewBusy ? "校验条数中…" : "应用并开始对比" }}
              </button>
            </div>
          </footer>
        </aside>
      </div>
    </transition>

    <!-- 医案下钻弹窗 -->
    <el-dialog
      :title="dialog.title"
      :visible.sync="dialog.open"
      custom-class="course-dialog"
      append-to-body
    >
      <CaseList v-if="dialog.open" :scope="dialog.selection" />
    </el-dialog>
  </main>
</template>

<script>
import * as echarts from "echarts";
import CaseList from "../components/CaseList.vue";
import { get, post, scopeName, labels, ages, errorText } from "../api/tcm";

const COLORS = ["#66ede2", "#fbbf24", "#60a5fa", "#fb7185", "#c084fc"];
const STACK_PALETTE = ["#66ede2", "#38bdf8", "#fbbf24", "#fb923c", "#f472b6", "#a78bfa"];
const LETTERS = ["A", "B", "C", "D", "E"];
const INK = "#ffffff";
const MUTED = "#e2f1ff";
const GRID = "rgba(70, 138, 217, 0.22)";

const FILTER_CATEGORIES = ["syndrome", "formula", "western", "symptom", "herb"];
const HERB_BAND_LABELS = ["1–8味", "9–15味", "16–22味", "23味以上"];
const BMI_BAND_LABELS = ["偏瘦", "正常", "超重", "肥胖"];
const COVERAGE_FIELDS = [
  ["syndrome", "证型"],
  ["formula", "方剂"],
  ["herb", "药味"],
  ["symptom", "主诉词"],
  ["age", "年龄"],
  ["height", "身高"],
  ["weight", "体重"],
  ["western", "西医诊断"],
];

const PRESETS = [
  {
    name: "性别（女 vs 男）",
    dimension: "syndrome",
    groups: [
      { customName: "", filterKey: "keyword", filters: { sex: "女" } },
      { customName: "", filterKey: "keyword", filters: { sex: "男" } },
    ],
  },
  {
    name: "年龄分层（青/中/老）",
    dimension: "syndrome",
    groups: [
      { customName: "青年 18-29", filterKey: "keyword", filters: { ageBand: 1 } },
      { customName: "中年 45-59", filterKey: "keyword", filters: { ageBand: 3 } },
      { customName: "老年 60-74", filterKey: "keyword", filters: { ageBand: 4 } },
    ],
  },
  {
    name: "主诉（失眠 vs 咳嗽）",
    dimension: "herb",
    groups: [
      { customName: "失眠人群", filterKey: "symptom", filters: { symptom: "失眠" } },
      { customName: "咳嗽人群", filterKey: "symptom", filters: { symptom: "咳嗽" } },
    ],
  },
  {
    name: "药味（黄芪 vs 柴胡）",
    dimension: "symptom",
    groups: [
      { customName: "含黄芪", filterKey: "herb", filters: { herb: "生黄芪" } },
      { customName: "含柴胡", filterKey: "herb", filters: { herb: "柴胡" } },
    ],
  },
];

export default {
  components: { CaseList },
  data() {
    return {
      labels,
      ages,
      presets: PRESETS,
      filterCategories: FILTER_CATEGORIES,
      mode: "groups",
      versions: [],
      versionId: null,
      dimension: "syndrome",
      groups: [],
      batches: [],
      batchSex: "",
      batchAge: "",
      quickBatchCount: 3,
      batchZoomMode: "selected",
      nextId: 3,
      drawerOpen: false,
      busy: false,
      error: "",
      result: null,
      applied: null,
      appliedUnits: [],
      autoSwitchReason: "",
      mainView: "chart",
      sortKey: "range",
      denominator: "total",
      chartType: "dumbbell",
      userPickedChartType: false,
      onlyDiff: false,
      baselineIdx: 0,
      focusedIdx: null,
      secondaryTab: "",
      tableSearch: "",
      // 自定义深色可搜索下拉状态
      activeComboId: null,
      comboOptions: [],
      comboLoading: false,
      comboTimer: null,
      previewTimers: {},
      dialog: { open: false, title: "", selection: null },
      charts: { main: null, secondary: null },
      resizeHandler: null,
    };
  },
  computed: {
    coverageKey() {
      const dim = this.applied ? this.applied.dimension : this.dimension;
      return dim === "ageBand" ? "age" : dim;
    },
    enabledGroups() {
      return this.groups.map((g, i) => ({ ...g, index: i })).filter((g) => g.enabled);
    },
    enabledBatches() {
      return this.batches.map((b, i) => ({ ...b, index: i })).filter((b) => b.enabled);
    },
    activeCount() {
      return this.mode === "groups" ? this.enabledGroups.length : this.enabledBatches.length;
    },
    canAnalyze() {
      if (this.mode === "groups") return this.enabledGroups.length >= 2;
      return this.enabledBatches.length >= 2 && !!this.versions.length;
    },
    anyPreviewBusy() {
      const list = this.mode === "groups" ? this.enabledGroups : this.enabledBatches;
      return list.some((x) => x.previewBusy);
    },
    drawerBlockReason() {
      const list = this.mode === "groups" ? this.enabledGroups : this.enabledBatches;
      if (list.length < 2) return "请至少启用 2 个对比组";
      if (this.mode === "batches") {
        const emptyBatch = list.find((x) => !x.batchIds || !x.batchIds.length);
        if (emptyBatch) return `组 ${this.letter(emptyBatch.index)} 尚未选择任何批次`;
      }
      const zeroItem = list.find((x) => x.previewTotal === 0);
      if (zeroItem) {
        const tag = this.letter(zeroItem.index);
        return `组 ${tag} 匹配数据为 0 条，请调整条件或停用该组`;
      }
      return "";
    },
    rows() {
      if (!this.result) return [];
      const list = (this.result.items || []).map((it) => {
        const counts = it.counts || [];
        const shares = counts.map((c, i) => {
          const d = this.denomOf(i);
          return d ? (c / d) * 100 : 0;
        });
        let maxIdx = 0;
        let minIdx = 0;
        shares.forEach((v, idx) => {
          if (v > shares[maxIdx]) maxIdx = idx;
          if (v < shares[minIdx]) minIdx = idx;
        });
        const range = shares.length ? shares[maxIdx] - shares[minIdx] : 0;
        return {
          ...it,
          counts,
          shares,
          range,
          maxIdx,
          minIdx,
          total: counts.reduce((s, c) => s + c, 0),
        };
      });
      if (this.sortKey === "total") {
        list.sort((x, y) => y.total - x.total || y.range - x.range);
      } else {
        list.sort((x, y) => y.range - x.range || y.total - x.total);
      }
      return list;
    },
    chartRows() {
      const src = this.onlyDiff ? this.rows.filter((r) => r.range >= 1.5) : this.rows;
      if (this.chartType === "quadrant") return src.slice(0, 25);
      const limit = this.chartType === "heatmap" ? 12 : 10;
      return src.slice(0, limit);
    },
    filteredRows() {
      const q = this.tableSearch.toLowerCase();
      const src = this.onlyDiff ? this.rows.filter((r) => r.range >= 1.5) : this.rows;
      if (!q) return src;
      return src.filter((r) => String(r.name).toLowerCase().includes(q));
    },
    topRange() {
      if (!this.rows.length) return null;
      return this.rows.reduce((best, r) => (r.range > best.range ? r : best));
    },
    topDiffList() {
      return this.rows.slice(0, 5);
    },
    chronologicalVersions() {
      return this.versions.slice().reverse();
    },
    availableChartTypes() {
      const n = this.appliedUnits.length;
      const list = [
        { key: "dumbbell", label: "哑铃", disabled: n !== 2, title: n === 2 ? "连线展示两组差距" : "仅适用于 2 组" },
        { key: "quadrant", label: "象限", disabled: n !== 2, title: n === 2 ? "散点对角线图：一眼区分共性与组内特异特征（全量 Top25）" : "仅适用于 2 组" },
        { key: "bars", label: "条形", disabled: false, title: "各组并排对比" },
        { key: "heatmap", label: "热力", disabled: false, title: "多组矩阵扫描" },
        { key: "diff", label: "差值", disabled: false, title: "相对基准组正负偏移" },
      ];
      if (this.mode === "batches") {
        list.splice(2, 0, {
          key: "trend",
          label: "趋势",
          disabled: n < 2,
          title: "Top 5 显著变化特征跨批次阶段演进折线图",
        });
      }
      return list;
    },
    mainSubtitle() {
      if (this.chartType === "dumbbell") return "连线越长差异越大 · 点击圆点下钻";
      if (this.chartType === "quadrant") return "对角线附近为共性，偏离越远特异性越强 · 点击气泡下钻";
      if (this.chartType === "trend") return "Top 5 显著变化特征随批次阶段的演进走势 · 点击节点下钻";
      if (this.chartType === "heatmap") return "颜色越亮占比越高 · 点击格子下钻";
      if (this.chartType === "diff") return `以【${this.appliedUnits[this.baselineIdx]?.label || "A"}】为 0 轴`;
      return "点击柱条可下钻查看医案";
    },
    portraitCandidates() {
      if (!this.result) return [];
      const profiles = this.result.profiles || [];
      const filtersList = this.appliedUnits.map((u) => u.filters || {});
      const dim = this.applied ? this.applied.dimension : this.dimension;
      const list = [];

      if (this.mode === "batches") {
        list.push({
          key: "batchScale",
          short: "批次规模",
          label: "批次新增与累计规模",
          valuable: true,
          score: 999,
          diffLabel: "",
          reason: "",
        });
      }

      const ageSameLocked =
        dim === "ageBand" ||
        (this.mode === "groups" && this.isFilterSameAndLocked(filtersList, "ageBand")) ||
        (this.mode === "batches" && this.batchAge !== "" && this.batchAge != null);
      const ageDiff = this.bucketMaxSpread(profiles, "ageDist");
      list.push({
        key: "age",
        short: "年龄",
        label: "年龄段分布差异",
        valuable: !ageSameLocked && ageDiff >= 1.0,
        score: ageDiff,
        diffLabel: ageDiff >= 1 ? `Δ${ageDiff.toFixed(0)}%` : "",
        reason: ageSameLocked ? "同年龄段或主维度已为年龄" : "各组年龄分布几乎无差异",
      });

      const sexLocked =
        dim === "sex" ||
        (this.mode === "groups" &&
          (this.isFilterSameAndLocked(filtersList, "sex") ||
            filtersList.every((f) => f.sex === "女" || f.sex === "男"))) ||
        (this.mode === "batches" && !!this.batchSex);
      const sexDiff = this.sexMaxSpread(profiles);
      list.push({
        key: "sex",
        short: "性别",
        label: "性别构成差异",
        valuable: !sexLocked && sexDiff >= 1.0,
        score: sexDiff,
        diffLabel: sexDiff >= 1 ? `Δ${sexDiff.toFixed(0)}%` : "",
        reason: sexLocked ? "已按性别分组或主维度已为性别" : "各组性别比例无显著差异",
      });

      const herbDiff = this.bucketMaxSpread(profiles, "herbBands");
      list.push({
        key: "herbs",
        short: "药味数",
        label: "处方复杂度（单方药味数）",
        valuable: herbDiff >= 1.0,
        score: herbDiff,
        diffLabel: herbDiff >= 1 ? `Δ${herbDiff.toFixed(0)}%` : "",
        reason: "各组处方药味数分布几乎一致",
      });

      const bmiValidGroups = profiles.filter((p) => (p.bmiValid || 0) >= 5).length;
      const bmiDiff = bmiValidGroups >= 2 ? this.bucketMaxSpread(profiles, "bmiBands") : 0;
      list.push({
        key: "bmi",
        short: "BMI",
        label: "体征 BMI 分布（有效样本）",
        valuable: bmiValidGroups >= 2 && bmiDiff >= 1.0,
        score: bmiDiff,
        diffLabel: bmiDiff >= 1 ? `Δ${bmiDiff.toFixed(0)}%` : "",
        reason: bmiValidGroups < 2 ? "有效 BMI 样本不足" : "各组 BMI 分布无显著差异",
      });

      if (this.mode === "groups") {
        const maxOv = this.maxOverlapInfo;
        list.push({
          key: "overlap",
          short: "重叠",
          label: "组间重叠医案矩阵",
          valuable: maxOv.count > 0,
          score: maxOv.rate,
          diffLabel: maxOv.count > 0 ? `${maxOv.rate.toFixed(0)}%` : "",
          reason: "各组完全互斥（0 重叠）",
        });
      }

      const covDiff = this.maxCoverageFieldSpread;
      list.push({
        key: "coverage",
        short: "覆盖率",
        label: "字段记录覆盖质量",
        valuable: covDiff >= 3.0,
        score: covDiff * 0.7,
        diffLabel: covDiff >= 3 ? `Δ${covDiff.toFixed(0)}%` : "",
        reason: "各组字段记录完整度基本一致",
      });

      return list;
    },
    valuablePortraits() {
      const valid = this.portraitCandidates.filter((p) => p.valuable);
      if (!valid.length && this.portraitCandidates.length) {
        const fallback = this.portraitCandidates.find((p) => p.key === "herbs" || p.key === "coverage");
        return fallback ? [fallback] : [];
      }
      return valid.slice().sort((a, b) => b.score - a.score);
    },
    hiddenPortraits() {
      const keep = new Set(this.valuablePortraits.map((p) => p.key));
      return this.portraitCandidates.filter((p) => !keep.has(p.key));
    },
    hiddenPortraitCount() {
      return this.hiddenPortraits.length;
    },
    hiddenPortraitTooltip() {
      return this.hiddenPortraits.map((p) => `${p.short}（${p.reason}）`).join("；");
    },
    activePortrait() {
      return this.valuablePortraits.find((t) => t.key === this.secondaryTab) || this.valuablePortraits[0] || null;
    },
    maxOverlapInfo() {
      const mat = (this.result && this.result.overlaps) || [];
      let count = 0;
      let rate = 0;
      let label = "";
      for (let i = 0; i < mat.length; i++) {
        for (let j = i + 1; j < mat.length; j++) {
          if (mat[i][j] > count) {
            count = mat[i][j];
            const minBase = Math.min(mat[i][i] || 0, mat[j][j] || 0);
            rate = minBase ? (count / minBase) * 100 : 0;
            label = `${this.appliedUnits[i]?.short}∩${this.appliedUnits[j]?.short} 重叠 ${count.toLocaleString()} 条`;
          }
        }
      }
      return { count, rate, label };
    },
    overlapShortText() {
      if (this.mode === "batches") {
        const sum = (this.result?.groups || []).reduce((s, g) => s + g.total, 0);
        return `共 ${this.appliedUnits.length} 批次 · 筛选后 ${sum.toLocaleString()} 条`;
      }
      return this.maxOverlapInfo.count > 0 ? this.maxOverlapInfo.label : "各组完全互斥 · 0 条重叠医案";
    },
    herbSummaryTitle() {
      const profiles = (this.result && this.result.profiles) || [];
      const vals = profiles.map((p) => p.avgHerbs).filter((v) => v != null);
      if (!vals.length) return "—";
      const min = Math.min(...vals);
      const max = Math.max(...vals);
      return min === max ? `均 ${min.toFixed(1)} 味/方` : `均 ${min.toFixed(1)} ~ ${max.toFixed(1)} 味/方`;
    },
    coverageStats() {
      if (!this.result) return { min: 100, spread: 0, minLabel: "" };
      const key = this.coverageKey;
      const rates = this.result.groups.map((g, i) => ({
        label: this.appliedUnits[i]?.short || "",
        rate: g.total ? ((g.coverage[key] || 0) / g.total) * 100 : 0,
      }));
      const minObj = rates.reduce((a, b) => (a.rate < b.rate ? a : b));
      const maxObj = rates.reduce((a, b) => (a.rate > b.rate ? a : b));
      return { min: minObj.rate, spread: maxObj.rate - minObj.rate, minLabel: minObj.label };
    },
    maxCoverageFieldSpread() {
      if (!this.result) return 0;
      let maxDiff = 0;
      COVERAGE_FIELDS.forEach(([key]) => {
        const rates = this.result.groups.map((g) => (g.total ? ((g.coverage[key] || 0) / g.total) * 100 : 0));
        if (rates.length) maxDiff = Math.max(maxDiff, Math.max(...rates) - Math.min(...rates));
      });
      return maxDiff;
    },
    coverageWarning() {
      return this.coverageStats.spread >= 15;
    },
    coverageDiagnosis() {
      const c = this.coverageStats;
      return `覆盖率相差 ${c.spread.toFixed(1)}pp（${c.minLabel}仅 ${c.min.toFixed(0)}%）`;
    },
  },
  created() {
    this.resetGroups();
    this.resetBatches();
    this.loadVersions();
  },
  mounted() {
    this.resizeHandler = () => {
      Object.values(this.charts).forEach((c) => c && c.resize());
    };
    window.addEventListener("resize", this.resizeHandler);
  },
  beforeDestroy() {
    window.removeEventListener("resize", this.resizeHandler);
    clearTimeout(this.comboTimer);
    Object.values(this.previewTimers).forEach((t) => clearTimeout(t));
    this.clearCharts();
  },
  methods: {
    letter(i) {
      return LETTERS[i] || String(i + 1);
    },
    colorOf(i) {
      return COLORS[i % COLORS.length];
    },
    makeGroup(id, customName, filterKey, filters) {
      return {
        id,
        enabled: true,
        customName: customName || "",
        filterKey: filterKey || "keyword",
        filters: { ...(filters || {}) },
        previewTotal: null,
        previewBusy: false,
      };
    },
    makeBatch(id, batchIds, customName = "") {
      const ids = Array.isArray(batchIds)
        ? Array.from(new Set(batchIds)).sort((a, b) => a - b)
        : batchIds != null
        ? [batchIds]
        : [];
      return {
        id,
        enabled: true,
        customName,
        batchIds: ids,
        search: "",
        previewTotal: null,
        previewBusy: false,
      };
    },
    versionOrderIndex(vid) {
      return this.chronologicalVersions.findIndex((v) => v.versionId === vid);
    },
    isContiguousBatchIds(ids) {
      if (ids.length <= 1) return true;
      const idxs = ids.map((id) => this.versionOrderIndex(id)).sort((a, b) => a - b);
      for (let i = 1; i < idxs.length; i++) {
        if (idxs[i] !== idxs[i - 1] + 1) return false;
      }
      return true;
    },
    autoBatchName(b) {
      const ids = b.batchIds || [];
      if (!ids.length) return "未选批次";
      if (ids.length === 1) return "批" + ids[0];
      if (this.isContiguousBatchIds(ids)) return `批${ids[0]}–${ids[ids.length - 1]}`;
      if (ids.length <= 3) return "批" + ids.join(",");
      return `批${ids[0]},${ids[1]}…(${ids.length}批)`;
    },
    filteredVersionsFor(b) {
      const q = (b.search || "").trim().toLowerCase();
      if (!q) return this.chronologicalVersions;
      return this.chronologicalVersions.filter(
        (v) =>
          String(v.versionId).includes(q) ||
          ("批" + v.versionId).includes(q) ||
          v.completedAt.toLowerCase().includes(q)
      );
    },
    toggleBatchId(b, vid) {
      const exists = b.batchIds.includes(vid);
      const next = exists ? b.batchIds.filter((x) => x !== vid) : [...b.batchIds, vid].sort((a, c) => a - c);
      this.$set(b, "batchIds", next);
      if (!next.length) {
        b.previewTotal = 0;
        b.previewBusy = false;
        return;
      }
      this.schedulePreview(b);
    },
    selectAllBatches(b) {
      const next = this.chronologicalVersions.map((v) => v.versionId);
      this.$set(b, "batchIds", next);
      this.schedulePreview(b);
    },
    clearBatches(b) {
      this.$set(b, "batchIds", []);
      b.previewTotal = 0;
      b.previewBusy = false;
    },
    applyBatchStrategy(kind) {
      const list = this.chronologicalVersions;
      if (list.length < 2) return;
      const n = Math.min(this.quickBatchCount, list.length, 5);
      const next = [];
      if (kind === "split") {
        for (let i = 0; i < n; i++) {
          const s = Math.floor((i * list.length) / n);
          const e = Math.floor(((i + 1) * list.length) / n);
          const ids = list.slice(s, Math.max(s + 1, e)).map((v) => v.versionId);
          next.push(this.makeBatch(i + 1, ids));
        }
      } else if (kind === "recent") {
        const tail = list.slice(-n);
        tail.forEach((v, i) => next.push(this.makeBatch(i + 1, [v.versionId])));
      } else if (kind === "sample") {
        for (let i = 0; i < n; i++) {
          const idx = n === 1 ? list.length - 1 : Math.round((i * (list.length - 1)) / (n - 1));
          next.push(this.makeBatch(i + 1, [list[idx].versionId]));
        }
      }
      this.batches = next;
      this.nextId = next.length + 1;
      this.previewAllActive();
    },
    setBatchZoom(mode) {
      this.batchZoomMode = mode;
      if (this.result && this.secondaryTab === "batchScale") {
        this.$nextTick(this.renderBatchScale);
      }
    },
    autoGroupName(g) {
      const f = g.filters || {};
      const parts = [];
      if (f.sex) parts.push(f.sex);
      if (f.ageBand !== undefined && f.ageBand !== null && f.ageBand !== "") parts.push(this.ages[f.ageBand]);
      for (const k of ["syndrome", "formula", "western", "symptom", "herb", "keyword"]) {
        if (f[k]) {
          const txt = String(f[k]);
          parts.push(txt.length > 7 ? txt.slice(0, 7) + "…" : txt);
        }
      }
      if (f.missingField) parts.push("缺" + (labels[f.missingField] || f.missingField));
      return parts.length ? parts.join("·") : "全部医案";
    },
    // ---------- 抽屉内专属深色筛选与 0 数据实时校验 ----------
    openDrawer() {
      this.drawerOpen = true;
      this.closeCombo();
      this.previewAllActive();
    },
    closeDrawer() {
      this.closeCombo();
      this.drawerOpen = false;
    },
    toggleGroupEnabled(g) {
      g.enabled = !g.enabled;
      if (g.enabled) this.schedulePreview(g);
    },
    toggleBatchEnabled(b) {
      b.enabled = !b.enabled;
      if (b.enabled) this.schedulePreview(b);
    },
    setGroupFilter(g, key, rawVal) {
      const next = { ...g.filters };
      const val = String(rawVal || "").trim();
      if (val) next[key] = key === "ageBand" ? Number(val) : val;
      else delete next[key];
      this.$set(g, "filters", next);
      this.schedulePreview(g);
    },
    onGroupFilterKeyChange(g) {
      const next = { ...g.filters };
      for (const k of [...FILTER_CATEGORIES, "keyword", "missingField"]) delete next[k];
      this.$set(g, "filters", next);
      this.closeCombo();
      this.schedulePreview(g);
    },
    openCombo(g) {
      if (!FILTER_CATEGORIES.includes(g.filterKey)) {
        this.closeCombo();
        return;
      }
      this.activeComboId = g.id;
      this.fetchComboOptions(g);
    },
    toggleCombo(g) {
      if (this.activeComboId === g.id) {
        this.closeCombo();
      } else {
        this.openCombo(g);
      }
    },
    closeCombo() {
      this.activeComboId = null;
      this.comboOptions = [];
    },
    onComboInput(g, val) {
      this.setGroupFilter(g, g.filterKey, val);
      if (FILTER_CATEGORIES.includes(g.filterKey)) {
        this.activeComboId = g.id;
        this.fetchComboOptions(g);
      }
    },
    clearComboValue(g) {
      this.setGroupFilter(g, g.filterKey, "");
      if (this.activeComboId === g.id) this.fetchComboOptions(g);
    },
    pickComboOption(g, val) {
      this.setGroupFilter(g, g.filterKey, val);
      this.closeCombo();
    },
    fetchComboOptions(g) {
      clearTimeout(this.comboTimer);
      const dim = g.filterKey;
      const q = g.filters[dim] || "";
      this.comboLoading = true;
      this.comboTimer = setTimeout(async () => {
        try {
          const opts = await post("/tcm/options", { versionId: this.versionId, dimension: dim, q });
          if (this.activeComboId === g.id && g.filterKey === dim) {
            this.comboOptions = (opts || []).slice(0, 30);
          }
        } catch (e) {
          this.comboOptions = [];
        } finally {
          this.comboLoading = false;
        }
      }, 180);
    },
    schedulePreview(item) {
      const key = (this.mode === "groups" ? "g" : "b") + item.id;
      clearTimeout(this.previewTimers[key]);
      item.previewBusy = true;
      this.previewTimers[key] = setTimeout(() => this.runPreview(item), 220);
    },
    async runPreview(item) {
      if (this.mode === "batches" && (!item.batchIds || !item.batchIds.length)) {
        item.previewTotal = 0;
        item.previewBusy = false;
        return;
      }
      item.previewBusy = true;
      try {
        const payload =
          this.mode === "groups"
            ? { versionId: this.versionId, filters: item.filters || {} }
            : {
                versionId: this.versions[0]?.versionId,
                batchIds: item.batchIds,
                filters: this.batchFilters(),
              };
        const res = await post("/tcm/overview", payload);
        item.previewTotal = typeof res.total === "number" ? res.total : 0;
      } catch (e) {
        item.previewTotal = null;
      } finally {
        item.previewBusy = false;
      }
    },
    previewAllActive() {
      const list = this.mode === "groups" ? this.groups : this.batches;
      list.forEach((item) => this.runPreview(item));
    },
    async applyFromDrawer() {
      // 兜底校验：确保每个启用组都有实时有效条数且均 > 0
      const activeList = this.mode === "groups" ? this.enabledGroups : this.enabledBatches;
      if (activeList.length < 2) return;
      await Promise.all(
        activeList
          .filter((item) => item.previewTotal === null || item.previewBusy)
          .map((item) => this.runPreview(item))
      );
      if (this.drawerBlockReason) return;
      this.closeDrawer();
      this.analyze(false);
    },
    // ---------- 通用统计与防退化辅助 ----------
    isFilterSameAndLocked(filtersList, key) {
      if (!filtersList.length) return false;
      const first = filtersList[0][key];
      if (first === undefined || first === null || first === "") return false;
      return filtersList.every((f) => f[key] === first);
    },
    isDimensionLockedByAllGroups(filtersList, dim) {
      if (!filtersList.length) return false;
      return filtersList.every((f) => f[dim] !== undefined && f[dim] !== null && f[dim] !== "");
    },
    bucketMaxSpread(profiles, prop) {
      if (profiles.length < 2) return 0;
      const pctLists = profiles.map((p) => {
        const arr = p[prop] || [];
        const sum = arr.reduce((a, b) => a + b, 0);
        return arr.map((v) => (sum ? (v / sum) * 100 : 0));
      });
      const len = pctLists[0]?.length || 0;
      let maxDiff = 0;
      for (let k = 0; k < len; k++) {
        const col = pctLists.map((row) => row[k] || 0);
        maxDiff = Math.max(maxDiff, Math.max(...col) - Math.min(...col));
      }
      return maxDiff;
    },
    sexMaxSpread(profiles) {
      if (profiles.length < 2) return 0;
      const femalePcts = profiles.map((p) => {
        const s = p.sexDist || {};
        const sum = (s["女"] || 0) + (s["男"] || 0) + (s["未知"] || 0);
        return sum ? ((s["女"] || 0) / sum) * 100 : 0;
      });
      return Math.max(...femalePcts) - Math.min(...femalePcts);
    },
    denomOf(i) {
      if (!this.result || !this.result.groups[i]) return 0;
      const g = this.result.groups[i];
      return this.denominator === "valid" ? g.coverage[this.coverageKey] || 0 : g.total || 0;
    },
    shareText(share, denom) {
      return denom ? share.toFixed(1) + "%" : "—";
    },
    formatDelta(val) {
      if (Math.abs(val) < 0.05) return "0.0";
      return (val > 0 ? "+" : "") + val.toFixed(1);
    },
    deltaClass(val) {
      if (val >= 0.5) return "pos";
      if (val <= -0.5) return "neg";
      return "flat";
    },
    shortTime(v) {
      return v.completedAt.replace("T", " ").slice(5, 16);
    },
    shortCaption(v) {
      return v ? `V${v.versionId} · ${v.total.toLocaleString()}条` : "未选择";
    },
    batchMeta(b) {
      const ids = b.batchIds || [];
      if (!ids.length) return "未选批次";
      if (ids.length === 1) {
        const v = this.versions.find((x) => x.versionId === ids[0]);
        return v ? `批次 ${v.versionId}（新增 ${v.inserted.toLocaleString()}）` : `批次 ${ids[0]}`;
      }
      return `包含 ${ids.length} 个批次：批${ids.join("、批")}`;
    },
    resetGroups() {
      this.groups = [
        this.makeGroup(1, "", "keyword", { sex: "女" }),
        this.makeGroup(2, "", "keyword", { sex: "男" }),
      ];
      this.nextId = 3;
    },
    resetBatches() {
      const list = this.chronologicalVersions;
      if (!list.length) {
        this.batches = [];
        return;
      }
      if (list.length <= 5) {
        const tail = list.slice(-Math.min(2, list.length));
        this.batches = tail.map((v, i) => this.makeBatch(i + 1, [v.versionId]));
      } else {
        const n = 3;
        const arr = [];
        for (let i = 0; i < n; i++) {
          const s = Math.floor((i * list.length) / n);
          const e = Math.floor(((i + 1) * list.length) / n);
          arr.push(this.makeBatch(i + 1, list.slice(s, Math.max(s + 1, e)).map((v) => v.versionId)));
        }
        this.batches = arr;
      }
      this.nextId = this.batches.length + 1;
    },
    addGroup() {
      if (this.groups.length >= 5) return;
      const g = this.makeGroup(this.nextId++, "", "keyword", {});
      this.groups.push(g);
      this.runPreview(g);
    },
    removeGroup(id) {
      if (this.groups.length <= 2) return;
      this.groups = this.groups.filter((g) => g.id !== id);
    },
    addBatch() {
      if (this.batches.length >= 5 || !this.versions.length) return;
      const used = new Set(this.batches.flatMap((b) => b.batchIds || []));
      const candidate = this.versions.find((v) => !used.has(v.versionId)) || this.versions[0];
      const b = this.makeBatch(this.nextId++, [candidate.versionId]);
      this.batches.push(b);
      this.runPreview(b);
    },
    removeBatch(id) {
      if (this.batches.length <= 2) return;
      this.batches = this.batches.filter((b) => b.id !== id);
    },
    applyPreset(preset) {
      this.dimension = preset.dimension;
      this.groups = preset.groups.map((g, i) => this.makeGroup(i + 1, g.customName, g.filterKey, g.filters));
      this.nextId = this.groups.length + 1;
      this.closeDrawer();
      this.analyze(false);
    },
    prevOf(versionId) {
      const i = this.versions.findIndex((v) => v.versionId === versionId);
      return i >= 0 && this.versions[i + 1] ? this.versions[i + 1].versionId : null;
    },
    batchFilters() {
      const filters = {};
      if (this.batchSex) filters.sex = this.batchSex;
      if (this.batchAge !== "" && this.batchAge != null) filters.ageBand = Number(this.batchAge);
      return filters;
    },
    units() {
      if (this.mode === "groups") {
        return this.enabledGroups.map((g) => {
          const short = this.letter(g.index);
          const name = g.customName || this.autoGroupName(g);
          return {
            key: "g" + g.id,
            label: `${short}·${name}`,
            short,
            color: this.colorOf(g.index),
            filters: g.filters || {},
            scope: scopeName(g.filters || {}),
          };
        });
      }
      return this.enabledBatches.map((b) => {
        const short = this.letter(b.index);
        const name = b.customName || this.autoBatchName(b);
        return {
          key: "b" + b.id,
          label: `${short}·${name}`,
          short,
          color: this.colorOf(b.index),
          filters: this.batchFilters(),
          batchIds: (b.batchIds || []).slice(),
          scope: this.batchMeta(b),
        };
      });
    },
    resolveEffectiveDimension(units, manualOverride) {
      this.autoSwitchReason = "";
      if (manualOverride || this.mode !== "groups") return this.dimension;
      const filtersList = units.map((u) => u.filters || {});
      const cur = this.dimension;
      if (!this.isDimensionLockedByAllGroups(filtersList, cur)) return cur;
      const priority = ["herb", "formula", "symptom", "syndrome", "ageBand", "sex"];
      const next = priority.find((d) => d !== cur && !this.isDimensionLockedByAllGroups(filtersList, d));
      if (next) {
        this.dimension = next;
        this.autoSwitchReason = `已自动切换（原“${labels[cur]}”被筛选条件锁定，无对比价值）`;
        return next;
      }
      return cur;
    },
    spec(dim) {
      const units = this.units();
      return {
        versionId: this.mode === "groups" ? this.versionId : this.versions[0].versionId,
        dimension: dim,
        limit: 25,
        sort: this.sortKey,
        denominator: this.denominator,
        groups: units.map((u) => ({
          filters: u.filters,
          ...(this.mode === "batches" ? { batchIds: u.batchIds } : {}),
        })),
      };
    },
    pickDefaultChartType(n) {
      if (n === 2) return "dumbbell";
      if (n >= 4) return "heatmap";
      return "bars";
    },
    switchMode(mode) {
      if (this.mode === mode) return;
      this.mode = mode;
      this.result = null;
      this.applied = null;
      this.appliedUnits = [];
      this.focusedIdx = null;
      this.baselineIdx = 0;
      this.userPickedChartType = false;
      this.autoSwitchReason = "";
      this.error = "";
      this.clearCharts();
      if (this.canAnalyze) this.analyze(false);
    },
    reset() {
      this.dimension = "syndrome";
      this.denominator = "total";
      this.sortKey = "range";
      this.onlyDiff = false;
      this.tableSearch = "";
      this.focusedIdx = null;
      this.baselineIdx = 0;
      this.userPickedChartType = false;
      this.mainView = "chart";
      this.batchSex = "";
      this.batchAge = "";
      if (this.mode === "groups") this.resetGroups();
      else this.resetBatches();
      this.analyze(false);
    },
    onManualDimensionChange() {
      if (this.result) this.analyze(true);
    },
    setMainView(v) {
      this.mainView = v;
      if (v === "chart" && this.result) {
        this.$nextTick(() => {
          this.renderMain();
          if (this.charts.main) this.charts.main.resize();
        });
      }
    },
    setChartType(key) {
      if ((key === "dumbbell" || key === "quadrant") && this.appliedUnits.length !== 2) return;
      this.chartType = key;
      this.userPickedChartType = true;
      if (this.result) this.$nextTick(this.renderMain);
    },
    setSort(key) {
      if (this.sortKey === key) return;
      this.sortKey = key;
      if (this.result) this.analyze(true);
    },
    setDenominator(key) {
      if (this.denominator === key) return;
      this.denominator = key;
      if (this.result) this.analyze(true);
    },
    setBaseline(idx) {
      this.baselineIdx = idx;
      if (this.result && this.chartType === "diff") this.$nextTick(this.renderMain);
    },
    toggleFocus(idx) {
      this.focusedIdx = this.focusedIdx === idx ? null : idx;
      if (this.result) this.$nextTick(this.renderCharts);
    },
    selectSecondaryTab(key) {
      this.secondaryTab = key;
      if (this.result) this.$nextTick(this.renderSecondary);
    },
    async loadVersions() {
      try {
        this.versions = await get("/tcm/versions");
        if (!this.versions.length) return;
        if (!this.versionId || !this.versions.some((v) => v.versionId === this.versionId)) {
          this.versionId = this.versions[0].versionId;
        }
        if (!this.batches.length) this.resetBatches();
        else {
          const validIds = new Set(this.versions.map((v) => v.versionId));
          const latestId = this.versions[0].versionId;
          this.batches = this.batches.map((b) => {
            const kept = (b.batchIds || []).filter((id) => validIds.has(id));
            return { ...b, batchIds: kept.length ? kept : [latestId] };
          });
        }
        await this.analyze(false);
      } catch (e) {
        this.error = errorText(e);
      }
    },
    async analyze(manualDimOverride = false) {
      if (!this.canAnalyze) {
        this.error = "请至少启用 2 个对比组";
        return;
      }
      this.busy = true;
      this.error = "";
      const nextUnits = this.units();
      const effectiveDim = this.resolveEffectiveDimension(nextUnits, manualDimOverride);
      const spec = this.spec(effectiveDim);
      try {
        const res = await post("/tcm/compare", spec);
        this.result = res;
        this.applied = spec;
        this.appliedUnits = nextUnits;
        // 同步各组预览条数
        const sourceList = this.mode === "groups" ? this.groups : this.batches;
        nextUnits.forEach((u, idx) => {
          const rawId = Number(u.key.slice(1));
          const target = sourceList.find((x) => x.id === rawId);
          if (target && res.groups[idx]) target.previewTotal = res.groups[idx].total;
        });
        if (this.baselineIdx >= nextUnits.length) this.baselineIdx = 0;
        if (this.focusedIdx !== null && this.focusedIdx >= nextUnits.length) this.focusedIdx = null;
        if (
          !this.userPickedChartType ||
          ((this.chartType === "dumbbell" || this.chartType === "quadrant") && nextUnits.length !== 2)
        ) {
          this.chartType = this.pickDefaultChartType(nextUnits.length);
        }
        const best = this.valuablePortraits[0];
        this.secondaryTab = best ? best.key : "";
        await this.$nextTick();
        this.renderCharts();
      } catch (e) {
        this.error = errorText(e);
      } finally {
        this.busy = false;
      }
    },
    clearCharts() {
      Object.keys(this.charts).forEach((k) => {
        if (this.charts[k]) {
          this.charts[k].dispose();
          this.charts[k] = null;
        }
      });
    },
    initChart(ref) {
      const el = this.$refs[ref];
      if (!el) return null;
      if (this.charts[ref]) this.charts[ref].dispose();
      const chart = echarts.init(el);
      this.charts[ref] = chart;
      return chart;
    },
    opacityFor(i) {
      return this.focusedIdx === null || this.focusedIdx === i ? 1 : 0.16;
    },
    baseTooltip(trigger = "axis") {
      return {
        trigger,
        axisPointer: { type: "shadow" },
        backgroundColor: "rgba(8, 24, 48, 0.96)",
        borderColor: "#468ad9",
        textStyle: { color: "#ffffff", fontSize: 13 },
      };
    },
    tipLines(row) {
      return this.appliedUnits
        .map((u, i) => {
          const d = this.denomOf(i);
          const pctStr = d ? row.shares[i].toFixed(2) + "%" : "—";
          return (
            `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${u.color};margin-right:6px;"></span>` +
            `${u.label}：<b>${row.counts[i].toLocaleString()}</b> 条（${pctStr}）`
          );
        })
        .join("<br/>");
    },
    renderCharts() {
      if (this.mainView === "chart") this.renderMain();
      this.renderSecondary();
    },
    renderMain() {
      if (!this.chartRows.length) {
        if (this.charts.main) {
          this.charts.main.dispose();
          this.charts.main = null;
        }
        return;
      }
      if (this.chartType === "dumbbell" && this.appliedUnits.length === 2) return this.renderDumbbell();
      if (this.chartType === "quadrant" && this.appliedUnits.length === 2) return this.renderQuadrant();
      if (this.chartType === "trend" && this.mode === "batches") return this.renderTrend();
      if (this.chartType === "heatmap") return this.renderHeatmap();
      if (this.chartType === "diff") return this.renderDiffBars();
      return this.renderBars();
    },
    // 批次阶段演进折线图（Top 5 显著变化特征随批次阶段的变化趋势）
    renderTrend() {
      const chart = this.initChart("main");
      const rows = this.chartRows.slice(0, 5);
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const lineColors = ["#66ede2", "#fbbf24", "#60a5fa", "#fb7185", "#c084fc"];
      const peak = Math.max(...rows.flatMap((r) => r.shares), 1);
      const maxY = Math.ceil((peak * 1.18) / 5) * 5;
      const self = this;

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            axisPointer: { type: "line", lineStyle: { color: "rgba(112,222,252,0.35)" } },
            formatter: (p) => {
              const gIdx = p[0].dataIndex;
              const u = units[gIdx];
              return (
                `<b>${u.label}</b>（${u.scope}）<br/>` +
                rows
                  .map(
                    (r, k) =>
                      `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${lineColors[k]};margin-right:6px;"></span>` +
                      `${r.name}：<b>${r.shares[gIdx].toFixed(2)}%</b>（${r.counts[gIdx]} 条）`
                  )
                  .join("<br/>")
              );
            },
          },
          legend: {
            data: rows.map((r) => (r.name.length > 10 ? r.name.slice(0, 10) + "…" : r.name)),
            bottom: 4,
            left: 8,
            itemWidth: 12,
            itemHeight: 8,
            textStyle: { color: INK, fontSize: 12.5 },
          },
          grid: { left: 48, right: 24, top: 20, bottom: 48, containLabel: true },
          xAxis: {
            type: "category",
            boundaryGap: false,
            data: units.map((u) => u.label),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 13, fontWeight: 600 },
          },
          yAxis: {
            type: "value",
            min: 0,
            max: maxY,
            axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID } },
          },
          series: rows.map((r, k) => ({
            name: r.name.length > 10 ? r.name.slice(0, 10) + "…" : r.name,
            type: "line",
            smooth: 0.25,
            symbol: "circle",
            symbolSize: 8,
            data: units.map((_, i) => Number(r.shares[i].toFixed(2))),
            lineStyle: { color: lineColors[k], width: 2.5 },
            itemStyle: { color: lineColors[k], borderColor: "#081833", borderWidth: 1.5 },
          })),
        },
        true
      );
      chart.on("click", (p) => {
        const row = rows[p.seriesIndex];
        if (row) self.drill(p.dataIndex, row);
      });
    },
    // 共性 vs 特异散点象限图（2 组专属：X=A组占比，Y=B组占比，y=x 对角线区分共性与组内富集）
    renderQuadrant() {
      const chart = this.initChart("main");
      const rows = this.chartRows;
      if (!chart || !rows.length) return;
      const [uA, uB] = this.appliedUnits;
      const peak = Math.max(...rows.map((r) => Math.max(r.shares[0], r.shares[1])), 1);
      const bound = Math.ceil((peak * 1.15) / 5) * 5;
      const maxTotal = Math.max(...rows.map((r) => r.total), 1);
      // 给差异最大的前 8 项常驻文字标签，避免全部标字重叠
      const topLabelSet = new Set(
        rows
          .slice()
          .sort((a, b) => b.range - a.range)
          .slice(0, 8)
          .map((r) => r.value)
      );
      const points = rows.map((r, idx) => {
        const diff = r.shares[0] - r.shares[1];
        const color = Math.abs(diff) < 0.8 ? "#c8e6ff" : diff > 0 ? uA.color : uB.color;
        const size = 10 + Math.sqrt(r.total / maxTotal) * 20;
        return {
          value: [Number(r.shares[0].toFixed(2)), Number(r.shares[1].toFixed(2)), r.total, idx],
          name: r.name,
          symbolSize: size,
          itemStyle: {
            color,
            opacity: 0.86,
            borderColor: "#06182c",
            borderWidth: 1.5,
          },
          label: {
            show: topLabelSet.has(r.value),
            position: diff >= 0 ? "right" : "top",
            formatter: () => (r.name.length > 8 ? r.name.slice(0, 8) + "…" : r.name),
            color: "#ffffff",
            fontSize: 12,
            textBorderColor: "rgba(6, 20, 42, 0.85)",
            textBorderWidth: 2,
            distance: 5,
          },
        };
      });
      const self = this;
      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("item"),
            formatter: (p) => {
              const r = rows[p.value[3]];
              const diff = r.shares[0] - r.shares[1];
              const bias =
                Math.abs(diff) < 0.8
                  ? "两组共性特征"
                  : diff > 0
                  ? `${uA.label} 显著偏高 (+${diff.toFixed(2)}pp)`
                  : `${uB.label} 显著偏高 (+${(-diff).toFixed(2)}pp)`;
              return `<b>${r.name}</b><br/>${this.tipLines(r)}<br/><span style="color:#fbbf24">${bias}</span>`;
            },
          },
          grid: { left: 60, right: 34, top: 26, bottom: 48 },
          xAxis: {
            type: "value",
            name: `${uA.label} (%)`,
            nameLocation: "middle",
            nameGap: 26,
            nameTextStyle: { color: "#ffffff", fontSize: 12.5, fontWeight: 600 },
            min: 0,
            max: bound,
            axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID } },
          },
          yAxis: {
            type: "value",
            name: `${uB.label} (%)`,
            nameTextStyle: { color: "#ffffff", fontSize: 12.5, fontWeight: 600 },
            min: 0,
            max: bound,
            axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID } },
          },
          series: [
            {
              type: "scatter",
              data: points,
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { type: "dashed", color: "rgba(226, 241, 255, 0.5)", width: 1.5 },
                label: { formatter: "共性基准线 (A = B)", color: "#ffffff", fontSize: 12, position: "insideEndTop" },
                data: [[{ coord: [0, 0] }, { coord: [bound, bound] }]],
              },
            },
          ],
        },
        true
      );
      chart.on("click", (p) => {
        if (p.value && rows[p.value[3]]) {
          const r = rows[p.value[3]];
          const targetIdx = r.shares[0] >= r.shares[1] ? 0 : 1;
          self.drill(targetIdx, r);
        }
      });
    },
    renderDumbbell() {
      const chart = this.initChart("main");
      const rows = this.chartRows;
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const peak = Math.max(...rows.map((r) => Math.max(...r.shares)), 1);
      const maxX = Math.ceil((peak * 1.18) / 5) * 5;
      const names = rows.map((r) => (r.name.length > 13 ? r.name.slice(0, 13) + "…" : r.name));
      const self = this;

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            axisPointer: { type: "line", lineStyle: { color: "rgba(112,222,252,0.28)", width: 1 } },
            formatter: (p) => {
              const r = rows[p[0].dataIndex];
              const diff = r.shares[0] - r.shares[1];
              return `<b>${r.name}</b><br/>${this.tipLines(r)}<br/><span style="color:#fbbf24">差值（A − B）：${diff >= 0 ? "+" : ""}${diff.toFixed(2)} pp</span>`;
            },
          },
          legend: {
            data: units.map((u) => u.label),
            bottom: 4,
            left: 8,
            itemWidth: 11,
            itemHeight: 11,
            textStyle: { color: INK, fontSize: 13 },
          },
          grid: { left: 148, right: 84, top: 12, bottom: 40 },
          xAxis: {
            type: "value",
            min: 0,
            max: maxX,
            axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID } },
          },
          yAxis: {
            type: "category",
            data: names,
            inverse: true,
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 13 },
          },
          series: [
            {
              type: "custom",
              silent: true,
              renderItem(params, api) {
                const idx = params.dataIndex;
                const y = api.coord([0, idx])[1];
                const x1 = api.coord([rows[idx].shares[0], idx])[0];
                const x2 = api.coord([rows[idx].shares[1], idx])[0];
                const diff = rows[idx].shares[0] - rows[idx].shares[1];
                const rightX = Math.max(x1, x2);
                const c = diff >= 0 ? units[0].color : units[1].color;
                return {
                  type: "group",
                  children: [
                    { type: "line", shape: { x1, y1: y, x2, y2: y }, style: { stroke: c, lineWidth: 3.5, opacity: 0.6 } },
                    {
                      type: "text",
                      style: {
                        x: rightX + 10,
                        y,
                        text: (diff >= 0 ? "+" : "") + diff.toFixed(1) + "pp",
                        fill: "#ffffff",
                        font: "600 12.5px system-ui, Microsoft YaHei",
                        textVerticalAlign: "middle",
                      },
                    },
                  ],
                };
              },
              data: rows.map((_, i) => i),
              z: 1,
            },
            ...units.map((u, i) => ({
              name: u.label,
              type: "scatter",
              symbolSize: 12,
              z: 3,
              data: rows.map((r, idx) => [Number(r.shares[i].toFixed(2)), idx]),
              itemStyle: { color: u.color, opacity: this.opacityFor(i), borderColor: "#081833", borderWidth: 2 },
            })),
          ],
        },
        true
      );
      chart.on("click", (p) => {
        if (p.seriesType === "scatter") {
          const uIdx = units.findIndex((u) => u.label === p.seriesName);
          if (uIdx >= 0 && rows[p.dataIndex]) self.drill(uIdx, rows[p.dataIndex]);
        }
      });
    },
    renderBars() {
      const chart = this.initChart("main");
      const rows = this.chartRows;
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const peak = Math.max(...rows.map((r) => Math.max(...r.shares)), 1);
      const maxX = Math.ceil((peak * 1.18) / 5) * 5;
      const self = this;

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            formatter: (p) => `<b>${rows[p[0].dataIndex].name}</b><br/>${this.tipLines(rows[p[0].dataIndex])}`,
          },
          legend: { data: units.map((u) => u.label), bottom: 4, left: 8, itemWidth: 11, itemHeight: 9, textStyle: { color: INK, fontSize: 12.5 } },
          grid: { left: 148, right: 42, top: 12, bottom: 40 },
          xAxis: { type: "value", min: 0, max: maxX, axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => v + "%" }, splitLine: { lineStyle: { color: GRID } } },
          yAxis: {
            type: "category",
            data: rows.map((r) => (r.name.length > 13 ? r.name.slice(0, 13) + "…" : r.name)),
            inverse: true,
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 13 },
          },
          series: units.map((u, i) => ({
            name: u.label,
            type: "bar",
            barMaxWidth: units.length > 3 ? 7 : 12,
            barGap: "18%",
            data: rows.map((r) => Number(r.shares[i].toFixed(2))),
            itemStyle: { color: u.color, opacity: this.opacityFor(i), borderRadius: [0, 3, 3, 0] },
          })),
        },
        true
      );
      chart.on("click", (p) => rows[p.dataIndex] && self.drill(p.seriesIndex, rows[p.dataIndex]));
    },
    renderHeatmap() {
      const chart = this.initChart("main");
      const rows = this.chartRows;
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const maxVal = Math.max(...rows.map((r) => Math.max(...r.shares)), 1);
      const data = [];
      rows.forEach((r, yIdx) => {
        units.forEach((_, xIdx) => {
          data.push({ value: [xIdx, yIdx, Number(r.shares[xIdx].toFixed(2))], itemStyle: { opacity: this.opacityFor(xIdx) } });
        });
      });
      const self = this;

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("item"),
            formatter: (p) => {
              const [xIdx, yIdx] = p.value;
              const r = rows[yIdx];
              return `<b>${r.name}</b><br/>${units[xIdx].label}：<b>${r.counts[xIdx].toLocaleString()}</b> 条（${r.shares[xIdx].toFixed(2)}%）`;
            },
          },
          grid: { left: 148, right: 20, top: 34, bottom: 40 },
          xAxis: { type: "category", position: "top", data: units.map((u) => u.label), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 13, fontWeight: 600 } },
          yAxis: {
            type: "category",
            data: rows.map((r) => (r.name.length > 13 ? r.name.slice(0, 13) + "…" : r.name)),
            inverse: true,
            axisTick: { show: false },
            axisLine: { show: false },
            axisLabel: { color: INK, fontSize: 13 },
          },
          visualMap: {
            min: 0,
            max: Number(maxVal.toFixed(1)),
            orient: "horizontal",
            left: "center",
            bottom: 2,
            itemWidth: 10,
            itemHeight: 130,
            text: ["高", "0%"],
            textStyle: { color: INK, fontSize: 12 },
            inRange: { color: ["#0f2547", "#164e63", "#0284c7", "#0ea5e9", "#f59e0b"] },
          },
          series: [
            {
              type: "heatmap",
              data,
              label: {
                show: true,
                fontSize: 12.5,
                fontWeight: 700,
                color: "#ffffff",
                textBorderColor: "rgba(6, 20, 42, 0.85)",
                textBorderWidth: 2,
                formatter: (p) => p.value[2].toFixed(1) + "%",
              },
              itemStyle: { borderColor: "#081833", borderWidth: 2, borderRadius: 4 },
            },
          ],
        },
        true
      );
      chart.on("click", (p) => rows[p.value[1]] && self.drill(p.value[0], rows[p.value[1]]));
    },
    renderDiffBars() {
      const chart = this.initChart("main");
      const rows = this.chartRows;
      if (!chart || !rows.length) return;
      const units = this.appliedUnits;
      const bIdx = this.baselineIdx;
      const others = units.map((u, i) => ({ ...u, idx: i })).filter((u) => u.idx !== bIdx);
      let maxAbs = 1;
      rows.forEach((r) => others.forEach((o) => (maxAbs = Math.max(maxAbs, Math.abs(r.shares[o.idx] - r.shares[bIdx])))));
      const bound = Math.ceil((maxAbs * 1.18) / 2) * 2;
      const self = this;

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            formatter: (p) => {
              const r = rows[p[0].dataIndex];
              return (
                `<b>${r.name}</b><br/>基准 ${units[bIdx].label}：${r.shares[bIdx].toFixed(2)}%<br/>` +
                others
                  .map((o) => {
                    const d = r.shares[o.idx] - r.shares[bIdx];
                    return `${o.label}：${r.shares[o.idx].toFixed(2)}%（<b>${d >= 0 ? "+" : ""}${d.toFixed(2)}pp</b>）`;
                  })
                  .join("<br/>")
              );
            },
          },
          legend: { data: others.map((o) => `${o.label} − ${units[bIdx].short}`), bottom: 4, left: 8, itemWidth: 11, itemHeight: 9, textStyle: { color: INK, fontSize: 12.5 } },
          grid: { left: 148, right: 26, top: 12, bottom: 40 },
          xAxis: { type: "value", min: -bound, max: bound, axisLabel: { color: MUTED, fontSize: 12, formatter: (v) => (v > 0 ? "+" : "") + v + "pp" }, splitLine: { lineStyle: { color: GRID } } },
          yAxis: {
            type: "category",
            data: rows.map((r) => (r.name.length > 13 ? r.name.slice(0, 13) + "…" : r.name)),
            inverse: true,
            axisTick: { show: false },
            axisLine: { lineStyle: { color: "rgba(112,222,252,0.35)" } },
            axisLabel: { color: INK, fontSize: 13 },
          },
          series: others.map((o) => ({
            name: `${o.label} − ${units[bIdx].short}`,
            type: "bar",
            barMaxWidth: others.length > 2 ? 8 : 13,
            data: rows.map((r) => Number((r.shares[o.idx] - r.shares[bIdx]).toFixed(2))),
            itemStyle: { color: o.color, opacity: this.opacityFor(o.idx), borderRadius: 3 },
          })),
        },
        true
      );
      chart.on("click", (p) => others[p.seriesIndex] && rows[p.dataIndex] && self.drill(others[p.seriesIndex].idx, rows[p.dataIndex]));
    },
    renderSecondary() {
      if (!this.valuablePortraits.length) {
        if (this.charts.secondary) {
          this.charts.secondary.dispose();
          this.charts.secondary = null;
        }
        return;
      }
      const tab = this.secondaryTab;
      if (tab === "batchScale") return this.renderBatchScale();
      if (tab === "age") return this.renderAgeCurve();
      if (tab === "sex") return this.renderSexDist();
      if (tab === "herbs") return this.renderBandDist("herbBands", HERB_BAND_LABELS);
      if (tab === "bmi") return this.renderBmiStack();
      if (tab === "coverage") return this.renderCoverage();
      if (tab === "overlap") return this.renderOverlap();
    },
    // 年龄段分布：有序连续变量最适配平滑面积折线曲线（4~5组去填充保清晰）
    renderAgeCurve() {
      const chart = this.initChart("secondary");
      const profiles = (this.result && this.result.profiles) || [];
      if (!chart || !profiles.length) return;
      const units = this.appliedUnits;
      const matrices = profiles.map((p) => {
        const raw = p.ageDist || this.ages.map(() => 0);
        const sum = raw.reduce((a, b) => a + b, 0);
        return { raw, sum, avg: p.avgAge, pcts: raw.map((v) => (sum ? Number(((v / sum) * 100).toFixed(1)) : 0)) };
      });
      const peak = Math.max(...matrices.flatMap((m) => m.pcts), 5);
      const maxY = Math.min(100, Math.ceil((peak * 1.18) / 5) * 5);

      chart.setOption(
        {
          animationDuration: 420,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            axisPointer: { type: "line", lineStyle: { color: "rgba(112,222,252,0.4)" } },
            formatter: (p) => {
              const b = p[0].dataIndex;
              return (
                `<b>${this.ages[b]}</b><br/>` +
                units
                  .map(
                    (u, i) =>
                      `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${u.color};margin-right:6px;"></span>` +
                      `${u.label}：<b>${matrices[i].pcts[b]}%</b>（${matrices[i].raw[b]} 条${matrices[i].avg != null ? ` · 均${matrices[i].avg}岁` : ""}）`
                  )
                  .join("<br/>")
              );
            },
          },
          legend: {
            data: units.map((u, i) => (matrices[i].avg != null ? `${u.label}(均${matrices[i].avg}岁)` : u.label)),
            bottom: 0,
            itemWidth: 12,
            itemHeight: 7,
            textStyle: { color: INK, fontSize: 11.5 },
          },
          grid: { left: 40, right: 16, top: 14, bottom: 40, containLabel: true },
          xAxis: {
            type: "category",
            boundaryGap: false,
            data: this.ages.map((a) => a.replace("及以上", "+")),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 11.5 },
          },
          yAxis: {
            type: "value",
            min: 0,
            max: maxY,
            axisLabel: { color: MUTED, fontSize: 11.5, formatter: (v) => v + "%" },
            splitLine: { lineStyle: { color: GRID } },
          },
          series: units.map((u, i) => ({
            name: matrices[i].avg != null ? `${u.label}(均${matrices[i].avg}岁)` : u.label,
            type: "line",
            smooth: 0.35,
            symbol: "circle",
            symbolSize: 6,
            data: matrices[i].pcts,
            lineStyle: { color: u.color, width: 2.2, opacity: this.opacityFor(i) },
            itemStyle: { color: u.color, opacity: this.opacityFor(i) },
            areaStyle:
              units.length <= 3
                ? {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                      { offset: 0, color: u.color },
                      { offset: 1, color: "rgba(8, 24, 51, 0)" },
                    ]),
                    opacity: this.opacityFor(i) * 0.24,
                  }
                : undefined,
          })),
        },
        true
      );
    },
    // BMI 分布：临床语义色 100% 堆叠条（偏瘦青、正常绿、超重琥珀、肥胖玫瑰红）
    renderBmiStack() {
      const chart = this.initChart("secondary");
      const profiles = (this.result && this.result.profiles) || [];
      if (!chart || !profiles.length) return;
      const units = this.appliedUnits;
      const bmiColors = ["#38bdf8", "#34d399", "#fbbf24", "#fb7185"];
      const matrices = profiles.map((p) => {
        const raw = p.bmiBands || [0, 0, 0, 0];
        const sum = raw.reduce((a, b) => a + b, 0);
        return { raw, sum, avg: p.avgBmi, pcts: raw.map((v) => (sum ? Number(((v / sum) * 100).toFixed(1)) : 0)) };
      });
      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            formatter: (p) => {
              const i = p[0].dataIndex;
              const m = matrices[i];
              return (
                `<b>${units[i].label}</b>（有效 ${m.sum.toLocaleString()} 条${m.avg != null ? ` · 均 BMI ${m.avg}` : ""}）<br/>` +
                BMI_BAND_LABELS.map(
                  (lb, k) =>
                    `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${bmiColors[k]};margin-right:6px;"></span>` +
                    `${lb}：<b>${m.pcts[k]}%</b>（${m.raw[k]} 条）`
                ).join("<br/>")
              );
            },
          },
          legend: { data: BMI_BAND_LABELS, bottom: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: INK, fontSize: 11.5 } },
          grid: { left: 82, right: 14, top: 12, bottom: 38 },
          xAxis: { type: "value", min: 0, max: 100, axisLabel: { color: MUTED, fontSize: 11.5, formatter: (v) => v + "%" }, splitLine: { lineStyle: { color: GRID } } },
          yAxis: {
            type: "category",
            data: units.map((u, i) => (matrices[i].avg != null ? `${u.label}\nBMI ${matrices[i].avg}` : u.label)),
            inverse: true,
            axisTick: { show: false },
            axisLine: { show: false },
            axisLabel: { color: INK, fontSize: 11.5, lineHeight: 15 },
          },
          series: BMI_BAND_LABELS.map((lb, k) => ({
            name: lb,
            type: "bar",
            stack: "bmi",
            barMaxWidth: 24,
            data: matrices.map((m) => m.pcts[k]),
            itemStyle: { color: bmiColors[k] },
            label: {
              show: true,
              fontSize: 11.5,
              fontWeight: 700,
              color: "#ffffff",
              textBorderColor: "rgba(6, 20, 42, 0.82)",
              textBorderWidth: 2,
              formatter: (p) => (p.value >= 12 ? p.value.toFixed(0) + "%" : ""),
            },
          })),
        },
        true
      );
    },
    renderBandDist(prop, bucketLabels) {
      const chart = this.initChart("secondary");
      const profiles = (this.result && this.result.profiles) || [];
      if (!chart || !profiles.length) return;
      const units = this.appliedUnits;
      const matrices = profiles.map((p) => {
        const raw = p[prop] || bucketLabels.map(() => 0);
        const sum = raw.reduce((a, b) => a + b, 0);
        return { raw, sum, pcts: raw.map((v) => (sum ? Number(((v / sum) * 100).toFixed(1)) : 0)) };
      });

      if (units.length >= 4) {
        chart.setOption(
          {
            animationDuration: 400,
            textStyle: { color: INK },
            tooltip: {
              ...this.baseTooltip("axis"),
              formatter: (p) => {
                const i = p[0].dataIndex;
                return (
                  `<b>${units[i].label}</b><br/>` +
                  bucketLabels.map((lb, k) => `${lb}：<b>${matrices[i].pcts[k]}%</b>（${matrices[i].raw[k]}）`).join("<br/>")
                );
              },
            },
            legend: { data: bucketLabels, bottom: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: INK, fontSize: 11.5 } },
            grid: { left: 80, right: 12, top: 8, bottom: 40 },
            xAxis: { type: "value", min: 0, max: 100, axisLabel: { color: MUTED, fontSize: 11.5, formatter: (v) => v + "%" }, splitLine: { lineStyle: { color: GRID } } },
            yAxis: { type: "category", data: units.map((u) => u.label), inverse: true, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 11.5, width: 74, overflow: "truncate" } },
            series: bucketLabels.map((lb, k) => ({
              name: lb,
              type: "bar",
              stack: "t",
              barMaxWidth: 18,
              data: matrices.map((m) => m.pcts[k]),
              itemStyle: { color: STACK_PALETTE[k % STACK_PALETTE.length] },
            })),
          },
          true
        );
        return;
      }

      const peak = Math.max(...matrices.flatMap((m) => m.pcts), 5);
      const maxY = Math.min(100, Math.ceil((peak * 1.18) / 5) * 5);
      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            formatter: (p) => {
              const b = p[0].dataIndex;
              return `<b>${bucketLabels[b]}</b><br/>` + units.map((u, i) => `${u.label}：<b>${matrices[i].pcts[b]}%</b>（${matrices[i].raw[b]}）`).join("<br/>");
            },
          },
          legend: { data: units.map((u) => u.label), bottom: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: INK, fontSize: 11.5 } },
          grid: { left: 40, right: 10, top: 10, bottom: 38, containLabel: true },
          xAxis: { type: "category", data: bucketLabels, axisTick: { show: false }, axisLine: { lineStyle: { color: GRID } }, axisLabel: { color: INK, fontSize: 11.5, interval: 0 } },
          yAxis: { type: "value", min: 0, max: maxY, axisLabel: { color: MUTED, fontSize: 11.5, formatter: (v) => v + "%" }, splitLine: { lineStyle: { color: GRID } } },
          series: units.map((u, i) => ({
            name: u.label,
            type: "bar",
            barMaxWidth: 18,
            data: matrices[i].pcts,
            itemStyle: { color: u.color, opacity: this.opacityFor(i), borderRadius: [3, 3, 0, 0] },
          })),
        },
        true
      );
    },
    // 性别构成：2~3 组用并排环形图（直观且环心标出主占比），4~5 组自动切 100% 堆叠条
    renderSexDist() {
      const chart = this.initChart("secondary");
      const profiles = (this.result && this.result.profiles) || [];
      if (!chart || !profiles.length) return;
      const units = this.appliedUnits;
      const rows = profiles.map((p) => {
        const s = p.sexDist || {};
        const f = s["女"] || 0;
        const m = s["男"] || 0;
        const u = s["未知"] || 0;
        const sum = f + m + u;
        return {
          raw: [f, m, u],
          sum,
          pcts: [f, m, u].map((v) => (sum ? Number(((v / sum) * 100).toFixed(1)) : 0)),
        };
      });
      const cats = [
        { name: "女", color: "#f472b6" },
        { name: "男", color: "#66ede2" },
        { name: "未知", color: "#64748b" },
      ];

      if (units.length <= 3) {
        const n = units.length;
        const centers = n === 2 ? [["28%", "47%"], ["72%", "47%"]] : [["18%", "47%"], ["50%", "47%"], ["82%", "47%"]];
        const radius = n === 2 ? ["48%", "68%"] : ["38%", "56%"];
        chart.setOption(
          {
            animationDuration: 420,
            textStyle: { color: INK },
            tooltip: {
              ...this.baseTooltip("item"),
              formatter: (p) => `<b>${p.seriesName}</b><br/>${p.name}：<b>${p.value.toLocaleString()}</b> 条（${p.percent}%）`,
            },
            legend: {
              data: ["女", "男"],
              bottom: 0,
              itemWidth: 11,
              itemHeight: 8,
              textStyle: { color: INK, fontSize: 12 },
            },
            title: units.map((u, i) => ({
              text: `女 ${rows[i].pcts[0].toFixed(0)}%`,
              subtext: u.label.length > 8 ? u.label.slice(0, 8) + "…" : u.label,
              left: centers[i][0],
              top: "39%",
              textAlign: "center",
              textStyle: { color: "#ffffff", fontSize: n === 2 ? 16 : 14, fontWeight: 700 },
              subtextStyle: { color: "#e2f1ff", fontSize: 11.5, fontWeight: 600 },
              itemGap: 4,
            })),
            series: units.map((u, i) => ({
              name: u.label,
              type: "pie",
              center: centers[i],
              radius,
              avoidLabelOverlap: false,
              label: { show: false },
              itemStyle: { borderColor: "#081833", borderWidth: 2, opacity: this.opacityFor(i) },
              data: cats
                .map((c, k) => ({ name: c.name, value: rows[i].raw[k], itemStyle: { color: c.color } }))
                .filter((d) => d.value > 0),
            })),
          },
          true
        );
        return;
      }

      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: this.baseTooltip("axis"),
          legend: { data: ["女", "男"], bottom: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: INK, fontSize: 11.5 } },
          grid: { left: 80, right: 12, top: 10, bottom: 36 },
          xAxis: { type: "value", min: 0, max: 100, axisLabel: { color: MUTED, fontSize: 11.5, formatter: (v) => v + "%" }, splitLine: { lineStyle: { color: GRID } } },
          yAxis: { type: "category", data: units.map((u) => u.label), inverse: true, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 11.5, width: 74, overflow: "truncate" } },
          series: cats.map((c, k) => ({
            name: c.name,
            type: "bar",
            stack: "s",
            barMaxWidth: 22,
            data: rows.map((r) => r.pcts[k]),
            itemStyle: { color: c.color },
            label: {
              show: true,
              fontSize: 11.5,
              fontWeight: 700,
              color: "#ffffff",
              textBorderColor: "rgba(6, 20, 42, 0.82)",
              textBorderWidth: 2,
              formatter: (p) => (p.value >= 12 ? p.value.toFixed(0) + "%" : ""),
            },
          })),
        },
        true
      );
    },
    // 字段覆盖质量：8 个固定短字段且同为 0~100% 量纲，2~3 组用完整度雷达图最直观，4~5 组用紧凑热力矩阵
    renderCoverage() {
      const chart = this.initChart("secondary");
      if (!chart || !this.result) return;
      const units = this.appliedUnits;
      const fields = COVERAGE_FIELDS.map(([, l]) => l);
      const rows = this.result.groups.map((g, i) => ({
        label: units[i].label,
        color: units[i].color,
        pcts: COVERAGE_FIELDS.map(([k]) => (g.total ? Number((((g.coverage[k] || 0) / g.total) * 100).toFixed(1)) : 0)),
      }));

      if (units.length <= 3) {
        chart.setOption(
          {
            animationDuration: 420,
            textStyle: { color: INK },
            tooltip: {
              ...this.baseTooltip("item"),
              formatter: (p) => {
                const row = rows.find((r) => r.label === p.name);
                if (!row) return "";
                return `<b>${p.name}</b><br/>` + fields.map((f, idx) => `${f}：<b>${row.pcts[idx]}%</b>`).join("<br/>");
              },
            },
            legend: {
              data: rows.map((r) => r.label),
              bottom: 0,
              itemWidth: 11,
              itemHeight: 8,
              textStyle: { color: INK, fontSize: 11.5 },
            },
            radar: {
              center: ["50%", "45%"],
              radius: "65%",
              splitNumber: 4,
              indicator: fields.map((name) => ({ name, max: 100 })),
              axisName: { color: "#ffffff", fontSize: 12 },
              splitLine: { lineStyle: { color: GRID } },
              splitArea: { areaStyle: { color: ["rgba(18,44,85,0.45)", "rgba(8,24,51,0.35)"] } },
              axisLine: { lineStyle: { color: GRID } },
            },
            series: [
              {
                type: "radar",
                symbolSize: 4,
                data: rows.map((r, i) => ({
                  name: r.label,
                  value: r.pcts,
                  itemStyle: { color: r.color, opacity: this.opacityFor(i) },
                  lineStyle: { color: r.color, width: 2, opacity: this.opacityFor(i) },
                  areaStyle: { color: r.color, opacity: this.opacityFor(i) * 0.14 },
                })),
              },
            ],
          },
          true
        );
        return;
      }

      const data = [];
      fields.forEach((_, yIdx) => {
        rows.forEach((r, xIdx) => data.push([xIdx, yIdx, r.pcts[yIdx]]));
      });
      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("item"),
            formatter: (p) => `<b>${fields[p.value[1]]}</b><br/>${rows[p.value[0]].label}：<b>${p.value[2]}%</b>`,
          },
          grid: { left: 74, right: 12, top: 26, bottom: 10 },
          xAxis: { type: "category", position: "top", data: units.map((u) => u.short), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 12.5, fontWeight: 700 } },
          yAxis: { type: "category", data: fields, inverse: true, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 11.5 } },
          visualMap: { show: false, min: 0, max: 100, inRange: { color: ["#0f2547", "#164e63", "#0284c7", "#0ea5e9"] } },
          series: [
            {
              type: "heatmap",
              data,
              label: {
                show: true,
                fontSize: 11.5,
                fontWeight: 700,
                color: "#ffffff",
                textBorderColor: "rgba(6, 20, 42, 0.85)",
                textBorderWidth: 2,
                formatter: (p) => p.value[2].toFixed(0) + "%",
              },
              itemStyle: { borderColor: "#081833", borderWidth: 2, borderRadius: 3 },
            },
          ],
        },
        true
      );
    },
    renderOverlap() {
      const chart = this.initChart("secondary");
      const mat = (this.result && this.result.overlaps) || [];
      if (!chart || !mat.length) return;
      const units = this.appliedUnits;
      const maxOff = Math.max(1, ...mat.flatMap((row, i) => row.filter((_, j) => i !== j)));
      const data = [];
      for (let i = 0; i < mat.length; i++) {
        for (let j = 0; j < mat.length; j++) {
          const val = mat[i][j];
          const ratio = i === j ? 100 : mat[i][i] ? (val / mat[i][i]) * 100 : 0;
          data.push({ value: [j, i, i === j ? -1 : val], raw: val, ratio, isDiag: i === j });
        }
      }
      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("item"),
            formatter: (p) => {
              const d = p.data;
              const [j, i] = d.value;
              return d.isDiag
                ? `<b>${units[i].label}</b>：${d.raw.toLocaleString()} 条`
                : `<b>${units[i].label} ∩ ${units[j].label}</b><br/>重叠 ${d.raw.toLocaleString()} 条（占 ${units[i].short} ${d.ratio.toFixed(1)}%）`;
            },
          },
          grid: { left: 74, right: 12, top: 28, bottom: 10 },
          xAxis: { type: "category", position: "top", data: units.map((u) => u.short), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 12.5, fontWeight: 700 } },
          yAxis: { type: "category", data: units.map((u) => u.label), inverse: true, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: INK, fontSize: 11.5, width: 66, overflow: "truncate" } },
          visualMap: { show: false, min: 0, max: maxOff, inRange: { color: ["#0f2547", "#0369a1", "#0ea5e9", "#f59e0b"] } },
          series: [
            {
              type: "heatmap",
              data,
              label: {
                show: true,
                fontSize: 12,
                fontWeight: 700,
                color: "#ffffff",
                textBorderColor: "rgba(6, 20, 42, 0.85)",
                textBorderWidth: 2,
                formatter: (p) => (p.data.isDiag ? p.data.raw : p.data.raw ? `${p.data.raw}\n(${p.data.ratio.toFixed(0)}%)` : "0"),
              },
              itemStyle: { borderColor: "#081833", borderWidth: 2, borderRadius: 4 },
            },
          ],
        },
        true
      );
    },
    // 批次规模统计：按总批次数 M 三级自适应（<=12 柱线、13~40 柱线+dataZoom、>40 双曲线+区间高亮+dataZoom）
    renderBatchScale() {
      const chart = this.initChart("secondary");
      if (!chart) return;
      const list = this.chronologicalVersions;
      if (!list.length) return;
      const totalM = list.length;

      // 映射每个批次属于哪些已选对比组（支持任意非连续多批）
      const colorByIdx = {};
      const ownersByIdx = {};
      const markAreas = [];
      const markPoints = [];
      let minSelIdx = totalM - 1;
      let maxSelIdx = 0;

      this.appliedUnits.forEach((u) => {
        const idxs = (u.batchIds || [])
          .map((id) => this.versionOrderIndex(id))
          .filter((idx) => idx >= 0)
          .sort((a, b) => a - b);
        if (!idxs.length) return;
        minSelIdx = Math.min(minSelIdx, idxs[0]);
        maxSelIdx = Math.max(maxSelIdx, idxs[idxs.length - 1]);
        idxs.forEach((k) => {
          colorByIdx[k] = u.color;
          if (!ownersByIdx[k]) ownersByIdx[k] = [];
          ownersByIdx[k].push(u.label);
        });
        // 将该组内的批次切分为连续子段：连续段画色带，离散点画锚点
        let runStart = idxs[0];
        let runPrev = idxs[0];
        const pushRun = (lo, hi) => {
          if (lo < hi) {
            markAreas.push([
              {
                name: u.short,
                xAxis: lo,
                itemStyle: { color: u.color, opacity: 0.14 },
                label: { color: u.color, fontSize: 10, fontWeight: 700, position: "insideTop" },
              },
              { xAxis: hi },
            ]);
          } else {
            markPoints.push({
              name: u.short,
              coord: [hi, list[hi].total],
              value: u.short,
              symbolSize: 26,
              itemStyle: { color: u.color },
              label: { color: "#06192e", fontSize: 10, fontWeight: 800 },
            });
          }
        };
        for (let i = 1; i < idxs.length; i++) {
          if (idxs[i] === runPrev + 1) {
            runPrev = idxs[i];
          } else {
            pushRun(runStart, runPrev);
            runStart = idxs[i];
            runPrev = idxs[i];
          }
        }
        pushRun(runStart, runPrev);
      });

      // 计算 dataZoom 初始视窗（当 M > 12 时启用）
      const needZoom = totalM > 12;
      let startIdx = 0;
      let endIdx = totalM - 1;
      if (needZoom) {
        if (this.batchZoomMode === "recent") {
          startIdx = Math.max(0, totalM - 20);
        } else if (this.batchZoomMode === "selected" && minSelIdx <= maxSelIdx) {
          startIdx = Math.max(0, minSelIdx - 2);
          endIdx = Math.min(totalM - 1, maxSelIdx + 2);
        }
      }
      const dataZoom = needZoom
        ? [
            { type: "inside", startValue: startIdx, endValue: endIdx },
            {
              type: "slider",
              height: 16,
              bottom: 22,
              borderColor: "rgba(70,138,217,0.35)",
              fillerColor: "rgba(102,237,226,0.18)",
              handleStyle: { color: "#66ede2" },
              textStyle: { color: MUTED, fontSize: 9 },
              startValue: startIdx,
              endValue: endIdx,
            },
          ]
        : [];

      const isLargeScale = totalM > 40;
      chart.setOption(
        {
          animationDuration: 400,
          textStyle: { color: INK },
          tooltip: {
            ...this.baseTooltip("axis"),
            formatter: (p) => {
              const idx = p[0].dataIndex;
              const v = list[idx];
              const owners = ownersByIdx[idx];
              const ownerLine = owners && owners.length ? `<br/><span style="color:#66ede2">所属对比组：${owners.join("、")}</span>` : "";
              return (
                `<b>批次 ${v.versionId}</b>（${v.completedAt.replace("T", " ").slice(5, 16)}）<br/>` +
                `本批新增：<b>${v.inserted.toLocaleString()}</b> 条<br/>` +
                `累计总量：<b>${v.total.toLocaleString()}</b> 条${ownerLine}`
              );
            },
          },
          legend: {
            data: ["本批新增", "累计"],
            bottom: 0,
            itemWidth: 10,
            itemHeight: 8,
            textStyle: { color: INK, fontSize: 11.5 },
          },
          dataZoom,
          grid: { left: 44, right: 48, top: 18, bottom: needZoom ? 56 : 36, containLabel: true },
          xAxis: {
            type: "category",
            boundaryGap: !isLargeScale,
            data: list.map((v) => "批" + v.versionId),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: GRID } },
            axisLabel: { color: INK, fontSize: 11.5 },
          },
          yAxis: [
            { type: "value", axisLabel: { color: MUTED, fontSize: 11 }, splitLine: { lineStyle: { color: GRID } } },
            { type: "value", axisLabel: { color: MUTED, fontSize: 11 }, splitLine: { show: false } },
          ],
          series: [
            isLargeScale
              ? {
                  name: "本批新增",
                  type: "line",
                  symbol: "none",
                  data: list.map((v) => v.inserted),
                  lineStyle: { color: "#60a5fa", width: 1.6 },
                  itemStyle: { color: "#60a5fa" },
                }
              : {
                  name: "本批新增",
                  type: "bar",
                  barMaxWidth: 20,
                  data: list.map((v, idx) => ({
                    value: v.inserted,
                    itemStyle: { color: colorByIdx[idx] || "#28507a", borderRadius: [3, 3, 0, 0] },
                  })),
                },
            {
              name: "累计",
              type: "line",
              yAxisIndex: 1,
              symbol: isLargeScale ? "none" : "circle",
              symbolSize: 5,
              data: list.map((v) => v.total),
              lineStyle: { color: "#fbbf24", width: 2 },
              itemStyle: { color: "#fbbf24" },
              areaStyle: isLargeScale ? { color: "rgba(251, 191, 36, 0.12)" } : undefined,
              markArea: markAreas.length ? { silent: true, data: markAreas } : undefined,
              markPoint: isLargeScale && markPoints.length ? { data: markPoints } : undefined,
            },
          ],
        },
        true
      );
    },
    drill(unitIndex, row) {
      const u = this.appliedUnits[unitIndex];
      this.dialog.selection = {
        filters: u.filters,
        item: { dimension: this.applied.dimension, value: row.value },
        ...(this.mode === "groups"
          ? { versionId: this.applied.versionId }
          : { versionId: this.applied.versionId, batchIds: u.batchIds }),
      };
      this.dialog.title = `${u.label} · ${row.name}`;
      this.dialog.open = true;
    },
  },
};
</script>

<style scoped>
/* ========== 首页同款深海科技单屏观测台（保留动态星空） ========== */
.gc-stage {
  --ink: #e2f2ff;
  --muted: #93b9db;
  --cyan: #66ede2;
  --sky: #70defc;
  --border: rgba(70, 138, 217, 0.42);
  --panel-bg: linear-gradient(142deg, rgba(18, 44, 85, 0.78), rgba(8, 24, 51, 0.9) 68%);
  height: calc(100vh - 96px);
  min-height: 580px;
  width: min(1540px, 100%);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 11px;
  overflow: hidden;
  color: var(--ink);
  font: 13px/1.45 "Microsoft YaHei", system-ui, sans-serif;
}
.gc-stage *,
.gc-stage *::before,
.gc-stage *::after {
  box-sizing: border-box;
}

/* 首页同款发光折角科技框 */
.corner-box {
  position: relative;
  border: 1px solid var(--border);
  background: var(--panel-bg);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  box-shadow: 0 12px 32px rgba(3, 12, 28, 0.42), inset 0 0 18px rgba(70, 138, 217, 0.1);
}
.corner-box::before,
.corner-box::after {
  content: "";
  position: absolute;
  width: 10px;
  height: 10px;
  pointer-events: none;
  border-color: var(--sky);
  border-style: solid;
}
.corner-box::before {
  top: -1px;
  left: -1px;
  border-width: 2px 0 0 2px;
}
.corner-box::after {
  bottom: -1px;
  right: -1px;
  border-width: 0 2px 2px 0;
}

/* ---------- 顶部控制条 ---------- */
.cmd-bar {
  flex: none;
  min-height: 50px;
  padding: 6px 12px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  gap: 12px;
}
.bar-left,
.bar-right {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
}
.mode-pill {
  display: inline-flex;
  padding: 2px;
  border-radius: 4px;
  background: rgba(10, 29, 54, 0.85);
  border: 1px solid #2d668f;
}
.mode-pill button {
  border: 0;
  background: transparent;
  color: var(--muted);
  padding: 4px 11px;
  border-radius: 3px;
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.mode-pill button[aria-pressed="true"] {
  background: #215c80;
  color: #effaff;
}
.mini-select {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--muted);
}
.mini-select select {
  border: 1px solid #366e96;
  background: #0e2845;
  color: #e3f6ff;
  border-radius: 4px;
  padding: 4px 8px;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
  color-scheme: dark;
}

/* 中部胶囊组 */
.bar-chips {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
}
.bar-chips::-webkit-scrollbar {
  display: none;
}
.gchip {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 7px 4px 9px;
  border-radius: 4px;
  background: rgba(13, 36, 65, 0.85);
  border: 1px solid rgba(70, 138, 217, 0.38);
  cursor: pointer;
  transition: 0.16s;
  font-size: 12px;
}
.gchip:hover,
.gchip.focused {
  border-color: var(--c);
  background: rgba(20, 52, 90, 0.92);
}
.gchip.dimmed {
  opacity: 0.35;
}
.gchip-dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: var(--c);
}
.gchip-name {
  font-weight: 600;
  color: #effaff;
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.gchip-num {
  font-style: normal;
  font-size: 11px;
  color: var(--cyan);
  font-variant-numeric: tabular-nums;
}
.gchip-star {
  border: 1px solid rgba(112, 222, 252, 0.28);
  background: transparent;
  color: var(--muted);
  border-radius: 3px;
  padding: 0 5px;
  font-size: 10px;
  cursor: pointer;
}
.gchip-star.on {
  background: rgba(102, 237, 226, 0.2);
  border-color: var(--cyan);
  color: var(--cyan);
  font-weight: 700;
}
.gchip-edit {
  flex: none;
  border: 1px dashed #4796e8;
  background: rgba(24, 65, 107, 0.45);
  color: #70defc;
  border-radius: 4px;
  padding: 4px 10px;
  font: inherit;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}
.gchip-edit:hover {
  background: #215c80;
  color: #fff;
}

.act-btn {
  border: 1px solid #366e96;
  background: #12344f;
  color: #e3f6ff;
  border-radius: 4px;
  padding: 5px 11px;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.act-btn:hover:not(:disabled) {
  background: #215c80;
  border-color: #5bb6dc;
}
.primary-btn {
  border: 0;
  border-radius: 4px;
  padding: 5px 13px;
  background: linear-gradient(105deg, #73efd9, #60c6f1);
  color: #061d32;
  font: inherit;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.primary-btn:hover:not(:disabled) {
  background: #a2f4f0;
}
.primary-btn:disabled,
.act-btn:disabled {
  opacity: 0.45;
  cursor: default;
}

.toast-err {
  flex: none;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 12px;
  border-radius: 4px;
  background: rgba(244, 63, 94, 0.18);
  border: 1px solid rgba(244, 63, 94, 0.5);
  color: #fecdd3;
  font-size: 12px;
}
.toast-err button {
  border: 0;
  background: none;
  color: inherit;
  font-size: 16px;
  cursor: pointer;
}

/* ========== 主体双栏 Bento ========== */
.bento {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1.56fr) minmax(350px, 1fr);
  gap: 11px;
}
.tcm-panel {
  min-width: 0;
  min-height: 0;
  border-radius: 4px;
  padding: 11px 13px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* 首页同款斜切双色蓝青标题条 */
.panel-strip {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-bottom: 1px solid rgba(59, 158, 195, 0.55);
  background: linear-gradient(115deg, rgba(32, 87, 139, 0.82) 0%, rgba(22, 75, 120, 0.82) 60%, rgba(15, 40, 63, 0.78) 61%);
}
.panel-strip.compact {
  padding: 5px 9px;
}
.strip-left,
.strip-right {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.panel-strip h2 {
  margin: 0;
  font-size: 15.5px;
  font-weight: 700;
  color: #effaff;
  white-space: nowrap;
}
.panel-strip h3 {
  margin: 0;
  font-size: 13.5px;
  font-weight: 700;
  color: #effaff;
  white-space: nowrap;
}
.strip-sym {
  color: #6bf6ff;
  font-size: 14px;
  line-height: 1;
}
.auto-pill {
  font-size: 11px;
  color: #fde68a;
  background: rgba(245, 158, 11, 0.18);
  border: 1px solid rgba(251, 191, 36, 0.45);
  padding: 1px 7px;
  border-radius: 3px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sub-tag {
  font-size: 10.5px;
  color: #70defc;
  background: rgba(13, 36, 62, 0.7);
  border: 1px solid rgba(112, 222, 252, 0.35);
  padding: 1px 6px;
  border-radius: 3px;
  cursor: help;
}

.view-switch {
  display: inline-flex;
  padding: 2px;
  border-radius: 4px;
  background: rgba(8, 24, 46, 0.78);
  border: 1px solid #2d668f;
}
.view-switch button {
  border: 0;
  background: transparent;
  color: var(--muted);
  padding: 2px 9px;
  border-radius: 3px;
  font: inherit;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}
.view-switch button[aria-pressed="true"] {
  background: #215c80;
  color: #effaff;
}

/* 紧凑工具行 */
.sub-toolbar {
  flex: none;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.seg-mini {
  display: inline-flex;
  padding: 2px;
  border-radius: 4px;
  background: rgba(10, 29, 54, 0.75);
  border: 1px solid rgba(54, 110, 150, 0.65);
}
.seg-mini button {
  border: 0;
  background: transparent;
  color: var(--muted);
  padding: 2px 8px;
  border-radius: 3px;
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}
.seg-mini button[aria-pressed="true"] {
  background: #215c80;
  color: #effaff;
}
.seg-mini button:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
.chk-mini {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--muted);
  cursor: pointer;
}
.sub-hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--muted);
}
.tbl-search {
  border: 1px solid #366e96;
  background: #0d243e;
  color: var(--ink);
  border-radius: 4px;
  padding: 4px 9px;
  font: inherit;
  font-size: 11.5px;
  width: 190px;
}

.stage-body {
  flex: 1;
  min-height: 0;
  position: relative;
}
.chart-fill {
  width: 100%;
  height: 100%;
}
.empty-state {
  height: 100%;
  display: grid;
  place-items: center;
  text-align: center;
  color: var(--muted);
  font-size: 12.5px;
  padding: 16px;
}

/* 明细表 */
.table-scroll {
  overflow: auto;
  border-top: 1px solid rgba(70, 138, 217, 0.25);
}
.data-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.data-tbl th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: #0d2544;
  text-align: left;
  padding: 7px 9px;
  color: #aad2f3;
  border-bottom: 1px solid rgba(70, 138, 217, 0.4);
  white-space: nowrap;
}
.data-tbl th small {
  display: block;
  font-size: 10px;
  color: #6b95bc;
  font-weight: 400;
}
.th-flex {
  display: flex;
  align-items: center;
  gap: 5px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 2px;
}
.base-tag {
  font-style: normal;
  font-size: 9.5px;
  color: var(--cyan);
  background: rgba(102, 237, 226, 0.16);
  padding: 0 4px;
  border-radius: 3px;
}
.data-tbl td {
  padding: 6px 9px;
  border-bottom: 1px solid rgba(50, 119, 157, 0.28);
}
.data-tbl tbody tr:hover td {
  background: rgba(70, 138, 217, 0.12);
}
.td-name {
  font-weight: 600;
  color: #effaff;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cell-line {
  display: flex;
  align-items: baseline;
  gap: 5px;
  white-space: nowrap;
}
.drill-num {
  border: 0;
  background: none;
  padding: 0;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.drill-num:hover {
  text-decoration: underline;
}
.cell-pct {
  color: var(--muted);
  font-size: 11px;
}
.cell-diff {
  font-size: 10px;
  font-weight: 600;
  padding: 0 4px;
  border-radius: 3px;
}
.cell-diff.pos {
  color: #66ede2;
  background: rgba(102, 237, 226, 0.14);
}
.cell-diff.neg {
  color: #fb7185;
  background: rgba(244, 63, 94, 0.14);
}
.cell-diff.flat {
  color: #6b8eb2;
}
.bar-track {
  height: 3px;
  margin-top: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.16);
}
.bar-track i {
  display: block;
  height: 100%;
  border-radius: 99px;
}
.col-range {
  text-align: right;
  white-space: nowrap;
}
.spread-tag {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 3px;
  background: rgba(251, 191, 36, 0.16);
  color: #fbbf24;
  font-weight: 700;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

/* ========== 右栏：首页质感指标卡 + 画像 + Top5速览 ========== */
.side-col {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 11px;
}
.metric-pair {
  flex: none;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.metric-card {
  min-width: 0;
  padding: 9px 12px;
  border: 1px solid rgba(64, 141, 194, 0.5);
  border-radius: 4px;
  background: linear-gradient(145deg, rgba(24, 65, 107, 0.85), rgba(16, 41, 71, 0.92));
  box-shadow: inset 0 1px rgba(112, 211, 255, 0.35);
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.metric-card.warn {
  border-color: rgba(251, 191, 36, 0.55);
  background: linear-gradient(145deg, rgba(64, 46, 18, 0.72), rgba(16, 35, 62, 0.92));
}
.metric-k {
  font-size: 11px;
  color: #c2dff2;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.metric-v {
  font-size: 16px;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}
.metric-v.cyan {
  color: #66ede2;
}
.metric-v.blue {
  color: #8bceff;
}
.metric-s {
  font-size: 11px;
  color: #9ec2e2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.metric-s b {
  color: #fbbf24;
}
.fix-btn {
  border: 0;
  background: rgba(251, 191, 36, 0.22);
  color: #fde68a;
  border-radius: 3px;
  padding: 1px 6px;
  font-size: 10px;
  font-weight: 600;
  cursor: pointer;
}

.portrait-card {
  flex: 1.18;
  min-height: 0;
}
.portrait-tabs {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.ptab {
  border: 1px solid #2d668f;
  background: rgba(13, 36, 62, 0.78);
  color: var(--muted);
  border-radius: 3px;
  padding: 3px 9px;
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.ptab em {
  font-style: normal;
  font-size: 10px;
  color: #fbbf24;
}
.ptab.active {
  background: #215c80;
  border-color: #70defc;
  color: #effaff;
}
.zoom-presets {
  margin-left: auto;
  display: inline-flex;
  gap: 3px;
}
.zoom-presets button {
  border: 1px solid rgba(70, 138, 217, 0.35);
  background: rgba(10, 29, 54, 0.7);
  color: var(--muted);
  border-radius: 3px;
  padding: 2px 6px;
  font: inherit;
  font-size: 10px;
  cursor: pointer;
}
.zoom-presets button.on {
  border-color: var(--cyan);
  color: var(--cyan);
  background: rgba(102, 237, 226, 0.14);
}
.batch-presets {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 4px;
  background: rgba(10, 29, 54, 0.72);
  border: 1px solid rgba(70, 138, 217, 0.32);
}
.bp-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.bp-total {
  margin-left: auto;
  font-size: 11px;
  color: var(--cyan);
}
.batch-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.bp-tools {
  display: flex;
  align-items: center;
  gap: 6px;
}
.bp-search {
  flex: 1;
  min-width: 0;
  border: 1px solid #2f6590;
  background: #091e38;
  color: #e3f6ff;
  border-radius: 3px;
  padding: 2px 7px;
  font: inherit;
  font-size: 11px;
}
.bp-ops {
  margin-left: auto;
  display: inline-flex;
  gap: 5px;
}
.bp-ops button {
  border: 0;
  background: none;
  color: #70defc;
  font: inherit;
  font-size: 11px;
  cursor: pointer;
  padding: 0 2px;
}
.bp-ops button:hover {
  text-decoration: underline;
}
.bp-pool {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  max-height: 112px;
  overflow-y: auto;
  padding: 6px;
  border-radius: 4px;
  background: rgba(8, 22, 42, 0.78);
  border: 1px solid rgba(54, 110, 150, 0.45);
}
.bp-chip {
  border: 1px solid rgba(70, 138, 217, 0.35);
  background: rgba(14, 38, 68, 0.7);
  color: var(--muted);
  border-radius: 3px;
  padding: 2px 8px;
  font: inherit;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
  transition: 0.14s;
}
.bp-chip:hover {
  border-color: var(--c);
  color: #effaff;
}
.bp-chip.on {
  background: rgba(33, 92, 128, 0.85);
  border-color: var(--c);
  color: #effaff;
  font-weight: 700;
  box-shadow: inset 0 0 0 1px var(--c);
}
.span-pill {
  font-size: 10.5px;
  color: #70defc;
  background: rgba(18, 52, 79, 0.85);
  border: 1px solid rgba(112, 222, 252, 0.3);
  padding: 2px 6px;
  border-radius: 3px;
  white-space: nowrap;
}
.portrait-body {
  flex: 1;
  min-height: 0;
}

.topdiff-card {
  flex: 0.88;
  min-height: 0;
}
.more-link {
  border: 0;
  background: none;
  color: #70defc;
  font: inherit;
  font-size: 11px;
  cursor: pointer;
}
.more-link:hover {
  text-decoration: underline;
}
.topdiff-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-right: 2px;
}
.td-row {
  padding: 6px 9px;
  border-radius: 4px;
  background: rgba(12, 34, 62, 0.72);
  border: 1px solid rgba(70, 138, 217, 0.25);
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.td-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.td-title {
  font-size: 12px;
  font-weight: 600;
  color: #effaff;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.td-bars {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.td-pill {
  border: 1px solid rgba(70, 138, 217, 0.35);
  background: rgba(8, 24, 48, 0.85);
  color: #cfe6ff;
  border-radius: 3px;
  padding: 2px 7px;
  font: inherit;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
}
.td-pill:hover {
  border-color: var(--c);
  color: #fff;
}
.td-dot {
  width: 6px;
  height: 6px;
  border-radius: 2px;
  background: var(--c);
}
.td-pill b {
  color: #effaff;
  font-variant-numeric: tabular-nums;
}
.empty-stage {
  flex: 1;
  align-items: center;
  justify-content: center;
  color: var(--muted);
}

/* ========== 右侧悬浮配置抽屉 + 自定义深色下拉 ========== */
.drawer-mask {
  position: fixed;
  inset: 0;
  z-index: 900;
  background: rgba(3, 10, 24, 0.6);
  backdrop-filter: blur(4px);
  display: flex;
  justify-content: flex-end;
}
.drawer-panel {
  width: min(490px, 94vw);
  height: 100vh;
  background: linear-gradient(155deg, rgba(14, 34, 66, 0.96), rgba(7, 19, 40, 0.98));
  border-left: 1px solid rgba(112, 222, 252, 0.38);
  box-shadow: -20px 0 60px rgba(0, 0, 0, 0.55);
  display: flex;
  flex-direction: column;
  padding: 16px 18px;
  gap: 12px;
}
.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 10px;
  border-bottom: 1px solid rgba(59, 158, 195, 0.45);
}
.drawer-head h2 {
  margin: 0;
  font-size: 16px;
  color: #effaff;
}
.drawer-head p {
  margin: 3px 0 0;
  font-size: 11.5px;
  color: var(--muted);
}
.close-x {
  border: 1px solid #366e96;
  background: #12344f;
  color: #dff1ff;
  width: 28px;
  height: 28px;
  border-radius: 4px;
  font-size: 17px;
  cursor: pointer;
}
.close-x:hover {
  background: rgba(244, 63, 94, 0.3);
  border-color: #fb7185;
}
.presets {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.preset-label {
  font-size: 11.5px;
  color: var(--muted);
}
.preset-btn {
  border: 1px solid #2d668f;
  background: rgba(18, 52, 79, 0.72);
  color: #bae6fd;
  border-radius: 4px;
  padding: 3px 9px;
  font: inherit;
  font-size: 11px;
  cursor: pointer;
}
.preset-btn:hover {
  background: #215c80;
  border-color: #70defc;
  color: #fff;
}
.drawer-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 4px;
}
.dcard {
  padding: 10px 12px;
  border-radius: 4px;
  background: rgba(12, 33, 62, 0.85);
  border: 1px solid rgba(70, 138, 217, 0.35);
  border-left: 3px solid var(--c);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.dcard.off {
  opacity: 0.45;
}
.dcard.zero {
  border-color: rgba(251, 113, 133, 0.65);
  background: rgba(58, 18, 34, 0.42);
}
.dcard-head {
  display: flex;
  align-items: center;
  gap: 7px;
}
.sw {
  width: 28px;
  height: 16px;
  border: 0;
  border-radius: 999px;
  background: #294c70;
  position: relative;
  cursor: pointer;
  flex: none;
}
.sw i {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #e2e8f0;
  transition: 0.18s;
}
.sw[aria-pressed="true"] {
  background: #215c80;
}
.sw[aria-pressed="true"] i {
  left: 14px;
  background: #66ede2;
}
.dbadge {
  width: 20px;
  height: 20px;
  border-radius: 3px;
  background: var(--c);
  color: #06182c;
  font-size: 11px;
  font-weight: 800;
  display: grid;
  place-items: center;
  flex: none;
}
.dname {
  flex: 1;
  min-width: 0;
  border: 1px solid transparent;
  background: transparent;
  color: #effaff;
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  padding: 2px 5px;
  border-radius: 3px;
}
.dname::placeholder {
  color: #93b9db;
}
.dname:hover,
.dname:focus {
  border-color: #4796e8;
  background: #0a203b;
  outline: none;
}
.dstat {
  font-size: 11.5px;
  color: var(--cyan);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.dstat.checking {
  color: var(--muted);
}
.dstat.zero {
  color: #fb7185;
}
.del-btn {
  border: 0;
  background: none;
  color: #7ea3c7;
  font-size: 17px;
  cursor: pointer;
}
.del-btn:hover {
  color: #fb7185;
}
.bselect {
  flex: 1;
  border: 1px solid #366e96;
  background: #0a223e;
  color: var(--ink);
  border-radius: 4px;
  padding: 5px 8px;
  font: inherit;
  font-size: 12px;
  color-scheme: dark;
}

/* 专属深色筛选网格与自定义下拉菜单 */
.dfilter-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}
.span-all {
  grid-column: 1 / -1;
}
.df-ctl {
  width: 100%;
  border: 1px solid #2f6590;
  background: #091e38;
  color: #e3f6ff;
  border-radius: 4px;
  padding: 5px 8px;
  font: inherit;
  font-size: 12px;
  color-scheme: dark;
}
.df-ctl:focus {
  outline: none;
  border-color: #70defc;
  box-shadow: 0 0 0 1px rgba(112, 222, 252, 0.35);
}
.combo-wrap {
  position: relative;
}
.combo-input {
  padding-right: 42px;
}
.combo-clear,
.combo-arrow {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  color: #8eb5d6;
  cursor: pointer;
  font-size: 12px;
  line-height: 1;
}
.combo-clear {
  right: 22px;
  border: 0;
  background: none;
  padding: 2px 4px;
  font-size: 14px;
}
.combo-clear:hover {
  color: #fb7185;
}
.combo-arrow {
  right: 8px;
  user-select: none;
}
.combo-menu {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  z-index: 950;
  max-height: 220px;
  overflow-y: auto;
  list-style: none;
  margin: 0;
  padding: 4px;
  border-radius: 5px;
  background: #091d38;
  border: 1px solid #468ad9;
  box-shadow: 0 14px 32px rgba(0, 0, 0, 0.65);
}
.combo-item {
  padding: 6px 9px;
  border-radius: 3px;
  font-size: 12px;
  line-height: 1.35;
  color: #dbeeff;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.combo-item:hover {
  background: #1a4772;
  color: #ffffff;
}
.combo-item.selected {
  background: rgba(102, 237, 226, 0.16);
  color: #66ede2;
  font-weight: 600;
}
.combo-empty {
  padding: 10px 9px;
  font-size: 11.5px;
  color: var(--muted);
  text-align: center;
}
.zero-tip {
  margin: 0;
  font-size: 11px;
  color: #fda4af;
}

.add-card {
  border: 1px dashed #468ad9;
  background: rgba(18, 52, 79, 0.35);
  color: #70defc;
  border-radius: 4px;
  padding: 10px;
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.add-card:hover {
  background: rgba(33, 92, 128, 0.55);
  color: #fff;
}
.drawer-foot {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid rgba(59, 158, 195, 0.38);
}
.foot-warn {
  font-size: 11.5px;
  color: #fda4af;
}
.foot-btns {
  display: flex;
  justify-content: flex-end;
  gap: 9px;
}
.primary-btn.wide {
  padding: 7px 18px;
}
.drawer-fade-enter-active,
.drawer-fade-leave-active {
  transition: opacity 0.18s ease;
}
.drawer-fade-enter,
.drawer-fade-leave-to {
  opacity: 0;
}

@media (max-width: 1080px) {
  .gc-stage {
    height: auto;
    overflow: visible;
  }
  .bento {
    grid-template-columns: 1fr;
  }
  .main-stage {
    min-height: 460px;
  }
  .portrait-card {
    min-height: 290px;
  }
}
</style>
