(function () {
  /* The bubbles of the code cards. A line with a hint keeps to one row when the piece the hint is about is then on screen, and
     wraps when it is not. The tip of the bubble stands under the piece; it is left out where another row or bubble is between them. */
  function place() {
    document.querySelectorAll('.noted .l.on').forEach(function (line) {
      var hits = line.querySelectorAll('.hit'), edge = line.closest('pre').getBoundingClientRect().right - 12;
      line.classList.add('one');
      if ([].some.call(hits, function (h) { return h.getBoundingClientRect().right > edge; })) { line.classList.remove('one'); }
      var note = line.nextElementSibling, bottom = line.getBoundingClientRect().bottom, k = 0;
      while (note && note.hidden) { note = note.nextElementSibling; k += 1; }
      var hit = hits[Math.min(k, hits.length - 1)];
      if (!note || !note.classList.contains('note') || !hit) { return; }
      note.style.removeProperty('--shift');
      /* a browser may report a piece in parts, one for each colour: take together those on its last row */
      var rects = [].slice.call(hit.getClientRects()), end = rects[rects.length - 1], box = note.getBoundingClientRect();
      var row = rects.filter(function (r) { return Math.abs(r.bottom - end.bottom) < end.height / 2; });
      var at = { left: Math.min.apply(null, row.map(function (r) { return r.left; })), right: end.right, bottom: end.bottom, height: end.height };
      at.width = at.right - at.left;
      note.classList.toggle('far', bottom - at.bottom > at.height / 2);
      var tip = Math.max(12, at.left + Math.min(at.width / 2, 40) - box.left - 5), shift = Math.max(0, tip + 24 - box.width);
      note.style.setProperty('--tip', tip - shift + 'px');
      note.style.setProperty('--shift', shift + 'px');       /* a short bubble moves along to its piece */
    });
  }
  place();
  window.addEventListener('resize', place);
})();
