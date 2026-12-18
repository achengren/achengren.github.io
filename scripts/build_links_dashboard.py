#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 Edge 书签 + favicon 缓存生成单文件离线导航页。

设计语言：Notion 风格（灰白极简），与个人主页 achengren.github.io 配套。
- 保留书签文件夹层级（子文件夹渲染为分区内子标题）
- favicon 内嵌，单文件离线

用法：
  python build_links_dashboard.py             # 从 Edge 书签重新生成
  python build_links_dashboard.py --offline   # 不联网补抓图标
"""
import base64
import json
import os
import re
import shutil
import socket
import sqlite3
import ssl
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent       # 仓库 scripts/
VAULT = SCRIPTS.parent                          # 仓库根目录
OUT = VAULT / "bookmark" / "app.html"           # 导航页 = bookmark/app.html
EDGE_DEFAULT = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Microsoft" / "Edge" / "User Data" / "Default"
BOOKMARKS = EDGE_DEFAULT / "Bookmarks"
FAVICONS = EDGE_DEFAULT / "Favicons"
ICON_CACHE = SCRIPTS / "icon_fallbacks.json"

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


# ────────────────────────── 书签加载（保留层级） ──────────────────────────

def load_bookmarks():
    data = json.loads(BOOKMARKS.read_text(encoding="utf-8"))
    links = []

    def walk(node, trail):
        for child in node.get("children", []):
            if child.get("type") == "folder":
                walk(child, trail + [child.get("name", "未命名")])
            elif child.get("type") == "url" and child.get("url") and trail:
                links.append({
                    "t": child.get("name") or child["url"],
                    "u": child["url"],
                    "g": trail[0],
                    "trail": "/".join(trail),
                })

    # 只以收藏夹栏为数据源；其他/移动收藏夹及无文件夹归属的散链接不纳入
    root = data["roots"].get("bookmark_bar")
    if root and root.get("children"):
        walk(root, [])

    tree = []
    seen = {}
    for x in links:
        g = x["g"]
        if g not in seen:
            seen[g] = {"name": g, "count": 0, "children": []}
            tree.append(seen[g])
        seen[g]["count"] += 1
        rest = x["trail"][len(g):].lstrip("/")
        if rest:
            sub = rest.split("/")[0]
            for c in seen[g]["children"]:
                if c["name"] == sub:
                    c["count"] += 1
                    break
            else:
                seen[g]["children"].append({"name": sub, "count": 1})
    return links, tree


# ────────────────────────── favicon 提取 ──────────────────────────

def load_icons(urls):
    """两级匹配 favicon 缓存：先精确 URL，再同域名兜底。"""
    result = {}
    if not FAVICONS.exists():
        return result
    tmp = Path(tempfile.gettempdir()) / "wb_favicons_readonly.db"
    try:
        shutil.copy2(FAVICONS, tmp)
        conn = sqlite3.connect(tmp)
        try:
            wanted = set(urls)
            # 第一级：精确 URL 命中（挑宽度最大的位图）
            exact = {}
            rows = conn.execute(
                "SELECT m.page_url, b.image_data, b.width FROM icon_mapping m "
                "JOIN favicon_bitmaps b ON b.icon_id = m.icon_id "
                "WHERE m.page_url IN (%s) AND b.width >= 16 ORDER BY b.width DESC"
                % ",".join("?" * len(wanted)),
                tuple(wanted),
            ).fetchall() if wanted else []
            for page_url, img, _w in rows:
                if img and page_url not in exact:
                    exact[page_url] = img

            # 第二级：按域名聚合缓存里的所有图标，供未命中者兜底
            by_domain = {}
            rows2 = conn.execute(
                "SELECT m.page_url, b.image_data, b.width FROM icon_mapping m "
                "JOIN favicon_bitmaps b ON b.icon_id = m.icon_id "
                "WHERE b.width >= 16 ORDER BY b.width DESC"
            ).fetchall()
            for page_url, img, _w in rows2:
                if not img:
                    continue
                host = urllib.parse.urlsplit(page_url).hostname or ""
                host = host.lower()
                if host.startswith("www."):
                    host = host[4:]
                if host not in by_domain:
                    by_domain[host] = img

            for u in wanted:
                if u in exact:
                    result[u] = "data:image/png;base64," + base64.b64encode(exact[u]).decode("ascii")
                    continue
                host = (urllib.parse.urlsplit(u).hostname or "").lower()
                if host.startswith("www."):
                    host = host[4:]
                if host in by_domain:
                    result[u] = "data:image/png;base64," + base64.b64encode(by_domain[host]).decode("ascii")
        finally:
            conn.close()
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return result


def fetch_site_favicons(missing):
    """对缓存仍缺图标的链接，直接请求 站点/favicon.ico 补齐（结果持久缓存）。"""
    if not missing:
        return {}
    cache = {}
    if ICON_CACHE.exists():
        try:
            cache = json.loads(ICON_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    todo = {}
    for u in missing:
        host = (urllib.parse.urlsplit(u).hostname or "").lower()
        if not host or is_private(host):
            continue
        base = host[4:] if host.startswith("www.") else host
        if base not in cache and base not in todo:
            todo[base] = f"https://{host}/favicon.ico"

    if todo:
        print(f"联网补抓 {len(todo)} 个站点的 favicon…")

        def _sniff_pack(data):
            if data[:8] == b"\x89PNG\r\n\x1a\n":
                mime = "image/png"
            elif data[:3] == b"\xff\xd8\xff":
                mime = "image/jpeg"
            elif data[:6] in (b"GIF87a", b"GIF89a"):
                mime = "image/gif"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                mime = "image/webp"
            elif data[:2] == b"BM":
                mime = "image/bmp"
            elif b"<svg" in data[:512] or b"<?xml" in data[:128]:
                mime = "image/svg+xml"
            else:
                mime = "image/x-icon"
            return mime, base64.b64encode(data).decode("ascii")

        def _grab(item):
            base, url = item
            try:
                req = urllib.request.Request(url, headers=UA)
                with _open(req, 10) as r:
                    data = r.read(512 * 1024)
                ctype = r.headers.get("Content-Type", "")
                if not data or "html" in ctype.lower():
                    # favicon.ico 落空：抓首页解析 <link rel="icon">
                    return base, _grab_from_html(base) or None
                return base, _sniff_pack(data) or None
            except Exception:
                return base, _grab_from_html(base) or None

        def _grab_from_html(base):
            for scheme in ("https", "http"):
                try:
                    req = urllib.request.Request(f"{scheme}://{base}/", headers=UA)
                    with _open(req, 8) as r:
                        data = r.read(200 * 1024)
                    if not data:
                        continue
                    html = data.decode("utf-8", errors="ignore")
                    m = (re.search(r'<link[^>]+rel=["\'](?:shortcut )?icon["\'][^>]+href=["\']([^"\']+)["\']', html, re.I)
                         or re.search(r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\'](?:shortcut )?icon["\']', html, re.I))
                    if not m:
                        continue
                    href = m.group(1)
                    if href.startswith("//"):
                        href = "https:" + href
                    elif href.startswith("/"):
                        href = f"https://{base}" + href
                    elif not href.startswith("http"):
                        href = f"https://{base}/" + href
                    req2 = urllib.request.Request(href, headers=UA)
                    with _open(req2, 10) as r2:
                        icon = r2.read(512 * 1024)
                    if icon and "html" not in r2.headers.get("Content-Type", "").lower():
                        return _sniff_pack(icon)
                except Exception:
                    continue
            return None

        with ThreadPoolExecutor(max_workers=12) as ex:
            for base, hit in ex.map(_grab, todo.items()):
                cache[base] = hit if hit else None
        ICON_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    out = {}
    for u in missing:
        host = (urllib.parse.urlsplit(u).hostname or "").lower()
        base = host[4:] if host.startswith("www.") else host
        hit = cache.get(base)
        if hit:
            out[u] = f"data:{hit[0]};base64,{hit[1]}"
    return out


# ────────────────────────── 链接健康探测 ──────────────────────────

def is_private(host):
    if not host:
        return True
    host = host.lower().strip()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    if host.startswith(("192.168.", "10.", "169.254.")):
        return True
    if host.startswith("172."):
        try:
            second = int(host.split(".")[1])
            return 16 <= second <= 31
        except (ValueError, IndexError):
            pass
    return False


def _open(req, timeout, verify=True):
    if verify:
        return urllib.request.urlopen(req, timeout=timeout)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return urllib.request.urlopen(req, timeout=timeout, context=ctx)


# ────────────────────────── 渲染 ──────────────────────────

AUX = [
    ("mint", "#e4f0ec", "#259675", "#9bd5be", "#0f3d30"),
    ("cyan", "#e4f0f0", "#258e96", "#9bd0d5", "#123c40"),
    ("violet", "#ece4f0", "#6d2596", "#be9bd5", "#3a1a4d"),
    ("magenta", "#f0e4e9", "#962566", "#d59bb8", "#4d1233"),
]


def aux_css():
    """为每个分类分配一组书生辅助色（L1 底 / L4 字，暗色 L2 底 / 深字）。"""
    rules = []
    for name, l1, l4, l2, dark_text in AUX:
        rules.append(
            f'.cat-{name}{{background:{l1};color:{l4}}}'
            f'html[data-theme="dark"] .cat-{name}{{background:{l2};color:{dark_text}}}'
        )
    return "".join(rules)


def vault_uri():
    # WSL 下 /mnt/c/... 需转回 Windows 盘符路径，否则「打开工作目录」链接失效
    m = re.match(r"^/mnt/([a-z])/(.*)$", str(VAULT))
    if m:
        return "file:///" + m.group(1).upper() + ":/" + m.group(2)
    return VAULT.as_uri()


def render():
    links, tree = load_bookmarks()
    icons = load_icons([x["u"] for x in links])
    if not ARGS.offline:
        missing = [x["u"] for x in links if x["u"] not in icons]
        icons.update(fetch_site_favicons(missing))
    for x in links:
        x["icon"] = icons.get(x["u"], "")

    stats = {
        "total": len(links),
        "icons": len(icons),
    }
    payload = json.dumps({"links": links, "tree": tree, "stats": stats}, ensure_ascii=False)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    doc = (HTML_TPL
           .replace("__DATA__", payload)
           .replace("__TIME__", now)
           .replace("__COUNT__", str(stats["total"]))
           .replace("__VAULT_URI__", vault_uri())
           .replace("__AUXCSS__", aux_css()))
    OUT.write_text(doc, encoding="utf-8")
    print(f"生成完成：{OUT}")
    print(f"书签 {stats['total']} 条 / 分类 {len(tree)} 个 / 内嵌图标 {stats['icons']} 个")
    print(f"文件大小：{OUT.stat().st_size / 1024:.0f} KB")


HTML_TPL = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2NCA2NCI+PHJlY3Qgd2lkdGg9IjY0IiBoZWlnaHQ9IjY0IiByeD0iMTQiIGZpbGw9IiMxNjJmNTIiLz48cmVjdCB4PSIxMyIgeT0iMTMiIHdpZHRoPSIxNyIgaGVpZ2h0PSIxNyIgcng9IjMuNSIgZmlsbD0iI2VhZjFmOCIvPjxyZWN0IHg9IjM0IiB5PSIxMyIgd2lkdGg9IjE3IiBoZWlnaHQ9IjE3IiByeD0iMy41IiBmaWxsPSIjZWFmMWY4Ii8+PHJlY3QgeD0iMTMiIHk9IjM0IiB3aWR0aD0iMTciIGhlaWdodD0iMTciIHJ4PSIzLjUiIGZpbGw9IiNlYWYxZjgiLz48cGF0aCBkPSJNMzQgMzQgaDE3IHYxNyBsLTguNS02IC04LjUgNnoiIGZpbGw9IiNlYWYxZjgiLz48L3N2Zz4=" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" media="print" onload="this.onload=null;this.media='all'">
<title>收藏导航</title>
<style>
:root{
  --accent:#2383e2;
  --rail:260px;
  --text:#1a1a1a; --text-muted:#6b6b6b; --text-subtle:#9b9b9b;
  --bg:#ffffff; --bg-soft:#f7f7f5; --bg-cool:#f1f1f0; --bg-white:#ffffff;
  --border:#e9e9e7; --border-strong:#d9d9d7; --tile:#d9d9d7;
  --shadow:0 1px 3px rgba(0,0,0,0.04);
  --font-sans:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','HarmonyOS Sans SC',sans-serif;
  --font-mono:ui-monospace,'SF Mono',Consolas,'JetBrains Mono',monospace;
}
*{box-sizing:border-box}
body{margin:0;color:var(--text);background:var(--bg);font-family:var(--font-sans);font-size:14px;line-height:1.6;
  min-height:100vh;display:flex;flex-direction:column}
a{color:inherit;text-decoration:none}

#top-nav{position:fixed;top:0;right:0;bottom:0;width:var(--rail);z-index:100;
  display:flex;flex-direction:column;align-items:stretch;justify-content:flex-start;
  padding:16px 0;background:var(--bg-soft);border-left:1px solid var(--border);overflow-y:scroll;
  overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:rgba(0,0,0,0.18) transparent}
#top-nav::-webkit-scrollbar{width:6px}
#top-nav::-webkit-scrollbar-track{background:transparent}
#top-nav::-webkit-scrollbar-thumb{background:rgba(0,0,0,0.18);border-radius:3px}
#top-nav::-webkit-scrollbar-thumb:hover{background:rgba(0,0,0,0.30)}
.nav-links{display:flex;flex-direction:column;align-items:stretch;gap:2px;padding:0 10px}
.nav-links a{display:flex;align-items:center;justify-content:space-between;height:34px;padding:0 10px;
  color:var(--text-muted);font-size:14px;font-weight:500;white-space:nowrap;font-family:var(--font-sans);
  border-radius:4px;transition:color .15s,background .15s}
.nav-links a:hover{color:var(--text);background:var(--bg-cool)}
.nav-links a.active{color:var(--text);background:var(--bg-cool)}
.nav-links a .n{font-family:var(--font-sans);font-size:11px;color:var(--text-subtle);margin-left:8px}
body{padding-right:var(--rail)}
.searchbar{padding:24px 32px 0;display:grid;grid-template-columns:36px minmax(0,640px) 36px;justify-content:center;align-items:center;gap:16px}
.nav-search{position:relative;width:100%;min-width:0;max-width:640px}
.nav-search input{width:100%;height:36px;padding:0 12px 0 34px;background:var(--bg-white);
  border:1px solid var(--border-strong);color:var(--text);font-family:var(--font-sans);font-size:13px;outline:none;
  transition:border-color .15s,background .15s;border-radius:5px}
.nav-search input::placeholder{color:var(--text-subtle)}
.nav-search input:focus{border-color:var(--accent)}
.nav-search svg{position:absolute;left:11px;top:50%;transform:translateY(-50%);opacity:.7;color:var(--text-subtle)}
.icon-btn,.grid-btn{width:36px;height:36px;flex:0 0 36px;display:flex;align-items:center;justify-content:center;
  background:var(--bg-white);border:1px solid var(--border-strong);color:var(--text-muted);cursor:pointer;font-size:14px;
  font-family:var(--font-sans);border-radius:4px;transition:background .15s,border-color .15s,color .15s}
.icon-btn:hover,.grid-btn:hover{background:var(--bg-cool);border-color:var(--border-strong);color:var(--text)}
.grid-btn.active{background:var(--bg-cool);border-color:var(--border-strong);color:var(--text)}

main{max-width:1240px;margin:0 auto;padding:36px 32px 60px;flex:1;width:100%;box-sizing:border-box}
.sec-head{display:flex;align-items:baseline;gap:12px;margin-bottom:20px}
.sec-head h2{font-family:var(--font-sans);font-size:22px;margin:0;font-weight:600;letter-spacing:.03em}
.sec-head .sub{font-size:12px;color:var(--text-muted);font-family:var(--font-mono)}

.sub-head{display:flex;align-items:center;gap:8px;margin:24px 0 12px}
.sub-head h3{font-size:13px;font-weight:600;margin:0;color:var(--text)}
.sub-head .sub{font-family:var(--font-mono);font-size:11px;color:var(--text-subtle)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:0}

.card{display:flex;align-items:center;gap:11px;padding:13px 14px;background:var(--bg-white);
  min-width:0;position:relative;transition:background .12s;
  box-shadow:0 0 0 1px var(--border)}
.card.c-tl{border-top-left-radius:6px}
.card.c-tr{border-top-right-radius:6px}
.card.c-bl{border-bottom-left-radius:6px}
.card.c-br{border-bottom-right-radius:6px}
.card:hover{background:var(--bg-cool)}
.ico{width:32px;height:32px;flex:0 0 32px;background:var(--tile);color:var(--text);
  display:flex;align-items:center;justify-content:center;font-family:var(--font-sans);font-size:16px;
  font-weight:600;overflow:hidden;border-radius:4px}
.card:hover .ico{background:var(--bg-white)}
.ico img{width:20px;height:20px;object-fit:contain}
.body{min-width:0;flex:1}
.name{font-size:13px;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}
.host{font-size:11px;color:var(--text-subtle);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  margin-top:2px;font-family:var(--font-mono);display:flex;align-items:center;gap:6px}

.empty{color:var(--text-muted);padding:80px 0;text-align:center;font-size:14px}
.site-foot{max-width:1240px;margin:0 auto;padding:18px 32px 40px;border-top:1px solid var(--border);
  display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;
  color:var(--text-subtle);font-size:11px;font-family:var(--font-mono)}
.site-foot a{color:var(--accent);border-bottom:1px solid var(--accent)}
@media(max-width:760px){
  :root{--rail:124px}
  #top-nav{padding:12px 0}
  .nav-links{padding:0 6px}
  .nav-links a{height:34px;padding:0 7px;font-size:13px}
  .nav-links a .n{display:none}
  .searchbar{padding:18px 14px 0;gap:10px}
  main{padding:20px 14px 40px}
  .site-foot{padding:18px 14px 32px}
}
</style>
</head>
<body>
<nav id="top-nav">
  <div class="nav-links" id="navlinks"></div>
</nav>
<div class="searchbar">
  <button class="grid-btn" id="allBtn" title="全部书签" aria-label="全部书签" onclick="return go('__all__')"><svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><circle cx="3" cy="3" r="1.6"/><circle cx="8" cy="3" r="1.6"/><circle cx="13" cy="3" r="1.6"/><circle cx="3" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13" cy="8" r="1.6"/><circle cx="3" cy="13" r="1.6"/><circle cx="8" cy="13" r="1.6"/><circle cx="13" cy="13" r="1.6"/></svg></button>
  <div class="nav-search">
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>
    <input id="q" type="search" placeholder="Search bookmarks · Enter to search Bing" autocomplete="off" />
  </div>
</div>
<main id="main"></main>
<footer class="site-foot">
  <span>数据来源：Edge 收藏夹栏 · __COUNT__ 条链接</span>
  <span><a href="__VAULT_URI__" title="打开工作目录">打开工作目录</a> · 更新于 __TIME__</span>
</footer>
<script>
const DATA = __DATA__;
const $ = s => document.querySelector(s);
let active = "portals";

function hostOf(u){try{return new URL(u).hostname.replace(/^www\./,"")}catch(e){return u.split("/")[0]}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}

function renderNav(){
  $("#navlinks").innerHTML = DATA.tree.map(t =>
    `<a href="#" class="${active===t.name?"active":""}" onclick="return go('${esc(t.name).replace(/'/g,"&#39;")}')">${esc(t.name)}<span class="n">${t.count}</span></a>`
  ).join("");
  $("#allBtn").classList.toggle("active", active === "__all__");
}

function go(g){ active = g; renderNav(); renderContent(); window.scrollTo(0,0); return false; }

function cardHTML(x){
  const initial = esc(x.t.trim().charAt(0).toUpperCase() || "?");
  const ico = x.icon
    ? `<div class="ico"><img src="${x.icon}" alt="" onerror="this.parentNode.textContent='${initial}'"/></div>`
    : `<div class="ico">${initial}</div>`;
  return `<a class="card" href="${esc(x.u)}" target="_blank" rel="noopener" title="${esc(x.u)}">${ico}<div class="body"><div class="name">${esc(x.t)}</div><div class="host">${esc(hostOf(x.u))}</div></div></a>`;
}

function renderContent(){
  const q = $("#q").value.trim().toLowerCase();
  let list = DATA.links.filter(x => {
    const gOK = active === "__all__" || x.g === active;
    const hay = (x.t + " " + x.u + " " + x.trail).toLowerCase();
    return gOK && (!q || hay.includes(q));
  });
  if (!list.length){ $("#main").innerHTML = `<div class="empty">无匹配。</div>`; return; }

  if (q){
    $("#main").innerHTML = `<div class="sec-head"><h2>搜索</h2><span class="sub">${list.length} 条</span></div><div class="grid">${list.map(cardHTML).join("")}</div>`;
    return;
  }

  if (active === "__all__"){
    let html = `<div class="sec-head"><h2>全部书签</h2><span class="sub">${DATA.stats.total} 条</span></div>`;
    for (const t of DATA.tree){
      const items = DATA.links.filter(x => x.g === t.name);
      html += sectionHTML(t, items);
    }
    $("#main").innerHTML = html;
    return;
  }

  const node = DATA.tree.find(t => t.name === active);
  const items = DATA.links.filter(x => x.g === active);
  $("#main").innerHTML = `<div class="sec-head"><h2>${esc(active)}</h2><span class="sub">${items.length} 条</span></div>` + sectionHTML(node, items, false);
}

function sectionHTML(node, items, withTitle = true){
  let html = "";
  if (withTitle && node){
    html += `<div class="sec-head"><h2>${esc(node.name)}</h2><span class="sub">${items.length} 条</span></div>`;
  }
  const direct = items.filter(x => x.trail === node.name);
  if (direct.length) html += `<div class="grid">${direct.map(cardHTML).join("")}</div>`;
  for (const c of (node ? node.children : [])){
    const sub = items.filter(x => x.trail === node.name + "/" + c.name);
    if (sub.length){
      html += `<div class="sub-head"><h3>${esc(c.name)}</h3><span class="sub">${sub.length}</span></div><div class="grid">${sub.map(cardHTML).join("")}</div>`;
    }
  }
  return html;
}

function roundCorners(){
  document.querySelectorAll(".grid").forEach(g=>{
    const cards = [...g.querySelectorAll(".card")];
    cards.forEach(c=>c.classList.remove("c-tl","c-tr","c-bl","c-br"));
    if(!cards.length) return;
    const cols = Math.max(1, getComputedStyle(g).gridTemplateColumns.split(" ").length);
    cards[0].classList.add("c-tl");
    cards[Math.min(cols, cards.length)-1].classList.add("c-tr");
    cards[cards.length-(cards.length%cols||cols)].classList.add("c-bl");
    cards[cards.length-1].classList.add("c-br");
  });
}
const __renderContent = renderContent;
renderContent = function(){ __renderContent(); roundCorners(); };
window.addEventListener("resize", roundCorners);

// 鼠标停在右侧栏上时，滚轮只滚侧栏本身，不带动页面
(function(){
  const nav = document.getElementById("top-nav");
  if (!nav) return;
  nav.addEventListener("wheel", e => {
    e.preventDefault();
    nav.scrollTop += e.deltaY;
  }, {passive:false});
})();

$("#q").addEventListener("input", renderContent);
document.addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement.tagName !== "INPUT"){ e.preventDefault(); $("#q").focus(); }
  if (e.key === "Escape" && document.activeElement === $("#q")){ $("#q").value=""; renderContent(); $("#q").blur(); }
  if (e.key === "Enter" && document.activeElement === $("#q")){
    e.preventDefault();
    const term = $("#q").value.trim();
    if (term){
      window.open("https://www.bing.com/search?q=" + encodeURIComponent(term), "_blank", "noopener");
      $("#q").value = "";
      renderContent();
    }
  }
});
renderNav();
renderContent();
</script>
</body>
</html>
'''


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="只用本地 favicon 缓存，不联网补抓图标")
    ARGS = ap.parse_args()
    render()
