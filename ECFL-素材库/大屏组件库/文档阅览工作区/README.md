# 文档阅览工作区（独立版）

[打开阅览工作区](preview/index.html) · [查看图标](preview/icons.html) · [操作说明](preview/使用说明.txt)

本组件单独运行，可用 iframe 嵌入，建议使用宽度至少 1100px 的桌面视口。默认空白、不同步。组件内置单个患者的仿真数据，不依赖业务路由或后端，不包含档案柜联动。阅览篮及阅读状态只在当前页面保留。

使用 Node 22 在本目录运行 npm ci 和 node build.cjs 可重建 preview。src/app.js 负责分栏与选择，src/viewer.js 负责 PDF、图像、同步及放大镜，src/model.js 提供文件索引，src/samples.js 为仿真数据。依赖授权见 preview/LICENSES.txt。
