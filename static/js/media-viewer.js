/* Full screen viewer for graphs and photos: drag to move, buttons or wheel to zoom, "View only" locks both.
   Images open by clicking any <img data-full-screen>. A graph opens from the button that follows it: <button data-full-screen="previous">. */
(function () {
  'use strict';
  var MIN_ZOOM = 1, MAX_ZOOM = 6, ZOOM_STEP = 1.4, VIEW_ONLY_KEY = 'cargo-viewer-view-only';
  var CHART_STYLES = ['fill', 'fill-opacity', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-opacity', 'opacity', 'font-family', 'font-size', 'font-weight', 'text-anchor'];

  function readViewOnly() { try { return localStorage.getItem(VIEW_ONLY_KEY) === 'yes'; } catch (error) { return false; } }
  function saveViewOnly(isViewOnly) { try { localStorage.setItem(VIEW_ONLY_KEY, isViewOnly ? 'yes' : 'no'); } catch (error) { /* private browsing */ } }

  /** A graph loses the page's styling once it is moved into the viewer, so its drawn styles are written onto the copy. */
  function copyOfGraph(graph) {
    var copy = graph.cloneNode(true);
    var originals = graph.querySelectorAll('*');
    copy.querySelectorAll('*').forEach(function (part, index) {
      var drawn = getComputedStyle(originals[index]);
      CHART_STYLES.forEach(function (name) { part.style.setProperty(name, drawn.getPropertyValue(name)); });
    });
    copy.removeAttribute('width');
    copy.removeAttribute('height');
    return copy;
  }

  function makeButton(label, onPress) {
    var button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', onPress);
    return button;
  }

  function open(source) {
    // A Quasar photo is a box around the real <img>.
    if (source.tagName === 'DIV') source = source.querySelector('img') || source;
    var isImage = source.tagName === 'IMG';
    var content = isImage ? document.createElement('img') : copyOfGraph(source);
    if (isImage) { content.src = source.currentSrc || source.src; content.alt = source.alt; content.draggable = false; }

    var viewer = document.createElement('dialog');
    viewer.className = 'media-viewer';
    viewer.setAttribute('aria-label', 'Full screen view');
    var stage = document.createElement('div');
    stage.className = 'media-viewer-stage';
    content.classList.add('media-viewer-content');
    stage.appendChild(content);

    var zoom = MIN_ZOOM, offsetX = 0, offsetY = 0, isViewOnly = readViewOnly(), dragStart = null;
    function draw() { content.style.transform = 'translate(' + offsetX + 'px,' + offsetY + 'px) scale(' + zoom + ')'; }
    function reset() { zoom = MIN_ZOOM; offsetX = 0; offsetY = 0; draw(); }
    function zoomBy(factor) {
      if (isViewOnly) return;
      zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom * factor));
      draw();
    }

    var zoomOut = makeButton('Zoom out', function () { zoomBy(1 / ZOOM_STEP); });
    var zoomIn = makeButton('Zoom in', function () { zoomBy(ZOOM_STEP); });
    var resetButton = makeButton('Reset', reset);
    var viewOnly = makeButton('View only', function () { isViewOnly = !isViewOnly; saveViewOnly(isViewOnly); showMode(); });
    var close = makeButton('Close', function () { viewer.close(); });
    function showMode() {
      viewOnly.setAttribute('aria-pressed', String(isViewOnly));
      stage.classList.toggle('view-only', isViewOnly);
      zoomOut.disabled = zoomIn.disabled = resetButton.disabled = isViewOnly;
      if (isViewOnly) reset();
    }

    stage.addEventListener('pointerdown', function (event) {
      if (isViewOnly) return;
      dragStart = { x: event.clientX - offsetX, y: event.clientY - offsetY };
      stage.setPointerCapture(event.pointerId);
    });
    stage.addEventListener('pointermove', function (event) {
      if (!dragStart) return;
      offsetX = event.clientX - dragStart.x;
      offsetY = event.clientY - dragStart.y;
      draw();
    });
    ['pointerup', 'pointercancel'].forEach(function (name) { stage.addEventListener(name, function () { dragStart = null; }); });
    stage.addEventListener('wheel', function (event) { event.preventDefault(); zoomBy(event.deltaY < 0 ? ZOOM_STEP : 1 / ZOOM_STEP); }, { passive: false });

    var toolbar = document.createElement('div');
    toolbar.className = 'media-viewer-tools';
    [viewOnly, zoomOut, zoomIn, resetButton, close].forEach(function (button) { toolbar.appendChild(button); });
    viewer.appendChild(toolbar);
    viewer.appendChild(stage);
    // Keys and clicks stay here, so Escape closes only the viewer and not the window it was opened from.
    ['keydown', 'click'].forEach(function (name) { viewer.addEventListener(name, function (event) { event.stopPropagation(); }); });
    viewer.addEventListener('close', function () { viewer.remove(); });
    // Inside an open Bootstrap window the viewer must be its child, or that window takes the focus back.
    (source.closest('.modal.show') || document.body).appendChild(viewer);
    showMode();
    viewer.showModal();
    draw();
  }

  document.addEventListener('click', function (event) {
    var trigger = event.target.closest && event.target.closest('[data-full-screen]');
    if (!trigger) return;
    var source = trigger.dataset.fullScreen === 'previous' ? trigger.previousElementSibling : trigger;
    if (!source) return;
    event.preventDefault();
    event.stopPropagation();
    open(source);
  }, true);
})();
