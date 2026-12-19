#!/usr/bin/env bash
# 从 Windows Edge 书签重新生成收藏导航，直接写入 collections/bookmark/app.html
# 用法：bash scripts/sync-bookmark.sh [--offline]
#   --offline  跳过联网补抓 favicon（更快，图标用本地缓存）
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"

LOCALAPPDATA="/mnt/c/Users/imach/AppData/Local" \
  python3 "$REPO/scripts/build_links_dashboard.py" "$@"

echo "已生成 $REPO/collections/bookmark/app.html"
git -C "$REPO" status --short