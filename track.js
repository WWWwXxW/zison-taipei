/* 自送 usage events → GoatCounter. Event names:
   order-<shopid>  官方訂餐連結點擊   line-<shopid> LINE 訂餐點擊
   tel-<shopid>    電話點擊           outbound      其他外站連結
   search / search-empty (title=關鍵字)
   suggest-open / report-open / report-open-shop / suggest-submit / report-submit

   goatcounter.count() is only called after count.js has installed it.
   Clicks that happen earlier stay queued. pagehide flushes with sendBeacon
   (count.js's own transport, or the same POST if the CDN script never loads).
   GET /count is 405 on zisong.goatcounter.com, so this file never falls back
   to an image beacon. Listeners do not cancel navigation.
   2026-11-03: shop id is also read from extension-less URLs (/shop/<id>),
   and if count.js fails to load (CDN error / not ready 2 s after window
   load) clicks are POSTed straight away instead of waiting for pagehide.
   Clicks inside the mobile sticky bar (nav.cta-bar[data-cta="sticky"]) keep
   the same event name (tel-<id>/order-<id>/line-<id>) and add " #sticky" to
   the title, so bar vs in-page buttons can be compared in GoatCounter.
   2026-11-04: Google Maps links ("看這家店的照片") are map-<shopid>, not order-.
   2026-11-05: a repeat of the same event name within 2 s (double tap, click
   + auxclick on one press) is dropped, so one tap = one event. The title keeps
   the link host (e.g. www.dinbendon.net) so 訂便當網「看菜單／訂餐」 can be
   told apart from other order- links in GoatCounter.
   2026-11-14: a click after window load while count.js is still missing
   (blocked; the error fired before this deferred file could listen) is
   POSTed at once instead of waiting for pagehide, which could be lost on
   same-tab navigation.
   2026-11-25: GoatCounter keeps one title per path, so the " #where" suffix
   in the title of order-/tel-/line- events only shows the first click ever
   recorded for that shop, not each click. Each shop tel/order/line click now
   also sends pos-<kind>-<where> (e.g. pos-tel-shop-top, pos-order-sticky,
   pos-order-home) so button positions can be counted per row. pos- events
   are not order-/tel- events and are not part of the click-rate sum.
   2026-11-30: clicks inside a 精選曝光 card ([data-featured] or .card-featured,
   usually also data-cta="featured") use order-featured-<id> / tel-featured-<id>
   / line-featured-<id>, not the shop's ordinary order-/tel-/line- events, plus
   pos-order-featured / pos-tel-featured / pos-line-featured.
   2026-12-30: a click on a 「這週大家最常訂」 card (#popular-week a.pw-card, an
   internal link to the shop page) sends pos-popular-<shopid> once per click.
   It is a pos- event, so it is not part of the order+tel click-rate sum, and
   it does not cancel navigation. Right-button auxclick is ignored. */
(function () {
  if (window.zisongTrack) return;
  var DEFAULT_ENDPOINT = 'https://zisong.goatcounter.com/count';
  var queue = [];
  var timer = null;
  var gcFailed = false;

  function page() { return location.pathname.replace(/^\/+/, '/') || '/'; }

  function endpoint() {
    var s = document.querySelector('script[data-goatcounter]');
    var url = s && (s.getAttribute('data-goatcounter') || s.dataset.goatcounter);
    return url || DEFAULT_ENDPOINT;
  }

  function countReady() {
    return !!(window.goatcounter && typeof window.goatcounter.count === 'function');
  }

  function sendDirect(ev) {
    var url = endpoint() +
      '?p=' + encodeURIComponent(ev[0]) +
      '&t=' + encodeURIComponent(ev[1] || '') +
      '&e=true' +
      '&rnd=' + Math.random().toString(36).slice(2, 7);
    try {
      if (navigator.sendBeacon && navigator.sendBeacon(url)) return true;
    } catch (e) {}
    try {
      var xhr = new XMLHttpRequest();
      xhr.open('POST', url, true);
      xhr.send();
      return true;
    } catch (e2) {}
    return false;
  }

  function flush() {
    if (!queue.length) return true;
    if (!countReady()) return false;
    var pending = queue;
    queue = [];
    for (var i = 0; i < pending.length; i++) {
      var ev = pending[i];
      try {
        window.goatcounter.count({ path: ev[0], title: ev[1], event: true });
      } catch (err) {
        queue.push(ev);
      }
    }
    return queue.length === 0;
  }

  function arm() {
    if (timer) return;
    var tries = 0;
    timer = setInterval(function () {
      tries += 1;
      if (flush() || tries > 120) {
        clearInterval(timer);
        timer = null;
      }
    }, 250);
  }

  var lastName = '';
  var lastAt = 0;

  function track(name, title) {
    if (!name) return;
    var now = Date.now();
    if (name === lastName && now - lastAt < 2000) return;
    lastName = name;
    lastAt = now;
    var ev = [String(name).slice(0, 120), String(title || page()).slice(0, 200)];
    // After window load, the async count.js has either run or failed, so a
    // missing goatcounter.count means it was blocked: send now (2026-11-14).
    if (!countReady() && (gcFailed || document.readyState === 'complete')) { sendDirect(ev); return; }
    queue.push(ev);
    if (!flush()) arm();
  }
  window.zisongTrack = track;

  function flushOnLeave() {
    if (flush()) return;
    var pending = queue;
    queue = [];
    for (var i = 0; i < pending.length; i++) sendDirect(pending[i]);
  }

  var gcScript = document.querySelector('script[data-goatcounter]');
  if (gcScript && !countReady()) {
    gcScript.addEventListener('load', flush);
    gcScript.addEventListener('error', function () { gcFailed = true; flushOnLeave(); });
  }
  window.addEventListener('load', function () {
    setTimeout(function () {
      if (!countReady()) { gcFailed = true; flushOnLeave(); }
    }, 2000);
  });
  window.addEventListener('pagehide', flushOnLeave);

  function pos(kind, where) {
    var w = where ? where.replace(/^ #/, '') : '';
    if (!w) {
      var pth = location.pathname;
      w = /^\/(index\.html)?$/.test(pth) ? 'home' : /\/detail\.html$/.test(pth) ? 'detail' : 'none';
    }
    track('pos-' + kind + '-' + w, page());
  }

  function shopId(el) {
    var c = el.closest && el.closest('[data-id]');
    if (c) return c.getAttribute('data-id');
    var m = location.pathname.match(/\/shop\/([^\/]+?)(?:\.html)?\/?$/);
    if (m) { try { return decodeURIComponent(m[1]); } catch (e) { return m[1]; } }
    if (/\/detail\.html$/.test(location.pathname)) {
      var q = new URLSearchParams(location.search).get('id');
      if (q) return q;
    }
    return '';
  }

  function lineHost(host) {
    return /(^|\.)line\.me$|(^|\.)lin\.ee$|(^|\.)line\.naver\.jp$/i.test(host || '');
  }

  function onActivate(e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (typeof e.button === 'number' && e.button !== 0 && e.type === 'click') return;
    var a = t.closest('a[href]');
    if (a) {
      var href = a.getAttribute('href') || '';
      var id = shopId(a);
      var where = a.closest('[data-cta]') ? ' #' + a.closest('[data-cta]').getAttribute('data-cta') : '';
      var featured = !!(a.closest('[data-featured]') || a.closest('.card-featured'));
      if (/^tel:/i.test(href)) {
        track(id ? (featured ? 'tel-featured-' + id : 'tel-' + id) : 'tel', page() + where);
        if (id) { if (featured) track('pos-tel-featured', page()); else pos('tel', where); }
        return;
      }
      if (/^mailto:/i.test(href)) { track('mailto', page()); return; }
      var external = /^https?:/i.test(href) || /^\/\//.test(href);
      if (external && a.hostname && a.hostname !== location.hostname) {
        if (!id) { track('outbound', a.hostname + ' @ ' + page()); return; }
        if (/(^|\.)google\.[a-z.]+$/i.test(a.hostname) && /^\/maps/.test(a.pathname)) {
          track((featured ? 'map-featured-' : 'map-') + id, page() + where); return;
        }
        var kind = lineHost(a.hostname) ? 'line' : 'order';
        track((featured ? kind + '-featured-' : kind + '-') + id, a.hostname + ' @ ' + page() + where);
        if (featured) track('pos-' + kind + '-featured', page());
        else pos(kind, where);
        return;
      }
    }
    // 2026-12-30: 「這週大家最常訂」 cards → pos-popular-<shopid> (pos- event only).
    var pw = t.closest('a.pw-card');
    if (pw && pw.closest('#popular-week')) {
      if (e.type === 'auxclick' && e.button !== 1) return;
      var pid = shopId(pw);
      track(pid ? 'pos-popular-' + pid : 'pos-popular', page());
      return;
    }
    // 2026-12-10 growth #2: links in the 「同區也能直接跟店家訂」 block. pos- events only
    // (not part of the order/tel click-rate sum).
    var rel = t.closest('a[data-rel]');
    if (rel && rel.closest('.detail-related')) {
      track(rel.getAttribute('data-rel') === 'shop' ? 'pos-rel-shop' : 'pos-rel-list', page());
    }
    var b = t.closest('[data-report-open],[data-report-shop]');
    if (b) {
      if (b.hasAttribute('data-report-shop')) track('report-open-shop', b.getAttribute('data-report-shop'));
      else track(b.getAttribute('data-report-open') === 'suggest' ? 'suggest-open' : 'report-open', page());
    }
  }

  document.addEventListener('click', onActivate, true);
  document.addEventListener('auxclick', onActivate, true);

  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f || !f.id) return;
    if (f.id === 'form-suggest') track('suggest-submit', page());
    else if (f.id === 'form-problem') track('report-submit', page());
  }, true);
})();
