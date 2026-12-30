#!/usr/bin/env python3
"""「這週大家最常訂」：取代原本的「精選」位置（district/ 與 guide/ 頁的 featured-slot）。

依 GoatCounter 近 7 天各店 order-*／tel-*（含 order-featured-*／tel-featured-*）事件次數排序，
只列 restaurants.json 裡 imageUrl 指向 assets/shops/ 且檔案存在的店（官方照片），且店頁存在、未轉址。
每頁：該頁行政區有 >=3 家符合的店 → 先列本區，不足 4 張再用同縣市補；
      否則同縣市有 >=3 家 → 先列同縣市；否則用全站排行。每頁 4–8 張。

GoatCounter 輸入（擇一）：
  --gc FILE [FILE ...]   GoatCounter 後台匯出的 JSON（每日流程 gc_*.json 格式：
                         {"YYYY-MM-DD|is:event": {"rows": [{"id": "order-xxx", "count": n}]}}）
                         多個檔案時，同一天只算一次。
  --clicks FILE          已整理好的 {"period": [...], "clicks": {"shop-id": n}}
  --from-saved           使用 scripts/popular_week_clicks.json（上次存下的數字）
加上 --save-clicks 會把這次的數字存回 scripts/popular_week_clicks.json。

Usage:
  python3 scripts/render_popular.py --gc gc_days.json --save-clicks          # 預覽
  python3 scripts/render_popular.py --gc gc_days.json --save-clicks --write  # 寫入頁面
  python3 scripts/render_popular.py --from-saved --write                    # 用上次數字重寫
"""
from __future__ import annotations
import json, html, re, sys, glob, collections
from pathlib import Path

ARGS = sys.argv[1:]
REPO = Path(__file__).resolve().parents[1]
WRITE = '--write' in ARGS
SAVE = '--save-clicks' in ARGS
SAVED = REPO / 'scripts' / 'popular_week_clicks.json'
EXCLUDE = REPO / 'scripts' / 'popular_week_exclude.json'  # 照片不是餐點照（例如菜單海報）的店，人工看過後列入
MIN_LOCAL = 3
MIN_CARDS = 4
MAX_CARDS = 8
STYLE_V = '20261230-popular'

START_MARKS = ('<!-- featured-slot:start -->', '<!-- popular-week:start -->')
END_MARKS = ('<!-- featured-slot:end -->', '<!-- popular-week:end -->')
NEW_START = '<!-- popular-week:start -->'
NEW_END = '<!-- popular-week:end -->'


def opt_list(flag):
    if flag not in ARGS:
        return []
    out = []
    for a in ARGS[ARGS.index(flag) + 1:]:
        if a.startswith('--'):
            break
        out.append(a)
    return out


def esc(s):
    return html.escape(s or '', quote=True)


def load_clicks():
    gc_files = opt_list('--gc')
    cl_files = opt_list('--clicks')
    if gc_files:
        days = {}
        for f in gc_files:
            data = json.loads(Path(f).read_text(encoding='utf-8'))
            for key, val in data.items():
                if not key.endswith('|is:event'):
                    continue
                day = key.split('|')[0]
                if '_' in day:  # multi-day range (row-capped) — refuse
                    raise SystemExit(f'{f}: {key} is a date range; use per-day exports')
                days.setdefault(day, val.get('rows') or [])
        ds = sorted(days)
        st = opt_list('--start'); en = opt_list('--end')
        if st:
            ds = [d for d in ds if d >= st[0]]
        if en:
            ds = [d for d in ds if d <= en[0]]
        if '--last-days' in ARGS:
            n = int(opt_list('--last-days')[0])
            ds = ds[-n:]
        elif not st and not en:
            ds = ds[-7:]
        if not ds:
            raise SystemExit('no days selected')
        clicks = collections.Counter()
        for day in ds:
            for r in days[day]:
                m = re.match(r'^(order|tel)-(.+)$', r.get('id') or '')
                if not m:
                    continue
                sid = m.group(2)
                if sid.startswith('featured-'):
                    sid = sid[len('featured-'):]
                clicks[sid] += int(r.get('count') or 0)
        return {'period': [ds[0], ds[-1]], 'days': ds, 'clicks': dict(clicks)}
    if cl_files:
        return json.loads(Path(cl_files[0]).read_text(encoding='utf-8'))
    if '--from-saved' in ARGS:
        return json.loads(SAVED.read_text(encoding='utf-8'))
    raise SystemExit('need --gc, --clicks or --from-saved')


def photo_path(r):
    img = (r.get('imageUrl') or '').strip()
    if 'assets/shops/' not in img:
        return ''
    rel = 'assets/shops/' + img.split('assets/shops/')[-1].split('?')[0]
    return rel if (REPO / rel).is_file() else ''


def page_ok(sid):
    p = REPO / 'shop' / f'{sid}.html'
    if not p.is_file():
        return False
    return 'http-equiv="refresh"' not in p.read_text(encoding='utf-8', errors='replace')


def slot_pages():
    pages = []
    for f in sorted(glob.glob(str(REPO / 'district' / '*.html')) + glob.glob(str(REPO / 'guide' / '*.html'))):
        s = Path(f).read_text(encoding='utf-8')
        if any(m in s for m in START_MARKS):
            pages.append(Path(f).relative_to(REPO).as_posix())
    return pages


def page_area(page, s, shops):
    """Return (city, district) for a district/guide page."""
    m = re.search(r'<span class="tag">([^<]+)</span>', s)
    if page.startswith('district/') and m:
        pass
    # majority (city, district) of shop cards / links on the page
    ids = re.findall(r'href="\.\./shop/([^"#?]+)\.html"', s)
    c = collections.Counter()
    for sid in ids:
        r = shops.get(sid)
        if r:
            c[(r.get('city') or '', r.get('district') or '')] += 1
    if not c:
        raise SystemExit(f'{page}: cannot determine district')
    return c.most_common(1)[0][0]


def short_cuisine(c):
    c = (c or '').strip()
    parts = [p for p in re.split(r'[、／/，,]', c) if p.strip()]
    out = '、'.join(parts[:2]) if parts else c
    return out[:14]


def card(r, photo):
    sid = r['id']
    area = f"{r.get('city') or ''}{r.get('district') or ''}"
    meta = '・'.join(x for x in (area, short_cuisine(r.get('cuisine'))) if x)
    return (
        f'<li data-id="{esc(sid)}"><a class="pw-card" href="../shop/{esc(sid)}.html">'
        f'<img src="../{esc(photo)}" alt="{esc(r["name"])} 餐點照片" width="320" height="240" loading="lazy" decoding="async" />'
        f'<strong>{esc(r["name"])}</strong><span>{esc(meta)}</span></a></li>'
    )


def block_html(cards, scope_label):
    sub = '依近 7 天在自送點「訂餐」或「打電話」的次數排序' + (f'・{scope_label}' if scope_label else '')
    return (
        f'{NEW_START}\n'
        '<section class="popular-week" id="popular-week" aria-labelledby="popular-week-title" data-cta="popular-week">\n'
        '  <h2 id="popular-week-title">這週大家最常訂</h2>\n'
        f'  <p class="pw-sub">{esc(sub)}</p>\n'
        '  <ul class="pw-row">\n    ' + '\n    '.join(cards) + '\n  </ul>\n'
        '</section>\n'
        f'{NEW_END}'
    )


def replace_slot(s, block):
    starts = [(s.find(m), m) for m in START_MARKS if m in s]
    if len(starts) != 1 or s.count(starts[0][1]) != 1:
        raise SystemExit('slot start marker problem')
    a, sm = starts[0]
    ends = [(s.find(m), m) for m in END_MARKS if m in s]
    if len(ends) != 1 or s.count(ends[0][1]) != 1:
        raise SystemExit('slot end marker problem')
    b, em = ends[0]
    b += len(em)
    if b < a:
        raise SystemExit('slot markers reversed')
    return s[:a] + block + s[b:]


def drop_featured_js(s):
    return re.sub(r'[ \t]*<script src="\.\./featured\.js(?:\?v=[^"]*)?" defer></script>\n', '', s)


def bump_style(s):
    return re.sub(r'href="\.\./style\.css(?:\?v=[^"]*)?"', f'href="../style.css?v={STYLE_V}"', s, count=1)


def main():
    data = load_clicks()
    clicks = data['clicks']
    shops = {r['id']: r for r in json.loads((REPO / 'restaurants.json').read_text(encoding='utf-8'))}
    ranked = []
    excluded = set(json.loads(EXCLUDE.read_text(encoding='utf-8')).get('ids', [])) if EXCLUDE.is_file() else set()
    for sid, n in clicks.items():
        r = shops.get(sid)
        if not r or n <= 0 or sid in excluded:
            continue
        ph = photo_path(r)
        if not ph or not page_ok(sid):
            continue
        ranked.append((n, sid, ph))
    ranked.sort(key=lambda t: (-t[0], t[1]))
    if SAVE:
        SAVED.write_text(json.dumps({'period': data.get('period'), 'days': data.get('days'),
                                     'note': 'GoatCounter 各店 order-*+tel-*（含 featured）次數，依日加總',
                                     'clicks': dict(sorted(clicks.items()))}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('period', data.get('period'), 'eligible photo shops with clicks', len(ranked))
    report = {}
    for page in slot_pages():
        path = REPO / page
        s = path.read_text(encoding='utf-8')
        city, dist = page_area(page, s, shops)
        local = [t for t in ranked if shops[t[1]].get('city') == city and shops[t[1]].get('district') == dist]
        cityl = [t for t in ranked if shops[t[1]].get('city') == city]
        if len(local) >= MIN_LOCAL:
            scope = 'district'
            chosen = list(local[:MAX_CARDS])
            if len(chosen) < MIN_CARDS:
                chosen += [t for t in cityl if t not in chosen][:MIN_CARDS - len(chosen)]
            if len(chosen) < MIN_CARDS:
                chosen += [t for t in ranked if t not in chosen][:MIN_CARDS - len(chosen)]
            label = f'{dist}優先'
        elif len(cityl) >= MIN_LOCAL:
            scope = 'city'
            chosen = list(cityl[:MAX_CARDS])
            if len(chosen) < MIN_CARDS:
                chosen += [t for t in ranked if t not in chosen][:MIN_CARDS - len(chosen)]
            label = f'{city}熱門'
        else:
            scope = 'sitewide'
            chosen = list(ranked[:MAX_CARDS])
            label = '全站'
        cards = [card(shops[sid], ph) for n, sid, ph in chosen]
        block = block_html(cards, label)
        new = replace_slot(s, block)
        new = drop_featured_js(new)
        new = bump_style(new)
        report[page] = {'area': [city, dist], 'scope': scope, 'shops': [[sid, n] for n, sid, ph in chosen]}
        print(page, city, dist, scope, [(sid, n) for n, sid, ph in chosen])
        if WRITE and new != s:
            path.write_text(new, encoding='utf-8')
    (REPO / 'scripts' / 'popular_week_last_run.json').write_text(
        json.dumps({'period': data.get('period'), 'pages': report}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8') if WRITE else None


if __name__ == '__main__':
    main()
