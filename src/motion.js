/* Scroll reveal, a brass cursor, golden liquid-glass light, and an occasional shooting star.
   If this file does not run, the page stays visible.
   Reduced motion and coarse pointers never get the cursor or the pointer effects. */
(function () {
  var reduce = false;
  var fine = false;
  try {
    reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    fine = window.matchMedia("(any-pointer: fine)").matches || window.matchMedia("(any-hover: hover)").matches;
  } catch (err) {
    reduce = false;
    fine = false;
  }
  setupTileFolds(reduce);
  if (reduce) return;

  var hero = document.querySelector(".hero");
  setupReveal();
  if (hero) {
    setupSky(hero);
    setupReplay(hero);
  }
  setupDepth();
  if (fine) setupPointer(hero);

  function setupTileFolds() {
    var root = document.documentElement;
    var techLabel = root.getAttribute("data-show-tech") || "Show all {n} technologies";
    var logoLabel = root.getAttribute("data-show-logos") || "Show all {n} logos";
    var lessLabel = root.getAttribute("data-show-less") || "Show less";
    var selector = ".stack-logos, .tech-marks, .mark-field, .org-marks";
    var found = document.querySelectorAll(selector);
    if (!found.length) return;
    var serial = 0;
    var buttons = typeof WeakMap === "function" ? new WeakMap() : null;
    var openState = typeof WeakMap === "function" ? new WeakMap() : null;

    function hostOf(grid) {
      return grid.closest(".tech-card") || grid.closest(".stack-group") || grid;
    }

    function tilesOf(grid) {
      var list = [];
      for (var i = 0; i < grid.children.length; i++) {
        var child = grid.children[i];
        if (!child.classList || !child.classList.contains("tile-more")) list.push(child);
      }
      return list;
    }

    function rowCount(nodes) {
      var top = 0;
      var count = 0;
      for (var i = 0; i < nodes.length; i++) {
        if (nodes[i].hidden) continue;
        var box = nodes[i].getBoundingClientRect();
        if (box.height < 1) continue;
        if (!count) top = box.top;
        if (box.top > top + 4) break;
        count += 1;
      }
      return count;
    }

    function gridReady(node) {
      return node.getBoundingClientRect().height > 1;
    }

    function capacity(grid) {
      var style = getComputedStyle(grid);
      var gap = parseFloat(style.columnGap);
      if (!gap) gap = parseFloat(style.gap) || 0;
      var width = grid.clientWidth;
      var min = 108;
      if (grid.classList.contains("mark-field")) min = 134;
      else if (grid.classList.contains("org-marks")) {
        var sample = tilesOf(grid)[0];
        min = sample ? Math.max(72, Math.min(sample.getBoundingClientRect().width, 180)) : 120;
      } else if (grid.classList.contains("stack-logos") && !grid.closest("#technologies")) min = 118;
      if (width < min) return 1;
      return Math.max(1, Math.floor((width + gap) / (min + gap)));
    }

    function icon() {
      var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 16 16");
      svg.setAttribute("width", "16");
      svg.setAttribute("height", "16");
      svg.setAttribute("aria-hidden", "true");
      var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M3.5 6.5 8 11l4.5-4.5");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.75");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      svg.appendChild(path);
      return svg;
    }

    function buttonFor(host) {
      var button = buttons ? buttons.get(host) : host._tileButton;
      if (button) return button;
      if (!host.id) {
        serial += 1;
        host.id = host.id || ("tile-group-" + serial);
      }
      button = document.createElement("button");
      button.type = "button";
      button.className = "tile-more";
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-controls", host.id);
      button.appendChild(icon());
      var text = document.createElement("span");
      text.className = "tile-more-label";
      button.appendChild(text);
      button.addEventListener("click", function () {
        var open = button.getAttribute("aria-expanded") === "true";
        layout(host, !open);
      });
      if (buttons) buttons.set(host, button);
      else host._tileButton = button;
      return button;
    }

    function phrase(host, total) {
      var grid = host.matches && host.matches(selector) ? host : host.querySelector(selector);
      var logos = grid && grid.classList.contains("org-marks");
      var template = logos ? logoLabel : techLabel;
      return template.replace("{n}", String(total));
    }

    function layout(host, open) {
      var grids = [];
      if (host.matches && host.matches(selector)) grids = [host];
      else {
        var nested = host.querySelectorAll(selector);
        for (var g = 0; g < nested.length; g++) grids.push(nested[g]);
      }
      if (!grids.length) return;
      var button = buttonFor(host);
      var total = 0;
      for (var i = 0; i < grids.length; i++) {
        var tiles = tilesOf(grids[i]);
        total += tiles.length;
        grids[i].hidden = false;
        grids[i].classList.remove("is-narrow");
        for (var t = 0; t < tiles.length; t++) tiles[t].hidden = false;
      }
      var preview = grids[0];
      var items = tilesOf(preview);
      if (!items.length || !gridReady(items[0])) return;
      var fits = true;
      var target = 0;
      var targetCols = 1;
      for (var n = 0; n < grids.length; n++) {
        var count = tilesOf(grids[n]).length;
        var room = capacity(grids[n]);
        if (count > room) {
          fits = false;
          target = n;
          targetCols = room;
        }
      }
      if (fits && grids.length === 1) {
        button.remove();
        if (openState) openState.set(host, false);
        return;
      }
      if (fits) target = grids.length - 1;
      preview = grids[target];
      items = tilesOf(preview);
      var cols = targetCols || capacity(preview);
      if (cols < 2) {
        preview.classList.add("is-narrow");
        cols = 2;
      }
      var keep = Math.min(items.length, Math.max(1, cols - 1));
      var anchor = items[keep] || null;
      if (anchor) preview.insertBefore(button, anchor);
      else preview.appendChild(button);
      var rowTop = items[0].getBoundingClientRect().top;
      if (button.getBoundingClientRect().top > rowTop + 4 && keep > 1) {
        keep -= 1;
        var next = items[keep] || null;
        if (next) preview.insertBefore(button, next);
        else preview.appendChild(button);
      }
      if (!open) {
        for (var b = 0; b < items.length; b++) items[b].hidden = b >= keep;
        for (var g = 0; g < grids.length; g++) {
          if (g === target) continue;
          if (g > target) {
            grids[g].hidden = true;
            continue;
          }
          var earlier = tilesOf(grids[g]);
          var room = capacity(grids[g]);
          for (var e = 0; e < earlier.length; e++) earlier[e].hidden = e >= room;
        }
      }
      var shown = keep;
      for (var s = 0; s < target; s++) {
        var before = tilesOf(grids[s]);
        for (var v = 0; v < before.length; v++) if (!before[v].hidden) shown += 1;
      }
      var hiddenCount = total - shown;
      if (hiddenCount < 1) {
        button.remove();
        for (var r = 0; r < grids.length; r++) {
          grids[r].hidden = false;
          grids[r].classList.remove("is-narrow");
          var restore = tilesOf(grids[r]);
          for (var u = 0; u < restore.length; u++) restore[u].hidden = false;
        }
        if (openState) openState.set(host, false);
        return;
      }
      button.hidden = false;
      button.setAttribute("aria-expanded", open ? "true" : "false");
      button.setAttribute("aria-label", open ? lessLabel : ("+" + hiddenCount + ". " + phrase(host, total)));
      button.querySelector(".tile-more-label").textContent = open ? lessLabel : ("+" + hiddenCount);
      if (openState) openState.set(host, open);
    }

    function scan(scope) {
      var list = (scope || document).querySelectorAll(selector);
      var seen = typeof WeakSet === "function" ? new WeakSet() : [];
      for (var i = 0; i < list.length; i++) {
        var host = hostOf(list[i]);
        if (seen instanceof WeakSet) {
          if (seen.has(host)) continue;
          seen.add(host);
        }
        var open = openState ? openState.get(host) === true : false;
        layout(host, open);
      }
    }

    scan(document);
    var pending = 0;
    window.addEventListener("resize", function () {
      window.clearTimeout(pending);
      pending = window.setTimeout(function () { scan(document); }, 120);
    });
  }

  function setupReveal() {
    var nodes = document.querySelectorAll(".reveal");
    if (!nodes.length) return;

    var pending = [];

    function reached(node) {
      return node.getBoundingClientRect().top < window.innerHeight;
    }

    function show(node) {
      node.classList.add("is-in");
    }

    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      var parent = node.parentElement;
      var order = 0;
      if (parent) {
        for (var c = 0; c < parent.children.length; c++) {
          var child = parent.children[c];
          if (!child.classList || !child.classList.contains("reveal")) continue;
          if (child === node) break;
          order += 1;
        }
      }
      node.style.setProperty("--reveal-delay", Math.min(order, 4) * 80 + "ms");
      if (reached(node)) show(node);
      else pending.push(node);
    }

    function sweep() {
      var next = [];
      for (var n = 0; n < pending.length; n++) {
        if (reached(pending[n])) show(pending[n]);
        else next.push(pending[n]);
      }
      pending = next;
      if (!pending.length) {
        window.removeEventListener("scroll", sweep);
        window.removeEventListener("resize", sweep);
      }
    }

    if (pending.length && "IntersectionObserver" in window) {
      try {
        var io = new IntersectionObserver(function (entries) {
          for (var j = 0; j < entries.length; j++) {
            if (!entries[j].isIntersecting && !reached(entries[j].target)) continue;
            show(entries[j].target);
            io.unobserve(entries[j].target);
          }
          sweep();
        }, { rootMargin: "0px 0px -10% 0px", threshold: 0 });
        for (var k = 0; k < pending.length; k++) io.observe(pending[k]);
      } catch (err) {
        for (var f = 0; f < pending.length; f++) show(pending[f]);
        pending = [];
      }
    } else {
      for (var f2 = 0; f2 < pending.length; f2++) show(pending[f2]);
      pending = [];
    }

    if (pending.length) {
      window.addEventListener("scroll", sweep, { passive: true });
      window.addEventListener("resize", sweep);
      sweep();
    }

    document.documentElement.classList.add("reveal-ready");
  }

  function setupDepth() {
    var hosts = document.querySelectorAll(".hero, .band");
    var cubes = [];
    for (var i = 0; i < hosts.length; i++) {
      var depth = document.createElement("div");
      depth.className = "depth";
      depth.setAttribute("aria-hidden", "true");
      var cube = document.createElement("div");
      cube.className = "depth-cube";
      for (var face = 0; face < 6; face++) cube.appendChild(document.createElement("span"));
      depth.appendChild(cube);
      hosts[i].appendChild(depth);
      cubes.push(cube);
    }
    document.addEventListener("visibilitychange", function () {
      var state = document.hidden ? "paused" : "running";
      for (var c = 0; c < cubes.length; c++) cubes[c].style.animationPlayState = state;
    });
  }

  // Gold shooting star drawn as inline SVG (vector, crisp at any DPR) and moved only by a CSS
  // transform/opacity animation on the compositor. Pattern: the original site star and Magic UI Meteors (MIT).
  function setupSky(host) {
    var layer = document.createElement("div");
    layer.className = "sky";
    layer.setAttribute("aria-hidden", "true");
    host.appendChild(layer);
    var uid = 0, timer = 0, current = null, started = 0;
    var starMedia = window.matchMedia("(prefers-reduced-motion: reduce)");
    var previous = null;

    function svg(len, tall, id) {
      var cy = tall / 2, head = len - tall * 0.42, r = tall * 0.4, core = tall > 50 ? 2.6 : 2.1;
      return '<svg viewBox="0 0 ' + len + ' ' + tall + '" width="' + len + '" height="' + tall + '">' +
        '<defs>' +
        '<linearGradient id="mt' + id + '" x1="0" y1="0" x2="1" y2="0">' +
        '<stop offset="0" stop-color="#e2b56a" stop-opacity="0"/>' +
        '<stop offset="0.45" stop-color="#e2b56a" stop-opacity="0.5"/>' +
        '<stop offset="0.8" stop-color="#e2b56a" stop-opacity="0.85"/>' +
        '<stop offset="1" stop-color="#fff1d2" stop-opacity="1"/></linearGradient>' +
        '<linearGradient id="mg' + id + '" x1="0" y1="0" x2="1" y2="0">' +
        '<stop offset="0.2" stop-color="#e2b56a" stop-opacity="0"/>' +
        '<stop offset="1" stop-color="#e2b56a" stop-opacity="0.38"/></linearGradient>' +
        '<radialGradient id="mh' + id + '">' +
        '<stop offset="0" stop-color="#fff8e8" stop-opacity="1"/>' +
        '<stop offset="0.22" stop-color="#ffe9bf" stop-opacity="0.85"/>' +
        '<stop offset="0.5" stop-color="#e2b56a" stop-opacity="0.42"/>' +
        '<stop offset="1" stop-color="#e2b56a" stop-opacity="0"/></radialGradient>' +
        '</defs>' +
        '<polygon points="0,' + cy + ' ' + head + ',' + (cy - tall * 0.075) + ' ' + head + ',' + (cy + tall * 0.075) + '" fill="url(#mg' + id + ')"/>' +
        '<polygon points="0,' + cy + ' ' + head + ',' + (cy - core) + ' ' + head + ',' + (cy + core) + '" fill="url(#mt' + id + ')"/>' +
        '<circle cx="' + head + '" cy="' + cy + '" r="' + r + '" fill="url(#mh' + id + ')"/>' +
        '<circle cx="' + head + '" cy="' + cy + '" r="' + (core * 1.25) + '" fill="#fff8e8"/>' +
        '</svg>';
    }

    function spawn() {
      if (current || document.hidden || starMedia.matches) return;
      var r = Math.random;
      var W = host.clientWidth, H = host.clientHeight;
      var mobile = W < 800;
      var run = W * (mobile ? 0.75 + r() * 0.3 : 0.65 + r() * 0.25);
      var top = 6, bottom = H * (mobile ? 0.85 : 0.8);
      var angle = Math.min(18 + r() * 14, Math.atan((bottom - top - 40) / run) * 180 / Math.PI);
      angle = Math.max(angle, 8);
      var drop = run * Math.tan(angle * Math.PI / 180);
      var sx = -run * 0.15 + r() * Math.max(0, W + run * 0.3 - run);
      var y0 = top + r() * Math.max(0, bottom - top - drop);
      if (previous && Math.abs(angle - previous.angle) < 3) {
        angle = angle < 23 ? angle + 4 : angle - 4;
        drop = run * Math.tan(angle * Math.PI / 180);
        y0 = top + r() * Math.max(0, bottom - top - drop);
      }
      if (previous && Math.abs(y0 - previous.y) < H * 0.04) {
        var maxY = top + Math.max(0, bottom - top - drop);
        var shift = (y0 - top < maxY - y0) ? 1 : -1;
        y0 = Math.max(top, Math.min(maxY, y0 + shift * H * 0.06));
      }
      previous = { angle: angle, y: y0 };
      var len = Math.round(run * (0.55 + r() * 0.2));
      var tall = mobile ? 44 : 60;
      var el = document.createElement("div");
      el.className = "meteor";
      el.style.width = len + "px";
      el.style.height = tall + "px";
      el.style.top = Math.round(y0 - tall / 2) + "px";
      el.style.setProperty("--mx0", Math.round(sx - len) + "px");
      el.style.setProperty("--my0", "0px");
      el.style.setProperty("--mx1", Math.round(sx + run) + "px");
      el.style.setProperty("--my1", Math.round(drop) + "px");
      el.style.setProperty("--mang", angle.toFixed(2) + "deg");
      el.style.setProperty("--mdur", Math.round(1100 + r() * 500) + "ms");
      el.innerHTML = svg(len, tall, ++uid);
      current = el;
      el.addEventListener("animationend", function () {
        if (el.parentNode) el.parentNode.removeChild(el);
        if (current === el) current = null;
        if (!starMedia.matches) later(6000 + Math.random() * 12000);
      });
      layer.appendChild(el);
    }

    var remaining = 1200 + Math.random() * 800;

    function later(ms) {
      remaining = ms;
      window.clearTimeout(timer);
      timer = 0;
      if (document.hidden || starMedia.matches) return;
      started = Date.now();
      timer = window.setTimeout(function () { timer = 0; spawn(); }, ms);
    }

    function pauseStar() {
      if (timer) {
        window.clearTimeout(timer);
        timer = 0;
        remaining = Math.max(0, remaining - (Date.now() - started));
      }
    }

    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        pauseStar();
        if (current) current.style.animationPlayState = "paused";
      } else if (!starMedia.matches) {
        if (current) current.style.animationPlayState = "running";
        else if (!timer) later(Math.max(300, remaining));
      }
    });

    function starPreferenceChanged() {
      if (starMedia.matches) {
        pauseStar();
        if (current && current.parentNode) current.parentNode.removeChild(current);
        current = null;
      } else if (!current && !timer) {
        later(6000 + Math.random() * 12000);
      }
    }
    if (starMedia.addEventListener) starMedia.addEventListener("change", starPreferenceChanged);
    else if (starMedia.addListener) starMedia.addListener(starPreferenceChanged);

    later(remaining);
    host.replayMeteor = function () {
      if (current || document.hidden || starMedia.matches) return;
      window.clearTimeout(timer);
      timer = 0;
      spawn();
    };
  }

  function setupReplay(host) {
    var button = host.querySelector(".replay");
    if (!button) return;
    document.documentElement.classList.add("has-motion");
    button.addEventListener("click", function () {
      var anims = host.getAnimations({ subtree: true });
      for (var i = 0; i < anims.length; i++) {
        var anim = anims[i];
        if (anim.timeline && anim.timeline !== document.timeline) continue;
        try {
          anim.currentTime = 0;
          anim.play();
        } catch (err) {
          continue;
        }
      }
      if (host.replayMeteor) host.replayMeteor();
    });
  }

  function createGlass() {
    var canvas = document.createElement("canvas");
    canvas.className = "glass";
    canvas.setAttribute("aria-hidden", "true");
    var gl = canvas.getContext("webgl", {
      alpha: true,
      premultipliedAlpha: false,
      antialias: false,
      depth: false,
      stencil: false,
      powerPreference: "low-power"
    });
    var gpu = gl ? linkGlass(gl) : null;
    if (!gpu) gl = null;
    var cpu = gl ? null : canvas.getContext("2d", { alpha: true });
    var host = null;
    var face = false;
    var quiet = 0;
    var rect = null;
    var px = 0;
    var py = 0;
    var targetX = 0.5;
    var targetY = 0.5;
    var bodyX = 0.5;
    var bodyY = 0.5;
    var specX = 0.5;
    var specY = 0.5;
    var sheenX = 0.5;
    var sheenY = 0.5;
    var sheenVx = 0;
    var sheenVy = 0;
    var want = 0;
    var strength = 0;
    var time = 0;
    var sizedW = 0;
    var sizedH = 0;

    function place(next, clientX, clientY) {
      px = clientX;
      py = clientY;
      if (next === host) {
        want = host ? 1 : 0;
        return;
      }
      if (!next) {
        want = 0;
        return;
      }
      if (host && canvas.parentNode === host) host.removeChild(canvas);
      host = next;
      face = host.classList.contains("portrait-frame");
      quiet = host.matches(".portrait-frame, .photo-frame, .still-media") ? 1 : 0;
      var media = host.matches(".photo-frame, .still-media, .portrait-frame");
      var light = host.matches(".logo-chip:not(.on-dark), .chips li, .tagline li, .plate, .pillar, .press-card, .cover, .school, .cert, .honor, .note, .talk, .quote, .seal, .role, .company, .timeline li, summary");
      canvas.classList.toggle("is-over", media);
      canvas.classList.toggle("is-face", face);
      canvas.classList.toggle("is-light", !media && light);
      host.appendChild(canvas);
      var box = host.getBoundingClientRect();
      var enter = local(box, clientX, clientY);
      targetX = bodyX = specX = sheenX = enter.x;
      targetY = bodyY = specY = sheenY = enter.y;
      sheenVx = 0;
      sheenVy = 0;
      rect = box;
      sizedW = 0;
      sizedH = 0;
      strength = 0;
      want = 1;
    }

    function leave() {
      want = 0;
    }

    function local(box, clientX, clientY) {
      var x = box.width ? (clientX - box.left) / box.width : 0.5;
      var y = box.height ? (clientY - box.top) / box.height : 0.5;
      if (x < 0) x = 0;
      if (x > 1) x = 1;
      if (y < 0) y = 0;
      if (y > 1) y = 1;
      return { x: x, y: y };
    }

    function resize(box) {
      var maxEdge = gl ? 440 : 180;
      var scale = Math.min(1.15, maxEdge / Math.max(box.width, box.height, 1));
      var w = Math.max(2, Math.round(box.width * scale));
      var h = Math.max(2, Math.round(box.height * scale));
      if (w === sizedW && h === sizedH) return;
      sizedW = w;
      sizedH = h;
      canvas.width = w;
      canvas.height = h;
      if (gl) gl.viewport(0, 0, w, h);
    }

    function step(dt) {
      if (host && want) {
        rect = host.getBoundingClientRect();
        if (rect.width > 1 && rect.height > 1) {
          var point = local(rect, px, py);
          targetX = point.x;
          targetY = point.y;
          resize(rect);
        }
      }
      var follow = 1 - Math.exp(-dt / 0.65);
      var snap = 1 - Math.exp(-dt / 0.34);
      bodyX += (targetX - bodyX) * follow;
      bodyY += (targetY - bodyY) * follow;
      specX += (targetX - specX) * snap;
      specY += (targetY - specY) * snap;
      sheenVx += ((targetX - sheenX) * 9 - sheenVx * 8) * dt;
      sheenVy += ((targetY - sheenY) * 9 - sheenVy * 8) * dt;
      sheenX += sheenVx * dt;
      sheenY += sheenVy * dt;
      strength += (want - strength) * (1 - Math.exp(-dt / 0.85));
      if (want || strength > 0.004) time += dt;
      if (!want && strength < 0.01 && host) {
        if (canvas.parentNode === host) host.removeChild(canvas);
        host = null;
        rect = null;
        strength = 0;
      }
    }

    function draw() {
      if (!host || strength < 0.004 || !sizedW) return false;
      var portrait = quiet;
      if (gl) {
        gpu.draw(sizedW, sizedH, bodyX, bodyY, sheenX, sheenY, specX, specY, time, strength, portrait);
      } else if (cpu) {
        paintGlassCpu(cpu, sizedW, sizedH, bodyX, bodyY, sheenX, sheenY, specX, specY, time, strength, portrait);
      }
      return strength > 0.004;
    }

    return { place: place, leave: leave, step: step, draw: draw };
  }

  function linkGlass(gl) {
    var vert = compile(gl, gl.VERTEX_SHADER, [
      "attribute vec2 aPos;",
      "void main(){ gl_Position = vec4(aPos, 0.0, 1.0); }"
    ].join("\n"));
    var frag = compile(gl, gl.FRAGMENT_SHADER, [
      "precision mediump float;",
      "uniform vec2 uRes;",
      "uniform vec2 uBody;",
      "uniform vec2 uSheen;",
      "uniform vec2 uSpec;",
      "uniform float uTime;",
      "uniform float uStrength;",
      "uniform float uPortrait;",
      "void main(){",
      "  vec2 uv = gl_FragCoord.xy / uRes;",
      "  uv.y = 1.0 - uv.y;",
      "  float aspect = uRes.x / max(uRes.y, 1.0);",
      "  vec2 p = (uv - 0.5) * vec2(aspect, 1.0);",
      "  vec2 body = (uBody - 0.5) * vec2(aspect, 1.0);",
      "  vec2 sheen = (uSheen - 0.5) * vec2(aspect, 1.0);",
      "  vec2 spec = (uSpec - 0.5) * vec2(aspect, 1.0);",
      "  vec2 db = p - body;",
      "  float sd = length(db);",
      "  float sheenD = length(p - sheen);",
      "  float pool = exp(-sd * sd * 2.2);",
      "  float sheet = exp(-sheenD * sheenD * 0.95);",
      "  vec2 dir = sd > 0.0008 ? db / sd : vec2(0.0);",
      "  vec2 bent = p - dir * (0.045 * exp(-sd * 2.2));",
      "  float sdBent = length(bent - body);",
      "  float lens = exp(-pow(sdBent - 0.22, 2.0) * 28.0);",
      "  float ndv = clamp(1.0 - smoothstep(0.05, 0.55, sd), 0.0, 1.0);",
      "  float fresnel = 0.18 + 0.82 * pow(1.0 - ndv, 5.0);",
      "  float rim = smoothstep(0.12, 0.28, sd) * (1.0 - smoothstep(0.28, 0.55, sd));",
      "  float rimLight = rim * fresnel;",
      "  vec2 edge = abs(uv - 0.5) * 2.0;",
      "  float edgeF = pow(clamp(max(edge.x, edge.y), 0.0, 1.0), 5.0);",
      "  float edgeLit = edgeF * exp(-sd * 1.1) * 0.55;",
      "  vec3 L = normalize(vec3(spec.x - p.x, spec.y - p.y, 0.42));",
      "  float ndh = clamp(normalize(L + vec3(0.0, 0.0, 1.0)).z, 0.0, 1.0);",
      "  float specTight = pow(ndh, 64.0) * (1.0 - uPortrait);",
      "  float specWide = pow(ndh, 8.0);",
      "  float opd = exp(-sheenD * 2.4) * 22.0 + uTime * 0.55;",
      "  vec3 film = vec3(0.5 + 0.5 * cos(opd * 1.15), 0.5 + 0.5 * cos(opd * 0.92 + 0.7), 0.5 + 0.5 * cos(opd * 1.55 + 1.8));",
      "  film.g *= 0.82;",
      "  film.b *= 0.28;",
      "  float w1 = sin(sdBent * 28.0 - uTime * 0.65 + sin(p.x * 6.0 + uTime * 0.2) * 1.3);",
      "  float w2 = sin(dot(bent, vec2(11.0, -8.0)) + sd * 6.0 + uTime * 0.4);",
      "  float caustic = pow(clamp(w1 * w2, 0.0, 1.0), 1.15) * exp(-sd * 1.35);",
      "  caustic *= 1.0 - uPortrait * 0.75;",
      "  float rings = smoothstep(0.55, 0.92, 0.5 + 0.5 * cos(sheenD * 42.0 - uTime * 0.9));",
      "  rings *= sheet * (1.0 - uPortrait);",
      "  vec3 deep = vec3(0.62, 0.38, 0.10);",
      "  vec3 brass = vec3(0.886, 0.710, 0.416);",
      "  vec3 cream = vec3(0.98, 0.86, 0.52);",
      "  vec3 col = brass * (0.55 + pool * 0.45);",
      "  col = mix(col, deep, clamp(rimLight, 0.0, 1.0) * 0.55);",
      "  col = mix(col, film, clamp(sheet, 0.0, 1.0) * 0.42);",
      "  col = mix(col, cream, clamp(specTight * 0.7 + specWide * 0.18 + caustic * 0.35 + rings * 0.4 + lens * 0.28, 0.0, 0.72));",
      "  col = min(col, vec3(0.98, 0.86, 0.55));",
      "  float alpha = pool * 0.62 + sheet * 0.34 + rimLight * 0.5 + specTight * 0.16;",
      "  alpha += specWide * 0.1 + caustic * 0.22 + lens * 0.24 + edgeLit * 0.3 + rings * 0.28;",
      "  alpha *= uStrength * mix(1.0, 0.28, uPortrait);",
      "  alpha = clamp(alpha, 0.0, mix(0.62, 0.2, uPortrait));",
      "  gl_FragColor = vec4(col, alpha);",
      "}"
    ].join("\n"));
    if (!vert || !frag) return null;
    var program = gl.createProgram();
    gl.attachShader(program, vert);
    gl.attachShader(program, frag);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
    gl.useProgram(program);
    var buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    var at = gl.getAttribLocation(program, "aPos");
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    var loc = {
      res: gl.getUniformLocation(program, "uRes"),
      body: gl.getUniformLocation(program, "uBody"),
      sheen: gl.getUniformLocation(program, "uSheen"),
      spec: gl.getUniformLocation(program, "uSpec"),
      time: gl.getUniformLocation(program, "uTime"),
      strength: gl.getUniformLocation(program, "uStrength"),
      portrait: gl.getUniformLocation(program, "uPortrait")
    };
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    return {
      draw: function (w, h, bodyX, bodyY, sheenX, sheenY, specX, specY, time, strength, portrait) {
        gl.useProgram(program);
        gl.uniform2f(loc.res, w, h);
        gl.uniform2f(loc.body, bodyX, bodyY);
        gl.uniform2f(loc.sheen, sheenX, sheenY);
        gl.uniform2f(loc.spec, specX, specY);
        gl.uniform1f(loc.time, time);
        gl.uniform1f(loc.strength, strength);
        gl.uniform1f(loc.portrait, portrait);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
    };
  }

  function compile(gl, type, source) {
    var shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      gl.deleteShader(shader);
      return null;
    }
    return shader;
  }

  function paintGlassCpu(ctx, w, h, bodyX, bodyY, sheenX, sheenY, specX, specY, time, strength, portrait) {
    var image = ctx.createImageData(w, h);
    var data = image.data;
    var aspect = w / Math.max(h, 1);
    var gain = strength * (portrait ? 0.28 : 1);
    var i = 0;
    for (var y = 0; y < h; y++) {
      var v = 1 - (y + 0.5) / h;
      for (var x = 0; x < w; x++) {
        var u = (x + 0.5) / w;
        var px = (u - 0.5) * aspect;
        var py = v - 0.5;
        var bx = (bodyX - 0.5) * aspect;
        var by = bodyY - 0.5;
        var dx = px - bx;
        var dy = py - by;
        var sd = Math.sqrt(dx * dx + dy * dy);
        var sx = px - (sheenX - 0.5) * aspect;
        var sy = py - (sheenY - 0.5);
        var sheenD = Math.sqrt(sx * sx + sy * sy);
        var pool = Math.exp(-sd * sd * 2.2);
        var sheet = Math.exp(-sheenD * sheenD * 0.95);
        var dirx = sd > 0.0008 ? dx / sd : 0;
        var diry = sd > 0.0008 ? dy / sd : 0;
        var bend = 0.045 * Math.exp(-sd * 2.2);
        var bentx = px - dirx * bend;
        var benty = py - diry * bend;
        var sdx = bentx - bx;
        var sdy = benty - by;
        var sdBent = Math.sqrt(sdx * sdx + sdy * sdy);
        var lens = Math.exp(-Math.pow(sdBent - 0.22, 2) * 28);
        var ndv = 1 - smooth(0.05, 0.55, sd);
        var fresnel = 0.18 + 0.82 * Math.pow(1 - ndv, 5);
        var rimIn = smooth(0.12, 0.28, sd);
        var rimOut = 1 - smooth(0.28, 0.55, sd);
        var rimLight = rimIn * rimOut * fresnel;
        var edge = Math.max(Math.abs(u - 0.5) * 2, Math.abs(v - 0.5) * 2);
        if (edge > 1) edge = 1;
        var edgeLit = Math.pow(edge, 5) * Math.exp(-sd * 1.1) * 0.55;
        var lx = ((specX - 0.5) * aspect) - px;
        var ly = (specY - 0.5) - py;
        var lz = 0.42;
        var llen = Math.sqrt(lx * lx + ly * ly + lz * lz) || 1;
        lx /= llen; ly /= llen; lz /= llen;
        var hx = lx;
        var hy = ly;
        var hz = lz + 1;
        var hlen = Math.sqrt(hx * hx + hy * hy + hz * hz) || 1;
        var ndh = hz / hlen;
        if (ndh < 0) ndh = 0;
        var specTight = Math.pow(ndh, 64) * (1 - portrait);
        var specWide = Math.pow(ndh, 8);
        var opd = Math.exp(-sheenD * 2.4) * 22 + time * 0.55;
        var filmR = 0.5 + 0.5 * Math.cos(opd * 1.15);
        var filmG = (0.5 + 0.5 * Math.cos(opd * 0.92 + 0.7)) * 0.82;
        var filmB = (0.5 + 0.5 * Math.cos(opd * 1.55 + 1.8)) * 0.28;
        var w1 = Math.sin(sdBent * 28 - time * 0.65 + Math.sin(px * 6 + time * 0.2) * 1.3);
        var w2 = Math.sin(bentx * 11 + benty * -8 + sd * 6 + time * 0.4);
        var caustic = Math.pow(Math.max(0, w1 * w2), 1.15) * Math.exp(-sd * 1.35);
        caustic *= 1 - portrait * 0.75;
        var rings = smooth(0.55, 0.92, 0.5 + 0.5 * Math.cos(sheenD * 42 - time * 0.9));
        rings *= sheet * (1 - portrait);
        var mixSpec = specTight * 0.7 + specWide * 0.18 + caustic * 0.35 + rings * 0.4 + lens * 0.28;
        if (mixSpec > 0.72) mixSpec = 0.72;
        if (mixSpec < 0) mixSpec = 0;
        var filmMix = sheet * 0.42;
        if (filmMix > 1) filmMix = 1;
        var rimMix = rimLight * 0.55;
        if (rimMix > 1) rimMix = 1;
        var br = 0.886 * (0.55 + pool * 0.45);
        var bgc = 0.710 * (0.55 + pool * 0.45);
        var bb = 0.416 * (0.55 + pool * 0.45);
        var r = br * (1 - rimMix) + 0.62 * rimMix;
        var g = bgc * (1 - rimMix) + 0.38 * rimMix;
        var b = bb * (1 - rimMix) + 0.10 * rimMix;
        r = r * (1 - filmMix) + filmR * filmMix;
        g = g * (1 - filmMix) + filmG * filmMix;
        b = b * (1 - filmMix) + filmB * filmMix;
        r = r * (1 - mixSpec) + 0.98 * mixSpec;
        g = g * (1 - mixSpec) + 0.86 * mixSpec;
        b = b * (1 - mixSpec) + 0.52 * mixSpec;
        if (r > 0.98) r = 0.98;
        if (g > 0.86) g = 0.86;
        if (b > 0.55) b = 0.55;
        var alpha = pool * 0.62 + sheet * 0.34 + rimLight * 0.5 + specTight * 0.16;
        alpha += specWide * 0.1 + caustic * 0.22 + lens * 0.24 + edgeLit * 0.3 + rings * 0.28;
        alpha *= gain;
        if (alpha > (portrait ? 0.2 : 0.62)) alpha = portrait ? 0.2 : 0.62;
        if (alpha < 0) alpha = 0;
        data[i] = Math.max(0, Math.min(255, r * 255));
        data[i + 1] = Math.max(0, Math.min(255, g * 255));
        data[i + 2] = Math.max(0, Math.min(255, b * 255));
        data[i + 3] = alpha * 255;
        i += 4;
      }
    }
    ctx.putImageData(image, 0, 0);
  }

  function smooth(edge0, edge1, value) {
    var t = (value - edge0) / (edge1 - edge0);
    if (t < 0) t = 0;
    if (t > 1) t = 1;
    return t * t * (3 - 2 * t);
  }

  function setupPointer(host) {
    var root = document.documentElement;
    root.classList.add("has-pointer");
    var cursor = document.createElement("div");
    cursor.className = "cursor";
    cursor.setAttribute("aria-hidden", "true");
    var ring = document.createElement("span");
    ring.className = "cursor-ring";
    var dot = document.createElement("span");
    dot.className = "cursor-dot";
    cursor.appendChild(ring);
    cursor.appendChild(dot);
    document.body.appendChild(cursor);

    var tx = 0;
    var ty = 0;
    var rx = 0;
    var ry = 0;
    var hot = false;
    var glass = createGlass();
    var items = ".logo-chip, .chips li, .tagline li, .proof li, .tech-card, .plate, .pillar, .work-card, .press-card, .cover, .honor, .school, .cert, .seal, .note, .talk, .role, .company, .timeline li, .quote, .photo-frame, .still-media, .portrait-frame, .replay, button, .hero-actions a, .profile-links a, summary";
    var running = false;
    var lastNow = 0;
    var hops = [];
    var shiftX = 0;
    var shiftY = 0;
    var shiftTX = 0;
    var shiftTY = 0;
    var tiltX = 0;
    var tiltY = 0;
    var tiltTX = 0;
    var tiltTY = 0;

    function hopFor(el) {
      for (var i = 0; i < hops.length; i++) {
        if (hops[i].el === el) return hops[i];
      }
      var hop = { el: el, x: 0, y: 0, tx: 0, ty: 0 };
      hops.push(hop);
      el.classList.add("is-pulled");
      return hop;
    }

    function aimPull(el, clientX, clientY) {
      for (var i = 0; i < hops.length; i++) {
        if (hops[i].el !== el) {
          hops[i].tx = 0;
          hops[i].ty = 0;
        }
      }
      if (!el || el.classList.contains("portrait-frame")) return;
      var box = el.getBoundingClientRect();
      if (!box.width || !box.height) return;
      var dx = clientX - (box.left + box.width / 2);
      var dy = clientY - (box.top + box.height / 2);
      var dist = Math.hypot(dx, dy) || 1;
      var limit = Math.min(4, Math.max(box.width, box.height) * 0.04);
      var force = Math.min(limit, dist * 0.06);
      var hop = hopFor(el);
      hop.tx = dx / dist * force;
      hop.ty = dy / dist * force;
    }

    function stepHops(dt) {
      var speed = 2.4 * dt;
      var moving = false;
      for (var i = hops.length - 1; i >= 0; i--) {
        var hop = hops[i];
        var dx = hop.tx - hop.x;
        var dy = hop.ty - hop.y;
        if (Math.abs(dx) <= speed) hop.x = hop.tx;
        else hop.x += dx > 0 ? speed : -speed;
        if (Math.abs(dy) <= speed) hop.y = hop.ty;
        else hop.y += dy > 0 ? speed : -speed;
        var idle = !hop.tx && !hop.ty && Math.abs(hop.x) < 0.04 && Math.abs(hop.y) < 0.04;
        if (idle) {
          hop.el.style.removeProperty("--pull-x");
          hop.el.style.removeProperty("--pull-y");
          hop.el.classList.remove("is-pulled");
          hops.splice(i, 1);
          continue;
        }
        hop.el.style.setProperty("--pull-x", hop.x.toFixed(2) + "px");
        hop.el.style.setProperty("--pull-y", hop.y.toFixed(2) + "px");
        moving = true;
      }
      return moving;
    }

    document.addEventListener("pointermove", function (event) {
      if (event.pointerType === "touch") return;
      tx = event.clientX;
      ty = event.clientY;
      cursor.classList.add("is-on");
      root.classList.add("cursor-on");
      var surface = event.target && event.target.closest ? event.target.closest(items) : null;
      var nextHot = !!surface;
      if (nextHot !== hot) {
        hot = nextHot;
        root.classList.toggle("is-hot", hot);
      }
      glass.place(surface, event.clientX, event.clientY);
      aimPull(surface, event.clientX, event.clientY);
      kick();
      if (!host) return;
      var heroBox = host.getBoundingClientRect();
      var inside = event.clientX >= heroBox.left && event.clientX <= heroBox.right && event.clientY >= heroBox.top && event.clientY <= heroBox.bottom;
      if (!inside || !heroBox.width || !heroBox.height) {
        shiftTX = 0;
        shiftTY = 0;
        tiltTX = 0;
        tiltTY = 0;
      } else {
        var px = (event.clientX - heroBox.left) / heroBox.width - 0.5;
        var py = (event.clientY - heroBox.top) / heroBox.height - 0.5;
        shiftTX = px * 14;
        shiftTY = py * 8;
        tiltTX = -py * 3.2;
        tiltTY = px * 4;
      }
    });

    document.documentElement.addEventListener("mouseleave", function () {
      cursor.classList.remove("is-on");
      root.classList.remove("cursor-on");
      glass.leave();
      aimPull(null, 0, 0);
      shiftTX = 0;
      shiftTY = 0;
      tiltTX = 0;
      tiltTY = 0;
      kick();
    });

    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) kick();
    });

    function kick() {
      if (running || document.hidden) return;
      running = true;
      lastNow = 0;
      window.requestAnimationFrame(tick);
    }

    function tick(now) {
      if (document.hidden) {
        running = false;
        return;
      }
      var dt = lastNow ? Math.min(0.05, (now - lastNow) / 1000) : 0.016;
      lastNow = now;
      var follow = 1 - Math.exp(-dt / 0.22);
      rx += (tx - rx) * follow;
      ry += (ty - ry) * follow;
      dot.style.transform = "translate3d(" + tx + "px," + ty + "px,0) translate(-50%, -50%)";
      ring.style.transform = "translate3d(" + rx + "px," + ry + "px,0) translate(-50%, -50%)";
      var drift = 1 - Math.exp(-dt / 0.7);
      shiftX += (shiftTX - shiftX) * drift;
      shiftY += (shiftTY - shiftY) * drift;
      tiltX += (tiltTX - tiltX) * drift;
      tiltY += (tiltTY - tiltY) * drift;
      if (host) {
        if (Math.abs(shiftX) < 0.05 && Math.abs(shiftY) < 0.05 && !shiftTX && !shiftTY) {
          host.style.removeProperty("--shift-x");
          host.style.removeProperty("--shift-y");
        } else {
          host.style.setProperty("--shift-x", shiftX.toFixed(2) + "px");
          host.style.setProperty("--shift-y", shiftY.toFixed(2) + "px");
        }
        var frame = host.querySelector(".portrait");
        if (frame) {
          if (Math.abs(tiltX) < 0.02 && Math.abs(tiltY) < 0.02 && !tiltTX && !tiltTY) {
            frame.style.removeProperty("--tilt-x");
            frame.style.removeProperty("--tilt-y");
          } else {
            frame.style.setProperty("--tilt-x", tiltX.toFixed(2) + "deg");
            frame.style.setProperty("--tilt-y", tiltY.toFixed(2) + "deg");
          }
        }
      }
      glass.step(dt);
      var drawing = glass.draw();
      var hopping = stepHops(dt);
      var cursorMoving = Math.abs(tx - rx) > 0.3 || Math.abs(ty - ry) > 0.3;
      var heroMoving = Math.abs(shiftTX - shiftX) > 0.05 || Math.abs(shiftTY - shiftY) > 0.05 || Math.abs(tiltTX - tiltX) > 0.02 || Math.abs(tiltTY - tiltY) > 0.02;
      if (cursor.classList.contains("is-on") || cursorMoving || drawing || hopping || heroMoving) {
        window.requestAnimationFrame(tick);
      } else {
        running = false;
      }
    }
  }
})();


/* Independent, subtle repeats for the portrait and hero. */
(function () {
  var hero = document.querySelector(".hero");
  if (!hero || !window.matchMedia) return;
  var media = window.matchMedia("(prefers-reduced-motion: reduce)");
  var paused = [];
  var effects = [];

  function randomDelay() { return 6000 + Math.random() * 12000; }

  function effect(play, stop) {
    var fx = { timer: 0, remaining: randomDelay(), started: 0, play: play, stop: stop };
    fx.resume = function () {
      if (fx.timer || document.hidden || media.matches) return;
      fx.started = Date.now();
      fx.timer = window.setTimeout(function () {
        fx.timer = 0;
        if (document.hidden || media.matches) return;
        if (!document.hidden) fx.play();
        fx.remaining = randomDelay();
        fx.resume();
      }, fx.remaining);
    };
    fx.pause = function () {
      if (!fx.timer) return;
      window.clearTimeout(fx.timer);
      fx.timer = 0;
      fx.remaining = Math.max(0, fx.remaining - (Date.now() - fx.started));
    };
    effects.push(fx);
    fx.resume();
    return fx;
  }

  var portrait = hero.querySelector(".portrait.is-photo .portrait-frame");
  if (portrait) {
    var flip = false;
    effect(function () {
      flip = !flip;
      portrait.classList.toggle("shine-a", flip);
      portrait.classList.toggle("shine-b", !flip);
    }, function () {
      portrait.classList.remove("shine-a", "shine-b");
    });
  }



  function stopAll() {
    for (var i = 0; i < effects.length; i++) {
      effects[i].pause();
      effects[i].stop();
    }
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) {
      for (var i = 0; i < effects.length; i++) effects[i].pause();
      if (hero.getAnimations) {
        var anims = hero.getAnimations({ subtree: true });
        for (var j = 0; j < anims.length; j++) {
          if (anims[j].playState === "running" &&
              (anims[j].animationName === "sheen" || anims[j].animationName === "sheen-repeat")) {
            anims[j].pause();
            paused.push(anims[j]);
          }
        }
      }
    } else {
      for (var k = 0; k < paused.length; k++) {
        if (!media.matches) {
          try { paused[k].play(); } catch (err) {}
        }
      }
      paused = [];
      for (var m = 0; m < effects.length; m++) effects[m].resume();
    }
  });

  function preferenceChanged() {
    if (media.matches) stopAll();
    else for (var i = 0; i < effects.length; i++) effects[i].resume();
  }
  if (media.addEventListener) media.addEventListener("change", preferenceChanged);
  else if (media.addListener) media.addListener(preferenceChanged);
})();
