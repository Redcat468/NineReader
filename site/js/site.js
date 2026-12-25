/* NineReader site: header state, scroll reveal, before/after slider. No tracking. */
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Header border once scrolled
  var header = document.querySelector(".site-header");
  if (header) {
    var onScroll = function () { header.classList.toggle("scrolled", window.scrollY > 8); };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // Scroll reveal
  var items = document.querySelectorAll(".reveal");
  if (!reduce && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add("in"); });
  }

  // Before / after comparison
  document.querySelectorAll("[data-ba]").forEach(function (root) {
    var handle = root.querySelector(".ba-handle");
    var pos = 50;
    var dragging = false;

    function set(p, fromUser) {
      pos = Math.max(0, Math.min(100, p));
      root.style.setProperty("--pos", pos + "%");
      handle.setAttribute("aria-valuenow", String(Math.round(pos)));
      handle.setAttribute("aria-valuetext", handle.dataset.label.replace("{n}", Math.round(pos)));
      if (fromUser) hinted = true;
    }
    function fromEvent(ev) {
      var r = root.getBoundingClientRect();
      return ((ev.clientX - r.left) / r.width) * 100;
    }

    root.addEventListener("pointerdown", function (ev) {
      if (ev.button !== 0) return;
      dragging = true;
      root.setPointerCapture(ev.pointerId);
      set(fromEvent(ev), true);
      handle.focus({ preventScroll: true });
    });
    root.addEventListener("pointermove", function (ev) { if (dragging) set(fromEvent(ev), true); });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (t) {
      root.addEventListener(t, function () { dragging = false; });
    });
    handle.addEventListener("keydown", function (ev) {
      var step = ev.shiftKey ? 10 : 2;
      var k = ev.key;
      if (k === "ArrowLeft" || k === "ArrowDown") set(pos - step, true);
      else if (k === "ArrowRight" || k === "ArrowUp") set(pos + step, true);
      else if (k === "PageDown") set(pos - 10, true);
      else if (k === "PageUp") set(pos + 10, true);
      else if (k === "Home") set(0, true);
      else if (k === "End") set(100, true);
      else return;
      ev.preventDefault();
    });
    set(50);

    // One gentle hint the first time the slider comes into view
    var hinted = false;
    if (!reduce && "IntersectionObserver" in window) {
      var hio = new IntersectionObserver(function (entries) {
        if (!entries[0].isIntersecting || hinted) return;
        hio.disconnect();
        hinted = true;
        var t0 = null;
        var path = function (t) { // 50 -> 28 -> 68 -> 50
          if (t < 0.33) return 50 - 22 * ease(t / 0.33);
          if (t < 0.75) return 28 + 40 * ease((t - 0.33) / 0.42);
          return 68 - 18 * ease((t - 0.75) / 0.25);
        };
        var ease = function (x) { return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; };
        var touched = false;
        root.addEventListener("pointerdown", function () { touched = true; }, { once: true });
        handle.addEventListener("keydown", function () { touched = true; }, { once: true });
        var frame = function (ts) {
          if (touched) return;
          if (t0 === null) t0 = ts;
          var t = (ts - t0) / 2200;
          if (t >= 1) { set(50); return; }
          set(path(t));
          requestAnimationFrame(frame);
        };
        setTimeout(function () { requestAnimationFrame(frame); }, 400);
      }, { threshold: 0.6 });
      hio.observe(root);
    }
  });
})();
