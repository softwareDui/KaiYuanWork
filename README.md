# 医疗疾病数据分析大屏可视化系统

## 项目简介

本项目是一个基于Python和Vue.js的医疗疾病数据分析可视化系统，集成了数据分析、机器学习预测、报告生成和AI智能对话等功能。系统采用深蓝色科技风格UI设计，提供直观的数据可视化展示和智能的医疗咨询服务。

## 核心功能

### 1. 数据可视化大屏
- 实时展示医疗数据统计信息
- 疾病分布地图可视化
- 多维度数据图表展示（饼图、柱状图、折线图等）
- 动态数据更新和交互

### 2. 疾病预测分析
- 基于机器学习的疾病预测模型
- 支持多种算法（随机森林、SVM、神经网络等）
- 预测结果可视化展示
- 模型性能评估指标

### 3. 数据管理
- 医疗数据表格展示
- 数据筛选和排序功能
- 数据导入导出
- 数据统计分析

### 4. 报告生成
- 自动生成数据分析报告
- 支持多种报告格式
- 可定制报告模板
- 报告下载和打印

### 5. AI医疗助手
- **多对话管理**：支持创建、切换、重命名、删除多个对话
- **智能问答**：基于DeepSeek大模型的医疗咨询服务
- **快速咨询**：提供常见医疗问题快速入口
- **Markdown支持**：AI回复支持富文本格式显示
- **数据持久化**：对话历史自动保存，支持30天内查看

## 技术栈

### 后端技术
- **Python 3.12**
- **Flask**: Web框架
- **Flask-SocketIO**: WebSocket通信
- **SQLAlchemy**: ORM数据库操作
- **Pandas**: 数据处理和分析
- **Scikit-learn**: 机器学习算法
- **OpenAI SDK**: 集成DeepSeek API
- **NumPy**: 数值计算

### 前端技术
- **Vue.js 2.x**: 前端框架
- **Vue Router**: 路由管理
- **Element UI**: UI组件库
- **ECharts**: 数据可视化图表
- **Socket.IO Client**: WebSocket客户端
- **Marked**: Markdown解析
- **Axios**: HTTP请求

### 数据库
- **MySQL 5.7+ / 8.0+**：作为病例数据和爬虫数据的主存储（`medicalinfo` 数据库）
- **SQLite (`data/data.db`)**：历史示例 / 轻量级测试（可选，不再作为主数据源）

## 项目结构

```
基于python医疗疾病数据分析大屏可视化系统/
│
├── app.py                       # Flask 启动入口
├── medical_app/                 # 应用工厂与 HTTP 业务模块
│   ├── analytics.py             # 大屏和分组统计
│   ├── prediction.py            # 模型加载与预测接口
│   ├── data/                    # 病例导入、采集来源与版本管理
│   └── reports/                 # 模板、报告内容与文件渲染
├── websocket_chat.py            # WebSocket 服务（AI 医疗助手，对接 DeepSeek）
├── requirements.txt             # Python 依赖包
├── .env                         # 环境配置文件（DeepSeek & 数据库等）
├── medicalinfo.sql              # MySQL 初始化脚本（病例数据表结构和示例数据）
├── .env.example                # 团队共享的环境变量模板
│
├── spiders/                     # 爬虫与定时任务模块
│   ├── spiderMain.py            # 爬虫主程序（按疾病爬取病例）
│   ├── spiderDetail.py          # 详情页解析
│   ├── data_sync_manager.py     # CSV -> MySQL 数据同步
│   ├── model_trainer.py         # 定时训练 / 评估模型
│   ├── start_scheduler.py       # 定时任务统一入口（APScheduler）
│   └── ...
│
├── utils/                       # 工具模块
│   ├── __init__.py
│   ├── db_config.py             # 统一数据库配置（从 .env 读取 DB_*）
│   ├── query.py                 # 通用 MySQL 查询封装
│   └── ...
│
├── machine/                     # 机器学习 / AI 模块
│   ├── __init__.py
│   ├── tree.py                  # BERT 模型与相似病例检索（MedicalAI）
│   └── ...
│
└── front-end-template-1-master/  # Vue前端项目
    ├── package.json              # 前端依赖配置
    ├── vue.config.js            # Vue配置
    │
    ├── public/                  # 静态资源
    │   └── index.html
    │
    └── src/                     # 源代码
        ├── main.js              # 入口文件
        ├── App.vue              # 根组件
        │
        ├── router/              # 路由配置
        │   └── index.js
        │
        ├── views/               # 页面组件
        │   ├── Index.vue        # 首页大屏
        │   ├── Pred.vue         # 疾病预测
        │   ├── TableData.vue    # 数据管理
        │   ├── Report.vue       # 报告生成
        │   └── AiChat.vue       # AI医疗助手
        │
        ├── components/          # 公共组件
        │   ├── Header.vue       # 导航栏
        │   └── ...
        │
        └── assets/              # 静态资源
            ├── css/
            ├── images/
            └── ...
```

## 安装部署

以下步骤以 Windows PowerShell 和 VS Code 为例。团队统一使用 Python 3.12、Node.js 24 和 MySQL 8.0。Python 和 Node.js 的安装位置由每位成员自行选择。疾病预测权重通过 Git LFS 下载。

### 1. 拉取代码和模型

在安装 Git LFS 后，从 GitHub 复制团队仓库的 HTTPS 地址，并替换下面的占位符。

```powershell
git lfs install
git clone <团队仓库地址>
cd <仓库目录>
git lfs pull
git lfs ls-files
```

`machine/medical_model.pth` 和 `machine/bert-base-chinese/model.safetensors` 应各有约 400 MB。`git lfs ls-files` 中两项都应标记为 `*`。若权重仍是几行文本，请确认当前账号有仓库访问权限，并检查团队仓库是否已上传 LFS 对象。

### 2. 安装 Python 和前端依赖

在仓库根目录执行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check

Push-Location .\front-end-template-1-master
npm.cmd ci
Pop-Location
```

在 VS Code 中使用 `Python: Select Interpreter` 选择仓库内的 `.venv\Scripts\python.exe`。下面的命令直接调用该解释器，可在 PowerShell 中执行。

### 3. 创建本地配置和数据库

首次配置时，在仓库根目录执行 `Copy-Item .env.example .env`。打开 `.env` 并填写本机 MySQL 的 `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD` 和 `DB_NAME`。MySQL 账号需要能读写项目数据库，并能创建应用使用的数据管理表和报告模板表。需要测试 AI 对话时，填写自己的 `DEEPSEEK_API_KEY`。

启动 MySQL。在仓库根目录登录 MySQL 客户端，`-u` 后填写可创建数据库的账号，`-p` 会在终端提示输入密码。

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p
```

在 MySQL 提示符执行以下命令。仅对新建的空数据库执行 `SOURCE`，因为初始化 SQL 会重建已有的 `cases` 表。若自定义了 `DB_NAME`，同步调整下面的库名。

```sql
CREATE DATABASE IF NOT EXISTS medicalinfo CHARACTER SET utf8mb4;
USE medicalinfo;
SOURCE medicalinfo.sql;
SELECT COUNT(*) FROM cases;
EXIT;
```

默认示例库应包含 345 条病例。

#### 3.1 数据模型升级（已有数据库必须执行）

当前版本为 `cases` 表新增了 `published_at`、`year_known`、`crawled_at`、`source`、`is_mock`、`content_hash` 六个字段，并创建 `import_batches` 表。**已导入过数据的数据库必须先执行迁移**，否则统计与报告接口会因缺列报错：

```powershell
.\.venv\Scripts\python.exe scripts\migrate_v2.py
```

脚本可重复执行（幂等），会回填内容指纹、标记"仅月日"记录的年份未知状态，并输出重复分组数。历史记录若只有月日（如 `01.09`），保留原值并记 `year_known = 0`，不参与日期范围筛选。

### 4. 在 VS Code 中启动

在仓库根目录打开三个 PowerShell 终端，每个终端分别运行下面的一组命令。

```powershell
.\.venv\Scripts\python.exe app.py
```

```powershell
.\.venv\Scripts\python.exe websocket_chat.py
```

```powershell
cd .\front-end-template-1-master
$env:NODE_OPTIONS = '--openssl-legacy-provider'
npm.cmd run serve -- --host 127.0.0.1 --port 8080
```

访问 [大屏首页](http://127.0.0.1:8080/) 和 [AI 医疗助手](http://127.0.0.1:8080/ai-chat)。Flask API 使用 5000 端口，对话 WebSocket 使用 5001 端口。Flask 首次启动时会加载权重并计算病例向量，看到 `Running on http://127.0.0.1:5000` 后即可请求接口。

### 手动和自动采集

在项目根目录的独立终端运行采集调度器。第一次启动 API 或调度器会创建配置、批次和来源映射表，并将旧快照的正文字段扩容。启用采集前应已执行上面的病例字段迁移。调度器与 Web 服务可以分别重启。

```powershell
.\.venv\Scripts\python.exe -m spiders.start_scheduler --action start --collection-only
```

- 数据管理 → 数据源管理中可以勾选病种、选择 5、10 或 30 分钟并保存。新选病种在下一次调度检查时即可开始，调度器依次处理到期任务。关闭实时或取消勾选后，正在执行的实时任务处理完当前页后退出。
- “每日 01:00 补采”拥有独立开关，沿用原项目的凌晨采集计划。要切换为纯手动，关闭实时和每日两个开关后保存。“停用”会取消该病种的实时选择并阻止所有入口启动新任务。
- 手动按钮直接调用 HTTP 服务，可在调度器离线时执行。来源要求验证或返回无法识别的列表时，页面显示失败原因；此前成功提交的页仍有效。
- 大屏、病例表、统计和分组对比订阅已提交的数据版本；报告草稿在数据变更后提示重新生成。Vue 开发代理同时转发 `/api` 和 `/case-events`，自定义后端地址可用 `MEDICAL_API_TARGET`。
- `--collection-only` 只运行采集相关任务。完整调度可继续运行原有模型维护任务；仅在确实需要导入旧中间文件时加 `--sync-legacy-csv`。

**模块分工。** `medical_app/collection/haodf.py` 将网页适配成规范的列表字段和详情正文；`service.py` 负责手动、实时和每日采集的共同流程，网络访问与写入事务分开；`repository.py` 通过稳定的病程编号识别病例并保留栏目关联。历史链接对应多条记录时标为待核对。调度层读取数据库中的选择、心跳及检查时间；通知层观察已提交的版本，浏览器重连后可追上最新版本。

开发测试使用 `python -m unittest discover -s tests`。设置 `COLLECTION_DB_TEST=1` 可运行 MySQL 集成测试，需要创建独立测试库的权限。测试仅复制病例表结构，使用构造的网页采集结果；结束时清理本次创建的测试库。


### 仓库维护

提交 `.env.example`、`requirements.txt`、`package-lock.json`、`medicalinfo.sql` 和模型文件。`.gitignore` 会忽略本机密钥和依赖目录。首次上传模型前，执行 `git lfs install` 并检查两个权重文件是否都体现在 `git lfs ls-files` 中。模型入库后，使用一个干净的克隆检查 LFS 下载和上述启动步骤。

## 统计口径与新增功能

### 口径约定

- 大屏、分组对比、数据质量与报告统一通过 `utils/stats.py` 取数，不再由前端自行聚合；
- "各年龄段记录构成比""男女性别记录构成比"的分母分别为年龄可解析记录数、全部记录数；口径与缺失数可通过 `GET /stats/overview` 核对，页面不再展示小字注释；
- "病种构成"使用雷达图展示各病种记录数，悬停可查看条数与占比；
- 身高、体重各自按有效记录数求均值，两者不必同时存在；
- 系统只提供"病例构成比"，不提供患病率：在线问诊样本属于自选择样本，非概率抽样；
- 年份未知的记录（历史数据只有月日）在"全部数据"模式下计入，在"指定日期范围"模式下排除，报告会写明条数。

### 新增页面与接口

| 功能 | 入口 / 接口 | 说明 |
|---|---|---|
| 病例分组对比 | `/group-compare` | A/B 两组按病种、科室、医院、性别对比记录数与组内占比，可点击下钻到病例明细 |
| 数据质量 | 数据管理页统计卡片 + `GET /stats/quality` | 疑似重复分组、年份未知、模拟数据、字段缺失率 |
| 导入预检 | 数据管理页上传时自动触发 + `POST /data/import/precheck` | 只分析不写库，返回预计新增/跳过/失败数与问题行 |
| 统一总览 | `GET /stats/overview` | 可直接核对大屏各项指标 |
| 分组明细 | `POST /stats/groupCases` | 保留组别与类别条件的下钻查询 |
| 报告日期模式 | 报告生成页"全部数据 / 指定日期范围" | 全部数据会纳入年份未知记录并标注 |

### 导入与采集规则

- 导入按 `content_hash`（详情链接 + 内容）去重，重复行跳过而不是整批失败；
- 每次导入写入 `import_batches`，记录读取、新增、跳过、失败条数；
- 爬虫抓取失败时写入 `spiders/failure_log.jsonl`，模拟数据只写入 `mock_preview.csv`，不进入正式导入链路；
- 数据源状态页的"记录数"以库内真实数据为准，并单独显示模拟数据条数。

## 使用说明
### 系统导航
1. **首页** - 数据可视化大屏，展示关键医疗数据指标
2. **数据预测** - 使用机器学习模型进行疾病预测分析
3. **数据管理** - 查看和管理医疗数据记录
4. **报告生成** - 生成数据分析报告
5. **AI医疗助手** - 智能医疗咨询对话

### AI医疗助手使用指南

#### 基本操作
- **新建对话**：点击左侧"新建对话"按钮开始新的咨询
- **切换对话**：点击左侧对话列表切换历史对话
- **发送消息**：输入问题后按Enter发送，Shift+Enter换行
- **快速提问**：点击快速问题卡片直接开始对话

#### 对话管理
- **重命名**：鼠标悬停在对话上，点击编辑图标修改标题
- **删除**：点击删除图标移除不需要的对话
- **自动保存**：所有对话自动保存30天

#### 支持的咨询类型
- 症状分析和初步诊断建议
- 用药指导和注意事项
- 体检报告解读
- 疾病预防和健康管理
- 医疗常识科普

## 配置说明

### AI 助手数据分析

助手支持查询系统统计、连续筛选、两组比较，以及从大屏/变化追踪页发起解释。一个会话保存一份独立上下文，侧栏与完整聊天页共用会话。已有数据库先备份，再执行 `.\.venv\Scripts\python.exe scripts\migrate_assistant.py` 增量升级，不重新导入初始化 SQL。

接口、设计模式、会话协议、迁移恢复和测试方法见 [AI 助手数据分析开发说明](docs/assistant-data-analysis.md)。

本地配置来自项目根目录的 `.env`。数据库连接由 `utils/db_config.py` 统一读取。可参照 [安装部署](#安装部署) 创建示例数据库并填入自己的 DeepSeek Key。

## 常见问题

### Q1: AI助手连接失败？
- 检查WebSocket服务是否正常启动（端口5001）
- 确认DeepSeek API Key配置正确
- 检查网络连接是否正常

### Q2: 依赖安装失败？

确认 `py -3.12 --version` 和 `node --version` 输出与安装步骤中的版本一致。Python 依赖使用仓库内的 `.venv` 安装，前端依赖在 `front-end-template-1-master` 中通过 `npm.cmd ci` 安装。若 `mysql` 命令找不到，可使用 MySQL 安装目录 `bin` 下的 `mysql.exe`。

### Q3: 数据可视化不显示？
- 检查后端API服务是否正常（端口5000）
- 查看浏览器控制台是否有错误信息
- 确认数据库中有数据

### Q4: 聊天记录丢失？
- 聊天记录保存在浏览器localStorage中
- 清除浏览器数据会导致记录丢失
- 系统自动保留30天内的对话

## 开发说明

### 后端体系结构与分工

Vue 通过原有 HTTP 接口访问 Flask，通过 Socket.IO 连接独立的对话服务。HTTP 服务采用模块化单体。应用工厂 `medical_app.create_app()` 注册业务蓝图，并在启动时装配预测引擎和爬虫调度器。

```mermaid
flowchart LR
    Vue -->|HTTP| API[Flask 业务蓝图]
    Vue -->|Socket.IO| Chat[websocket_chat.py]
    API --> Analytics[大屏与分组统计]
    API --> Cases[病例导入、来源与版本]
    API --> Model[预测与相似检索]
    API --> Reports[模板与报告]
    Analytics --> Stats[utils.stats]
    Cases --> Spider[爬虫调度器]
    Model --> BERT[MedicalAI]
    Reports -->|相似病例区块| BERT
    Reports --> Render[导出格式策略]
    Stats --> DB[(MySQL)]
    Cases --> DB
    Reports --> DB
    Chat --> LLM[DeepSeek]
```

以下业务模块路径均相对 `medical_app/`，或按注明的项目根路径定位。

| 开发任务 | 修改位置与约定 |
|---|---|
| 增加大屏指标或分组维度 | 在项目根目录的 `utils/stats.py` 实现计算，在 `analytics.py` 暴露接口。旧版大屏行数组由接口层适配。 |
| 调整病例导入 | `data/cases.py` 处理 HTTP 请求。`data/imports.py` 共用文件解析和预检规则，正式导入在一个事务中写入病例、快照与批次。 |
| 增加数据源或修改版本管理 | 来源操作在 `data/sources.py`，调度器通过应用工厂装配。版本查询和回滚在 `data/versions.py`，快照写入由 `data/snapshots.py` 复用调用方的事务。 |
| 更换预测模型 | 装配提供 `predict(text)` 的引擎，返回 `prediction` 和 `similar_cases`。预测接口和相似病例报告共享该实例。 |
| 扩展报告 | `reports/content.py` 负责筛选、指标和内容区块。`reports/exporters.py` 采用策略模式，每个渲染函数接收 `ReportExport` 并返回已定位到开头的内存文件。在 `EXPORT_FORMATS` 中登记格式、文件名及 MIME 类型。 |

病例导入的协作顺序如下，事务由导入服务提交或回滚。

```mermaid
sequenceDiagram
    participant UI as 数据管理页
    participant API as 病例接口
    participant S as 导入服务
    participant DB as MySQL
    UI->>API: POST /data/import/precheck
    API->>S: 解析文件并预检
    S->>DB: 查询已有病例指纹
    S-->>API: 预计新增数和问题行
    API-->>UI: 返回预检结果
    UI->>API: POST /data/import
    API->>S: 重新校验并提交批次
    S->>DB: 有新增时写病例和快照，记录批次
    alt 写入成功
        S->>DB: 提交事务
        API-->>UI: 批次编号和实际新增数
    else 写入失败
        S->>DB: 回滚事务
        API-->>UI: 返回导入错误
    end
```

新增 HTTP 接口时优先加入对应业务蓝图。新增独立业务域时，在应用工厂注册蓝图。前端页面和导航分别放在 Vue 项目的 `src/views/` 与 `src/router/`。组员可通过 `create_app(initialize=False)` 创建测试应用，跳过迁移检查、模型加载和爬虫初始化。使用 `python -m unittest discover -s tests` 运行模块协作测试。

### 数据格式
- API响应格式：JSON
- 时间格式：ISO 8601
- 编码：UTF-8

### 代码规范
- Python: PEP 8
- JavaScript: ESLint
- Vue: Vue Style Guide

## 注意事项

1. **数据安全**：生产环境部署时请更换所有默认密钥
2. **API限制**：DeepSeek API有调用频率限制，请合理使用
3. **浏览器兼容**：建议使用Chrome、Firefox、Edge等现代浏览器
4. **数据备份**：定期备份数据库和重要配置文件

## 许可证

本项目仅供学习和研究使用，不得用于商业目的。

## 联系方式

如有问题或建议，请通过以下方式联系：
- 项目Issues
- 邮箱：[联系邮箱]

## 更新日志

### v1.0.0 (2024-12)
- ✅ 基础功能实现
- ✅ 数据可视化大屏
- ✅ 机器学习预测模块
- ✅ AI医疗助手集成
- ✅ 多对话管理功能
- ✅ Markdown渲染支持
- ✅ 响应式设计优化

---

**声明**：本系统提供的医疗建议仅供参考，不能替代专业医生的诊断和治疗。如有健康问题，请及时就医。


数据库结构由 Flyway 管理，启动前运行 `python scripts/migrate_assistant.py`；配置 `FLYWAY_EXECUTABLE` 或将官方 Flyway CLI 加入 PATH。升级前先备份原 medicalinfo，禁止重导初始化 SQL 覆盖已有数据。工作区支持会话搜索定位、置顶、收藏、分页、批量删除及停止生成，详细协议见 docs/assistant-data-analysis.md。
