# ECFL 食管癌专病平台

Windows 桌面端本地仿真项目。包含临床资料管理、影像浏览、专病库、科研项目、队列、数据集、科研助手和两个数据总览。平台使用本地演示身份和模拟数据，仅供软件开发与验证，请勿接入真实患者信息或开放公网访问。

## 近期更新 · 2027-01-02

- 数据汇聚按导入批次展示文件数量、导入趋势和治理进展，可直接进入对应批次的数据解析。
- 数据解析保存实际工具输出的 JSON，并提供 Markdown 阅览；身份关联使用系统患者号，支持姓名、性别、出生日期匹配、首次建档及资料归属核对。
- 身份确认后自动进入资料关联。同次检查共用检查节点，CT 按检查、序列和切片组织；患者关系图支持医学关系编辑、原件定位和修改记录。
- 公共组件补充统一文字跳转、资料选择、身份归集、玫瑰图、关联统计及平面关系图，保留离线预览与第三方许可。新增仿真输入与运行所需的原 16 人治理关联清单均包含在 data 中。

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

构建入口会自动生成 frontend/installed.ts。正式前端构建和模块清单位于用户缓存目录下的 ECFL/builds/<工程标识>/dist，Windows 默认使用 %LOCALAPPDATA%。在 platform 目录执行 `python -c "from assemble import DIST; print(DIST)"` 可查看具体位置。单独运行 npm run build 使用系统临时目录，不替换运行中的正式构建。首次启动从 data/course-16.tar.xz.001 至 .003 自动合并、校验和导入。请完整保留三个分卷。数据库位于 platform/.runtime/ecfl.sqlite，存在时复用。若要重建，请先停止服务并将整个 .runtime 文件夹备份到仓库外。

## 仿真数据

[SIM-014 身份关联五轮仿真](data/identity/README.md) 使用 V1.3.0，三院各 10 人，独立导入。

启动所需的固定样本、正式验证输入和生成摘要随仓库分发。请完整保留各输入目录、索引和批次清单；运行数据库由本机初始化或导入生成。

| 数据 | 位置 | 输入文件数 / 用途 |
| --- | --- | --- |
| 原 16 人基线 | data/course-16.tar.xz.001 至 .003、data/course-16-governance.json | 默认启动及专病库演示；三个分卷共同构成原始输入包，治理清单按原件摘要核验 |
| 关联边界、30 人、300 人 | data/relations/gold、source30、source300 | 分别为 77、213、1,698 个输入文件 |
| 18 人治理样本 | data/relations/governance18 | 393 个输入文件，覆盖取材、病理冲突及来源异常 |
| 身份关联五轮样本 | data/identity/SIM-014 | 1,331 个输入文件，包含三院初始、补传、更正及重复场景 |
| 12 人自动关联样本 | data/relations/automatic12 | 263 个输入文件，治理配置 governance-1.1，种子 270105 |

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

## 数据治理

在「数据汇聚 → 批量导入」选择文件或文件夹，可附 Excel 或 JSON 索引，填写批次名称和来源，补充导入可选择原批次。预检不建批，确认后创建批次。中断续传、失败重试和复核沿用原批次。单份 PDF 直接上传时独立建批，历史无批次资料保留在「历史单独导入」。

数据汇聚总览按批次展示导入趋势、文件数量和治理状态。选择「查看治理进展」直接进入对应批次的数据解析，也可在「数据治理 → 数据解析」切换批次。治理状态仅显示已完成、未完成，资料发布或没有待核对项不代表整个批次已完成治理。

数据解析按格式使用 openpyxl、pypdf、python-docx、pydicom 和 OCR 等工具，保留实际解析输出及版本，不直接修饰原始内容。目录提供「查看解析结果」和「查看原件」，解析结果以 Markdown 展示。分类优先采用清单标记，缺少标记时从标题或 CT 元数据识别。分类图按 CT 序列统计，目录与进度按文件统计。

身份关联使用平台生成的系统患者号归集资料。姓名、性别、出生日期齐全且唯一匹配时自动关联，满足建档条件且无冲突时创建档案；冲突或信息不足时对照候选与原件核对。院内编号保留为来源线索，各医院独立核验。

资料完成身份关联后，由后台队列自动处理受影响患者，不需要手动启动。关系图按检查归集报告与图片，CT 使用原始 Study/Series 标识组织序列；病灶、标本与病理结果保留独立医学关系及多处来源。工作区支持筛选、展开全部、关系编辑、原件定位和修改记录。资料更正、撤回或改绑后重新核验有效关系，启动不补跑历史患者。

当前关联主要依赖明确编号和业务单据追溯，时间用于辅助核查；独立的时间与语义召回尚未完成。标准化治理管理字段字典与版本，质量治理保留异常核对与隔离记录；整个治理流程的统一批次验收仍需完善。

## 全维专病库

专病库默认使用原 16 人、665 份资料。陈医生进入「资源目录 → 内镜 → 图片」，筛选「有据鳞癌」，打开图片可核对病灶、取材编号、病理原文和原件。逐帧定位和取材流水号由仿真补充，病理结论以对应标本的原始报告为依据。

仿真控制台默认选择「原始 16 人 · 更新治理关联」。也可在仓库根目录执行 `simulator\.venv\Scripts\python.exe simulator\simulate.py --refresh-course`。程序校验三个固定分卷，按原种子 261234 复原诊疗事件并与原始清单及病理原文交叉校验。只更新 [原库治理关联清单](data/course-16-governance.json)，重复执行不会新建批次或写入数据库。刷新专病库即可读取。该清单仅适用于原始版本的已发布仿真资料，更正或撤回后原关联不再沿用。

[独立关联及异常仿真输入](data/relations/README.md)供专项测试，单独导入，不合并到默认库。

进入「专病库 → 关联分析 → 患者总览 → 全维覆盖」。点击患者姓名查看全部事件，点击检查次数定位该维度。内镜与 CT 按有报告的检查计次，绿色单元格同时展示已确认关联且能读取的关键帧或切片。横线表示没有可见记录，不能据此判断患者检查结果。切换至「字段分布」可查看原有字段统计。

时间线按照发生时间排序，支持筛选阶段、就诊编号与维度。展开来源查看原件编号、发布版本、签发和首次可见时间。检查编号冲突、缺少配对资料、重复影像等问题在「数据治理 → 资料关联」处理。记录核对意见只更新处置状态，不会强行合并影像或改写原件。

平台使用当前授权范围内的已发布资料构建全维快照。接口 `GET /api/v1/registry` 返回机构、字典版本、快照摘要及每名患者的字段和事件。内部接口 `registry.snapshot.v2` 提供同一数据结构，原有队列继续读取 `registry.snapshot.v1`。快照按当前来源重新计算，不能用于重放已撤回的记录。

## 患者档案柜

选择患者后默认打开档案柜，展示当前有权查看的已发布文书。有权限时可在 CT 影像和内镜影像抽屉中查看关联序列。问卷、随访记录等归入其他文书，缺失阶段保留为未分期。点击文件打开原件，点击「详情」查看资料来源及检验指标趋势。可跨阶段选入阅览篮，最多四份并排查看，默认独立滚动。已发布资料的撤回、更正与重新发布由复核人员在「数据治理 → 复核发布 → 资料复核」中处理。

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
