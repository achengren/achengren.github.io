# 将 Notion 笔记合集同步到个人主页

在 Notion 编辑笔记。GitHub Actions 每两小时读取合集，在 Actions 临时工作目录生成 assets/data/notes.json，然后打包并直接部署 GitHub Pages。向 main 推送任意代码变更、手动运行 Sync Notion Notes 也会执行相同流程。工作流不提交或推送 Git 数据。如果读取失败，部署会被跳过，线上继续使用上次成功发布的版本。仓库里的 JSON 用于本地预览。

## 首次启用或恢复

1. 在 Notion 的 Blog 父页面的 Connections 中添加有 Read content 权限的 integration。
2. 在 GitHub 仓库 Settings → Secrets and variables → Actions 中设置仓库 secret NOTION_TOKEN。脚本已内置 Blog 页面 ID。
3. 将同步代码合入 main，在 Settings → Pages → Build and deployment → Source 选择 GitHub Actions。
4. 打开 Actions → Sync Notion Notes。如果显示已停用，点击 Enable workflow，再从 main 运行 Run workflow。
5. 检查 Fetch notes from Notion 输出的条数和 Deploy GitHub Pages 的结果。打开线上首页，在 Notes 中核对一条最近改过的标题。定时运行可能排队延迟。

## 同步范围

默认从 [Blog](https://achengren.notion.site/Blog-4c452899dc1d83bea7830119827a803f) 开始。要切换父页面，在仓库 Actions Variables 设置 NOTION_ROOT_PAGE_ID 为该页面 ID，并将该页连接到 integration。此模式收录其下的子页面和内嵌数据库条目，递归处理多层目录，跳过外部链接和同步块。标题按 Notion 的 title 属性类型识别，其余字段沿用现有中文列名。Notion 视图的筛选条件不会自动应用。卡片优先链接到笔记公开地址，其余使用 Notion 页面地址，访问权限由 Notion 控制。

## 定位问题

- Missing NOTION_TOKEN 表示运行环境没有收到该密钥。
- HTTP 401 时检查 integration token，HTTP 403 或 404 时检查数据源 ID、数据库 Connections 和 integration 的读取权限。
- 长期没有定时运行记录时，检查工作流是否因仓库不活跃而被停用。
- 本地需要真实数据时，在仓库根目录设置环境变量 NOTION_TOKEN 后运行 python3 scripts/fetch-notes.py。此命令更新本地预览文件。
