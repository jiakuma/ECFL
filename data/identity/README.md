# SIM-014 · 身份关联五轮仿真

引擎 1.3.0，配置 identity，种子 261231。每院 10 人，共 30 人。保留 SIM-009 的 16 人病程并新增 14 人。固定分卷仍使用种子 261234，新增病例和文件名使用本批种子。仅供软件验证。

## 导入

从 [输入目录](SIM-014/input/) 依次打开 01 至 05，按当前机构选择对应的 H01、H02 或 H03 文件夹。三院共 15 次接入。第 1、2、4 轮有 Excel 索引，第二轮省略身份字段。第 3、5 轮不提供索引。首次建档测试使用空库，避免原平台已有的 16 份档案影响结果。

| 轮次 | H01 | H02 | H03 | 合计 | 场景 |
|---|---:|---:|---:|---:|---|
| 01 | 34 | 30 | 31 | 95 | 初次接入、同名及图片先到 |
| 02 | 360 | 353 | 311 | 1,024 | 后续检查、多模态资料与异名文书 |
| 03 | 37 | 41 | 71 | 149 | 报告补传、三项匹配、无身份图片、业务号冲突 |
| 04 | 7 | 7 | 7 | 21 | 生日或性别错误、同号异名、更正、分类冲突 |
| 05 | 11 | 11 | 11 | 33 | 重复上传、损坏件、一人多号和质量异常 |

1,322 份交付文件包括 9 份重放和 3 份故意损坏的 PNG。另有 9 张 Excel 表，共 1,331 个输入文件。[摘要](SIM-014/summary.json) 按输入目录记录 SHA-256。影像按文件计，文件数不能当作诊疗事件数。

## 复现与校验

从仓库根目录运行。以下复现目录必须尚未存在。生成器也提供“身份关联 · 五轮交付”控制台选项，支持 30 至 48 人。姓名扰动比例为新增临床文书的抽样概率，设为零仍保留固定冲突场景。

```powershell
simulator\.venv\Scripts\python.exe -B simulator\simulate.py --verify data\identity\SIM-014
simulator\.venv\Scripts\python.exe -B simulator\simulate.py --profile identity --count 30 --seed 261231 --noise 10 --output simulator\runs\identity-replay
platform\.venv\Scripts\python.exe -B platform\tests\identity_sim.py simulator\runs\identity-replay
```

交付目录只校验输入，运行目录另外核对独立答案、DICOM 身份字段、补传及重放关系。最后一条命令通过真实批次接口向临时空库上传文件，验证预检、接收与去重。运行目录的 truth 不参与平台导入。

## 归属评分

在 simulator 目录执行 `.\.venv\Scripts\python.exe -B -m engine.identity_score runs\identity-replay result.json --through 5`。结果为截至指定轮次的完整 JSON 数组，每个交付文件一条，索引表除外。path 取相对于 input 的路径，以 / 分隔。patient_id 取平台实际患者号，待关联填 null。status 为实际处理结果，控制项采用“人工复核”“隔离”“去重”。漏行、重复路径或跨轮次输入会停止评分。

评分按机构比较同档文件对和真值同人文件对，无需平台号等于仿真编号。另计一人多档、多人一档、提前关联、复核与回溯。待关联图片在收到报告前不得挂接，补传后应和报告同档。无身份图片、重放和损坏文件独立计数。该评分需要实际处理结果，不代表已测得平台患者匹配准确率。
