# 下一会话交接｜用 Blender + MCP 完善交互人体

更新于 2026-12-12。项目根目录为 `F:\medical-data-visualization-py-main`，Windows PowerShell，分支 `zhonyao_data_rework`。路径均相对项目根目录。请直接在本机现有工作区继续，人体资产、脚本和很多前端改动尚未提交，重新克隆 main 会漏掉它们。

## 可直接复制给新会话的任务

> 请阅读本文，实际接通 Codex 与本地 Blender 的 MCP 连接，先读取场景并验证能操作对象、获取预览，再在现有人体副本上进行真正的三维建模、雕刻和拓扑修整。工具和资源优先下载到 F 盘。重点改进脸、颈肩、手掌朝向、手指、体态和上下身比例，校准细分部位拾取和虚线。将候选 GLB 接入 /pred 页面，用正侧背和局部截图、浏览器点击测试验证。保留可编辑 .blend、复现脚本、原版备份及对比图。尽量自行完成，只在确需本人处理时说明具体操作。保留现有证型预测功能。

## 1. 当前状态和用户偏好

- 课程大作业，重视展示效果。左侧为可旋转人体，右侧输入主诉、预测中医证型、补充问诊及查看历史方剂。选中部位用于描述不适位置，重点是细分体表区域。训练语料以部位为主，不要擅自改为穴位定位。
- 用户希望以自主建模和调整为主，可以参考优秀医用、角色或艺术人体，避免简单换成网上的整个人物。中性、自然、比例协调、轮廓清楚，延续当前半透明教学模型。之前反馈偏壮、上身长下身短、脖子过长、掌心方向不对、脸不好看。已有过一轮程序调整，应先看现状再改。
- 首选 **Blender + MCP**。本次只做交接。当前会话没有 Blender MCP 工具，用户级 Codex 配置未查到对应项。PATH 能找到 codex.ps1，未发现 blender、uv、uvx，常用安装目录也未发现 Blender。未做全盘扫描，不能断定机器上没有。尚未安装插件、连接或生成 .blend。
- 原模型由 `scripts/build_body_mesh.py` 用 Python、NumPy、SciPy、scikit-image、Trimesh 等程序生成。截面插值、隐式曲面、镜像、Marching Cubes、减面和平滑生成一体网格。F 盘已有 `F:\tcm-model-tools`。旧预览可找 `F:\tcm-pred-*.png`，例如 face03、neck03；以实际页面和 GLB 为准。不要把来源不明的 `F:\tcm-skin.glb` 当作当前源文件。

## 2. 接通 Blender 与 Codex

连接结构为 Codex 通过 stdio 启动本地 MCP 服务，再由服务连接 Blender 内的插件。MCP 供开发时操作场景。部署后的 Vue 页面只加载 GLB，不依赖用户启动 Blender 或 MCP。

1. 检查已有环境，查看当前会话工具列表、Codex 已注册服务及 Blender 安装位置。避免重复注册或覆盖其他服务。不要打印完整配置或密钥。

```powershell
Get-Command blender,uv,uvx,codex -ErrorAction SilentlyContinue
codex mcp list
Get-ChildItem 'C:\Program Files\Blender Foundation','F:\tcm-model-tools' -ErrorAction SilentlyContinue
```

2. 如缺失，优先从 [Blender 官方下载页](https://www.blender.org/download/) 获取适合 Windows 的稳定版或 LTS 便携包，解压到例如 `F:\tcm-model-tools\Blender\`。用 [Astral 的 uv 安装说明](https://docs.astral.sh/uv/getting-started/installation/) 获取包含 uvx 的 Windows 发行包。建议将工具放在 F 盘独立子目录，避免改动项目 Python 和 CUDA 环境。记录实际版本、来源、路径，校验官方提供的散列值。

3. 使用社区项目 [MCP for Blender](https://github.com/ahujasid/mcp-for-blender)（原 blender-mcp）。核对当前 README、包名和插件版本。下方为官方仓库当前列出的手动接入方式，假设 uvx 已在 PATH，执行前检查帮助。自定义安装目录可能无法被插件安装器识别，届时用 Blender 偏好设置中的从磁盘安装功能加载同版本发布的插件并启用。不要重复运行自动配置和手动注册。

```powershell
uvx mcp-for-blender --help
uvx mcp-for-blender install-addon
codex mcp add blender -- uvx mcp-for-blender
codex mcp list
```

4. 桌面应用可能找不到终端里的 PATH。注册时可把命令中的 uvx 换成实际 `uvx.exe` 绝对路径，例如 `codex mcp add blender -- 'F:\tcm-model-tools\uv\uvx.exe' mcp-for-blender`。只选一种方式。已有同名服务时先检查配置。参考 [Codex MCP 配置文档](https://developers.openai.com/codex/mcp/)。若当前会话不刷新工具，先保存工作，再重载客户端或新开会话。
5. 打开 Blender 的独立工作文件，3D 视图按 N，检查 MCP for Blender 面板。若服务未运行，点击 Start MCP Server。只允许本机连接，不开放公网端口。不要启动多个相同服务。该插件可执行 Blender Python，先检查脚本，不执行下载来的未知脚本，不上传医案或项目私有数据。
6. **验证真实连接**。用当前工具列表中实际暴露的场景查询工具读出对象名；在空白副本中新建一个自命名测试对象，改变位置，再查对象变换并获取视口截图，最后只删除该测试对象。记录结果。仅有 `codex mcp list` 或能启动 blender.exe 不代表端到端已连接。
7. 排错按层检查：是否有 uvx、桌面端能否执行绝对路径、插件是否启用、是否正在监听、两端主机与端口是否一致、是否有重复实例、客户端是否完成刷新。若连接受阻，可先以 Blender 后台 bpy 完成导入、几何检查、批量预览和导出。明确说明实际走的路径，后续再补 MCP 验证。若必须用户操作，给出具体面板、按钮和原因。

## 3. 项目入口与几何约束

前端根目录为 `front-end-template-1-master/`。下表的短路径以该目录为起点。

| 文件 | 接手重点 |
|---|---|
| `public/anatomy/body.glb` | 页面实际资产。先备份。旧 Python 生成脚本会直接写回这个文件，不要在 Blender 精修后直接重跑 |
| `src/views/Pred.vue` | 接收 BodyPicker 的 insert 事件，按光标写入中文部位，清理旧结果。保留输入、案例和问诊逻辑 |
| `src/views/prediction/BodyPicker.vue` | 分区虚线默认开启，可关闭。现有正、左、背、右、全身复位、标签靠近位置、局部选择和无 WebGL 菜单兜底 |
| `src/views/prediction/viewer.js` | Three.js、GLTFLoader、正交相机、OrbitControls、透明 ShaderMaterial、顶点高亮、射线拾取、局部聚焦。当前请求 `anatomy/body.glb?v=3` |
| `src/views/prediction/regions.js` | `regions`、`paired`、`choices`、`locate` 及 face、arm、leg、torso。返回 group、side、area、detail。左右按患者本人 |
| `src/views/prediction/boundaries.js` | 从网格位置和部位判定构造虚线。点击、边界、高亮和菜单必须使用一致的分区 |

交接实测 GLB 为 44,998 顶点、90,000 三角面，Trimesh 检测单连通体、闭合体积有效。SHA-256 为 `47F924EEA20F408FBE3B6D9DC87B538EB6C8ED2FCDAF0DDA7A43487DE3C82132`。包围盒约为 X −389.53 至 389.55，Y −0.23 至 1767.22，Z −121.10 至 181.94。

**关键坑点**

- 当前 JS 按毫米数值判断，Y 向上，脚底约 0，正面朝 +Z，+X 为患者左侧。Blender 内部通常 Z 向上。若在 Blender 中用米建模，导出后可能只有 1.767 高。应在导出阶段或前端加载阶段统一转换一次，再核验实际顶点坐标。不要仅调相机让外观看似等大。
- 当前 viewer 只拿第一个 Mesh 的 geometry，直接读取 `geometry.index.array`，丢弃原材质并创建新 Mesh。节点缩放、旋转、父级变换、额外网格及贴图都可能失效。最小改动方案是单一带索引、法线正确、变换烘焙的静态网格和单材质。多对象、眼球、饰面或多材质需要同步改加载、合并、拾取和边界逻辑。脸部细节要在网页实际着色下可见。
- 老脚本在 Y 1480 以上渐进压缩颈部最多 33 毫米。`locate()` 开头有反向补偿。勿再机械缩短 33 毫米。头颈、四肢或骨盆改变后重新标定阈值、聚焦中心、机位和虚线。不要让手指误判成大腿、颈部误判成下颌。

## 4. 建模和联调顺序

1. 先用相同视口、光照、缩放记录原版正侧背和脸、双手特写。建议将原模型备份、可编辑 .blend、过程渲染和候选 GLB 放入 `F:\tcm-body-work\`，正式版本通过验收后才替换页面资产。不要修改无关工作区文件。
2. 导入副本，先调锁骨、肩宽、腰胯、膝高和腿身比例，再修胸锁乳突肌至下颌过渡。保持自然站姿和手臂与躯干间隙。正面掌心朝前、拇指向身体外侧，调整前臂旋转、腕部、虎口、指节和指间分离，背面应见手背。别只翻转法线。
3. 在 Blender 中按需局部重拓扑、雕刻、平滑，重点是眉弓、眼窝、上下眼睑、鼻翼、唇线、下巴、耳廓及侧脸。保留简洁教学风格。检查膝盖、脚踝和脚趾。原网格是已减面的三角网格，精修时保留高精度源文件和网页低面数副本。避免大幅全局平滑吃掉手指和五官。
4. 先校准现有坐标分区。若要提高不规则边界精度，可在 Blender 标记面分区，导出稳定的分区 ID 与中文名映射。验证 glTF 导出后属性、接缝拆点和索引变化，避免依赖 Blender 原始面序号。射线、虚线和高亮应从同一份分区数据读取，保留菜单回退。
5. 候选资产另存如 `body-v4.glb` 并让开发页加载，确认缓存已更新。保留原版供快速回滚。最终提交可复现的 bpy 脚本、源文件位置、资源许可说明、最终 GLB、前后截图和测量结果。若以前端文件替换方式交付，核验 git 状态和大文件规则。

## 5. 验收与演示

在项目根目录执行。下面只读检查原版，评估候选时替换路径。该检查把场景合并为 mesh，另需在 Three.js 中确认首个 geometry 本身的坐标正确。

```powershell
$env:PYTHONPATH = 'F:/tcm-model-tools'
py -3.12 -c "import trimesh as t; m=t.load('front-end-template-1-master/public/anatomy/body.glb',force='mesh'); print(m.bounds,len(m.faces),len(m.vertices),m.is_volume,m.body_count)"
npm.cmd --prefix front-end-template-1-master run serve
```

按终端地址打开 `/pred`。人体选择可单独测试。若需预测联调，另开终端按 [证型预测交接](下一会话交接-中医证型预测.md) 启动 Flask。构建可用 `npm.cmd --prefix front-end-template-1-master run build -- --dest F:/tcm-body-work/build-v4`，选用空的专用输出目录。已有浏览器测试可参考 `data/demo_local.py`，注意它指向旧构建路径，且未覆盖人体精细拾取。

- 四向全身加斜侧角，脸和手放大检查，确认无漂浮、穿插、孔洞、断指、翻面或明显锯齿。记录模型大小、面数、首屏加载、旋转流畅程度，比较原版。
- 至少逐点检查左右耳、眼睑、鼻翼、下颌、颈前后、肩峰、上腹、脐周、腰侧、掌心、手背、拇指、小指、膝前后、踝和足背。正面患者左侧出现在屏幕右边，旋转后仍按本人侧别。分界两侧都点，记录预期与实际。
- 第一次点击聚焦，选择细部时只写入该细部；只有明确选择整个区域才写入大区。拖动旋转不能误插入。检查光标插入、重复操作、重置、标签跟随和屏幕边缘避让、虚线开关、窄屏及加载失败菜单。
- 最后给用户一组**实际页面**对比图，说明是否真正使用 MCP、改动了哪些几何与交互、有哪些偏差仍需调整。不要把 Blender 离线渲染当作前端实际效果。
