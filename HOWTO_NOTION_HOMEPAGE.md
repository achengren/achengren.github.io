# 将 Notion 笔记库接入个人主页

> 在 Notion 里管理笔记，主页自动同步渲染，风格统一，支持筛选。

## 整体架构

```
Notion（内容编辑） ──► Notion API ──► Python 脚本拉取 ──► JSON 文件 ──► 前端渲染
                                        │
                              GitHub Actions 定时/手动触发
```

核心思路：Notion 做 CMS，代码负责展示。改内容不改代码，改代码不动内容。

## 第一步：Notion 侧准备

### 1.1 搭建笔记数据库

在 Notion 里创建一个 Database（表格视图），建议包含以下字段：

| 属性名   | 类型         | 用途         |
| -------- | ------------ | ------------ |
| 标题     | Title        | 笔记标题     |
| 类型     | Select       | 分类（书/文章/视频等） |
| 评分     | Select       | 星级评分     |
| 日期     | Date         | 阅读日期     |
| 评论     | Text         | 一句话点评   |

可以直接复制 Notion 社区模板来快速搭建。

### 1.2 创建 Notion Integration

1. 打开 [notion.so/my-integrations](https://www.notion.so/my-integrations)
2. 点击 **New integration**
   - Name: 随便填（比如 `Homepage`）
   - Capabilities: 勾选 **Read content** 即可
   - 关联的 Workspace 选择对应的
3. 创建后复制 **Internal Integration Secret**（`ntn_` 或 `secret_` 开头），妥善保存

### 1.3 授权数据库

1. 在 Notion 里打开你的笔记页面
2. 右上角 `...` → **Connections** → 添加刚创建的 Integration

这一步很关键——Integration 不会自动获得所有数据库权限，需要手动授权。

### 1.4 获取数据库 ID

Notion 页面链接格式为：
```
https://xxx.notion.site/Page-Name-<32位十六进制ID>
```

如果你的页面包含嵌套数据库（比如页面内部嵌了一个 Database View），需要找到内嵌数据库的 ID：

```bash
curl -s "https://api.notion.com/v1/blocks/<PAGE_ID>/children?page_size=50" \
  -H "Authorization: Bearer <YOUR_TOKEN>" \
  -H "Notion-Version: 2022-06-28"
```

结果中 `type` 为 `child_database` 的 block 就是你的数据库，记录它的 ID。

## 第二步：数据拉取脚本

创建一个 Python 脚本，调用 Notion API 查询数据库，解析后输出 JSON。

```python
# scripts/fetch-notes.py
import json, os, subprocess

NOTION_TOKEN = os.environ['NOTION_TOKEN']
DATABASE_ID = '<YOUR_DATABASE_ID>'
OUTPUT = 'assets/data/notes.json'

def fetch_all():
    """遍历分页，拉取全部记录"""
    results = []
    cursor = None
    while True:
        body = json.dumps({'start_cursor': cursor} if cursor else {})
        res = subprocess.run([
            'curl', '-s', '-X', 'POST',
            f'https://api.notion.com/v1/databases/{DATABASE_ID}/query',
            '-H', f'Authorization: Bearer {NOTION_TOKEN}',
            '-H', 'Notion-Version: 2022-06-28',
            '-H', 'Content-Type: application/json',
            '-d', body,
        ], capture_output=True, text=True)
        data = json.loads(res.stdout)
        results.extend(data.get('results', []))
        if not data.get('has_more'):
            break
        cursor = data.get('next_cursor')
    return results

def extract_note(page):
    """从 Notion page 对象中提取所需字段"""
    props = page['properties']
    pid = page['id'].replace('-', '')
    purl = page.get('url', f'https://www.notion.so/{pid}')

    def get_title(p):
        return ''.join(t['plain_text'] for t in (p or {}).get('title', []))
    def get_select(p):
        return (p or {}).get('select', {}).get('name', '') if (p or {}).get('select') else ''
    def get_text(p):
        return ''.join(t['plain_text'] for t in (p or {}).get('rich_text', []))
    def get_date(p):
        return (p or {}).get('date', {}).get('start', '') if (p or {}).get('date') else ''

    return {
        'id': pid,
        'url': purl,
        'title': get_title(props.get('标题')),
        'type': get_select(props.get('类型')),
        'rating': get_select(props.get('评分')),
        'date': get_date(props.get('日期')),
        'comment': get_text(props.get('评论')),
    }

def main():
    print('Fetching notes from Notion...')
    pages = fetch_all()
    notes = [extract_note(p) for p in pages]
    with open(OUTPUT, 'w') as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    print(f'Wrote {len(notes)} notes to {OUTPUT}')

if __name__ == '__main__':
    main()
```

> 使用 `subprocess` 调 `curl` 而非 `requests` 库，是为了在任何安装了 Python 的环境直接运行，零依赖。

输出的 JSON 示例：

```json
[
  {
    "id": "38b52899dc1d80a79ab1d0528a31c20c",
    "url": "https://www.notion.so/38b52899dc1d80a79ab1d0528a31c20c",
    "title": "浅谈飞机进气道设计与附面层",
    "type": "工程",
    "rating": "★★★",
    "date": "2025-12-26",
    "comment": ""
  }
]
```

## 第三步：前端渲染

主页是纯静态 HTML + CSS + JS。笔记板块的核心逻辑：

### 3.1 异步加载数据

```javascript
const res = await fetch('assets/data/notes.json');
const notes = await res.json();
```

### 3.2 筛选组件

用自定义下拉菜单替代原生 `<select>`，实现 Notion 风格的筛选交互：

```javascript
class NotesFilter {
  constructor(filterEl, gridEl) {
    this.filterEl = filterEl;  // 筛选栏容器
    this.gridEl = gridEl;      // 卡片网格容器
    this.activeType = null;    // 当前选中的类型筛选
    this.activeRating = null;  // 当前选中的评分筛选
  }

  renderFilters() {
    // 从数据中提取所有不重复的类型和评分
    // 渲染自定义下拉：Trigger 按钮 + 弹出选项菜单
    // 点击 Trigger → toggle .open → 菜单淡入弹出
    // 点击选项 → 更新筛选状态 → 重新渲染
    // 点击页面其他地方 → 自动关闭
  }

  renderGrid() {
    // 根据 activeType/activeRating 过滤笔记
    // 渲染卡片网格：标题 + 类型标签 + 评分 + 日期
  }
}
```

### 3.3 下拉菜单样式关键点

```css
/* 按钮和菜单等宽，浅灰背景 */
.notes-dropdown {
  position: relative;
  min-width: 120px;
}

/* 弹出动画 */
.notes-dropdown-menu {
  display: none;
  opacity: 0;
  transform: translateY(-4px);
  transition: opacity 0.12s ease, transform 0.12s ease;
}

.notes-dropdown.open .notes-dropdown-menu {
  display: block;
  opacity: 1;
  transform: translateY(0);
}

/* 点击外部关闭 —— 在 JS 中通过 document click 事件实现 */
```

## 第四步：自动化同步

### 4.1 GitHub Actions 工作流

创建 `.github/workflows/sync-notes.yml`：

```yaml
name: Sync Notion Notes

on:
  schedule:
    - cron: '37 7 * * *'   # 每天 UTC 07:37 自动运行
  workflow_dispatch:        # 支持手动触发

jobs:
  sync:
    runs-on: ubuntu-latest
    permissions:
      contents: write       # 需要 push 权限
    steps:
      - uses: actions/checkout@v4

      - name: Fetch notes from Notion
        env:
          NOTION_TOKEN: ${{ secrets.NOTION_TOKEN }}
        run: python3 scripts/fetch-notes.py

      - name: Commit and push if changed
        run: |
          if ! git diff --quiet assets/data/notes.json; then
            git config user.name 'github-actions[bot]'
            git config user.email 'github-actions[bot]@users.noreply.github.com'
            git add assets/data/notes.json
            git commit -m 'Sync notes from Notion'
            git push
          fi
```

### 4.2 配置 Secret

在 GitHub 仓库 **Settings → Secrets and variables → Actions** 中添加：

- Name: `NOTION_TOKEN`
- Value: 第一步中复制的 Integration Secret

### 4.3 本地开发

将 Token 写入 shell 配置文件：

```bash
echo 'export NOTION_TOKEN="ntn_..."' >> ~/.bashrc
source ~/.bashrc
```

之后本地运行：

```bash
python3 scripts/fetch-notes.py   # 手动拉取最新数据
```

> **不要将 Token 提交到 Git 仓库。** 脚本中始终用 `os.environ['NOTION_TOKEN']` 从环境变量读取。

## 工作流总结

```
日常使用：
  在 Notion 里写/改笔记 → 自动同步（每天一次）
  或去 GitHub Actions → Run workflow → 即时同步

偶尔：
  本地 python3 scripts/fetch-notes.py → 本地预览
```

## 为什么不用 iframe

Notion 公开页面会设置 `X-Frame-Options: SAMEORIGIN`，无法通过 `<iframe>` 嵌入外部网站。Notion API + 原生渲染是更可靠的方案，且能完全控制样式，与网站风格统一。

## 可选增强

- **封面图**：Notion Database 页面可设置封面，API 返回 `page.cover` 字段，渲染到卡片上
- **全文展示**：通过 API 拉取 page content blocks，在主页直接渲染笔记正文
- **搜索**：基于 JSON 数据做客户端搜索
- **排序**：按日期、评分排序，切换列表/网格视图
