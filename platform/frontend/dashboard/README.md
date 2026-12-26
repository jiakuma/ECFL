# ECFL 数据大屏组件库

组件面向 Vue 3.5、TypeScript 和 ECharts 6.1。统一从 frontend/dashboard/index.ts 导入，基础样式使用 db- 前缀。示例页独立于平台路由，不连接业务接口。不同图表使用独立的演示数据，不能跨图推算真实业务指标。

## 快速使用

```vue
<script setup lang="ts">
import { DashboardPanel, TrendChart, type Timeline, type Pick } from './frontend/dashboard'
const data: Timeline = {
  labels: ['周一','周二','周三'],
  series: [{ name: '接收', type: 'bar', values: [42, 51, 60] },
           { name: '发布', values: [35, null, 46] }]
}
function inspect(point: Pick) {
  console.log(point.name, point.series, point.value)
}
</script>
<template>
  <DashboardPanel title="资料趋势">
    <TrendChart label="接收和发布数量" :data="data" @select="inspect" />
  </DashboardPanel>
</template>
```

把相对路径换成所在文件到组件目录的路径。examples/dashboard/Gallery.vue 展示全部组件的组合方式。点击预览中的英文组件名可查看这张图的示例参数。

## 组件索引

| 组件 | 输入与交互 |
| --- | --- |
| StatusTiles | rows 为名称 name、计数 value 数组，select 返回选中项。传入零值可保留固定分类 |
| RatioList | rows 为名称 name、分子 value、分母 total，分母为零时显示破折号，select 返回对应行 |
| MetricCard | title、value、unit、change、history、icon。change 用百分数，空值显示破折号，select 返回标题 |
| DashboardPanel | title、note、loading、error、empty、默认插槽、tools 插槽。错误时支持 retry |
| PeriodSwitch | options 字符串列表与 v-model |
| BoardTools | updated、busy、可选全屏元素 target。refresh 交给上层请求，error 返回全屏失败原因 |
| DetailDrawer | open、title、内容插槽。关闭按钮和 Esc 触发 close |
| ActivityList | rows 为 Activity 数组，select 返回一行 |
| TrendChart | Timeline。同单位折线和柱状数据，缺测传 null |
| StackedChart | Timeline。各分类共用一组横轴，叠加展示数值 |
| RankChart | Item 数组，按传入顺序绘制，调用方决定排序 |
| DonutChart | 互斥分类的 Item 数组，中心显示合计 |
| FunnelChart | 同批次递进环节的 Item 数组，按顺序绘制 |
| CoverageMatrix | Matrix。cells 为列索引、行索引、状态索引的三元组，均从 0 开始。levels 最多五种颜色 |
| ModalityMatrix | columns 为列名数组，rows 每行提供 id、name、code 和 cells。单元格提供 label、detail、alert 和 hint，空 label 表示未记录。select 返回行 id 和列索引，点选姓名时索引为 -1 |
| FileCabinet | 患者档案柜。传入 owner、stages、categories 和 files，按阶段与类型归档，空抽屉置灰 |
| FileDrawer | 独立抽屉。传入 label 和 files，可选 owner、tone，支持拖动、按日期排序、分页、键盘翻阅 |
| EvidenceTrail | steps 提供有序节点，label 为环节、value 为依据，missing 标出证据缺口 |
| EventTimeline | entries 每条提供 id、date、title、subtitle 和 alert。active 指定选中的事件，select 返回事件 id。同日检查分别保留 |
| PathSankey | Flow。只传入无环、有向、非负权重的路径。复诊回路请拆成不同阶段 |
| AgePyramid | Pyramid。传入左右两组非负计数，组件处理左侧镜像 |
| SiteMap | segments 按颈段、胸上、中、下段传入四个 Item。selected 为当前分段名称，select 返回 Item。示意图不用于定位诊断 |
| SurvivalChart | Survival。传入外部算好的时间（月）、生存概率（0 至 1）点列，时间升序。仅渲染阶梯曲线，不做统计估计、置信区间或显著性检验 |
| RiskTable | 与 SurvivalChart 共用数据，atRisk 每行对应一条曲线，每列对应 months 的一个时点 |

九种 ECharts 图表使用 data、label、height，select 事件返回 Pick，包含 name、series、value、index 和可选 coordinates。热力图返回状态文本。没有数据时面板显示暂无数据。挂载时自动监听尺寸，卸载时释放图表实例。

## 运行与复用

在工程根目录安装依赖后运行 npm run dashboard 构建离线页，npm run test:dashboard 用本机 Edge 验证交互。预览文件可单独复制到离线电脑。源码包的演示页刷新按钮模拟加载，正式页面通过 refresh 事件绑定请求。

接入业务数据时，统计范围、时间点、去重方式和权限由上层业务确定。下钻要按当前授权重新查询。不要向未授权浏览器传输明细或身份标识。


## 档案查阅

离线示例页的「档案查阅」提供整柜和独立抽屉两种交互。两个组件都使用 ArchiveFile 数组，id 必须在当前患者内唯一，stamp 使用本地 ISO 日期或日期时间。日期未记录时传空字符串，排在末尾。同一时点按 id 排序。每组最多八份，文件编号跨组连续。

```vue
<script setup lang="ts">
import { FileCabinet, FileDrawer, type ArchiveFile } from './frontend/dashboard'
const files: ArchiveFile[] = [
  {id: 1, version: 2, title: '病理报告', stamp: '2026-03-09T09:10',
   stage: '治疗', category: '病理', summary: '仿真报告'}
]
</script>
<template>
  <FileCabinet owner="仿真患者" :files="files" :stages="['早筛','诊断','治疗','随访']" :categories="['检验','CT','病理']"/>
  <FileDrawer label="治疗 · 病理" :files="files" :tone="4"/>
</template>
```

单抽屉由调用方传入同一组文件。整柜按 stage 和 category 精确分组，自动追加未在列表中预设的维度。select 事件返回所选文件，release 事件用于释放预览资源。默认显示 summary，业务方可以通过 #preview="{file}" 插槽提供报告视图。每次打开原件时，调用方按用户、机构、患者、文件及版本重新核验权限。撤回时移除对应条目，变更时更新 version，组件会关闭旧预览。

## ArchiveWorkspace

在患者档案柜中组合 FileCabinet、FileDrawer、ArchiveTray 和按需加载的阅览区。保留 FileCabinet 的独立用法。Vue 接入示例见 modules/course/View.vue。组件库的 HTML 演示单独使用仿真数据。

- files、owner、stages、categories 为当前患者目录、患者标识、阶段与类型顺序。文件 id 在当前目录内唯一。影像系列可传 frames，每帧包含 id 和 version。
- original(file, page, signal, thumb) 返回 Promise<Blob>。page 从零计数。请求方负责按当前患者、权限、发布版本读取数据并响应取消。支持 PDF、PNG、JPEG、WebP、纯文本及服务端转换后的影像帧。
- select、release 和 preview 插槽用于原有详情。单击文件打开原件，点详情查看结构化内容或进入专业影像模块。通过阅览篮重排最多四栏。
- 按会话和患者标识设置组件 key。离开患者或目录版本变化会清空临时阅览状态。阅读页在同源 iframe 中按需创建，持有有限的内存缓存。
- 用 node tests/archive.mjs 和 node tests/reader.mjs 在带仿真数据的项目环境验证。可通过 BOARD_URL 指定本地服务地址。

