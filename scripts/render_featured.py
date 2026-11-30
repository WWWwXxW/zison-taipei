#!/usr/bin/env python3
"""Build the 精選曝光 HTML slot from featured.json + restaurants.json.

Usage:
  python3 scripts/render_featured.py [repo]
  python3 scripts/render_featured.py [repo] --write   # insert/replace slots on listed pages

The public card is labeled「精選」and is not part of the ordinary shop ranking.
Clicks are tracked as order-featured-<id> / tel-featured-<id> (see track.js).
"""
from __future__ import annotations
import json, html, re, sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1])
WRITE = '--write' in sys.argv
START_MARK = '<!-- featured-slot:start -->'
END_MARK = '<!-- featured-slot:end -->'

def esc(s):
    return html.escape(s or '', quote=True)

def active_items(data, page):
    return [it for it in data.get('items') or [] if page in (it.get('pages') or [])]

def delivery_text(r):
    # Prefer the shop's submitted wording when it is a 滿800-style minimum,
    # plus official area text already stored on the record.
    lab = (r.get('deliveryMinLabel') or '').strip()
    summary = (r.get('deliverySummary') or '').strip()
    if summary:
        return summary
    if lab:
        return lab
    return '外送條件請向店家確認'

def card_html(r, item):
    rid = r['id']
    dish = (item.get('dish') or r.get('imageDish') or '').strip()
    img = (r.get('imageUrl') or '').strip()
    if img.startswith('https://zisong.tw/'):
        img = '..' + img[len('https://zisong.tw'):]
    elif img.startswith('/'):
        img = '..' + img
    order = r.get('orderUrl') or r.get('lineUrl') or ''
    phone = (r.get('phone') or '').strip()
    tel = re.sub(r'[^0-9+]', '', phone.split('、')[0]) if phone else ''
    cond = delivery_text(r)
    alt = f"{r['name']} {dish}".strip() if dish else r['name']
    badges = ['<span class="badge featured">精選</span>']
    if r.get('district'):
        badges.append(f'<span class="badge district">{esc(r["district"])}</span>')
    if r.get('city'):
        badges.append(f'<span class="badge city">{esc(r["city"])}</span>')
    media = ''
    if img:
        media = (f'<div class="card-media"><img src="{esc(img)}" width="800" height="800" '
                 f'loading="eager" decoding="async" alt="{esc(alt)}" '
                 f'onerror="this.parentNode.hidden=true" /></div>')
    actions = ['<div class="actions" data-cta="featured">']
    if order:
        actions.append(f'<a class="btn btn-primary btn-featured-order" href="{esc(order)}" target="_blank" rel="noopener noreferrer">前往官方訂餐</a>')
    if tel:
        actions.append(f'<a class="btn btn-ghost" href="tel:{esc(tel)}">打電話訂 {esc(phone)}</a>')
    actions.append(f'<a class="btn btn-ghost" href="../shop/{esc(rid)}.html">看菜單／詳情</a></div>')
    body = [
        f'<div class="badges">{"".join(badges)}</div>',
        f'<h2><a href="../shop/{esc(rid)}.html">{esc(r["name"])}</a></h2>',
    ]
    if dish:
        body.append(f'<p class="featured-dish">招牌菜：{esc(dish)}</p>')
    if r.get('address'):
        body.append(f'<p class="addr">{esc(r["address"])}</p>')
    body.append(f'<p class="featured-cond">外送條件：{esc(cond)}</p>')
    body.append(''.join(actions))
    start, end = item.get('start') or '', item.get('end') or ''
    return (
        f'<article class="card card-featured" data-id="{esc(rid)}" data-featured="1" '
        f'data-featured-start="{esc(start)}" data-featured-end="{esc(end)}">'
        f'{media}<div class="card-body">{"".join(body)}</div></article>'
    )

def slot_html(cards):
    if not cards:
        return ''
    inner = '\n'.join(cards)
    return (
        f'{START_MARK}\n'
        '<section class="featured-slot" data-featured-slot aria-labelledby="featured-kicker">\n'
        '  <p class="featured-kicker" id="featured-kicker">精選</p>\n'
        '  <p class="featured-note">這是本期精選介紹，不是依點擊、搜尋或門檻排出的名次。</p>\n'
        f'  {inner}\n'
        '</section>\n'
        f'{END_MARK}'
    )

def replace_slot(page_html: str, slot: str) -> str:
    if START_MARK in page_html and END_MARK in page_html:
        return re.sub(re.escape(START_MARK) + r'.*?' + re.escape(END_MARK), slot, page_html, count=1, flags=re.S)
    # Insert immediately after the first content <h1>…</h1> in <main>
    m = re.search(r'(<main\b[^>]*>.*?<h1\b[^>]*>.*?</h1>)', page_html, flags=re.S)
    if not m:
        raise SystemExit('no <h1> in main')
    return page_html[:m.end()] + '\n      ' + slot + page_html[m.end():]

def bump_assets(page_html: str, rel: str) -> str:
    # rel is '' on root pages, '../' on district/guide
    page_html = re.sub(
        r'href="' + re.escape(rel) + r'style\.css(?:\?v=[^"]*)?"',
        f'href="{rel}style.css?v=20261130-featured"',
        page_html,
        count=1,
    )
    page_html = re.sub(
        r'src="' + re.escape(rel) + r'track\.js(?:\?v=[^"]*)?"',
        f'src="{rel}track.js?v=20261130-featured"',
        page_html,
        count=1,
    )
    if 'featured.js' not in page_html:
        page_html = page_html.replace(
            f'<script src="{rel}track.js?v=20261130-featured" defer></script>',
            f'<script src="{rel}featured.js?v=20261130-featured" defer></script>\n'
            f'  <script src="{rel}track.js?v=20261130-featured" defer></script>',
            1,
        )
    return page_html

def main():
    data = json.loads((REPO / 'featured.json').read_text(encoding='utf-8'))
    shops = {r['id']: r for r in json.loads((REPO / 'restaurants.json').read_text(encoding='utf-8'))}
    pages = {}
    for it in data.get('items') or []:
        if it['id'] not in shops:
            raise SystemExit(f"unknown shop {it['id']}")
        for p in it.get('pages') or []:
            pages.setdefault(p, []).append(it)
    for page, items in pages.items():
        cards = [card_html(shops[it['id']], it) for it in items]
        slot = slot_html(cards)
        print(page, 'cards', len(cards))
        if not WRITE:
            continue
        path = REPO / page
        s = path.read_text(encoding='utf-8')
        s = replace_slot(s, slot)
        rel = '' if '/' not in page else '../'
        s = bump_assets(s, rel)
        assert START_MARK in s and 'data-featured="1"' in s
        assert 'yajonelan' not in s
        path.write_text(s, encoding='utf-8')
        print(' wrote', page)

if __name__ == '__main__':
    main()
