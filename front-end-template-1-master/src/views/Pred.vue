<template>
  <div class="pred-page">
    <!-- 页头：标题 + 免责声明 -->
    <header class="page-header">
      <div class="page-heading">
        <img src="../assets/logo.png" class="page-logo" alt="" />
        <div>
          <h2 class="page-title">病情初步预测</h2>
          <p class="page-desc">描述症状后，模型给出病种分类参考，并检索相似的真实病例</p>
        </div>
      </div>
      <div class="disclaimer">
        <span class="disclaimer-icon">!</span>
        仅为机器预测结果，不能替代医生诊断；如有不适请及时前往正规医院就诊
      </div>
    </header>

    <div class="pred-grid">
      <!-- ============ 左列 ============ -->
      <div class="col">
        <!-- 症状输入 -->
        <section class="panel">
          <div class="panel-header">
            <div class="panel-title"><span class="step">1</span>描述症状</div>
            <div class="panel-tip">越具体越准确：部位、持续时间、伴随症状</div>
          </div>

          <div class="input-wrap" :class="{ focused: inputFocused }">
            <textarea
              v-model="formSubmit.content"
              class="symptom-input"
              :maxlength="maxLength"
              placeholder="例如：近一周持续发热伴咳嗽、咽痛，夜间出汗明显，体温最高 38.6℃。"
              @focus="inputFocused = true"
              @blur="inputFocused = false"
              @keydown.ctrl.enter.prevent="submit"
            ></textarea>
            <div class="input-footer">
              <span class="hint">Ctrl + Enter 快速提交</span>
              <span class="counter">{{ contentLength }} / {{ maxLength }}</span>
            </div>
          </div>

          <div class="field-label">常见症状 <span>点击添加到描述</span></div>
          <div class="symptom-tags">
            <button
              v-for="item in symptomSuggestions"
              :key="item"
              type="button"
              class="symptom-tag"
              :class="{ active: hasSymptom(item) }"
              @click="appendSymptom(item)"
            >
              <span v-if="hasSymptom(item)" class="tag-check">✓</span>{{ item }}
            </button>
          </div>

          <transition name="fade">
            <div v-if="smartTips.length" class="smart-tips">
              <div class="smart-tips-title">就医提示</div>
              <ul>
                <li v-for="(tip, index) in smartTips" :key="index">{{ tip }}</li>
              </ul>
            </div>
          </transition>

          <div class="actions">
            <button
              type="button"
              class="btn ghost"
              :disabled="submitting || !formSubmit.content"
              @click="clearInput"
            >
              清空
            </button>
            <button
              type="button"
              class="btn primary btn-submit"
              :disabled="submitting || !formSubmit.content.trim()"
              @click="submit"
            >
              <span v-if="submitting" class="spinner"></span>
              {{ submitting ? '模型分析中…' : '提交预测' }}
            </button>
          </div>
        </section>

        <!-- 预测历史 -->
        <section class="panel">
          <div class="panel-header">
            <div class="panel-title">
              预测历史
              <span v-if="historyList.length" class="count-badge">{{ historyList.length }}</span>
            </div>
            <div class="panel-tip">勾选两条可对比（保存在本机浏览器）</div>
          </div>

          <div v-if="!historyList.length" class="empty-mini">
            暂无记录，完成第一次预测后会自动保存在这里
          </div>
          <ul v-else class="history-list">
            <li
              v-for="item in historyList"
              :key="item.id"
              class="history-item"
              :class="{ active: compareIds.includes(item.id) }"
              :title="item.content"
              @click="toggleCompare(item.id)"
            >
              <span class="check-box">{{ compareIds.includes(item.id) ? '✓' : '' }}</span>
              <div class="history-main">
                <div class="history-top">
                  <span class="history-disease">{{ item.disease }}</span>
                  <span class="history-score">{{ formatScore(item.confidence) }}</span>
                </div>
                <div class="history-desc">{{ item.briefContent }}</div>
              </div>
              <span class="history-time">{{ item.time }}</span>
            </li>
          </ul>

          <transition name="fade">
            <div v-if="compareItems.length" class="compare">
              <div class="compare-title">
                结果对比
                <span>{{ compareItems.length === 1 ? '再选一条即可对比' : '已选 2 条' }}</span>
              </div>
              <div class="compare-cards">
                <div v-for="item in compareItems" :key="item.id" class="compare-card">
                  <div class="compare-disease">{{ item.disease }}</div>
                  <div class="score-bar small">
                    <i :style="{ width: scoreWidth(item.confidence) }"></i>
                  </div>
                  <div class="compare-meta">
                    <span>得分 {{ formatScore(item.confidence) }}</span>
                    <span>{{ item.time }}</span>
                  </div>
                  <div class="compare-desc">{{ item.content || item.briefContent }}</div>
                </div>
              </div>
            </div>
          </transition>
        </section>
      </div>

      <!-- ============ 右列 ============ -->
      <div class="col">
        <!-- 预测结果 -->
        <section class="panel panel-result">
          <div class="panel-header">
            <div class="panel-title"><span class="step">2</span>预测结果</div>
          </div>

          <!-- 分析中 -->
          <div v-if="submitting" class="state-box">
            <div class="pulse-ring"><span></span></div>
            <div class="state-title">模型正在分析症状描述…</div>
            <div class="state-desc">通常需要几秒钟</div>
          </div>

          <!-- 空状态：使用引导 -->
          <div v-else-if="!parsedPredictions.length" class="state-box">
            <svg class="state-icon" viewBox="0 0 64 64" fill="none" aria-hidden="true">
              <rect x="12" y="8" width="40" height="48" rx="6" stroke="currentColor" stroke-width="2.5" />
              <path d="M22 22h20M22 31h20M22 40h12" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" />
              <circle cx="46" cy="46" r="9" fill="#051231" stroke="#29e1ff" stroke-width="2.5" />
              <path d="M52.5 52.5l5 5" stroke="#29e1ff" stroke-width="2.5" stroke-linecap="round" />
            </svg>
            <div class="state-title">还没有预测结果</div>
            <ol class="guide-steps">
              <li><b>1</b>在左侧描述症状，或点击常见症状</li>
              <li><b>2</b>点击「提交预测」</li>
              <li><b>3</b>查看病种分类与相似病例</li>
            </ol>
          </div>

          <!-- 结果 -->
          <div v-else class="result">
            <div
              v-for="(item, index) in parsedPredictions"
              :key="item.id"
              class="result-card"
              :class="{ primary: index === 0 }"
            >
              <div class="result-label">{{ index === 0 ? '最可能的病种分类' : '其他可能' }}</div>
              <div class="result-row">
                <div class="result-disease">{{ item.disease || '未知' }}</div>
                <div class="result-score">
                  <template v-if="item.confidence !== null">
                    <b>{{ formatScore(item.confidence) }}</b>
                    <span>分类得分</span>
                  </template>
                  <span v-else class="muted">得分待提供</span>
                </div>
              </div>
              <div v-if="item.confidence !== null" class="score-bar">
                <i :style="{ width: scoreWidth(item.confidence) }"></i>
              </div>
              <div class="advice">
                <div class="advice-title">模型建议</div>
                <p>{{ item.advice || defaultAdviceText }}</p>
              </div>
            </div>
          </div>

          <p class="footnote">
            分类得分来自在"采集病种标签"上训练的 BERT 模型，标签并非临床确诊，<b>得分不代表患病概率</b>，仅用于演示分类能力。
          </p>
        </section>

        <!-- 相似病例 -->
        <section class="panel">
          <div class="panel-header">
            <div class="panel-title">
              <span class="step">3</span>相似病例参考
              <span v-if="displaySimilarCases.length" class="count-badge">{{ displaySimilarCases.length }}</span>
            </div>
            <div class="panel-tip">点击展开详情</div>
          </div>

          <div v-if="!displaySimilarCases.length" class="empty-mini">
            {{ submitting ? '正在检索相似病例…' : '提交预测后，将根据症状描述检索最相似的真实病例' }}
          </div>
          <ul v-else class="case-list">
            <li
              v-for="item in displaySimilarCases"
              :key="item.id"
              class="case-item"
              :class="{ open: selectedCase && selectedCase.id === item.id }"
            >
              <button type="button" class="case-head" @click="selectCase(item)">
                <div class="case-main">
                  <div class="case-title">
                    <span class="case-disease">{{ item.disease }}</span>
                    <span class="case-meta">{{ item.gender }} · {{ item.age }}岁 · {{ item.visitTime }}</span>
                  </div>
                  <div class="case-symptom">{{ item.symptoms }}</div>
                </div>
                <div class="case-sim">
                  <b>{{ formatScore(item.similarity, 0) }}</b>
                  <span>相似度</span>
                  <div class="score-bar small green">
                    <i :style="{ width: scoreWidth(item.similarity) }"></i>
                  </div>
                </div>
                <span class="case-arrow">›</span>
              </button>
              <div v-if="selectedCase && selectedCase.id === item.id" class="case-detail">
                <div class="detail-grid">
                  <span>医院</span><span>{{ item.docHospital || '—' }}</span>
                  <span>科室</span><span>{{ item.department || '—' }}</span>
                  <span>医生</span><span>{{ item.docName || '—' }}</span>
                  <span>原文</span>
                  <span>
                    <a v-if="item.detailUrl" :href="item.detailUrl" target="_blank" rel="noopener">查看原始问诊 ↗</a>
                    <template v-else>—</template>
                  </span>
                </div>
                <div class="detail-content">{{ item.content || item.symptoms }}</div>
              </div>
            </li>
          </ul>

          <p v-if="displaySimilarCases.length" class="footnote">
            相似度为病例文本向量检索的相似程度，与上方"分类得分"不是同一指标。
          </p>
        </section>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'Pred',
  data() {
    return {
      formSubmit: {
        content: '',
      },
      maxLength: 500,
      inputFocused: false,
      submitting: false,
      // 原始后端返回的结果字符串（兼容旧逻辑）
      resultData: '暂无信息',
      // 结构化的预测结果列表（前端使用）
      predictionList: [],
      // 相似病例推荐
      similarCases: [],
      // 历史记录（保存在本地 localStorage，仅前端）
      historyList: [],
      // UI 辅助状态
      selectedCase: null,
      compareIds: [],
      symptomSuggestions: [
        '发热',
        '咳嗽',
        '咽痛',
        '胸闷气短',
        '乏力',
        '头痛',
        '腹痛',
        '恶心呕吐',
        '腹泻',
        '心悸',
      ],
      keywordTipsMap: {
        发热: '如体温持续 ≥ 38.5℃ 且超过 3 天，建议尽快就医并完善血常规等检查。',
        咳嗽: '注意区分干咳或有痰咳嗽，是否伴随胸痛、呼吸困难等症状。',
        胸闷: '如胸闷伴胸痛、出冷汗、活动后加重等情况，应立即前往急诊就诊。',
        腹痛: '请描述腹痛部位（上腹/下腹/右下腹等）、性质（隐痛/绞痛）及持续时间。',
        头痛: '留意是否伴有视物模糊、肢体无力、呕吐等神经系统相关症状。',
      },
      defaultAdviceText:
        '建议结合详细病史及体格检查，由专业医生做出最终诊断和治疗方案。如症状持续或加重，请尽快就医。',
    };
  },
  computed: {
    contentLength() {
      return (this.formSubmit.content || '').length;
    },
    // 根据后端返回 + 本地 predictionList，生成用于展示的列表
    parsedPredictions() {
      if (this.predictionList && this.predictionList.length) {
        return this.predictionList;
      }
      if (!this.resultData || this.resultData === '暂无信息') {
        return [];
      }
      // 兼容旧后端：仅返回一个字符串结果
      return [{ id: 'single', disease: this.resultData, confidence: null, advice: '' }];
    },
    // 智能建议：根据输入内容中的关键词实时给出文字提示
    smartTips() {
      const content = this.formSubmit.content || '';
      const tips = [];
      Object.keys(this.keywordTipsMap).forEach((key) => {
        if (content.includes(key)) tips.push(this.keywordTipsMap[key]);
      });
      return Array.from(new Set(tips)).slice(0, 3);
    },
    displaySimilarCases() {
      return this.similarCases || [];
    },
    // 历史记录中被选中的条目，用于对比展示
    compareItems() {
      if (!this.compareIds.length) return [];
      return this.historyList.filter((item) => this.compareIds.includes(item.id));
    },
  },
  created() {
    this.loadHistory();
  },
  methods: {
    hasSymptom(text) {
      return (this.formSubmit.content || '').includes(text);
    },
    // 追加常见症状到输入框
    appendSymptom(text) {
      if (!this.formSubmit.content) {
        this.formSubmit.content = text;
        return;
      }
      if (this.formSubmit.content.includes(text)) return;
      this.formSubmit.content = `${this.formSubmit.content}，${text}`;
    },
    clearInput() {
      this.formSubmit.content = '';
    },
    // 0.9968 -> "99.7%"；空值显示 "--"
    formatScore(value, digits = 1) {
      if (typeof value !== 'number' || Number.isNaN(value)) return '--';
      return `${(value * 100).toFixed(digits)}%`;
    },
    scoreWidth(value) {
      if (typeof value !== 'number' || Number.isNaN(value)) return '0%';
      return `${Math.max(0, Math.min(1, value)) * 100}%`;
    },

    // 提交预测（仅调用原有接口，不做任何后端改动）
    async submit() {
      if (this.submitting) return;
      if (!this.formSubmit.content.trim()) {
        this.$message && this.$message.warning('请先输入症状描述');
        return;
      }
      this.submitting = true;
      this.selectedCase = null;
      try {
        const res = await this.$http.post('./submitModel', this.formSubmit);
        // 兼容原有字段
        this.resultData = res.data.resultData || '暂无信息';
        this.updatePredictionFromResponse(res.data);
        this.updateSimilarCasesFromResponse(res.data);
        this.appendHistoryFromResponse(res.data);
      } catch (e) {
        console.error('submitModel error:', e);
        this.$message && this.$message.error('预测失败，请稍后重试或检查网络连接');
      } finally {
        this.submitting = false;
      }
    },

    // 根据接口返回的数据更新 predictionList（前端解析，不要求后端改动）
    updatePredictionFromResponse(data = {}) {
      const list = [];
      const pickScore = (o) =>
        typeof o.confidence === 'number' ? o.confidence : typeof o.score === 'number' ? o.score : null;

      if (Array.isArray(data.predictions)) {
        data.predictions.forEach((item, index) => {
          list.push({
            id: item.id || `api-${index}`,
            disease: item.disease || item.label || this.resultData,
            confidence: pickScore(item),
            advice: item.advice || '',
          });
        });
      } else if (data.disease || data.label || this.resultData) {
        list.push({
          id: 'single-api',
          disease: data.disease || data.label || this.resultData,
          confidence: pickScore(data),
          advice: data.advice || '',
        });
      }
      this.predictionList = list;
    },

    // 更新相似病例。每次提交都重置，避免沿用上一次的结果；
    // 保留医院、科室、医生、原文链接等字段（原先被丢弃，详情里永远显示"—"）
    updateSimilarCasesFromResponse(data = {}) {
      const list = Array.isArray(data.similarCases) ? data.similarCases : [];
      this.similarCases = list.map((item, index) => ({
        id: item.id || `case-${index}`,
        disease: item.disease || item.type || item.label || '未命名病例',
        age: item.age || '--',
        gender: item.gender || '--',
        visitTime: item.visitTime || item.date || '--',
        // 没有相似度时显示 "--"，不再默认填 70%
        similarity:
          typeof item.similarity === 'number'
            ? item.similarity
            : typeof item.score === 'number'
            ? item.score
            : null,
        symptoms: item.symptoms || item.description || '—',
        content: item.content || '',
        docHospital: item.docHospital || '',
        department: item.department || '',
        docName: item.docName || '',
        detailUrl: item.detailUrl || '',
      }));
    },

    // 将本次预测记录存入历史（本地）
    appendHistoryFromResponse(data = {}) {
      const firstPrediction =
        (this.predictionList && this.predictionList[0]) || this.parsedPredictions[0];
      if (!firstPrediction) return;

      const now = new Date();
      const pad = (n) => String(n).padStart(2, '0');
      const timeStr = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(
        now.getHours()
      )}:${pad(now.getMinutes())}`;

      const content = this.formSubmit.content || '';
      const brief = content.length > 24 ? `${content.slice(0, 24).replace(/\s+/g, '')}…` : content;

      const item = {
        id: `history-${now.getTime()}`,
        time: timeStr,
        content,
        briefContent: brief || '（无症状描述）',
        disease: firstPrediction.disease || data.disease || this.resultData,
        confidence:
          typeof firstPrediction.confidence === 'number'
            ? firstPrediction.confidence
            : typeof data.confidence === 'number'
            ? data.confidence
            : null,
      };

      this.historyList.unshift(item);
      // 最多保留 20 条
      if (this.historyList.length > 20) {
        this.historyList = this.historyList.slice(0, 20);
      }
      this.saveHistory();
    },

    // 展开/收起相似病例详情
    selectCase(item) {
      this.selectedCase = this.selectedCase && this.selectedCase.id === item.id ? null : item;
    },

    // 选择历史记录用于对比（最多 2 条）
    toggleCompare(id) {
      const index = this.compareIds.indexOf(id);
      if (index > -1) {
        this.compareIds.splice(index, 1);
      } else {
        if (this.compareIds.length >= 2) this.compareIds.shift();
        this.compareIds.push(id);
      }
    },

    saveHistory() {
      try {
        window.localStorage.setItem('pred_history', JSON.stringify(this.historyList));
      } catch (e) {
        console.warn('saveHistory error:', e);
      }
    },
    loadHistory() {
      try {
        const raw = window.localStorage.getItem('pred_history');
        if (raw) this.historyList = JSON.parse(raw) || [];
      } catch (e) {
        console.warn('loadHistory error:', e);
      }
    },
  },
};
</script>

<style lang="less" scoped>
@cyan: #29e1ff;
@blue: #1b67ff;
@text: #e5f1ff;
@text2: #9fb8d8;
@text3: #6f88aa;
@border: rgba(63, 150, 165, 0.45);

.pred-page {
  width: 100%;
  max-width: 1560px;
  margin: 0 auto;
  padding: 4px clamp(0px, 1vw, 12px) 24px;
  color: @text;
}

/* ---------- 页头 ---------- */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 24px;
  margin-bottom: 16px;
}
.page-heading {
  display: flex;
  align-items: center;
  gap: 14px;
}
.page-logo {
  width: 46px;
  height: 46px;
  filter: drop-shadow(0 0 8px rgba(41, 225, 255, 0.5));
}
.page-title {
  margin: 0;
  font-size: 24px;
  font-weight: bold;
  letter-spacing: 2px;
  color: #e8f4ff;
  text-shadow: 0 0 12px rgba(41, 225, 255, 0.35);
}
.page-desc {
  margin: 4px 0 0;
  font-size: 13px;
  color: @text2;
}
.disclaimer {
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: 560px;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(246, 189, 22, 0.45);
  background: rgba(246, 189, 22, 0.08);
  color: #ffe4a0;
  font-size: 13px;
  line-height: 1.5;
}
.disclaimer-icon {
  flex: 0 0 18px;
  height: 18px;
  border-radius: 50%;
  background: #f6bd16;
  color: #051231;
  font-size: 12px;
  font-weight: bold;
  line-height: 18px;
  text-align: center;
}

/* ---------- 栅格 ---------- */
.pred-grid {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
  gap: 18px;
  align-items: start;
}
.col {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

/* ---------- 面板（与分组对比页一致） ---------- */
.panel {
  position: relative;
  padding: 16px 18px 18px;
  border: 1px solid @border;
  border-radius: 10px;
  background: linear-gradient(180deg, rgba(9, 28, 58, 0.92), rgba(5, 18, 43, 0.9));
  box-shadow: 0 0 18px rgba(41, 225, 255, 0.08), inset 0 0 26px rgba(27, 103, 255, 0.06);

  &::before,
  &::after {
    content: "";
    position: absolute;
    width: 14px;
    height: 14px;
    pointer-events: none;
  }
  &::before {
    top: -1px;
    left: -1px;
    border-top: 2px solid @cyan;
    border-left: 2px solid @cyan;
    border-top-left-radius: 10px;
  }
  &::after {
    right: -1px;
    bottom: -1px;
    border-right: 2px solid @cyan;
    border-bottom: 2px solid @cyan;
    border-bottom-right-radius: 10px;
  }
}
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-bottom: 14px;
}
.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: bold;
  color: #4fd2e8;
}
.step {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: linear-gradient(135deg, @blue, @cyan);
  color: #fff;
  font-size: 12px;
  box-shadow: 0 0 8px rgba(41, 225, 255, 0.6);
}
.panel-tip {
  font-size: 12px;
  color: @text3;
}
.count-badge {
  padding: 0 8px;
  border-radius: 999px;
  background: rgba(41, 225, 255, 0.15);
  color: @cyan;
  font-size: 12px;
  font-weight: normal;
  line-height: 20px;
}

/* ---------- 输入 ---------- */
.input-wrap {
  border-radius: 10px;
  border: 1px solid rgba(82, 162, 228, 0.35);
  background: rgba(3, 12, 32, 0.6);
  transition: border-color 0.2s, box-shadow 0.2s;

  &.focused {
    border-color: @cyan;
    box-shadow: 0 0 0 3px rgba(41, 225, 255, 0.12);
  }
}
.symptom-input {
  display: block;
  width: 100%;
  min-height: 150px;
  padding: 12px 14px 4px;
  border: none;
  outline: none;
  background: transparent;
  color: @text;
  font-size: 14px;
  line-height: 1.7;
  font-family: inherit;
  resize: vertical;

  &::placeholder {
    color: #5d7699;
  }
}
.input-footer {
  display: flex;
  justify-content: space-between;
  padding: 4px 12px 8px;
  font-size: 12px;
  color: @text3;
}
.field-label {
  margin: 16px 0 8px;
  font-size: 13px;
  color: @text2;

  span {
    margin-left: 6px;
    font-size: 12px;
    color: @text3;
  }
}
.symptom-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.symptom-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(41, 225, 255, 0.35);
  background: rgba(41, 225, 255, 0.05);
  color: #8fe9f7;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s;

  &:hover {
    border-color: @cyan;
    background: rgba(41, 225, 255, 0.14);
  }
  &.active {
    border-color: @cyan;
    background: rgba(41, 225, 255, 0.22);
    color: #fff;
  }
}
.tag-check {
  font-size: 11px;
  color: @cyan;
}
.smart-tips {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 8px;
  border-left: 3px solid #f6bd16;
  background: rgba(246, 189, 22, 0.07);

  ul {
    margin: 0;
    padding-left: 18px;
    font-size: 13px;
    line-height: 1.7;
    color: #e9dcb4;
  }
}
.smart-tips-title {
  margin-bottom: 4px;
  font-size: 13px;
  font-weight: bold;
  color: #f6bd16;
}
.actions {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}

/* ---------- 按钮 ---------- */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-width: 88px;
  height: 40px;
  padding: 0 18px;
  border: 1px solid transparent;
  border-radius: 999px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;

  &:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
  &.primary {
    background: linear-gradient(90deg, @blue, @cyan);
    color: #fff;
    font-weight: bold;
    letter-spacing: 2px;
    box-shadow: 0 0 14px rgba(41, 225, 255, 0.35);

    &:hover:not(:disabled) {
      box-shadow: 0 0 20px rgba(41, 225, 255, 0.6);
    }
  }
  &.ghost {
    background: transparent;
    border-color: #295a9b;
    color: #7da5ff;

    &:hover:not(:disabled) {
      border-color: @cyan;
      color: #d7f4ff;
      background: rgba(41, 225, 255, 0.08);
    }
  }
}
.btn-submit {
  flex: 1;
}
.spinner {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.35);
  border-top-color: #fff;
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- 历史 ---------- */
.empty-mini {
  padding: 18px 12px;
  border-radius: 8px;
  border: 1px dashed rgba(82, 162, 228, 0.3);
  color: @text3;
  font-size: 13px;
  text-align: center;
}
.history-list {
  max-height: 248px;
  margin: 0;
  padding: 0 2px 0 0;
  list-style: none;
  overflow-y: auto;
}
.history-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;

  & + & {
    margin-top: 4px;
  }
  &:hover {
    background: rgba(41, 225, 255, 0.06);
  }
  &.active {
    border-color: rgba(41, 225, 255, 0.55);
    background: rgba(41, 225, 255, 0.1);
  }
}
.check-box {
  flex: 0 0 16px;
  height: 16px;
  border-radius: 4px;
  border: 1px solid rgba(82, 162, 228, 0.6);
  color: @cyan;
  font-size: 11px;
  line-height: 14px;
  text-align: center;

  .active & {
    border-color: @cyan;
    background: rgba(41, 225, 255, 0.2);
  }
}
.history-main {
  flex: 1;
  min-width: 0;
}
.history-top {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.history-disease {
  font-size: 14px;
  font-weight: bold;
  color: #fff;
}
.history-score {
  font-size: 12px;
  color: #ffd666;
}
.history-desc {
  margin-top: 2px;
  font-size: 12px;
  color: @text3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.history-time {
  flex: 0 0 auto;
  font-size: 12px;
  color: @text3;
  font-variant-numeric: tabular-nums;
}
.compare {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed rgba(82, 162, 228, 0.3);
}
.compare-title {
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: bold;
  color: #4fd2e8;

  span {
    margin-left: 6px;
    font-weight: normal;
    color: @text3;
  }
}
.compare-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}
.compare-card {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid rgba(41, 225, 255, 0.3);
  background: rgba(3, 12, 32, 0.6);
}
.compare-disease {
  margin-bottom: 6px;
  font-size: 15px;
  font-weight: bold;
}
.compare-meta {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  font-size: 12px;
  color: @text2;
}
.compare-desc {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: @text3;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* ---------- 得分条 ---------- */
.score-bar {
  height: 8px;
  border-radius: 999px;
  background: rgba(82, 162, 228, 0.15);
  overflow: hidden;

  i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, @blue, @cyan);
    box-shadow: 0 0 8px rgba(41, 225, 255, 0.6);
    transition: width 0.6s ease;
  }
  &.small {
    height: 5px;
  }
  &.green i {
    background: linear-gradient(90deg, #12a36b, #5ad8a6);
    box-shadow: none;
  }
}

/* ---------- 结果 ---------- */
.panel-result {
  min-height: 300px;
  display: flex;
  flex-direction: column;
}
.state-box {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 20px 12px;
  text-align: center;
}
.state-icon {
  width: 64px;
  height: 64px;
  color: #3a6aa8;
}
.state-title {
  font-size: 15px;
  color: @text;
}
.state-desc {
  font-size: 13px;
  color: @text3;
}
.guide-steps {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px 18px;
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
  font-size: 13px;
  color: @text2;

  li {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  b {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 1px solid rgba(41, 225, 255, 0.5);
    color: @cyan;
    font-size: 11px;
  }
}
.pulse-ring {
  position: relative;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  border: 2px solid rgba(41, 225, 255, 0.25);

  span {
    position: absolute;
    inset: -2px;
    border-radius: 50%;
    border: 2px solid transparent;
    border-top-color: @cyan;
    animation: spin 1s linear infinite;
  }
}
.result {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.result-card {
  padding: 16px 18px;
  border-radius: 10px;
  border: 1px solid rgba(82, 162, 228, 0.3);
  background: rgba(3, 12, 32, 0.55);

  &.primary {
    border-color: rgba(41, 225, 255, 0.5);
    background: linear-gradient(135deg, rgba(27, 103, 255, 0.16), rgba(41, 225, 255, 0.06));
  }
}
.result-label {
  font-size: 12px;
  color: @text2;
  letter-spacing: 1px;
}
.result-row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin: 6px 0 10px;
}
.result-disease {
  font-size: 32px;
  font-weight: bold;
  line-height: 1.2;
  background: linear-gradient(90deg, #ffffff, #7ff3ff);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.result-score {
  display: flex;
  align-items: baseline;
  gap: 6px;

  b {
    font-size: 26px;
    color: #ffd666;
    font-variant-numeric: tabular-nums;
  }
  span {
    font-size: 12px;
    color: @text2;
  }
}
.muted {
  color: @text3;
}
.advice {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 8px;
  background: rgba(5, 18, 49, 0.7);

  p {
    margin: 4px 0 0;
    font-size: 14px;
    line-height: 1.7;
    color: #d6e6f8;
  }
}
.advice-title {
  font-size: 12px;
  color: #9fa6ff;
}
.footnote {
  margin: 12px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: @text3;

  b {
    color: @text2;
  }
}

/* ---------- 相似病例 ---------- */
.case-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.case-item {
  border-radius: 8px;
  border: 1px solid rgba(82, 162, 228, 0.22);
  background: rgba(3, 12, 32, 0.5);
  transition: border-color 0.15s;

  & + & {
    margin-top: 8px;
  }
  &:hover,
  &.open {
    border-color: rgba(41, 225, 255, 0.55);
  }
}
.case-head {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.case-main {
  flex: 1;
  min-width: 0;
}
.case-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 10px;
}
.case-disease {
  font-size: 14px;
  font-weight: bold;
  color: #fff;
}
.case-meta {
  font-size: 12px;
  color: @text2;
}
.case-symptom {
  margin-top: 4px;
  font-size: 12px;
  color: @text3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.case-sim {
  flex: 0 0 76px;
  text-align: right;

  b {
    font-size: 16px;
    color: #5ad8a6;
  }
  span {
    margin-left: 4px;
    font-size: 11px;
    color: @text3;
  }
  .score-bar {
    margin-top: 4px;
  }
}
.case-arrow {
  flex: 0 0 auto;
  font-size: 20px;
  color: @text3;
  transition: transform 0.2s;

  .open & {
    transform: rotate(90deg);
    color: @cyan;
  }
}
.case-detail {
  padding: 0 12px 12px;
  font-size: 13px;
}
.detail-grid {
  display: grid;
  grid-template-columns: 44px minmax(0, 1fr) 44px minmax(0, 1fr);
  gap: 6px 10px;
  padding: 10px 12px;
  border-radius: 6px;
  background: rgba(5, 18, 49, 0.7);

  > span:nth-child(odd) {
    color: @text3;
  }
  a {
    color: #52a2e4;
    text-decoration: none;

    &:hover {
      text-decoration: underline;
    }
  }
}
.detail-content {
  margin-top: 8px;
  line-height: 1.7;
  color: #c9dcf2;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s;
}
.fade-enter,
.fade-leave-to {
  opacity: 0;
}

/* ---------- 响应式 ---------- */
/* 大屏（1680+）：适当放大，减少下方留白 */
@media (min-width: 1680px) {
  .pred-grid,
  .col {
    gap: 22px;
  }
  .panel {
    padding: 20px 22px 22px;
  }
  .symptom-input {
    min-height: 210px;
    font-size: 15px;
  }
  .panel-result {
    min-height: 360px;
  }
  .result-card {
    padding: 20px 22px;
  }
  .result-disease {
    font-size: 38px;
  }
  .result-score b {
    font-size: 30px;
  }
  .case-head {
    padding: 13px 14px;
  }
  .history-list {
    max-height: 320px;
  }
}

@media (max-width: 1100px) {
  .pred-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .disclaimer {
    max-width: none;
    border-radius: 10px;
  }
}

@media (max-width: 640px) {
  .page-title {
    font-size: 20px;
  }
  .page-logo {
    width: 38px;
    height: 38px;
  }
  .panel {
    padding: 14px 12px 14px;
  }
  .result-disease {
    font-size: 26px;
  }
  .result-score b {
    font-size: 22px;
  }
  .history-time {
    display: none;
  }
  .detail-grid {
    grid-template-columns: 44px minmax(0, 1fr);
  }
  .case-sim {
    flex-basis: 62px;
  }
}
</style>
