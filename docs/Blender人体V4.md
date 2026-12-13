# 交互人体 V4 交接

2026-12-12，开发页 http://127.0.0.1:8197/pred 。工作目录为 F:\tcm-body-work。所有下列未注明路径的文件均在该目录。

## 文件和来源

- 原始 v3.glb 来自项目 public/anatomy/body.glb，SHA-256 为 47F924EEA20F408FBE3B6D9DC87B538EB6C8ED2FCDAF0DDA7A43487DE3C82132。只在需要回退时配合 V3 的 viewer.js 和 regions.js 恢复。不要直接运行旧 build_body_mesh.py 覆盖 V4。
- Body.blend 含隐藏的 geometry_0 原版、Body Study 细分雕刻及可见的 Web Body。编辑高精度网格前先在大纲中显示 Body Study，隐藏 Web Body。导出时只选一个网格。
- body-v4.glb 与页面文件相同，SHA-256 为 E34311946B1FC334FF9C8E5F15644EBC59B1E7061AEC8BBFACA7F75B1E49C994。基于项目原网格和自行生成的手掌，沿用项目资产许可，未引入外部人物或贴图。
- Blender 4.5.3 便携版来自 Berkeley OCF 的 Blender 镜像，b.zip 与 RWTH Aachen 镜像的 blender-4.5.3.sha256 核对一致。MCP 服务来自 PyPI mcp-for-blender 2.5.2，配套插件 2.3，协议 19。env 为独立 Python 3.12 环境。工具未打包到页面。

## 复现

在项目根目录执行前两行生成手掌。第三行只在没有活动 Blender MCP 实例时运行，使用本机 9876 端口。插件由 start.py 在本次进程内加载。Codex 已注册 blender 服务，环境变量关闭遥测。MCP 可执行 Python，仅在本机受信任环境中启动。

~~~powershell
$env:PYTHONPATH='F:/tcm-model-tools'
py -3.11 scripts/body_palm.py
& F:/tcm-body-work/blender-4.5.3-windows-x64/blender.exe --factory-startup -noaudio -P F:/tcm-body-work/start.py
~~~

通过 execute_blender_code 在独立默认场景执行以下代码。已有 Body.blend 时只需执行最后一行。脚本会重建两个派生对象，并写入工作目录中的 Body.blend 和 body-v4.glb，保留手动修改前请另存文件。

~~~python
import bpy
for obj in bpy.context.scene.objects:
    obj.hide_set(True)
    obj.hide_render=True
bpy.ops.import_scene.gltf(filepath='F:/tcm-body-work/v3.glb')
exec(compile(open('F:/medical-data-visualization-py-main/scripts/refine_body.py').read(),'refine_body.py','exec'))
~~~

保持 GLB 的毫米坐标、Y 轴向上、正面 +Z、患者左侧 +X。区域转换在 regions.js 中反解腿长、臂长和颈部高度。虚线通过 boundaries.js 的边插值求交，射线按命中点分类，高亮按三角形中心分类并在共享顶点平均，边缘可能有小幅过渡。菜单保留部分无独立表面的细项，例如口腔。

## 验证

原版 44998 顶点、90000 三角面、2161008 字节。新版 64152 顶点、128300 三角面、2310340 字节。Trimesh 单连通闭合体，欧拉特征数 2。包围盒约为 (-389.13,-0.23,-124.63) 至 (389.13,1766.78,181.94)。Blender BVH 对两个派生对象分别自交检查均为零。页面加载至角度按钮可见的本地 Edge 单次采样约为旧版 0.81 秒、新版 0.82 秒，非性能基准。

运行 npm.cmd --prefix front-end-template-1-master run serve -- --port 8197 后可在工作目录复测。先同步最新 GLB 和 regions.js 至 body-v4.glb 和 regions.mjs，再执行下列命令。test.py 测试页面真实鼠标点击并读取主诉，result.txt 存有 27 个预期与实际值。extra.py 包含故意中断模型请求的降级测试。页面对比采用相同视口，关闭虚线查看形体，另保留虚线点选截图。未验证预测后端或临床准确性。

~~~powershell
node boxes.mjs
./env/Scripts/python -X utf8 test.py pick
./env/Scripts/python -X utf8 extra.py new
./env/Scripts/python capture.py new
./env/Scripts/python sheet.py
~~~
