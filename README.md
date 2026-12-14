# 中医医案数据观测台

课程系统使用 Vue 2、Flask 和 MySQL 8。本地 v2 医案按批次进入课程库，模拟网站采集。累计数量、筛选结果、自动刷新和历史分析均基于已提交的数据。模型单独读取预测训练集。

- [重构与答辩精读指南](docs/重构与答辩精读指南.md)
- [开发交接与验收](docs/中医医案系统开发交接.md)
- [数据包来源与复现](数据集说明.md)
- [包结构、依赖方向与扩展方法](docs/任务4-系统重构.md)

## 代码导航

后端从 [应用工厂](medical_app/__init__.py) 进入。按业务分为 collection（采集）、cases（医案）、dashboard（大屏）、reports（报告）、assistant（分析助手）和 prediction（预测）。common 提供数据库连接、路径、事件、脱敏及 HTTP 工具。前端 [路由表](front-end-template-1-master/src/router/index.js) 按需加载六个页面。

分包后请使用下方新命令启动调度器和校验数据。若已有旧版 Flask 或调度器进程，请在下次启动时重启，避免旧进程继续执行旧代码。HTTP 地址和数据库结构保持不变。

## 首次准备

Windows 需要 Python 3.12、Node.js、npm 和运行中的 MySQL 8。助手迁移还需 Java 17 或 21 和 Flyway CLI。请拉取 `zhonyao_data_rework` 分支。仓库附带预测页使用的 BGE 七证模型和分词器。医案由组员在本机从公开来源生成，请先阅读[数据集说明](数据集说明.md)。

首次加入项目时，在 PowerShell 中克隆开发分支。

```powershell
git clone --branch zhonyao_data_rework https://github.com/softwareDui/KaiYuanWork.git
cd KaiYuanWork
```

已有仓库的组员请先保存本地改动，然后在仓库根目录执行 `git fetch origin`、`git switch zhonyao_data_rework` 和 `git pull --ff-only`。保留本地配置与数据，依赖变更后重新安装依赖。

在项目根目录用 PowerShell 执行。校验应输出五个文件的行数和 SHA-256。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-prediction.txt
.\.venv\Scripts\python.exe scripts/setup_data.py
.\.venv\Scripts\python.exe -m medical_app.collection.dataset
cd front-end-template-1-master
npm.cmd ci
cd ..
```

**已有组员提供的完整数据包时**，把压缩包内的 `data` 放在与 `app.py` 同级的位置，确认没有多套一层 `data/data`。安装预测依赖后，可用下面的命令代替上面的 `scripts/setup_data.py`。它只读取本地文件，不下载、不重建索引，也不修改数据库。

```powershell
.\.venv\Scripts\python.exe scripts/setup_data.py --check-full
```

自检校验五份课程数据，检查相似医案索引，并依次试运行三套七证模型和旧版疾病分类。更换数据包后重启后端以清空模型和索引缓存。打开 [中医证型预测](http://127.0.0.1:8080/pred)，默认使用 BGE-small，点击“切换预测模型”可选择 ZY-BERT 或 MacBERT。旧版疾病分类单独读取 `data/prediction_models/selected.json`。请勿将医案明细、额外权重或本机配置提交到仓库。

**已存在有效的 `.env.tcm` 可跳过建库。** 本机首次运行以下命令，输入本地 MySQL 管理账号密码。默认用户为 root，端口为 3306。也可在环境变量或本机 `.env` 中设置 `DB_USER`、`DB_PASSWORD` 和 `DB_PORT`。

```powershell
.\.venv\Scripts\python.exe scripts/setup_local.py
```

脚本创建 `medical_tcm_course`、只对该库有权限的本机账号，并将随机密码写进 `.env.tcm`。已有该文件时脚本退出。手动配置时复制 `.env.example` 为 `.env.tcm`，填写课程账号。库名须以 `medical_tcm_` 开头。新库须为空，启动会自动建表。不要分发本机配置或导入其他数据库的 SQL。

### 初始化助手

将 Flyway 加入 PATH 后运行下方最后一行。没有安装 Flyway 的 Windows 用户可以在项目根目录执行整段命令，工具只解压到虚拟环境目录。

```powershell
$zip = "$PWD\.venv\flyway.zip"
curl.exe -fL https://repo.maven.apache.org/maven2/org/flywaydb/flyway-commandline/10.20.1/flyway-commandline-10.20.1.zip -o $zip
if ((Get-FileHash $zip).Hash -ne 'E8EC85C1C949B91ABBCC612713B2B82CD38A6DC320A0AB97922D1D867F054AB7') { throw 'Flyway checksum mismatch' }
tar.exe -xf $zip -C .venv
$env:FLYWAY_EXECUTABLE = "$PWD\.venv\flyway-10.20.1\flyway.cmd"
.\.venv\Scripts\python.exe scripts/migrate_assistant.py
```

在本机 `.env.tcm` 中单独添加一行 `DEEPSEEK_API_KEY=自己的密钥` 并重启后端，才能使用在线大模型。请勿提交账号、密钥或医案。

## 日常启动

在根目录分别打开终端。已装好依赖的本机也可将下文的虚拟环境解释器替换为 `py -3.12`。

**终端一启动后端。** 首次启动导入 1,000 条，之后启动保留进度。

```powershell
.\.venv\Scripts\python.exe app.py
```

**终端二启动前端。**

```powershell
cd front-end-template-1-master
npm.cmd run serve -- --host 127.0.0.1 --port 8080
```

打开 [首页](http://127.0.0.1:8080/) 或 [医案管理](http://127.0.0.1:8080/tableData)。前端代理到本机 5000，分析助手无需单独启动。点击「立即采集」会实际提交下一批。

**需要定时采集时**，在第三个终端从根目录启动调度器，再到医案管理开启自动采集。

```powershell
.\.venv\Scripts\python.exe -m medical_app.collection.scheduler
```

自动采集默认暂停。开启后从上次成功采集起计时，已满 5 分钟会在下次检查时执行。演示结束请暂停自动采集。终端中按 Ctrl+C 停服务。

## 开发自检

在项目根目录执行。部分集成测试需要额外配置，运行时会显示跳过原因。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/*.test.mjs
cd front-end-template-1-master
npm.cmd run build
cd ..
```

## 常见问题

- 数据包缺失或校验失败时，重新复制完整目录，保持 JSONL 文件原始字节和换行。不要修改游标。
- 数据库登录失败时检查 `.env.tcm`、MySQL 服务和端口。应用不读取旧库名 `DB_NAME`。
- 「自动采集服务离线」时检查第三个终端。手动采集独立可用。
- 如果无法连接 Hugging Face，可从[源文件](https://huggingface.co/datasets/SylvanL/Traditional-Chinese-Medicine-Dataset-SFT/resolve/main/SFT_structGeneral_310860.json)获取原始 JSON，再运行 `.\.venv\Scripts\python.exe scripts/setup_data.py --source D:\datasets\SFT_structGeneral_310860.json`。已有完整课程数据包时脚本跳过下载，校验并生成缺失的索引。
- 打开 [预测页](http://127.0.0.1:8080/pred)，输入“腹痛腹泻”验证前三个候选及相似医案检索。页面使用本地 bge-top7-v1，无需 GPU、重新训练或 API 密钥。仅供教学演示。
- 旧版 /submitModel 疾病分类请求（未指定 syndrome）默认使用 char-lr-1，首次从课程训练集拟合。仓库未包含开发机上的 macbert、medical30k 实验集成模型，旧接口预测分数可能不同。
- 本项目供本机课程演示使用，无用户鉴权。不要将开发服务暴露到公网。

## 助手开发与迁移

助手页面现支持独立会话管理、DeepSeek 工具分析和首页图表框选；部署前需安装依赖及官方 Flyway CLI，再运行 `python scripts/migrate_assistant.py`。迁移继续使用独立课程库，保留已有医案，不能套用旧系统数据库脚本。接口、权限和验收说明见 [中医医案助手开发说明](docs/中医医案助手开发说明.md)。
