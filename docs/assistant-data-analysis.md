# AI 助手数据分析接口与开发说明

## 功能与体系结构

助手支持直接询问系统统计，也支持从大屏、变化追踪页携带已成功渲染的数据范围进入侧栏。侧栏和完整聊天页共用 `AssistantPanel.vue`、`api/assistant.js`，保留原有深蓝聊天样式。

一个会话保存一份当前分析上下文。每条已完成回答保留自己的统计证据，因此切换人群或刷新到新版本后，旧回答仍可核对。请求编号仅用于去重与结果分发，不创建额外会话。

| 模块 | 职责与模式 |
| --- | --- |
| `medical_app/assistant/analysis.py` | 统计门面，复用现有统计和追踪引擎 |
| `medical_app/assistant/snapshots.py` | 快照适配器，在一个读事务内确定版本并读取快照 |
| `medical_app/assistant/conversations.py` | 会话仓储，持久化上下文、提问与回答 |
| `assistant_chat/tools.py` | 查询策略注册表与固定 HTTP 适配器 |
| `assistant_chat/model.py` | DeepSeek 适配器，隔离 SDK |
| `assistant_chat/service.py` | 工具调用编排、状态转换、统计摘要降级 |
| `websocket_chat.py` | Socket.IO 传输入口，不实现统计、不按连接保存历史 |

统计接口不依赖大模型。对话服务通过固定的 Flask 地址查询数据，不让模型运行 SQL 或选择任意 URL。只将汇总数据传给模型，不发送病例正文、医生姓名或原始详情链接。

## 数据库增量迁移

本机 `.env` 使用 `DB_NAME=medicalinfo`。迁移前使用 MySQL 的 `mysqldump --single-transaction` 备份该库，备份留在本机，不提交仓库。

```powershell
.\.venv\Scripts\python.exe scripts\migrate_assistant.py
```

脚本幂等补齐病例统计字段、追踪结构、数据管理结构及以下两张表，不删除病例或重新导入 `medicalinfo.sql`，并核对升级前后病例数量：

- `assistant_conversations`：会话编号、浏览器归属、标题、唯一的当前分析上下文、创建及更新时间。
- `assistant_turns`：会话编号、请求编号、问题指纹、问题、处理状态、回答及统计证据。会话编号与请求编号的组合唯一。

恢复代码时可保留新增表；不需要删除现有病例字段。若确需移除助手历史，先另行备份会话表，再依次删除 `assistant_turns`、`assistant_conversations`。整库备份只在确认可以覆盖当前数据时用于恢复。

旧版浏览器聊天记录在首次发现服务器没有会话时迁移；原 localStorage 记录保留。浏览器通过 HttpOnly、SameSite=Lax Cookie 标识本机使用者，服务端存储其哈希。不同浏览器无法访问彼此会话。该标识不代表项目已建立账号登录系统。

## 查询接口

以下为 Flask 路径，浏览器经现有代理访问时前置 `/api`。成功响应统一为 `{code:200,message:"success",data:...}`；错误同时使用实际 HTTP 状态码和 `{code,message,error:{type,message}}`。

| 模型工具 | HTTP 接口 | 参数 |
| --- | --- | --- |
| `get_analysis_options` | `GET /assistant/options` | 可选 `versionId`，返回真实病种、科室、医院和支持的查询类型 |
| `list_data_versions` | `GET /assistant/versions` | 返回真实版本、提交说明及当前版本编号 |
| `query_statistics` | `POST /assistant/statistics` | `versionId`、完整 `filters`、`topic`、`topN`、`includeTies`、可选 `targetDisease` |
| `compare_groups` | `POST /assistant/group-comparisons` | `versionId`、`baseFilters`、`dimension`、两组 `groups`、`topN` |
| `explain_changes` | `POST /assistant/change-analyses` | `fromVersionId`、`toVersionId`、`filters`、`targetDisease`、`metric`、可选 `operationKey` |

### 统一筛选

支持 `gender`、`disease`、`department`、`hospital`、`ageBand`、`time` 字符串数组，以及包含边界的 `ageMin`、`ageMax`。空数组表示不限。`ageBand` 示例为 `0-10`（0—9岁）、`60+`；`time` 是库内已有的就诊月日值，不推断年份。不提供“最近一个月”等相对日期查询。

查询接口接受完整有效条件。模型工具接受对当前会话的 `filters` 更新，省略字段保留原值，空数组/null 清除相应字段，`resetFilters:true` 清除全部筛选。会话服务合并完成后调用接口，失败时保留原上下文。`useLatest:true` 仅在用户明确更新数据时使用。

### 统计示例

```json
{
  "versionId": 1,
  "filters": {"gender": ["女"]},
  "topic": "disease",
  "topN": 5,
  "includeTies": true
}
```

`topic` 支持 `overview/disease/age/gender/department/hospital/body`。响应 `data` 包含：

- `context`：实际 `versionId`、`latestVersionId`、规范化 `filters`、`filterText`、`source:live`。
- `result`：主题、总样本数，以及相关统计字段。
- `actions`：由后端生成的核对入口，模型不生成链接。

分类统计的 `items` 返回 `name/count/sharePct/rank`；`denominator` 始终为完整筛选范围的相应有效分母，`isTruncated` 标明是否只展示部分类别。`targetDisease` 只选择解释对象，不缩小占比分母。排行保留边界并列项；年龄使用有效年龄作分母；身高和体重各自返回有效样本数；不可计算比例返回 null。

### 分组比较示例

```json
{
  "versionId": 1,
  "baseFilters": {"ageMin": 60},
  "dimension": "disease",
  "groups": [
    {"label": "女性", "filters": {"gender": ["女"]}},
    {"label": "男性", "filters": {"gender": ["男"]}}
  ]
}
```

两组使用同一个快照。组条件覆盖公共条件的同名字段，返回每组最终筛选、样本量和类别数量/组内占比。`differences` 的数量差、百分点差方向固定为 **B − A**；任一组分母为零时百分点差为 null。支持病种、性别、科室、医院维度。

### 版本变化

必须指定真实存在且顺序正确的起止版本，不能自动回退到最新版本。`targetDisease` 与分母筛选分开；`operationKey` 必须属于区间。返回前后分子/分母/占比、批次贡献、历史未归属差额、警告和下钻动作。

同一个版本可用于解释当前基线，`hasComparison:false`，不生成上升下降原因。批次影响按提交顺序计算；贡献合计与端点差额核对。来源未记录的差额不当作已查明批次。动作携带版本、完整筛选、批次和 `numerator/denominator` 明细范围，追踪页负责恢复并展开批次。演练沙盒只展示既有本地说明，不调用真实助手接口。

主要错误：`INVALID_ARGUMENT`、`INVALID_FILTER`（422/400）、`VERSION_NOT_FOUND`（404）、`INVALID_VERSION_RANGE`（422）、`OPERATION_OUT_OF_RANGE`（422）、`DATA_SERVICE_UNAVAILABLE`（503）。零条样本是成功结果。

## 会话与 Socket.IO

- `GET/POST /assistant/conversations`：列出/创建当前浏览器的会话；创建时可带已渲染图表的 `context`。
- `GET /assistant/conversations/{id}`：恢复上下文和最近40轮消息，旧记录通过消息分页接口加载。
- `PATCH /assistant/conversations/{id}`：修改标题、置顶或收藏，不改变最近聊天时间。
- `DELETE /assistant/conversations/{id}`：删除本会话与其聊天记录。

先经 HTTP 初始化浏览器 Cookie，再连接 `http://127.0.0.1:5001/ws/chat`，沿用 Socket.IO 的 `message`、`response` 事件。

```json
{
  "conversationId": "服务器生成的会话编号",
  "requestId": "本次问题的唯一编号",
  "content": "只看女性呢？"
}
```

成功响应返回相同的编号，以及 `content/context/evidence/answerMode`。`answerMode:model` 为模型说明，`summary` 为真实统计摘要，`history` 为导入的旧聊天文字。前端按会话与请求定位结果，不依赖当前选中的会话。

同编号同问题重试复用已完成回答；同编号不同问题返回 `REQUEST_CONFLICT`。每会话同一时间处理一个问题，其他会话互不影响。断线不删除记录；前端恢复持久化消息。处理异常标记失败，超过5分钟未结束的请求允许原编号重试。

## 启动与验证

沿用 README 的三个服务。对话服务通过 `ASSISTANT_API_URL` 查询 Flask，默认 `http://127.0.0.1:5000`；模型适配器使用本机 `DEEPSEEK_API_KEY`，可用 `DEEPSEEK_MODEL` 覆盖默认模型名称。密钥不进入浏览器或仓库。

```powershell
.\.venv\Scripts\python.exe -m pip check
$env:COLLECTION_DB_TEST = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests
Remove-Item Env:COLLECTION_DB_TEST
Push-Location front-end-template-1-master
npm.cmd run build
Pop-Location
```

集成测试自动建立并清理独立 `test_assistant_*` 数据库，不向原库写测试病例。覆盖排行并列、零分母、年龄缺失、组间比较、版本/批次校验、分子分母归因、浏览器隔离、持久化恢复、重复请求、失败重试和旧聊天迁移。

浏览器检查大屏解释入口、侧栏与完整会话切换、两会话隔离、刷新恢复、批次跳转，以及390px窄屏的输入框和横向溢出。真实模型检查“病种排行 → 只看女性 → 与男性比较 → 恢复全部病例”，每轮核对工具证据。确定性工具测试与真实模型回答质量分别验收。

### 本次验证记录

- 34项单元与隔离 MySQL 集成测试全部通过，`pip check` 和前端构建通过。
- 实际 DeepSeek 工具调用完成连续筛选、男女比较和恢复全部；断线重连后恢复女性范围，另一个会话保持全部病例；同请求重放未新增重复消息。
- 原库当前只有基线版本。多批次分子/分母归因以固定测试数据验证；浏览器用演练沙盒验证版本、批次与明细范围的深链接恢复，不向真实病例库制造测试变更。
- 桌面与390px移动视口检查通过，侧栏及完整聊天页输入框可见，页面无横向溢出。浏览器存在既有的 unload 权限策略提示；构建保留既有资源体积提醒。
- 将升级前备份恢复到独立临时库核对，345条病例的编号及14个原业务字段完全一致。
- 生产依赖审计报告15项问题（低3、中5、高6、严重1），对应路径均已存在于原锁文件；新增 DOMPurify 没有审计命中。本次不扩展为原框架与其他依赖的升级任务。


### 图表卡片、追问与版本更新

- 追踪页的解释入口位于前后对照区域；每个批次行可单独发起并携带该行 operationKey。大屏病种选项和指标卡也提供解释入口，加载新筛选时禁用，参数来自最后成功渲染的响应。
- 同一轮打开的图表会话继续追加卡片；切换图表范围以新请求的 entryContext 传入，通过 POST /assistant/contexts 重新校验快照、筛选和版本。正在分析时串行排队，每张已完成卡片保留自己的范围与样本数。
- Socket 消息可携带 replyTo: {requestId, evidenceIndex, refreshLatest?}。服务器从该会话已保存的回答中取得卡片，检查归属和索引，不接受客户端覆盖旧卡片数据。追问恢复该卡片范围；refreshLatest=true 保留起点、更新终点并新增回答，旧卡片不改写。
- 请求指纹包含问题、卡片引用或图表范围，重试须沿用原内容。数据库增量加入 assistant_turns.reply_to 和 entry_context 两个可空 JSON 字段，不改动病例字段。
- 变化卡片依次展示摘要、前后数值、前三个贡献批次及其余合计、证据限制。已选批次优先展示；其余占比贡献使用未四舍五入的数值求和。查看对应批次恢复同一区间并展开批次；核对分母直接选中该批次的分母脱敏明细。
- 沙盒抽屉显示“演示数据 · 本地说明”，使用独立演示汇总，不请求真实会话或模型；所有跳转携带 sandbox=1。
- 每张真实卡片检查最新版本，显示“已有新版本”和“按新版本重新解释”；核对中的卡片与跳转区间仍保持原值。

补充验证：`npm run test:assistant` 覆盖成功响应范围冻结、基线与沙盒跳转。后端增加旧卡片引用、新图表范围、归属检查、请求指纹、贡献合计和更新版本的测试。

本轮实测：同一图表会话分别保留全库345条与60岁以上51条的卡片；追问全库旧卡片时，DeepSeek说明与新证据均回到感冒60条/分母345条。390px沙盒抽屉无页面横向溢出，贡献表在卡片内横向滚动。五项前端测试包含同会话排队与冻结请求范围；新版本切换采用受控工具测试验证，真实库仍只保留基线版本。


## 当前会话工作区与 Flyway

结构变更统一由 Flyway 13.13.0 管理。安装官方 Windows CLI，将 `FLYWAY_EXECUTABLE` 指向 flyway.cmd，或加入 PATH；本机工具在被 Git 忽略的 `.vscode/tools/`。命令 `python scripts/migrate_assistant.py` 从本机 `.env` 读取连接配置，通过环境变量传递密码，不写入仓库。禁止 clean，禁止自动接受未知结构。依据 `db/baseline.json` 核对已有表后，完整原库标记 V1 基线并执行 V2；空库执行 V1、V2。现有旧结构不匹配时停止，不能用基线掩盖差异。V1 不包含病例或聊天数据。已执行 SQL 不得修改，后续新增 V3 等版本。业务启动仅检查迁移版本，不执行 DDL；仍保留默认业务配置与首个快照的初始化。旧 migrate_v2.py 入口委托同一 Flyway 迁移。

官方参考：[CLI](https://documentation.red-gate.com/flyway/reference/usage/command-line)、[基线](https://documentation.red-gate.com/flyway/reference/commands/baseline)。

管理接口新增：`GET /assistant/conversations/search?q=...` 搜索标题和全部历史消息，返回定位编号与片段；`GET /assistant/conversations/{id}/messages?beforeId=...&limit=40` 向前分页，`aroundId` 定位搜索命中；`PATCH` 修改 title/pinned/favorite；`POST /assistant/conversations/batch-delete` 逐项报告结果；`POST /assistant/conversations/{id}/requests/{requestId}/cancel` 停止生成。

新建对话先使用本机草稿，第一次发送才创建服务端记录；重复点击不产生空记录。草稿按会话保存到本机；置顶、收藏、标题、聊天内容由数据库持久化。侧栏按置顶与时间分组，搜索支持键盘选择；已删除会话不能被迟到回答重新写入。模型流式输出和工具执行仍由应用服务编排，停止状态跨进程保存在数据库，监测线程关闭上游流，保留已收到的文本。消息携带会话和请求编号，切换会话不改变回答归属。

页面移除固定范围条；每张证据卡片保留自己的筛选与版本。深色样式使用统一变量，由会话侧栏、搜索弹层、消息工作区和输入组件复用。没有新增账号系统，浏览器身份边界保持现状。

本次本地验证：34项后端测试通过，8项前端行为测试通过，生产构建通过（保留原有资源体积提醒）。真实 DeepSeek 完成病种排行；通过独立浏览器会话验证正文搜索定位、置顶、刷新草稿恢复，390px无页面横向溢出。真实上游流收到部分文字后取消，确认请求为cancelled且保留部分回答，测试会话已清理。原medicalinfo升级前有完整本机SQL备份，迁移前后病例及原聊天内容校验一致。

大屏助手采用独立深色浮动窗口，标题栏可拖拽，支持最大化、还原和关闭；移动端限制窗口在可见区域内。回答区域恢复 Markdown 列表层级并收紧段落间距，统计对照优先使用表格；移除入口装饰箭头，快捷提问按钮按内容收窄，年龄分布使用高斯曲线图标。实际浏览器已验证拖动、最大化/还原、关闭及390px显示。
