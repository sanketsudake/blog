/* Site-wide click-to-zoom lightbox for mermaid diagrams.
   Loaded by layouts/_partials/extend-footer.html on pages that use the
   mermaid shortcode; styles live in assets/css/custom.css (.diagram-zoom).
   Click a diagram to open it full-screen: wheel or pinch zooms, drag pans,
   the +/− buttons step zoom, ×/Escape/backdrop close, double-click refits. */
(function () {
  'use strict';

  var MIN_SCALE = 0.2;
  var MAX_SCALE = 12;
  var BTN_STEP = 1.3;
  var WHEEL_STEP = 1.15;
  var FIT_PAD = 56; // px of breathing room around the fitted diagram

  function svgSize(svg) {
    var vb = svg.viewBox && svg.viewBox.baseVal;
    if (vb && vb.width && vb.height) return { w: vb.width, h: vb.height };
    var r = svg.getBoundingClientRect();
    return { w: r.width || 800, h: r.height || 600 };
  }

  function openZoom(diagram, opener) {
    var source = diagram.querySelector('svg');
    if (!source) return;
    var size = svgSize(source);

    var overlay = document.createElement('dialog');
    overlay.className = 'diagram-zoom';
    overlay.setAttribute('aria-label', 'Diagram viewer');
    overlay.innerHTML =
      '<div class="diagram-zoom__panel" tabindex="-1" autofocus>' +
      '<div class="diagram-zoom__stage"></div>' +
      '<span class="diagram-zoom__hint" hidden>Drag to pan</span>' +
      '<div class="diagram-zoom__controls">' +
      '<button class="diagram-zoom__btn" data-zoom="fit" aria-label="Fit whole diagram">Fit</button>' +
      '<button class="diagram-zoom__btn" data-zoom="in" aria-label="Zoom in" title="Zoom in">+</button>' +
      '<button class="diagram-zoom__btn" data-zoom="out" aria-label="Zoom out" title="Zoom out">&minus;</button>' +
      '<button class="diagram-zoom__btn" data-zoom="close" aria-label="Close" title="Close">&times;</button>' +
      '</div></div>';
    var panel = overlay.firstChild;
    var stage = panel.querySelector('.diagram-zoom__stage');
    var hint = panel.querySelector('.diagram-zoom__hint');

    // Clone at natural (viewBox) size; mermaid's inline max-width/width
    // styles would otherwise fight the transform math.
    var svg = source.cloneNode(true);
    svg.removeAttribute('style');
    svg.setAttribute('width', size.w);
    svg.setAttribute('height', size.h);
    stage.appendChild(svg);

    document.body.appendChild(overlay);
    document.documentElement.classList.add('diagram-zoom-open');
    overlay.showModal();

    var scale = 1;
    var tx = 0;
    var ty = 0;

    function apply() {
      stage.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
    }

    // Fit within the panel with FIT_PAD margins; never upscale small
    // diagrams past natural size — whitespace beats blur.
    function fitScale() {
      var pad = panel.clientWidth < 600 ? 16 : FIT_PAD;
      return Math.min((panel.clientWidth - 2 * pad) / size.w,
        (panel.clientHeight - 2 * pad) / size.h, 1);
    }

    function fit() {
      scale = fitScale();
      tx = (panel.clientWidth - size.w * scale) / 2;
      ty = (panel.clientHeight - size.h * scale) / 2;
      hint.hidden = true;
      apply();
    }

    // Zoom keeping the panel-relative point (px, py) fixed on screen.
    // Stage has transform-origin 0 0, so: tx' = px − (px − tx)·f.
    function zoomAt(px, py, factor) {
      var next = Math.min(MAX_SCALE, Math.max(Math.min(MIN_SCALE, fitScale()), scale * factor));
      factor = next / scale;
      if (factor === 1) return;
      hint.hidden = true;
      tx = px - (px - tx) * factor;
      ty = py - (py - ty) * factor;
      scale = next;
      apply();
    }

    overlay.addEventListener('keydown', function (e) {
      var step = 48;
      switch (e.key) {
        case 'ArrowRight': tx -= step; break;
        case 'ArrowLeft': tx += step; break;
        case 'ArrowDown': ty -= step; break;
        case 'ArrowUp': ty += step; break;
        default: return;
      }
      e.preventDefault();
      hint.hidden = true;
      apply();
    });
    overlay.addEventListener('close', function () {
      overlay.remove();
      document.documentElement.classList.remove('diagram-zoom-open');
      if (opener) opener.focus({ preventScroll: true });
    });

    panel.addEventListener('wheel', function (e) {
      e.preventDefault();
      var rect = panel.getBoundingClientRect();
      // ctrlKey wheel is a macOS trackpad pinch — track it continuously.
      var factor = e.ctrlKey
        ? Math.exp(-e.deltaY * 0.01)
        : (e.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP);
      zoomAt(e.clientX - rect.left, e.clientY - rect.top, factor);
    }, { passive: false });

    // One pointer pans, two pinch-zoom around their midpoint.
    var pointers = new Map();
    panel.addEventListener('pointerdown', function (e) {
      if (e.target.closest('.diagram-zoom__controls')) return;
      e.preventDefault();
      hint.hidden = true;
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      // Best-effort: keeps the drag when the pointer leaves the panel.
      try { panel.setPointerCapture(e.pointerId); } catch (err) {}
    });
    panel.addEventListener('pointermove', function (e) {
      var prev = pointers.get(e.pointerId);
      if (!prev) return;
      if (pointers.size === 1) {
        tx += e.clientX - prev.x;
        ty += e.clientY - prev.y;
        apply();
      } else if (pointers.size === 2) {
        var rect = panel.getBoundingClientRect();
        var entries = Array.from(pointers.entries());
        var other = entries[0][0] === e.pointerId ? entries[1][1] : entries[0][1];
        var prevMidX = (prev.x + other.x) / 2 - rect.left;
        var prevMidY = (prev.y + other.y) / 2 - rect.top;
        var prevDist = Math.hypot(prev.x - other.x, prev.y - other.y);
        var midX = (e.clientX + other.x) / 2 - rect.left;
        var midY = (e.clientY + other.y) / 2 - rect.top;
        var dist = Math.hypot(e.clientX - other.x, e.clientY - other.y);
        if (prevDist > 0) zoomAt(prevMidX, prevMidY, dist / prevDist);
        tx += midX - prevMidX;
        ty += midY - prevMidY;
        apply();
      }
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    });
    function releasePointer(e) {
      pointers.delete(e.pointerId);
    }
    panel.addEventListener('pointerup', releasePointer);
    panel.addEventListener('pointercancel', releasePointer);

    panel.addEventListener('dblclick', function (e) {
      if (!e.target.closest('.diagram-zoom__controls')) fit();
    });
    panel.querySelector('[data-zoom="fit"]').addEventListener('click', fit);
    panel.querySelector('[data-zoom="in"]').addEventListener('click', function () {
      zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, BTN_STEP);
    });
    panel.querySelector('[data-zoom="out"]').addEventListener('click', function () {
      zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, 1 / BTN_STEP);
    });
    panel.querySelector('[data-zoom="close"]').addEventListener('click', function () {
      overlay.close();
    });
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) overlay.close();
    });

    if (opener && window.matchMedia('(max-width: 48rem), (pointer: coarse) and (max-height: 32rem)').matches) {
      // Keep the first message or flowchart node in view at natural text size.
      var controls = panel.querySelector('.diagram-zoom__controls');
      var first = svg.querySelector('.messageText') || svg.querySelector('.nodes .node');
      tx = Math.max(12, (panel.clientWidth - size.w) / 2);
      ty = Math.max(controls.offsetTop + controls.offsetHeight + 12, (panel.clientHeight - size.h) / 2);
      if (first && size.w > panel.clientWidth) {
        var bounds = first.getBoundingClientRect();
        var center = bounds.left + bounds.width / 2 - svg.getBoundingClientRect().left;
        tx = Math.min(12, Math.max(panel.clientWidth - size.w - 12, panel.clientWidth / 2 - center));
      }
      hint.hidden = tx + size.w <= panel.clientWidth && tx >= 0 && ty + size.h <= panel.clientHeight;
      apply();
    } else {
      fit();
    }
  }

  function init() {
    document.querySelectorAll('.mermaid').forEach(function (d) {
      if (d.dataset.zoomBound) return;
      d.dataset.zoomBound = '1';
      d.setAttribute('title', 'Click to zoom');
      var opener;
      if (d.closest('.book-content')) {
        opener = document.createElement('button');
        opener.type = 'button';
        opener.className = 'diagram-zoom__open';
        opener.textContent = 'Enlarge diagram';
        opener.setAttribute('aria-haspopup', 'dialog');
        d.before(opener);
        opener.addEventListener('click', function () { openZoom(d, opener); });
      }
      d.addEventListener('click', function () { openZoom(d, opener); });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
