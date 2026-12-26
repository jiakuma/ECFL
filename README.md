# ECFL 食管癌专病平台

Windows 桌面端本地仿真项目。包含临床资料管理、影像浏览、专病库、科研项目、队列、数据集、科研助手和两个数据总览。平台使用本地演示身份和模拟数据，仅供软件开发与验证，请勿接入真实患者信息或开放公网访问。

## 目录

| 路径 | 内容 |
| --- | --- |
| platform/backend、frontend、modules | FastAPI、Vue 3、TypeScript 和 11 个应用模块 |
| platform/frontend/dashboard | [大屏组件源码及使用说明](platform/frontend/dashboard/README.md) |
| platform/examples/dashboard | 组件示例及独立演示数据 |
| ECFL-素材库 | 251 项素材及大屏组件库，可离线浏览 |
| simulator | 仿真数据生成器、控制台、命令行与引擎测试 |
| data | 16 人基线仿真包的 3 个分卷、[多中心关联仿真输入](data/relations/README.md)及可选 IDC 影像下载清单 |

## 启动平台

在 Windows 10/11 x64 上安装 Python 3.14（验证版本 3.14.5）、Node.js 22.17.0 和 npm。确保终端能运行 python 和 npm.cmd。请安装 Windows 简体中文 OCR 语言功能，首次导入有 16 张扫描件需要本地识别。

1. 保持整个仓库目录结构，双击根目录的 start.cmd。首次运行联网安装 Python 和 npm 依赖，构建页面，校验并解压样本，自动创建本地 SQLite 演示库。
2. 打开 http://127.0.0.1:8773/ 。选择陈医生可体验两个大屏、临床资料和科研流程。关闭服务可在终端按 Ctrl+C。
3. 修改前端后执行 `start.cmd --build`。执行 `start.cmd --check` 可检查启动及数据数量。端口被占用时可执行 `start.cmd --port 8873`。

在仓库根目录打开 PowerShell，也可手动运行以下命令。

```powershell
Set-Location platform
$env:PYTHONUTF8 = "1"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
.\.venv\Scripts\python.exe launch.py --build --check
.\.venv\Scripts\python.exe launch.py
```

构建入口会自动生成 frontend/installed.ts 和 dist/modules.json。首次启动从 data/course-16.tar.xz.001 至 .003 自动合并、校验和导入。请完整保留三个分卷。数据库位于 platform/.runtime/ecfl.sqlite，存在时复用。若要重建，请先停止服务并将整个 .runtime 文件夹备份到仓库外。

## 仿真数据

固定样本来自生成器的 clinical 配置，种子 261234。3 个模拟中心共有 16 名患者、665 份资料、2,454 项检验记录。首次初始化在隔离目录自动发布固定样本，通过原始文件清单校验后生成 1 个科研项目、2 个队列版本、1 个数据集版本及观察记录。首家医院基线为 292 份已发布资料。开发机曾有 1 份待复核，本仓库不包含开发机数据库、会话或操作历史。

双击 simulator/start.cmd 启动独立控制台，地址为 http://127.0.0.1:8766/ 。生成报告默认使用 Windows 宋体，可通过 SIM_FONT 指定中文字体。也可在 simulator 目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe simulate.py --profile clinical --count 16 --seed 261234 --media 16 --slices 12 --output runs/demo16
.\.venv\Scripts\python.exe simulate.py --verify runs/demo16
.\.venv\Scripts\python.exe -m unittest test_engine
```

每次选择新的输出目录。input 用于平台导入，truth 仅用于校验。自生成批次不会自动进入固定科研演示库。在 platform 目录运行 ` .\.venv\Scripts\python.exe scripts/load_simulation.py ../simulator/runs/demo16/input --run demo16` 可导入独立的 .runtime/sim-demo16 测试库。

## 可选模型与独立影像

以下命令在 platform 目录执行，需要联网，并将文件存放于 .runtime。第三方数据和模型按各来源许可使用。

| 命令 | 用途 |
| --- | --- |
| `.\.venv\Scripts\python.exe modules/assistant/semantic.py` | 获取并校验 Xenova/bge-small-zh-v1.5 量化模型，启用本地相近问法推荐。缺少模型时显示固定示例 |
| `.\.venv\Scripts\python.exe scripts/fetch_ct.py` | 从 NCI Imaging Data Commons 获取清单中的 4 组 TCGA-ESCA CT 并检查 SHA-256 |
| `.\.venv\Scripts\python.exe scripts/fetch_slides.py` | 从 GDC 获取并校验 3 张 TCGA-ESCA 病理切片 |

完成后重启平台。独立影像样本与仿真患者无关联。仿真患者本身的 CT 切片和内镜图已包含在固定样本中。

## 全维专病库

专病库默认展示资源目录。先按模态查资料，再从依据抽屉核对病灶、标本和原件。仓库已提供 [gold、30 人和 300 人三组关联仿真输入](data/relations/README.md)，可直接导入独立演示库。默认启动仍使用 16 人基线。

进入「专病库 → 关联分析 → 患者总览 → 全维覆盖」。点击患者姓名查看全部事件，点击检查次数定位该维度。内镜与 CT 按有报告的检查计次，绿色单元格同时展示已确认关联且能读取的关键帧或切片。横线表示没有可见记录，不能据此判断患者检查结果。切换至「字段分布」可查看原有字段统计。

时间线按照发生时间排序，支持筛选阶段、就诊编号与维度。展开来源查看原件编号、发布版本、签发和首次可见时间。检查编号冲突、缺少配对资料、重复影像等问题在「质量核对 → 字段与事件 → 关联核对」处理。记录核对意见只更新处置状态，不会强行合并影像或改写原件。

平台使用当前授权范围内的已发布资料构建全维快照。接口 `GET /api/v1/registry` 返回机构、字典版本、快照摘要及每名患者的字段和事件。内部接口 `registry.snapshot.v2` 提供同一数据结构，原有队列继续读取 `registry.snapshot.v1`。快照按当前来源重新计算，不能用于重放已撤回的记录。

## 患者档案柜

选择患者后默认打开档案柜，展示当前有权查看的已发布文书。有权限时可在 CT 影像和内镜影像抽屉中查看关联序列。问卷、随访记录等归入其他文书，缺失阶段保留为未分期。点击文件打开原件，点击「详情」查看资料来源及检验指标趋势。可跨阶段选入阅览篮，最多四份并排查看，默认独立滚动。已发布资料的撤回、更正与重新发布由复核人员在「资料复核」中处理。

离线组件库中的「档案查阅」包含 FileCabinet、FileDrawer、独立阅览工作区和档案柜联动示例。在 platform 目录使用初始演示库运行 `node tests/archive.mjs` 和 `node tests/reader.mjs` 可验证患者档案柜，默认端口 8774，可通过 BOARD_URL 更改。

## 素材与验证

双击 ECFL-素材库/打开素材库.html，保留同目录 gallery-*.js。双击 ECFL-素材库/大屏组件库/打开大屏组件库.html 可直接体验交互。

在 platform 目录运行 `npm.cmd run dashboard` 可重新构建组件库。安装 Microsoft Edge 后可执行 `npm.cmd run test:dashboard`。另开终端，在平台运行且使用初始仿真数据时执行以下桌面测试。

```powershell
node tests/overview.mjs
node tests/registry.mjs
.\.venv\Scripts\python.exe tests/registry.py
node tests/layout.mjs
node tests/trim.mjs
```

专病库 Python 测试会复制本地初始演示数据库，在临时副本验证影像可读性、跨机构隔离、资料撤回和字典变更。浏览器测试可通过环境变量 BOARD_URL 指向指定的本机端口。

## 版本管理

推荐通过 Git 客户端提交整个仓库。依赖环境由 platform/requirements.txt、platform/package-lock.json 和 simulator/requirements.lock.txt 重建。请保留 .gitignore 和 .gitattributes，避免提交虚拟环境、构建目录、数据库、生成批次和本机配置。
