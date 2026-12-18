#!/usr/bin/env bash
# 从 Windows Edge 书签重新生成收藏导航，并同步到 bookmark/app.html
# 用法：bash scripts/sync-bookmark.sh [--offline]
#   --offline  跳过联网补抓 favicon（更快，图标用本地缓存）
set -euo pipefail

VAULT="/mnt/c/Users/imach/OneDrive/Vault/Collection"
REPO="$(cd "$(dirname "$0")/.." && pwd)"

LOCALAPPDATA="/mnt/c/Users/imach/AppData/Local" \
  python3 "$VAULT/.scripts/build_links_dashboard.py" "$@"

cp "$VAULT/index.html" "$REPO/bookmark/app.html"
echo "已同步到 $REPO/bookmark/app.html"
git -C "$REPO" status --short