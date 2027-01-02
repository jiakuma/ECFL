# 多中心关联仿真输入

本目录包含三套由 `simulator/relations.py` 生成的关联输入，以及治理和自动关联验证输入。仅用于演示与软件验证，不能用于临床诊断或证明真实跨院身份匹配的准确性。

## 治理仿真 governance18

独立补充样本，三院各 6 人，与原 16 人无身份映射。每院覆盖分瓶、混合取材、延迟回报、图片待定位、病理冲突和来源异常。内镜图和 CT 是几何仿真图，成像方式为模拟元数据。切片号仅作引用。五批依次为初始、补传、更正、撤回、重放。共 393 个输入文件，含索引和批次清单，摘要见 [summary.json](governance18/summary.json)。

从仓库根目录运行。前提是平台已构建、两套虚拟环境已安装、Windows 中文 OCR 可用。导入目标须为新目录。

```powershell
simulator\.venv\Scripts\python.exe simulator\simulate.py --verify data\relations\governance18
platform\.venv\Scripts\python.exe platform\scripts\seed_relations.py data\relations\governance18\input platform\.runtime\gov-preview --governance --through 1
```

务必使用 `--governance`。仅此仿真导入模式会执行字段提取、保留有疑点的记录待复核并模拟发布其余资料。常规上传流程仍需人工发布。陈医生在 H01 搜索 G2612280001，F04 对应病灶 B 和 S02。分瓶取材的更正会改变标签，撤回会移除相应证据。

重新生成及验证时另选未使用的输出目录。评测答案仅保留在 runs 内。

```powershell
simulator\.venv\Scripts\python.exe simulator\simulate.py --profile governance --count 18 --seed 261228 --output simulator\runs\gov-check
platform\.venv\Scripts\python.exe platform\tests\governance_sim.py simulator\runs\gov-check
```

## 关联样本

| 目录 | 生成参数 | 用途 | 输入文件数 |
|---|---|---|---:|
| gold/input | `--size 0 --seed 261235` | 旧号、同名、重复资料、影像冲突、病灶与标本关联及版本变更 | 77 |
| source30/input | `--size 30 --seed 261265` | 30 人多中心关联验证 | 213 |
| source300/input | `--size 300 --seed 261535` | 300 人多中心规模验证 | 1,698 |

每组按 H01、H02、H03 分开。人数按生成器的模拟个体统计，同一个人可能在多个中心有院内身份。每个中心的 index.json 保存本院来源身份，1.json 至 5.json 对应初始、补传、更正、撤回、重放。批次中同一文件可被多次引用。请保留原件字节和换行，导入会按 digest 校验。gold 刻意包含损坏文件等异常输入，预期会有隔离记录。规模组中的小图仅用于关联验证。

## 导入独立演示库

按仓库根目录 README 完成依赖安装和平台构建。在 Windows PowerShell 中进入 platform 目录，使用平台虚拟环境执行以下命令。

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py scripts\seed_relations.py ..\data\relations\gold\input .runtime\relations-gold --through 1
```

将 gold 换成 source30 或 source300 即可使用规模组。每次导入指定新的输出目录，避免混用不同样本。默认只导入第一批，`--through 5` 表示顺序执行全部五批。需要保留原 16 人样本时，可在基线库初始化后加 `--copy`，脚本会在新目录中使用基线副本。默认启动不会自动切换到新库。

仓库仅分发输入，不包含运行数据库或 truth 评测答案。若需运行依赖答案的测试，请在仿真器环境用表中的参数重新生成一套完整的本地测试批次，并使用同批生成的输入与答案。

## 自动关联验证批次 automatic12

本批次来自治理配置 governance-1.1，种子 270105，共 12 个模拟个体、263 个输入文件。H01 第一批已用于平台自动流转验证，包含 4 人、79 份资料。导入说明与摘要见 [automatic12](automatic12/README.md)。本轮没有替换固定 16 人数据包，也没有重新处理旧批次。
