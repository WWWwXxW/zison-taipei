/* 精選曝光：依 featured card 上的 start／end（台北時間、含當天）顯示或隱藏。
   過期後即使還沒下次發佈，卡片也會收起來。名單來源是 featured.json，由
   scripts/render_featured.py 寫進各頁。 */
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
    var any = false;
    slot.querySelectorAll('.card-featured[data-featured-start], .card-featured[data-featured-end]').forEach(function (card) {
      var start = card.getAttribute('data-featured-start') || '';
      var end = card.getAttribute('data-featured-end') || '';
      var on = (!start || today >= start) && (!end || today <= end);
      card.hidden = !on;
      if (on) any = true;
    });
    if (!any) slot.hidden = true;
  });
})();
