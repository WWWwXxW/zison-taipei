#!/usr/bin/env python3
"""Build the 精選曝光 HTML slot from featured.json + restaurants.json.

Usage:
  python3 scripts/render_featured.py [repo]
  python3 scripts/render_featured.py [repo] --write   # insert/replace slots on listed pages

The public card is labeled「精選」and is not part of the ordinary shop ranking.
Clicks are tracked as order-featured-<id> / tel-featured-<id> / line-featured-<id>
(see track.js). Official order buttons are only emitted when the shop page already
has a non-訂便當網 order (or LINE) link. Photos only come from the shop's existing
official/owner imageUrl. Do not invent hours, prices, or dishes.
"""
from __future__ import annotations
import json, html, re, sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1])
WRITE = '--write' in sys.argv
START_MARK = '<!-- featured-slot:start -->'
END_MARK = '<!-- featured-slot:end -->'
ASSET_V = '20261130-delist'


def esc(s):
    return html.escape(s or '', quote=True)


def is_line_url(u: str) -> bool:
    u = (u or '').lower()
    return any(h in u for h in ('lin.ee/', 'lin.ee', 'line.me', 'line.naver'))


def official_order_url(r) -> str:
    u = (r.get('orderUrl') or '').strip()
    if not u:
        return ''
    if 'dinbendon.net' in u.lower() or is_line_url(u):
        return ''
    return u


def line_url(r) -> str:
    for key in ('lineUrl', 'orderUrl'):
        u = (r.get(key) or '').strip()
        if u and is_line_url(u):
            return u
    return ''


def has_official_photo(r) -> bool:
    img = (r.get('imageUrl') or '').strip()
    if not img:
        return False
    return 'assets/shops/' in img


def has_order_link(r) -> bool:
    return bool(official_order_url(r) or line_url(r))


def delivery_text(r):
    summary = (r.get('deliverySummary') or '').strip()
    if summary:
        return summary
    lab = (r.get('deliveryMinLabel') or '').strip()
    if lab:
        return lab
    return ''


def sort_items(items, shops):
    def key(it_idx):
        it, idx = it_idx
        r = shops[it['id']]
        pin = 0 if it.get('pin') else 1
        order_photo = 0 if (has_order_link(r) and has_official_photo(r)) else 1
        order_only = 0 if has_order_link(r) else 1
        photo_only = 0 if has_official_photo(r) else 1
        return (pin, order_photo, order_only, photo_only, idx)
    return [it for idx, it in sorted(enumerate(items), key=lambda p: key((p[1], p[0])))]


def order_button(r):
    ou = official_order_url(r)
    if ou:
        if 'bendon-dao.com' in ou:
            label = '前往訂餐（便當報報）'
        else:
            label = '前往官方訂餐'
        return label, ou
    lu = line_url(r)
    if lu:
        return '用 LINE 訂餐', lu
    return None


def card_html(r, item):
    rid = r['id']
    dish = (item.get('dish') or r.get('imageDish') or '').strip()
    img = (r.get('imageUrl') or '').strip() if has_official_photo(r) else ''
    if img.startswith('https://zisong.tw/'):
        img = '..' + img[len('https://zisong.tw'):]
    elif img.startswith('/'):
        img = '..' + img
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
        media = (
            f'<div class="card-media"><img src="{esc(img)}" width="800" height="800" '
            f'loading="eager" decoding="async" alt="{esc(alt)}" '
            f'onerror="this.parentNode.hidden=true" /></div>'
        )
    btn = order_button(r)
    actions = ['<div class="actions" data-cta="featured">']
    if btn:
        actions.append(
            f'<a class="btn btn-primary btn-featured-order" href="{esc(btn[1])}" '
            f'target="_blank" rel="noopener noreferrer">{esc(btn[0])}</a>'
        )
    if tel:
        phone_cls = 'btn btn-primary btn-featured-order' if not btn else 'btn btn-ghost'
        actions.append(f'<a class="{phone_cls}" href="tel:{esc(tel)}">打電話訂 {esc(phone)}</a>')
    actions.append(f'<a class="btn btn-ghost" href="../shop/{esc(rid)}.html">看菜單／詳情</a></div>')
    body = [
        f'<div class="badges">{"".join(badges)}</div>',
        f'<h2><a href="../shop/{esc(rid)}.html">{esc(r["name"])}</a></h2>',
    ]
    if dish:
        body.append(f'<p class="featured-dish">招牌菜：{esc(dish)}</p>')
    if r.get('address'):
        body.append(f'<p class="addr">{esc(r["address"])}</p>')
    if cond:
        body.append(f'<p class="featured-cond">外送條件：{esc(cond)}</p>')
    body.append(''.join(actions))
    start, end = item.get('start') or '', item.get('end') or ''
    extra = '' if img else ' no-photo'
    return (
        f'<article class="card card-featured{extra}" data-id="{esc(rid)}" data-featured="1" '
        f'data-featured-start="{esc(start)}" data-featured-end="{esc(end)}">'
        f'{media}<div class="card-body">{"".join(body)}</div></article>'
    )


def slot_html(cards):
    if not cards:
        return ''
    hero = cards[0]
    rail = cards[1:]
    multi = ' featured-has-rail' if rail else ' featured-solo'
    rail_inner = '\n      '.join(rail)
    rail_block = ''
    if rail:
        rail_block = (
            '  <div class="featured-rail" data-featured-rail>\n'
            f'      {rail_inner}\n'
            '  </div>\n'
        )
    else:
        rail_block = '  <div class="featured-rail" data-featured-rail hidden></div>\n'
    return (
        f'{START_MARK}\n'
        f'<section class="featured-slot{multi}" data-featured-slot data-featured-rotate aria-labelledby="featured-kicker">\n'
        '  <p class="featured-kicker" id="featured-kicker">精選</p>\n'
        '  <p class="featured-note">本期精選介紹，不是依點擊或門檻排出的名次。</p>\n'
        f'  <div class="featured-hero" data-featured-hero>\n    {hero}\n  </div>\n'
        f'{rail_block}'
        '</section>\n'
        f'{END_MARK}'
    )


def replace_slot(page_html: str, slot: str) -> str:
    if START_MARK in page_html and END_MARK in page_html:
        return re.sub(re.escape(START_MARK) + r'.*?' + re.escape(END_MARK), slot, page_html, count=1, flags=re.S)
    m = re.search(r'(<main\b[^>]*>.*?<h1\b[^>]*>.*?</h1>)', page_html, flags=re.S)
    if not m:
        raise SystemExit('no <h1> in main')
    return page_html[:m.end()] + '\n      ' + slot + page_html[m.end():]


def bump_assets(page_html: str, rel: str) -> str:
    page_html = re.sub(
        r'href="' + re.escape(rel) + r'style\.css(?:\?v=[^"]*)?"',
        f'href="{rel}style.css?v={ASSET_V}"',
        page_html,
        count=1,
    )
    page_html = re.sub(
        r'src="' + re.escape(rel) + r'track\.js(?:\?v=[^"]*)?"',
        f'src="{rel}track.js?v={ASSET_V}"',
        page_html,
        count=1,
    )
    if 'featured.js' not in page_html:
        page_html = page_html.replace(
            f'<script src="{rel}track.js?v={ASSET_V}" defer></script>',
            f'<script src="{rel}featured.js?v={ASSET_V}" defer></script>\n'
            f'  <script src="{rel}track.js?v={ASSET_V}" defer></script>',
            1,
        )
    else:
        page_html = re.sub(
            r'src="' + re.escape(rel) + r'featured\.js(?:\?v=[^"]*)?"',
            f'src="{rel}featured.js?v={ASSET_V}"',
            page_html,
            count=1,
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
        items = sort_items(items, shops)
        cards = [card_html(shops[it['id']], it) for it in items]
        slot = slot_html(cards)
        print(page, 'cards', [it['id'] for it in items])
        if not WRITE:
            continue
        path = REPO / page
        s = path.read_text(encoding='utf-8')
        s = replace_slot(s, slot)
        rel = '' if '/' not in page else '../'
        s = bump_assets(s, rel)
        assert START_MARK in s and 'data-featured="1"' in s
        assert 'yajonelan' not in s
        assert '台派' not in s
        path.write_text(s, encoding='utf-8')
        print(' wrote', page)


if __name__ == '__main__':
    main()
