import json
import os
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BLOG_PAGE_ID = '4c452899dc1d83bea7830119827a803f'
OUTPUT = Path('assets/data/notes.json')


def request(path, body=None):
    token = os.getenv('NOTION_TOKEN')
    if not token:
        raise SystemExit('Missing NOTION_TOKEN. Configure the repository Actions secret.')
    req = Request(
        'https://api.notion.com/v1/' + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': 'Bearer ' + token, 'Notion-Version': '2025-09-03',
                 'Content-Type': 'application/json'},
    )
    for attempt in range(4):
        try:
            with urlopen(req, timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 429 and attempt < 3:
                sleep(int(exc.headers.get('Retry-After', '2')))
                continue
            detail = exc.read().decode(errors='replace')
            raise SystemExit(f'Notion HTTP {exc.code}: {detail}') from exc


def items(path, query=False):
    cursor = {}
    while True:
        if query:
            batch = request(path, cursor)
        else:
            batch = request(path + ('?' + urlencode(cursor) if cursor else ''))
        yield from batch['results']
        if not batch['has_more']:
            return
        after = batch['next_cursor']
        if not after or after == cursor.get('start_cursor'):
            raise ValueError('Invalid Notion pagination cursor')
        cursor = {'start_cursor': after}


def fetch_all():
    root = os.getenv('NOTION_ROOT_PAGE_ID') or BLOG_PAGE_ID
    pages = {}
    pending = [root]

    def add(page):
        if page['id'] not in pages:
            pages[page['id']] = page
            pending.append(page['id'])

    def database(database_id):
        sources = [
            src['id'] for src in request('databases/' + database_id)['data_sources']
        ]
        for src in sources:
            for page in items(f'data_sources/{src}/query', query=True):
                add(page)

    visited = set()
    while pending:
        parent = pending.pop()
        if parent in visited:
            continue
        visited.add(parent)
        for block in items(f'blocks/{parent}/children'):
            kind = block['type']
            if kind == 'child_page':
                add(request('pages/' + block['id']))
            elif kind == 'child_database':
                database(block['id'])
            elif block['has_children'] and kind != 'synced_block':
                pending.append(block['id'])
    return list(pages.values())


def extract_note(page):
    props = page['properties']
    pid = page['id'].replace('-', '')
    purl = page.get('public_url') or page.get('url', f'https://www.notion.so/{pid}')

    def gt(p):
        return ''.join(t['plain_text'] for t in (p or {}).get('title', []))
    def gs(p):
        return (p or {}).get('select', {}).get('name', '') if (p or {}).get('select') else ''
    def gt2(p):
        return ''.join(t['plain_text'] for t in (p or {}).get('rich_text', []))
    def gd(p):
        return (p or {}).get('date', {}).get('start', '') if (p or {}).get('date') else ''
    def gms(p):
        return [o['name'] for o in (p or {}).get('multi_select', [])]

    return {
        'id': pid,
        'url': purl,
        'title': gt(next(p for p in props.values() if p.get('type') == 'title')),
        'type': gs(props.get('类型')),
        'rating': gs(props.get('评分')),
        'date': gd(props.get('日期')),
        'created_at': page['created_time'],
        'comment': gt2(props.get('摘要', props.get('评论'))),
        'tags': gms(props.get('标签')),
        'pinned': bool(props.get('固定到首页', {}).get('checkbox')),
    }

def main():
    print('Fetching notes from Notion...')
    pages = fetch_all()
    notes = [extract_note(p) for p in pages]
    notes = sorted((n for n in notes if n['title'].strip()), key=lambda n: (n['created_at'], n['id']), reverse=True)
    temp = OUTPUT.with_suffix('.json.tmp')
    with temp.open('w', encoding='utf-8') as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    temp.replace(OUTPUT)
    print(f'Wrote {len(notes)} notes to {OUTPUT}')

if __name__ == '__main__':
    try:
        main()
    except (Exception, SystemExit) as error:
        if os.getenv('GITHUB_ACTIONS'):
            message = str(error).replace('%', '%25').replace(chr(10), '%0A').replace(chr(13), '%0D')
            print(f'::error::{message}')
        raise
