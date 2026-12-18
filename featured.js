/* 精選曝光：依 start／end（台北時間、含當天）顯示或隱藏；同一頁有多家時，
   每次載入把其中一張輪到大卡，其餘進橫滑列。名單來自 featured.json，
   由 scripts/render_featured.py 寫進各頁。無 JS 時靜態 HTML 顯示第一張為大卡。 */
(function () {
  function todayTW() {
    try {
      return new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
    } catch (e) {
      var d = new Date();
      return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    }
  }
  var today = todayTW();
  document.querySelectorAll('[data-featured-slot]').forEach(function (slot) {
    var cards = [];
    slot.querySelectorAll('.card-featured').forEach(function (card) {
      var start = card.getAttribute('data-featured-start') || '';
      var end = card.getAttribute('data-featured-end') || '';
      var on = (!start || today >= start) && (!end || today <= end);
      card.hidden = !on;
      if (on) cards.push(card);
    });
    if (!cards.length) {
      slot.hidden = true;
      return;
    }
    var hero = slot.querySelector('[data-featured-hero]');
    var rail = slot.querySelector('[data-featured-rail]');
    if (!hero || !rail) return;
    var pick = cards.length === 1 ? 0 : Math.floor(Math.random() * cards.length);
    cards.forEach(function (card, i) {
      if (i === pick) hero.appendChild(card);
      else rail.appendChild(card);
    });
    rail.hidden = cards.length < 2;
    if (cards.length >= 2) {
      slot.classList.add('featured-has-rail');
      slot.classList.remove('featured-solo');
    } else {
      slot.classList.add('featured-solo');
      slot.classList.remove('featured-has-rail');
    }
  });

  // 2026-12-18: 同區店頁「同區也能直接跟店家訂」最前面的同區精選，同樣依 start／end 顯示或隱藏。
  document.querySelectorAll('[data-rel-featured]').forEach(function (box) {
    var shown = 0;
    box.querySelectorAll('.rel-feat-card').forEach(function (card) {
      var start = card.getAttribute('data-featured-start') || '';
      var end = card.getAttribute('data-featured-end') || '';
      var on = (!start || today >= start) && (!end || today <= end);
      card.hidden = !on;
      if (on) shown += 1;
    });
    box.hidden = shown === 0;
  });
})();
