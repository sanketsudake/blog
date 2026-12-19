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

  function openZoom(svg, trigger) {
    var size = svgSize(svg);
    var book = svg.closest('.book-content');

    var overlay = document.createElement('dialog');
    overlay.className = 'diagram-zoom';
    overlay.setAttribute('aria-label', svg.querySelector('title')?.textContent || 'Diagram');
    overlay.innerHTML =
      '<div class="diagram-zoom__panel">' +
      '<div class="diagram-zoom__stage"></div>' +
      '<span class="diagram-zoom__hint" hidden>Drag to pan</span>' +
      '<div class="diagram-zoom__controls">' +
      '<button class="diagram-zoom__btn" data-zoom="in" aria-label="Zoom in" title="Zoom in">+</button>' +
      '<button class="diagram-zoom__btn" data-zoom="out" aria-label="Zoom out" title="Zoom out">&minus;</button>' +
      '<button class="diagram-zoom__btn" data-zoom="fit" aria-label="Fit whole diagram" title="Fit whole diagram">Fit</button>' +
      '<button class="diagram-zoom__btn" data-zoom="close" aria-label="Close" title="Close">&times;</button>' +
      '</div></div>';
    var panel = overlay.firstChild;
    var stage = panel.querySelector('.diagram-zoom__stage');
    var hint = panel.querySelector('.diagram-zoom__hint');
    var controls = panel.querySelector('.diagram-zoom__controls');

    // Move the SVG so that marker and accessibility IDs remain unique.
    var placeholder = document.createElement('div');
    placeholder.style.width = svg.clientWidth + 'px';
    placeholder.style.height = svg.clientHeight + 'px';
    svg.replaceWith(placeholder);
    stage.style.width = size.w + 'px';
    stage.appendChild(svg);

    document.body.appendChild(overlay);
    overlay.showModal();
    document.documentElement.classList.add('diagram-zoom-open');

    var scale = 1;
    var tx = 0;
    var ty = 0;

    function apply() {
      hint.hidden = true;
      stage.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
    }

    // Keep the toolbar clear above the diagram but use more width on phones.
    function fit() {
      var pw = panel.clientWidth;
      var ph = panel.clientHeight;
      var sidePad = Math.min(FIT_PAD, pw * 0.04);
      var verticalPad = Math.min(Math.max(FIT_PAD, controls.offsetTop + controls.offsetHeight + 4), ph * 0.25);
      scale = Math.min((pw - 2 * sidePad) / size.w, (ph - 2 * verticalPad) / size.h, 1.5);
      tx = (pw - size.w * scale) / 2;
      ty = (ph - size.h * scale) / 2;
      apply();
    }

    // On a phone, fitting a whole sequence can shrink text to a few pixels.
    // Keep book labels at natural size and start at the first step.
    function readFirstStep() {
      var width = panel.clientWidth;
      var height = panel.clientHeight;
      var top = controls.offsetTop + controls.offsetHeight + 12;
      var first = svg.querySelector('.messageText') || svg.querySelector('.nodes .node');
      tx = (width - size.w) / 2;
      ty = Math.max(top, (height - size.h) / 2);
      if (first) {
        var bounds = first.getBoundingClientRect();
        var origin = svg.getBoundingClientRect();
        if (size.w > width) {
          var center = bounds.left - origin.left + bounds.width / 2;
          tx = Math.min(12, Math.max(width - size.w - 12, width / 2 - center));
        }
        if (ty + bounds.bottom - origin.top > height - 12) {
          ty = top - (bounds.top - origin.top);
        }
      }
      apply();
      hint.hidden = size.w <= width && size.h + top <= height;
    }

    // Zoom keeping the panel-relative point (px, py) fixed on screen.
    // Stage has transform-origin 0 0, so: tx' = px − (px − tx)·f.
    function zoomAt(px, py, factor) {
      var next = Math.min(MAX_SCALE, Math.max(Math.min(scale, MIN_SCALE), scale * factor));
      factor = next / scale;
      if (factor === 1) return;
      tx = px - (px - tx) * factor;
      ty = py - (py - ty) * factor;
      scale = next;
      apply();
    }

    function onKey(e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      switch (e.key) {
        case '+': case '=': zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, BTN_STEP); break;
        case '-': zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, 1 / BTN_STEP); break;
        case '0': fit(); break;
        case 'ArrowLeft': tx += 40; apply(); break;
        case 'ArrowRight': tx -= 40; apply(); break;
        case 'ArrowUp': ty += 40; apply(); break;
        case 'ArrowDown': ty -= 40; apply(); break;
        default: return;
      }
      e.preventDefault();
    }

    function close() {
      overlay.close();
      placeholder.replaceWith(svg);
      overlay.remove();
      document.documentElement.classList.remove('diagram-zoom-open');
      window.removeEventListener('resize', fit);
      trigger.focus({ preventScroll: true });
    }
    overlay.addEventListener('cancel', function (e) {
      e.preventDefault();
      close();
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
    panel.querySelector('[data-zoom="in"]').addEventListener('click', function () {
      zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, BTN_STEP);
    });
    panel.querySelector('[data-zoom="out"]').addEventListener('click', function () {
      zoomAt(panel.clientWidth / 2, panel.clientHeight / 2, 1 / BTN_STEP);
    });
    panel.querySelector('[data-zoom="fit"]').addEventListener('click', fit);
    panel.querySelector('[data-zoom="close"]').addEventListener('click', close);
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) close();
    });
    overlay.addEventListener('keydown', onKey);
    window.addEventListener('resize', fit);

    if (book && matchMedia('(max-width: 48rem), (pointer: coarse) and (max-height: 32rem)').matches) {
      readFirstStep();
    } else {
      fit();
    }
  }

  function prepare(id) {
    var svg = document.getElementById(id);
    var diagram = svg.closest('.mermaid');
    var title = svg.querySelector('title')?.textContent;
    var actions = document.createElement('div');
    actions.className = 'diagram-actions';
    var hint = document.createElement('span');
    hint.textContent = 'Scroll sideways';
    hint.id = id + '-scroll';
    var trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'diagram-expand';
    trigger.textContent = 'Expand diagram';
    if (title) trigger.setAttribute('aria-label', 'Expand diagram — ' + title);
    trigger.setAttribute('aria-haspopup', 'dialog');
    actions.append(hint, trigger);
    diagram.after(actions);

    // Limit downscaling to keep 16px labels near 14px on narrow screens.
    svg.style.minWidth = (svgSize(svg).w * 0.875) + 'px';
    function updateScrollHint() {
      var wide = diagram.scrollWidth > diagram.clientWidth + 1;
      diagram.tabIndex = wide ? 0 : -1;
      hint.hidden = !wide;
      if (wide) diagram.setAttribute('aria-describedby', hint.id);
      else diagram.removeAttribute('aria-describedby');
    }
    updateScrollHint();
    new ResizeObserver(updateScrollHint).observe(diagram);
    trigger.addEventListener('click', function () { openZoom(svg, trigger); });
    svg.addEventListener('click', function () {
      if (diagram.contains(svg)) openZoom(svg, trigger);
    });
  }

  mermaid.run({ querySelector: '.mermaid', postRenderCallback: prepare });
})();
