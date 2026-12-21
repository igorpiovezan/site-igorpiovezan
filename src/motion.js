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

  // Realistic meteor on a HiDPI canvas. Draws only while a meteor (or its afterglow) is on screen.
  function setupSky(host) {
    var canvas = document.createElement("canvas");
    canvas.className = "sky";
    canvas.setAttribute("aria-hidden", "true");
    host.insertBefore(canvas, host.firstChild);
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var W = 0, H = 0, dpr = 1;
    var meteor = null, raf = 0, timer = 0, last = 0, nextAt = 0;

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 3);
      W = host.clientWidth;
      H = host.clientHeight;
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    window.addEventListener("resize", resize);

    function rel(el) {
      var hr = host.getBoundingClientRect();
      var r = el.getBoundingClientRect();
      return { left: r.left - hr.left, top: r.top - hr.top, right: r.right - hr.left, bottom: r.bottom - hr.top };
    }

    // Open sky lanes that stay clear of the kicker text, the logo, the portrait and the name.
    function lanes() {
      var kicker = host.querySelector(".kicker");
      var h1 = host.querySelector("h1");
      if (!kicker || !h1) return [];
      var rg = document.createRange();
      rg.selectNodeContents(kicker);
      var kt = rel(rg);
      var nameTop = rel(h1).top;
      var logoEl = host.querySelector(".hero-employer");
      var logo = logoEl ? rel(logoEl) : null;
      var pic = host.querySelector(".portrait");
      var pr = pic ? rel(pic) : null;
      var sideBySide = pr && pr.left > W * 0.5 && pr.top < nameTop + 120;
      var out = [];
      if (sideBySide) {
        // Right of the kicker text, above the name, left of the portrait.
        out.push({ x0: kt.right + 28, x1: Math.min(pr.left, W) - 16, y0: 6, y1: nameTop - 12 });
      } else {
        // Above the kicker line.
        out.push({ x0: 12, x1: W - 12, y0: 5, y1: kt.top - 5 });
        // Right of the logo, between the kicker and the name.
        var lx = logo ? logo.right + 18 : W * 0.45;
        if (W - 12 - lx > 120) out.push({ x0: lx, x1: W - 12, y0: kt.bottom + 6, y1: nameTop - 10 });
      }
      return out.filter(function (l) { return l.x1 - l.x0 > 90 && l.y1 - l.y0 > 22; });
    }

    function spawn() {
      var r = Math.random;
      var list = lanes();
      if (!list.length) return;
      // Prefer the larger lane, but vary.
      var lane = list.length > 1 && r() < 0.35 ? list[0] : list[list.length - 1];
      var lw = lane.x1 - lane.x0, lh = lane.y1 - lane.y0;
      var dir = r() < 0.65 ? 1 : -1;
      var angle = (18 + r() * 14) * Math.PI / 180;
      var drop = lh * (0.7 + r() * 0.25);
      var dist = drop / Math.sin(angle);
      var maxDist = lw * 0.8;
      if (dist > maxDist) { dist = maxDist; drop = dist * Math.sin(angle); }
      var sx = lane.x0 + r() * (lw - dist * Math.cos(angle));
      var x0 = dir > 0 ? sx : sx + dist * Math.cos(angle);
      var y0 = lane.y0 + r() * (lh - drop);
      var bright = 0.72 + r() * 0.28;
      var sparks = [];
      var count = bright > 0.82 ? 2 + Math.floor(r() * 3) : 0;
      for (var i = 0; i < count; i++) {
        sparks.push({ at: 0.35 + r() * 0.55, off: (r() - 0.5) * 5, drift: 6 + r() * 14, size: 0.35 + r() * 0.45, life: 0.18 + r() * 0.16 });
      }
      meteor = {
        x0: x0, y0: y0, dx: dir * Math.cos(angle), dy: Math.sin(angle), dist: dist,
        dur: 750 + r() * 500, fade: 160 + r() * 90,
        tail: dist * (0.6 + r() * 0.2), bright: bright, warm: r() < 0.5,
        flareAt: 0.55 + r() * 0.15, sparks: sparks, t: 0
      };
    }

    function glow(x, y, radius, stops) {
      var g = ctx.createRadialGradient(x, y, 0, x, y, radius);
      for (var i = 0; i < stops.length; i++) g.addColorStop(stops[i][0], stops[i][1]);
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fill();
    }

    // Hairline trail from `from` to `to` (distance along the path), alpha falling off exponentially behind the head.
    function trail(m, from, to, alpha, width) {
      if (to - from < 1 || alpha <= 0.003) return;
      var n = 36;
      var halo = m.warm ? "255, 214, 150" : "176, 214, 255";
      ctx.lineCap = "round";
      for (var i = 0; i < n; i++) {
        var a = from + (to - from) * i / n;
        var b = from + (to - from) * (i + 1) / n;
        var u = (to - (a + b) / 2) / Math.max(1, to - from); // 0 at head, 1 at tail tip
        var k = Math.exp(-2.3 * u) * (1 - u);
        var ax = m.x0 + m.dx * a, ay = m.y0 + m.dy * a;
        var bx = m.x0 + m.dx * b, by = m.y0 + m.dy * b;
        ctx.beginPath();
        ctx.moveTo(ax, ay);
        ctx.lineTo(bx, by);
        ctx.strokeStyle = "rgba(" + halo + "," + (alpha * k * 0.22).toFixed(3) + ")";
        ctx.lineWidth = width * (2.6 - 1.6 * u);
        ctx.stroke();
        var mix = Math.min(1, u * 2.2);
        var cr = Math.round(255 - (255 - (m.warm ? 246 : 196)) * mix);
        var cg = Math.round(255 - (255 - (m.warm ? 226 : 222)) * mix);
        var cb = Math.round(255 - (255 - (m.warm ? 190 : 255)) * mix);
        ctx.strokeStyle = "rgba(" + cr + "," + cg + "," + cb + "," + (alpha * k * 0.95).toFixed(3) + ")";
        ctx.lineWidth = width * (1 - 0.7 * u);
        ctx.stroke();
      }
    }

    function draw() {
      ctx.clearRect(0, 0, W, H);
      var m = meteor;
      if (!m) return;
      var p = Math.min(1, m.t / m.dur);
      var after = Math.max(0, m.t - m.dur) / m.fade; // 0..1 during afterglow
      var head = m.dist * p;
      var tailLen = Math.min(m.tail, head) * (p < 0.18 ? 0.4 + 0.6 * p / 0.18 : 1);
      var flare = 1 + 0.9 * Math.exp(-Math.pow((p - m.flareAt) / 0.07, 2));
      var born = Math.min(1, p / 0.08);
      var dying = p > 0.86 ? Math.max(0, 1 - (p - 0.86) / 0.14) : 1;
      var hx = m.x0 + m.dx * head, hy = m.y0 + m.dy * head;

      if (after <= 0) {
        trail(m, head - tailLen, head, Math.min(1, m.bright * born * (0.35 + 0.65 * dying) * 1.15), 1.0);
        var core = m.bright * born * dying * flare;
        if (core > 0.01) {
          var halo = m.warm ? "255, 206, 140" : "170, 210, 255";
          var a1 = Math.min(1, core);
          glow(hx, hy, 3.5 + 1.8 * flare, [[0, "rgba(" + halo + "," + (0.55 * a1).toFixed(3) + ")"], [0.4, "rgba(" + halo + "," + (0.16 * a1).toFixed(3) + ")"], [1, "rgba(" + halo + ",0)"]]);
          glow(hx, hy, 1.9, [[0, "rgba(255,255,255," + (0.95 * a1).toFixed(3) + ")"], [0.6, "rgba(255,255,255," + (0.45 * a1).toFixed(3) + ")"], [1, "rgba(255,255,255,0)"]]);
          ctx.fillStyle = "rgba(255,255,255," + a1.toFixed(3) + ")";
          ctx.beginPath();
          ctx.arc(hx, hy, 0.8, 0, Math.PI * 2);
          ctx.fill();
        }
      } else {
        // Lingering ionization: the trail stays, thins and fades; the far end dissolves first.
        var linger = (1 - after) * (1 - after);
        trail(m, head - tailLen * (1 - 0.6 * after), head, m.bright * 0.45 * linger, 0.8);
      }

      for (var i = 0; i < m.sparks.length; i++) {
        var s = m.sparks[i];
        var age = (m.t - s.at * m.dur) / (s.life * 1000);
        if (age <= 0 || age >= 1) continue;
        var base = m.dist * s.at;
        var sx = m.x0 + m.dx * (base - s.drift * age) - m.dy * s.off;
        var sy = m.y0 + m.dy * (base - s.drift * age) + m.dx * s.off + 3 * age;
        ctx.fillStyle = "rgba(255, 236, 200," + ((1 - age) * 0.7 * m.bright).toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(sx, sy, s.size, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    function frame(now) {
      raf = 0;
      if (document.hidden) return;
      var dt = last ? Math.min(64, now - last) : 0;
      last = now;
      if (!meteor && now >= nextAt) spawn();
      if (meteor) {
        meteor.t += dt;
        if (meteor.t >= meteor.dur + meteor.fade) {
          meteor = null;
          ctx.clearRect(0, 0, W, H);
          nextAt = now + 6000 + Math.random() * 7000;
        } else {
          draw();
        }
      }
      if (meteor || now < nextAt) raf = window.requestAnimationFrame(frame);
      else schedule();
    }

    // Quiet interval: no animation frames at all, just one timer.
    function schedule() {
      last = 0;
      window.clearTimeout(timer);
      timer = window.setTimeout(function () {
        if (!document.hidden && !raf) raf = window.requestAnimationFrame(frame);
      }, Math.max(0, nextAt - performance.now()));
    }

    function start() {
      if (!raf) raf = window.requestAnimationFrame(frame);
    }

    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        if (raf) window.cancelAnimationFrame(raf);
        raf = 0;
        window.clearTimeout(timer);
      } else {
        last = 0;
        if (meteor || performance.now() >= nextAt) start();
        else schedule();
      }
    });

    nextAt = performance.now() + 1500 + Math.random() * 1000;
    schedule();
    host.replayMeteor = function () {
      if (meteor) return;
      nextAt = performance.now();
      window.clearTimeout(timer);
      start();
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
