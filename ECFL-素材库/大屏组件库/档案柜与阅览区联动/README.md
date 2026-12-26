# ECFL 档案联动样稿

独立评审版本。入口为 preview/index.html，操作说明见 preview/使用说明.txt。柜体与抽屉使用组件库的 Vue 组件副本，src/cabinet.js 负责切换与共享阅览篮，src/app.js 负责检索筛选和阅览状态。没有接入正式路由或后端。

使用 Node 22 执行 npm ci 和 node build.cjs 可重建离线页面。项目接入版位于 platform/frontend/dashboard/ArchiveWorkspace.vue，在 platform 目录运行 node tests/reader.mjs 可验证项目联动功能。
