import json, os, sys, subprocess

NOTION_TOKEN = os.environ['NOTION_TOKEN']
DATABASE_ID = '11452899dc1d83cb8bd2815cbebe6908'
OUTPUT = 'assets/data/notes.json'

def fetch_all():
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
        if data.get('object') == 'error':
            raise Exception(f"Notion API error: {data.get('message')}")
        results.extend(data.get('results', []))
        if not data.get('has_more'):
            break
        cursor = data.get('next_cursor')
    return results

def extract_note(page):
    props = page['properties']
    pid = page['id'].replace('-', '')
    purl = page.get('url', f'https://www.notion.so/{pid}')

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
        'title': gt(props.get('标题')),
        'type': gs(props.get('类型')),
        'rating': gs(props.get('评分')),
        'date': gd(props.get('日期')),
        'comment': gt2(props.get('评论')),
        'tags': gms(props.get('标签')),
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
