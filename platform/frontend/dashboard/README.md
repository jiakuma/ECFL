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
| PathSankey | Flow。只传入无环、有向、非负权重的路径。复诊回路请拆成不同阶段 |
| AgePyramid | Pyramid。传入左右两组非负计数，组件处理左侧镜像 |
| SiteMap | segments 按颈段、胸上、中、下段传入四个 Item。selected 为当前分段名称，select 返回 Item。示意图不用于定位诊断 |
| SurvivalChart | Survival。传入外部算好的时间（月）、生存概率（0 至 1）点列，时间升序。仅渲染阶梯曲线，不做统计估计、置信区间或显著性检验 |
| RiskTable | 与 SurvivalChart 共用数据，atRisk 每行对应一条曲线，每列对应 months 的一个时点 |

九种 ECharts 图表使用 data、label、height，select 事件返回 Pick，包含 name、series、value、index 和可选 coordinates。热力图返回状态文本。没有数据时面板显示暂无数据。挂载时自动监听尺寸，卸载时释放图表实例。

## 运行与复用

在工程根目录安装依赖后运行 npm run dashboard 构建离线页，npm run test:dashboard 用本机 Edge 验证交互。预览文件可单独复制到离线电脑。源码包的演示页刷新按钮模拟加载，正式页面通过 refresh 事件绑定请求。

接入业务数据时，统计范围、时间点、去重方式和权限由上层业务确定。下钻要按当前授权重新查询。不要向未授权浏览器传输明细或身份标识。

