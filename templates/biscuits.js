(() => {
  // Word biscuits, glossary/biscuits/ (aipulse/biscuits.py)
  const host = document.getElementById("wb"), band = document.getElementById("biscuits"); if (!host || host.dataset.on) return;
  host.dataset.on = "1";
  const st = document.createElement("style"); st.textContent = `.wb{--b0:#F5D58A;--b1:#E3A04A;--b2:#7A4524;--crumb:#4A2A12;--cr:#4A2A12}
.wb *{box-sizing:border-box}
.wb .toy{position:relative;height:620px;overflow:hidden;touch-action:none;user-select:none;background:#FFF7EA;border:1px solid color-mix(in srgb,var(--ink) 20%,transparent);border-radius:18px}
.wb .toy svg.art{position:absolute;inset:0;width:100%;height:100%;margin:0;pointer-events:none}
.wb .toy svg,.wb .card svg{padding:0;border:0;box-sizing:content-box}
.wb .toy svg.back{z-index:0}
.wb .toy svg.front{z-index:4}
.wb .jars{position:absolute;z-index:5;top:0;display:flex;justify-content:center;gap:clamp(10px,3vw,34px)}
.wb .jar{position:relative;width:112px;padding:0;border:0;background:none;cursor:pointer;color:var(--ink);font:400 14px var(--head);text-align:center}
.wb .jar svg{display:block;width:112px;height:124px;overflow:visible}
.wb .jar .lid{transition:transform .25s;transform-origin:50% 100%;transform-box:fill-box}
.wb .jar:hover .lid,.wb .jar:focus-visible .lid{transform:translateY(-5px) rotate(-8deg)}
.wb .jar.on .lid{transform:translateY(-16px) rotate(-22deg)}
.wb .jar.on svg{animation:wb-tip .6s ease-in-out}
@keyframes wb-tip{40%{transform:rotate(-14deg)}}
.wb .jar span{display:inline-block;margin-top:14px;font:400 12.5px var(--body);color:#6B5A4A;padding:2px 9px;border-radius:999px}
.wb .toy.ask .jar svg{animation:wb-ask 2.4s ease-in-out infinite}
.wb .toy.ask .jar:nth-child(2) svg{animation-delay:.3s}
.wb .toy.ask .jar:nth-child(3) svg{animation-delay:.6s}
@keyframes wb-ask{0%,70%,100%{transform:none}78%{transform:rotate(-6deg)}86%{transform:rotate(5deg)}93%{transform:rotate(-2deg)}}
@media (prefers-reduced-motion:reduce){.wb .toy.ask .jar svg{animation:none}}
.wb .card .full{margin:16px 0 6px;font-size:13px;color:var(--muted)}
.wb .card .btn.topic{border-color:#000}
.wb .jar.on span{background:#F0E442;color:#000}
.wb .jar:focus-visible{outline:3px solid var(--ink);outline-offset:4px;border-radius:12px}
.wb .stk{position:absolute;left:0;top:0;z-index:2;display:block;cursor:grab;text-decoration:none;will-change:transform}
.wb .stk:active{cursor:grabbing}
.wb .stk,.wb .mini{--tx:#74480F}
.wb .stk.l1,.wb .mini.l1{--tx:#4E2A05}
.wb .stk.l2,.wb .mini.l2{--tx:#F7DBB4}
.wb .stk span{position:relative;isolation:isolate;display:inline-flex;align-items:center;gap:.35em;white-space:nowrap;font-family:var(--head);letter-spacing:.015em;line-height:1;
  padding:.8em 1.2em;color:var(--tx);text-shadow:0 1px 0 rgba(255,250,235,.7),0 -1px 0 rgba(90,50,10,.35);transform-origin:50% 100%}
.wb .stk.l2 span,.wb .mini.l2{text-shadow:0 -1px 0 rgba(0,0,0,.45),0 1px 0 rgba(255,220,180,.25)}
.wb svg.bk{position:absolute;inset:0;width:100%;height:100%;overflow:visible;z-index:-1;pointer-events:none}
.wb .eyes{display:inline-flex;gap:.08em;flex:none;margin-right:.05em;position:relative;z-index:1}
.wb .eye{position:relative;display:block;width:.5em;height:.5em;border:1.5px solid #2A1708;border-radius:50%;background:#fff;
  animation:wb-blink var(--bl,5s) infinite var(--bd,0s);transform-origin:50% 50%}
.wb .eye b{position:absolute;left:50%;top:50%;width:.24em;height:.24em;margin:-.12em 0 0 -.12em;border-radius:50%;background:#000;
  transform:translate(calc(var(--ex,0) * .1em),calc(var(--ey,0) * .1em));transition:transform .12s}
@keyframes wb-blink{0%,95%,100%{transform:scaleY(1)}97.5%{transform:scaleY(.1)}}
.wb .stk.held .eye{width:.62em;height:.62em;animation:none}
.wb .stk.held .eye b{width:.16em;height:.16em;margin:-.08em 0 0 -.08em}
.wb .stk.dizzy .eye{animation:none}
.wb .stk.dizzy .eye b{animation:wb-dizzy .45s linear infinite;transition:none}
@keyframes wb-dizzy{from{transform:rotate(0deg) translateX(.1em)}to{transform:rotate(360deg) translateX(.1em)}}
.wb .stk.served{cursor:pointer;z-index:3}
.wb .stk.served .eye{height:.3em;margin-top:-.1em;border-radius:.3em .3em 0 0;border-bottom:0;background:transparent;animation:none}
.wb .stk.served .eye b{display:none}
.wb .crumb{position:absolute;z-index:3;width:7px;height:6px;border-radius:2px;background:var(--b1);border:1.5px solid var(--crumb);pointer-events:none}
.wb .pow{position:absolute;z-index:6;pointer-events:none;width:96px;height:66px;margin:-33px 0 0 -48px;display:grid;place-items:center;
  font:400 15px var(--head);color:#3F2306;background:var(--cr);
  clip-path:polygon(50% 0,60% 22%,84% 6%,78% 32%,100% 38%,80% 54%,96% 78%,68% 70%,58% 100%,46% 74%,22% 96%,26% 68%,0 62%,20% 46%,4% 20%,32% 26%)}
.wb .pow::before{content:"";position:absolute;inset:4px 5px;background:#F0E442;clip-path:inherit}
.wb .pow span{position:relative;rotate:-8deg}
.wb .stk:hover span,.wb .stk:focus-visible span{animation:wb-wob .45s ease-in-out}
.wb .stk:focus-visible{outline:none}
.wb .stk:focus-visible span{outline:3px solid var(--ink);outline-offset:3px}
@keyframes wb-wob{0%,100%{rotate:0deg}25%{rotate:-6deg}75%{rotate:5deg}}
.wb .bub{position:absolute;z-index:6;pointer-events:none;font:400 15px var(--head);color:#000;background:#fff;border:2.5px solid #000;border-radius:14px;
  padding:6px 11px;opacity:0;transition:opacity .3s;white-space:nowrap}
.wb .bub::after{content:"";position:absolute;left:22px;bottom:-11px;width:14px;height:14px;background:#fff;border-right:2.5px solid #000;border-bottom:2.5px solid #000;transform:skewX(-25deg) rotate(45deg)}
.wb .bub.on{opacity:1;animation:wb-bob 1.2s ease-in-out infinite}
@keyframes wb-bob{50%{translate:0 -5px}}
.wb .card{position:absolute;z-index:5;text-align:center;color:#24170C}
.wb .card .btn{color:#000;background:#fff}
.wb .card .btn.wb-go{background:#F0E442}
.wb .card h3{font:400 22px/1.15 var(--head);margin:0}
.wb .card .lv{display:inline-block;margin:8px 0 0;font-size:12.5px;padding:2px 9px;border:1.5px solid var(--crumb);border-radius:999px;color:#2A1708}
.wb .card .lv.l2{color:#FFF6E8}
.wb .card p{margin:10px 0 0;font-size:15px;line-height:1.5}
.wb .card .hint{color:#6B5A4A}
.wb .card .acts{display:flex;justify-content:center;gap:8px;flex-wrap:wrap;margin-top:14px}
.wb .wb-more{margin:14px 0 0;padding-top:12px;border-top:2px dashed rgba(74,42,18,.25)}
.wb .wb-more > b{display:block;font:400 15px var(--head);margin-bottom:4px}
.wb .wb-more .row{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:6px;margin-top:6px;font-size:13px;color:#6B5A4A}
.wb .wb-more .row > span{margin-right:2px}
.wb .mini{position:relative;isolation:isolate;display:inline-block;font:400 12.5px var(--head);letter-spacing:.015em;color:var(--tx);padding:.85em 1.15em;margin:2px 1px 5px;text-shadow:0 1px 0 rgba(255,250,235,.7),0 -1px 0 rgba(90,50,10,.35);cursor:pointer;text-decoration:none;transition:translate .15s,rotate .15s}
.wb .mini:hover,.wb .mini:focus-visible{translate:0 -2px;rotate:-3deg}
.wb .btn{font:400 15px var(--body);color:var(--ink);background:var(--bg);border:1px solid color-mix(in srgb,var(--ink) 30%,transparent);border-radius:10px;padding:9px 14px;cursor:pointer;text-decoration:none}
.wb .btn:hover,.wb .btn:focus-visible{background:#F0E442;color:#000;border-color:#000}
.wb .btn.wb-go{background:#F0E442;color:#000;border-color:#000}
.wb .toy-foot{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px 16px;margin-top:12px}
.wb .toy-foot p{margin:0;font-size:13px;color:var(--muted)}
.wb .btns{display:flex;gap:10px;flex-wrap:wrap}
@media (max-width:640px){.wb .card h3{font-size:19px}
.wb .card p{font-size:14px}
.wb .jar,.wb .jar svg{width:88px}
.wb .jar svg{height:98px}}`; document.head.append(st);
  fetch("/glossary/biscuits.json", {cache: "no-cache"}).then(r => { if (!r.ok) throw r.status; return r.json(); }).then(D => {
    host.innerHTML = `<div class="toy" id="wb-toy" aria-label="Word biscuits to play with">
  <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <radialGradient id="wb-g0" cx=".5" cy=".42" r=".72"><stop offset=".45" stop-color="#F8DE9A"/><stop offset="1" stop-color="#DDA552"/></radialGradient>
    <radialGradient id="wb-g1" cx=".5" cy=".42" r=".72"><stop offset=".45" stop-color="#E9AC58"/><stop offset="1" stop-color="#BD7424"/></radialGradient>
    <radialGradient id="wb-g2" cx=".5" cy=".42" r=".72"><stop offset=".45" stop-color="#84502A"/><stop offset="1" stop-color="#5A2F15"/></radialGradient>
    <linearGradient id="wb-bowlG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF1DC"/><stop offset="1" stop-color="#F2C891"/></linearGradient>
    <linearGradient id="wb-wellG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#EEF3F7"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient>
  </defs></svg>
  <svg class="art back" id="wb-back" aria-hidden="true"></svg><svg class="art front" id="wb-front" aria-hidden="true"></svg>
  <div class="jars" id="wb-jars"></div>
  <div class="bub" id="wb-bub">Grab me!</div>
  <div class="card" id="wb-card" aria-live="polite"></div>
</div>
<div class="toy-foot">
  <p>The bigger the biscuit, the more stories used the word in the last 3 months.</p>
  <div class="btns"><button type="button" class="btn" id="wb-shake">Shake the dish</button><a class="btn wb-go" href="/glossary/learn/">See all ${D.count} words</a></div>
</div>`;
    run(D);
  }, () => { band.hidden = true; });  // no data: no band (a fault in the toy itself still shows in the console)
  function run(D) {
  const WD = D.words, LV = ["Easy", "Medium", "Hard"];
  const FILL = ["url(#wb-g0)", "url(#wb-g1)", "url(#wb-g2)"], FLAT = ["#F2CF7E", "#E3A04A", "#7A4524"], EDGE = ["#B97F2C", "#93561A", "#3E1F0B"], CR = "#4A2A12";
  const toy = document.getElementById("wb-toy"), bub = document.getElementById("wb-bub"), card = document.getElementById("wb-card");
  const back = document.getElementById("wb-back"), front = document.getElementById("wb-front"), jarsBox = document.getElementById("wb-jars");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const G = 2200, REST = 0.3, FRICTION = 0.86, ITER = 6;
  let bodies = [], W = 0, H = 0, R = null, P = null, held = null, served = null, touched = false, last = 0, raf = 0, phone = false, level = -1;
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };

  // three jars, one per level, each drawn with its biscuits showing through the glass
  LV.forEach((name, l) => {
    const b = make("button", "jar"); b.type = "button"; b.dataset.l = l; b.setAttribute("aria-pressed", "false");
    const lid = ["#F0E442", "#E69F00", "#CC79A7"][l], mini = (x, y, w, r) => `<rect x="${x}" y="${y}" width="${w}" height="13" rx="3.5" fill="${FILL[l]}" stroke="${CR}" stroke-width="1.6" transform="rotate(${r} ${x + w / 2} ${y + 6})"/>`;
    b.setAttribute("aria-label", `${name} word biscuits`);
    b.innerHTML = `<svg viewBox="0 0 112 124" aria-hidden="true">
      <g class="lid"><rect x="28" y="5" width="56" height="17" rx="5" fill="${lid}" stroke="${CR}" stroke-width="3"/>
        ${[36, 43, 50, 57, 64, 71].map(x => `<path d="M${x + 2} 9 v9" stroke="${CR}" stroke-width="1.5" opacity=".35"/>`).join("")}</g>
      <rect x="33" y="22" width="46" height="8" rx="2" fill="#E3F0F8" stroke="${CR}" stroke-width="3"/>
      <path d="M33 30 C14 32 9 44 9 58 V102 C9 113 17 119 29 119 H83 C95 119 103 113 103 102 V58 C103 44 98 32 79 30 Z" fill="#EAF4FB" fill-opacity=".9" stroke="${CR}" stroke-width="3" stroke-linejoin="round"/>
      ${mini(17, 98, 32, -9)}${mini(50, 101, 34, 6)}${mini(30, 84, 30, 4)}${mini(64, 86, 26, -7)}${mini(24, 70, 28, 8)}
      <rect x="22" y="44" width="68" height="20" rx="5" fill="#fff" stroke="${CR}" stroke-width="2"/>
      <text x="56" y="58.5" text-anchor="middle" font-family="Archivo Black, Arial Black, sans-serif" font-size="11" letter-spacing=".5" fill="${CR}">${name.toUpperCase()}</text>
      <path d="M19 72 V96" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".9"/><path d="M21 42 C23 38 26 35 31 34" stroke="#fff" stroke-width="3.5" stroke-linecap="round" fill="none"/>
    </svg><span>${D.jars[l].length} words</span>`;
    b.addEventListener("click", () => pour(l));
    jarsBox.append(b);
  });

  // the dish: its rim, floor and how far in its walls curve at each height (the same curve draws it and holds the biscuits)
  function geometry() {
    phone = toy.clientWidth < 640;
    toy.style.height = phone ? "1080px" : "620px";
    W = toy.clientWidth; H = toy.clientHeight;
    const x0 = phone ? 12 : 26, x1 = phone ? W - 12 : W * .64, top = phone ? 150 : 176, dishH = phone ? 520 : H - 14;
    const rimY = top + (dishH - top) * (phone ? .22 : .3), bottom = dishH - 40, rimW = x1 - x0, lean = rimW * .24;
    const inset = y => { if (y <= rimY) return 0; const t = Math.min(1, (y - rimY) / (bottom - rimY)); return lean * (1 - Math.sqrt(1 - t * t)); };
    R = {x0, x1, rimY, bottom, inset, cx: (x0 + x1) / 2, rx: rimW / 2, top};
    jarsBox.style.left = x0 + "px"; jarsBox.style.width = (x1 - x0) + "px"; jarsBox.style.top = (phone ? 10 : 14) + "px";
    P = phone ? {cx: W / 2, cy: 610, rx: Math.min(150, W * .42)} : {cx: W * .825, cy: 120, rx: Math.min(160, W * .14)};
    P.ry = P.rx * .3;
    card.style.left = (phone ? 20 : W * .67 + 18) + "px";
    card.style.width = (phone ? W - 40 : W * .33 - 50) + "px";
    card.style.top = (P.cy + P.ry + 20) + "px";
    draw();
  }
  function wallPath() {
    const pts = [];
    for (let i = 0; i <= 24; i++) { const y = R.rimY + (R.bottom - R.rimY) * i / 24; pts.push([R.x0 + R.inset(y), y]); }
    const right = pts.slice().reverse().map(([x, y]) => [R.x1 - (x - R.x0), y]);
    return "M" + pts.concat(right).map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" L");
  }
  function draw() {
    const ry = Math.min(20, R.rx * .07), fw = R.rx * .5, t = toy.getBoundingClientRect();
    let b = "";
    // the shelf the jars stand on
    const js = [...jarsBox.children].map(j => j.querySelector("svg").getBoundingClientRect());
    const sy = js[0].bottom - t.top - 3, sl = js[0].left - t.left - 22, sr = js[2].right - t.left + 22;
    b += `<rect x="${sl}" y="${sy}" width="${sr - sl}" height="12" rx="4" fill="#D9A066" stroke="${CR}" stroke-width="2.5"/><path d="M${sl + 6} ${sy + 4} H${sr - 6}" stroke="#F1C691" stroke-width="2" stroke-linecap="round"/>`;
    // the placemat, the plate on it
    const mat = phone ? [10, P.cy - P.ry - 46, W - 20, H - (P.cy - P.ry - 46) - 10] : [W * .67, 16, W * .33 - 16, H - 32];
    b += `<rect x="${mat[0]}" y="${mat[1]}" width="${mat[2]}" height="${mat[3]}" rx="16" fill="#FFFDF8" stroke="${CR}" stroke-opacity=".22" stroke-width="1.5"/>`;
    // the bowl: its foot, body, a blue band, a gloss, and the rim with its inside
    b += `<ellipse cx="${R.cx}" cy="${R.bottom + 30}" rx="${R.rx * .62}" ry="9" fill="${CR}" opacity=".1"/>`;
    b += `<path d="M${R.cx - fw * .72},${R.bottom - 4} L${R.cx - fw * .86},${R.bottom + 22} Q${R.cx},${R.bottom + 32} ${R.cx + fw * .86},${R.bottom + 22} L${R.cx + fw * .72},${R.bottom - 4} Z" fill="url(#wb-bowlG)" stroke="${CR}" stroke-width="3" stroke-linejoin="round"/>`;
    b += `<path d="${wallPath()} Z" fill="url(#wb-bowlG)" stroke="${CR}" stroke-width="3.5" stroke-linejoin="round"/>`;
    [[.2, 5], [.29, 2]].forEach(([k, sw]) => {
      const y = R.rimY + (R.bottom - R.rimY) * k, i = R.inset(y);
      b += `<path d="M${R.x0 + i + 2},${y} Q${R.cx},${y + (R.bottom - R.rimY) * .16} ${R.x1 - i - 2},${y}" fill="none" stroke="#3E8FC7" stroke-width="${sw}" stroke-linecap="round"/>`;
    });
    const g = k => { const y = R.rimY + (R.bottom - R.rimY) * k; return [R.x0 + R.inset(y) + 18, y]; };
    const [a1, a2, a3] = [g(.42), g(.6), g(.78)];
    b += `<path d="M${a1[0]},${a1[1]} Q${a2[0] - 4},${a2[1]} ${a3[0] + 6},${a3[1]}" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".75"/>`;
    b += `<ellipse cx="${R.cx}" cy="${R.rimY}" rx="${R.rx}" ry="${ry}" fill="#F6D9B4" stroke="${CR}" stroke-width="3.5"/>`;
    b += `<ellipse cx="${R.cx}" cy="${R.rimY + 1}" rx="${R.rx - 11}" ry="${ry - 5}" fill="#E7B47E" stroke="${CR}" stroke-width="2" stroke-opacity=".55"/>`;
    // the plate: its underside, top, blue rim line and well
    b += `<ellipse cx="${P.cx}" cy="${P.cy + 8}" rx="${P.rx * .97}" ry="${P.ry}" fill="#D7E4EC" stroke="${CR}" stroke-width="3"/>`;
    b += `<ellipse cx="${P.cx}" cy="${P.cy}" rx="${P.rx}" ry="${P.ry}" fill="#fff" stroke="${CR}" stroke-width="3"/>`;
    b += `<ellipse cx="${P.cx}" cy="${P.cy}" rx="${P.rx * .87}" ry="${P.ry * .8}" fill="none" stroke="#3E8FC7" stroke-width="2.5"/>`;
    b += `<ellipse cx="${P.cx}" cy="${P.cy + 1}" rx="${P.rx * .62}" ry="${P.ry * .55}" fill="url(#wb-wellG)" stroke="${CR}" stroke-opacity=".3" stroke-width="1.5"/>`;
    back.innerHTML = b;
    front.innerHTML = "";
  }

  function scallop(w, h) {  // a butter biscuit's outline: scalloped sides and a round ear at each corner
    const e = Math.min(11, h * .28), seg = 8.5;
    let d = `M${e},0`;
    const edge = (len, dx, dy) => { const n = Math.max(1, Math.round(len / seg)), st = len / n, r = (st * .62).toFixed(2);
      for (let i = 0; i < n; i++) d += ` a${r},${r} 0 0 1 ${(dx * st).toFixed(2)},${(dy * st).toFixed(2)}`; };
    const ear = (dx, dy) => { const r = (e * .8).toFixed(2); d += ` a${r},${r} 0 1 1 ${dx.toFixed(2)},${dy.toFixed(2)}`; };
    edge(w - 2 * e, 1, 0); ear(e, e); edge(h - 2 * e, 0, 1); ear(-e, e); edge(w - 2 * e, -1, 0); ear(-e, -e); edge(h - 2 * e, 0, -1); ear(e, -e);
    return d + " Z";
  }
  function bake(s, l, small) {  // draw the biscuit behind its word: its baked side, outline, raised border, pricked holes
    const w = s.offsetWidth, h = s.offsetHeight, e = Math.min(11, h * .28), side = small ? 2.5 : 4;
    let holes = "";
    const n = Math.max(2, Math.round((w - 2 * e - 16) / 17));
    for (let i = 0; i <= n; i++) { const x = e + 8 + (w - 2 * e - 16) * i / n; [h * .17, h * .83].forEach(y => holes += `<circle cx="${x.toFixed(1)}" cy="${(y + .6).toFixed(1)}" r="${small ? 1.4 : 2.1}" fill="#fff" opacity=".35"/><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${small ? 1.4 : 2.1}" fill="${EDGE[l]}"/>`); }
    s.insertAdjacentHTML("afterbegin", `<svg class="bk" viewBox="0 0 ${w} ${h}" aria-hidden="true">
      <g class="body"><path d="${scallop(w, h)}" transform="translate(0 ${side})" fill="${EDGE[l]}" stroke="${CR}" stroke-width="2.2" stroke-linejoin="round"/>
      <path d="${scallop(w, h)}" fill="${FILL[l]}" stroke="${CR}" stroke-width="2.2" stroke-linejoin="round"/>
      <rect x="6" y="6" width="${w - 12}" height="${h - 12}" rx="6" fill="none" stroke="${EDGE[l]}" stroke-opacity=".45" stroke-width="1.3"/>${holes}</g></svg>`);
  }

  function bite(b) {  // a bite out of the biscuit's top right corner; it keeps it, even back in the bowl
    const svg = b.sp.querySelector("svg.bk"), g = svg.querySelector("g.body"); if (g.hasAttribute("mask")) return;
    const w = b.sp.offsetWidth, h = b.sp.offsetHeight, id = "bite" + Math.random().toString(36).slice(2, 8);
    svg.insertAdjacentHTML("afterbegin", `<defs><mask id="${id}" maskUnits="userSpaceOnUse" x="-30" y="-30" width="${w + 60}" height="${h + 60}">
      <rect x="-30" y="-30" width="${w + 60}" height="${h + 60}" fill="#fff"/>
      <circle cx="${w}" cy="0" r="${h * .4}" fill="#000"/><circle cx="${w - h * .5}" cy="${-h * .08}" r="${h * .24}" fill="#000"/><circle cx="${w + h * .06}" cy="${h * .42}" r="${h * .2}" fill="#000"/></mask></defs>`);
    g.setAttribute("mask", `url(#${id})`);
  }
  function biscuit(id) {  // a word biscuit: its element and its body
    const w = WD[id], a = make("a", `stk l${w.l}`); a.href = `/glossary/learn/?w=${id}`; a.draggable = false;
    const s = make("span"), eyes = make("i", "eyes"); eyes.innerHTML = '<i class="eye"><b></b></i><i class="eye"><b></b></i>';
    s.append(eyes, w.t); s.style.fontSize = Math.round(Math.max(12, Math.min(34, w.px) * (phone ? .62 : .78))) + "px";
    a.style.setProperty("--bl", (3.5 + Math.random() * 4).toFixed(2) + "s"); a.style.setProperty("--bd", (-Math.random() * 6).toFixed(2) + "s");
    a.append(s); toy.append(a); bake(s, w.l);
    const r = s.getBoundingClientRect();
    return {el: a, sp: s, w: r.width, h: r.height, word: w, tilt: Math.random() * 8 - 4, x: 0, y: -200, vx: 0, vy: 0};
  }
  function jarMouth(l) { const j = jarsBox.children[l].getBoundingClientRect(), t = toy.getBoundingClientRect(); return {x: j.left - t.left + j.width / 2, y: j.top - t.top + 30}; }
  function pour(l) {  // the jar's lid pops, the dish's biscuits fly off, and the jar's pour in
    if (l === level) return;
    if (level < 0 && !touched) setTimeout(() => { if (!touched) bub.classList.add("on"); }, 3200);
    level = l; toy.classList.remove("ask");
    if (!served) showCard(null);
    [...jarsBox.children].forEach((j, n) => { j.classList.toggle("on", n === l); j.setAttribute("aria-pressed", String(n === l)); });
    bodies.forEach(b => { if (!b.served && !b.tw) { b.gone = true; b.vy = -1400 - Math.random() * 500; b.vx = (Math.random() - .5) * 900; } });
    const ids = D.jars[l].slice(0, phone ? 9 : 14), m = jarMouth(l);
    ids.forEach((id, n) => {
      if (bodies.some(b => b.word.id === id && !b.gone)) return;
      const b = biscuit(id); b.wait = performance.now() + 200 + n * 110; b.el.style.visibility = "hidden";
      b.x = m.x - b.w / 2; b.y = m.y; const aim = R.x0 + R.rx * .3 + Math.random() * R.rx * 1.4; b.vx = (aim - m.x) * 1.3; b.vy = -350 - Math.random() * 200;
      bodies.push(b);
    });
    if (still) {  // no motion: the biscuits lie tidily in the dish
      bodies = bodies.filter(b => { if (b.gone) { b.el.remove(); return false; } return true; });
      let x = R.x0 + 30, y = R.rimY - 40, row = 0;
      bodies.filter(b => !b.served).forEach(b => { b.wait = 0; b.el.style.visibility = ""; if (x + b.w > R.x1 - 30) { x = R.x0 + 30; y += row + 8; row = 0; } b.x = x; b.y = y; x += b.w + 8; row = Math.max(row, b.h); place(b); });
    }
  }
  function place(b) { b.el.style.transform = `translate(${b.x}px, ${b.y}px) rotate(${b.served ? 0 : b.tilt}deg)`; }
  function squash(b, v) {
    if (v < 420) return;
    const k = Math.min(.25, v / 5000);
    b.sp.animate([{transform: "scale(1,1)"}, {transform: `scale(${1 + k},${1 - k})`}, {transform: "scale(.97,1.04)"}, {transform: "scale(1,1)"}], {duration: 360, easing: "ease-out"});
  }
  let lastPow = 0;
  const POW = ["Crunch!", "Bonk!", "Boing!", "Plop!", "Whee!", "Oof!"];
  function pow(x, y, v, word) {
    const t = performance.now(); if (!word && (v < 1250 || t - lastPow < 450)) return; lastPow = t;
    const d = make("div", "pow"); d.style.left = Math.max(50, Math.min(W - 50, x)) + "px"; d.style.top = Math.max(36, Math.min(H - 36, y)) + "px";
    d.append(make("span", "", word || POW[Math.floor(Math.random() * POW.length)])); toy.append(d);
    d.animate([{scale: .2, opacity: 1}, {scale: 1.15, opacity: 1, offset: .25}, {scale: 1, opacity: 1, offset: .7}, {scale: 1, opacity: 0}], {duration: 800, easing: "ease-out"}).onfinish = () => d.remove();
  }
  function crumbs(x, y) {  // a bite leaves crumbs
    if (still) return;
    for (let i = 0; i < 7; i++) {
      const c = make("i", "crumb"); c.style.left = x + "px"; c.style.top = y + "px"; toy.append(c);
      const dx = (Math.random() - .5) * 90, dy = 30 + Math.random() * 40;
      c.animate([{transform: "translate(0,0) rotate(0)"}, {transform: `translate(${dx * .6}px,${-20 - Math.random() * 20}px) rotate(90deg)`, offset: .35},
                 {transform: `translate(${dx}px,${dy}px) rotate(220deg)`, opacity: 0}], {duration: 750, easing: "ease-in"}).onfinish = () => c.remove();
    }
  }
  const free = b => b !== held && !b.served && !b.fly && !b.tw && !b.gone && !b.wait;
  function walls(b) {
    const yb = Math.min(b.y + b.h, R.bottom), i = R.inset(yb), L = R.x0 + i + 4, Rt = R.x1 - i - 4;
    if (b.x < L) { pow(b.x, b.y + b.h / 2, -b.vx); b.x = L; if (b.vx < 0) b.vx = -b.vx * .4; }
    else if (b.x + b.w > Rt) { pow(b.x + b.w, b.y + b.h / 2, b.vx); b.x = Rt - b.w; if (b.vx > 0) b.vx = -b.vx * .4; }
    if (b.y + b.h > R.bottom) { pow(b.x + b.w / 2, R.bottom, b.vy); squash(b, b.vy); b.y = R.bottom - b.h; b.vy = b.vy > 0 ? -b.vy * REST : b.vy; b.vx *= FRICTION; if (Math.abs(b.vy) < 40) b.vy = 0; }
  }
  function step(dt, now) {
    bodies.forEach(b => {
      if (b.wait) { if (now < b.wait) return; b.wait = 0; b.el.style.visibility = ""; }
      if (b === held || b.served || b.tw) return;
      b.vy += G * dt; b.vx *= .999; b.x += b.vx * dt; b.y += b.vy * dt;
      if (b.gone) return;
      if (b.fly) {  // on its way back: up out of sight, then down into the dish
        if (b.vy > 0 && b.y < -b.h - 10) { b.fly = false; b.x = R.cx - b.w / 2 + (Math.random() - .5) * R.rx; b.vx = 0; }
        return;
      }
      walls(b);
    });
    bodies = bodies.filter(b => { if (b.gone && (b.y > H + 100 || b.y < -600 || b.x < -400 || b.x > W + 400)) { b.el.remove(); return false; } return true; });
    const live = bodies.filter(b => !b.served && !b.fly && !b.tw && !b.gone && !b.wait);
    for (let it = 0; it < ITER; it++) {
      for (let i = 0; i < live.length; i++) for (let j = i + 1; j < live.length; j++) {
        const a = live[i], c = live[j];
        const ox = Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x), oy = Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y);
        if (ox <= 0 || oy <= 0) continue;
        const ia = a === held ? 0 : 1, ic = c === held ? 0 : 1, sum = ia + ic; if (!sum) continue;
        if (ox < oy) {
          const d = a.x + a.w / 2 < c.x + c.w / 2 ? -1 : 1;
          a.x += d * ox * ia / sum; c.x -= d * ox * ic / sum;
          const rv = a.vx - c.vx; if (rv * d < 0) { const imp = rv * (1 + REST) / sum; a.vx -= imp * ia; c.vx += imp * ic; }
        } else {
          const d = a.y + a.h / 2 < c.y + c.h / 2 ? -1 : 1;
          if (it === 0) { const top = d < 0 ? c : a, bot = d < 0 ? a : c; squash(top, Math.abs(top.vy - bot.vy)); }
          a.y += d * oy * ia / sum; c.y -= d * oy * ic / sum;
          const rv = a.vy - c.vy;
          if (rv * d < 0) { const imp = rv * (1 + REST) / sum; a.vy -= imp * ia; c.vy += imp * ic; a.vx *= FRICTION ** (ia / 3); c.vx *= FRICTION ** (ic / 3); }
          const t = d < 0 ? a : c, u = d < 0 ? c : a;  // a biscuit on another slides off its nearer edge: the pile spreads into a heap
          if (t !== held) { const off = (t.x + t.w / 2) - (u.x + u.w / 2); t.vx += (Math.abs(off) < 2 ? (Math.random() < .5 ? -1 : 1) : Math.sign(off)) * 7; }
        }
      }
      if (it % 2) live.forEach(b => { if (free(b)) walls(b); });
    }
  }
  function tween(b, t) {  // a biscuit flying in an arc onto the plate
    const k = Math.min(1, (t - b.tw.t0) / 560), e = 1 - (1 - k) ** 3;
    b.x = b.tw.fx + (b.tw.tx - b.tw.fx) * e;
    b.y = b.tw.fy + (b.tw.ty - b.tw.fy) * e - Math.sin(Math.PI * k) * 120;
    if (k === 1) {
      b.tw = null; b.served = true; b.el.classList.add("served"); squash(b, 1600); showCard(b.word);
      setTimeout(() => { if (b.served) { bite(b); pow(P.cx + b.w / 2, P.cy - P.ry - b.h, 0, "Yum!"); crumbs(P.cx + b.w / 2 - 10, P.cy - b.h); } }, 380);
    }
  }
  let lookX = null, lookY = null;
  addEventListener("pointermove", ev => { const r = toy.getBoundingClientRect(); lookX = ev.clientX - r.left; lookY = ev.clientY - r.top; }, {passive: true});
  function look(b) {
    if (lookX === null) return;
    const dx = lookX - (b.x + b.w / 2), dy = lookY - (b.y + b.h / 2), n = Math.hypot(dx, dy) || 1;
    b.el.style.setProperty("--ex", (dx / n).toFixed(2)); b.el.style.setProperty("--ey", (dy / n).toFixed(2));
  }
  function loop(t) {
    const dt = Math.min(.033, last ? (t - last) / 1000 : .016); last = t;
    step(dt / 2, t); step(dt / 2, t);
    bodies.forEach(b => {
      if (b.tw) tween(b, t);
      if (b.served) b.y = P.cy - b.h + P.ry * .25 + Math.sin(t / 380) * 3;
      place(b); look(b);
    });
    const big = bodies.filter(free).sort((a, b) => b.w * b.h - a.w * a.h)[0];
    if (big && bub.classList.contains("on")) { bub.style.left = Math.min(W - 110, big.x + big.w - 40) + "px"; bub.style.top = Math.max(4, big.y - 40) + "px"; }
    raf = requestAnimationFrame(loop);
  }

  function serve(b) {  // put a biscuit on the plate; the one there hops back into the dish
    if (served && served !== b) {
      const o = served; o.served = false; o.el.classList.remove("served"); o.fly = true;
      o.vy = -Math.sqrt(2 * G * (o.y + o.h + 80)); o.vx = (R.cx - (o.x + o.w / 2)) * .6;
    }
    served = b; b.vx = b.vy = 0; b.fly = false; b.gone = false;
    b.tw = {fx: b.x, fy: b.y, tx: P.cx - b.w / 2, ty: P.cy - b.h + P.ry * .25, t0: performance.now()};
  }
  function serveId(id) {  // serve a word: from the dish if it is there, else fresh from its jar
    let b = bodies.find(x => x.word.id === id && !x.gone && !x.served);
    if (!b) { const m = jarMouth(WD[id].l); b = biscuit(id); b.x = m.x - b.w / 2; b.y = m.y; bodies.push(b); jarsBox.children[WD[id].l].querySelector("svg").animate([{transform: "rotate(0)"}, {transform: "rotate(-14deg)"}, {transform: "rotate(0)"}], {duration: 500}); }
    serve(b);
  }
  function showCard(w) {
    card.replaceChildren();
    if (!w) { card.append(make("p", "hint", level < 0 ? "Pick a jar to pour its biscuits into the bowl." : "Your plate is empty. Drag a biscuit onto it, or tap one to taste it.")); return; }
    const lv = make("span", `lv l${w.l}`, LV[w.l]); lv.style.background = FLAT[w.l];
    card.append(make("h3", "", w.t), lv, make("p", "", w.d));
    // want more of these? the words that go with it: to have first, and to try next (the hand-picked links)
    const rows = [["Have first", w.first], ["Then try", w.next]].filter(([, l]) => l.length);
    if (rows.length) {
      const more = make("div", "wb-more"); more.append(make("b", "", "Want more of these?"));
      rows.forEach(([label, list]) => {
        const row = make("div", "row"); row.append(make("span", "", label));
        list.slice(0, 3).forEach(([id, how]) => {
          const k = WD[id], m = make("a", `mini l${k.l}`, k.t); m.href = `/glossary/learn/?w=${id}`; m.title = how;
          m.addEventListener("click", ev => { ev.preventDefault(); serveId(id); });
          row.append(m);
        });
        more.append(row);
      });
      card.append(more);
      more.querySelectorAll(".mini").forEach(m => bake(m, +m.className.match(/l(\d)/)[1], true));
    }
    const acts = make("div", "acts"), go = make("a", "btn wb-go", `Learn ${w.t}`); go.href = `/glossary/learn/?w=${w.id}`;
    const again = make("button", "btn", "Another biscuit"); again.type = "button";
    again.addEventListener("click", () => { const pool = bodies.filter(free); if (pool.length) serve(pool[Math.floor(Math.random() * pool.length)]); });
    acts.append(go, again); card.append(acts);
    // after the third biscuit, the plate points on to that word's whole topic on the Learn page
    tasted.add(w.id);
    if (tasted.size >= 3) {
      const t = make("a", "btn topic", `Explore all ${w.g} words`); t.href = `/glossary/learn/#${w.tg}`;
      const p = make("p", "full", `${tasted.size} biscuits tasted. Hungry for more?`); card.append(p, t);
    }
  }
  const tasted = new Set();
  const onPlate = (x, y) => ((x - P.cx) / (P.rx * 1.25)) ** 2 + ((y - P.cy) / (P.ry * 3.2)) ** 2 < 1;

  // grab, drag and throw; drop on the plate (or tap) to taste it; a tap on the tasted biscuit opens its word
  let start = null, trail = [];
  toy.addEventListener("pointerdown", ev => {
    const a = ev.target.closest(".stk"); if (!a || still) return;
    ev.preventDefault();
    const b = bodies.find(x => x.el === a); if (!b || b.gone) return;
    touched = true; bub.classList.remove("on");
    if (b.served) { b.sp.animate([{transform: "scale(1)"}, {transform: "scale(1.1)"}, {transform: "scale(1)"}], {duration: 250}); setTimeout(() => location.href = a.href, 230); return; }
    if (b.tw) return;
    held = b; b.fly = false; b.vx = b.vy = 0;
    const r = toy.getBoundingClientRect();
    start = {px: ev.clientX, py: ev.clientY, dx: ev.clientX - r.left - b.x, dy: ev.clientY - r.top - b.y, moved: false};
    trail = [{x: ev.clientX, y: ev.clientY, t: performance.now()}];
    toy.setPointerCapture(ev.pointerId); a.style.zIndex = 5; a.classList.add("held");
    b.sp.animate([{transform: "scale(1)"}, {transform: "scale(1.08)"}], {duration: 120, fill: "forwards"});
  });
  toy.addEventListener("pointermove", ev => {
    if (!held) return;
    const r = toy.getBoundingClientRect();
    if (Math.hypot(ev.clientX - start.px, ev.clientY - start.py) > 5) start.moved = true;
    held.x = Math.max(0, Math.min(W - held.w, ev.clientX - r.left - start.dx));
    held.y = Math.max(0, Math.min(H - held.h, ev.clientY - r.top - start.dy));
    trail.push({x: ev.clientX, y: ev.clientY, t: performance.now()}); trail = trail.filter(p => performance.now() - p.t < 90);
  });
  function drop() {
    if (!held) return;
    const b = held, p0 = trail[0], p1 = trail[trail.length - 1], dt = Math.max(16, p1.t - p0.t) / 1000;
    b.el.style.zIndex = ""; b.el.classList.remove("held"); b.sp.getAnimations().forEach(a => a.cancel());
    held = null;
    const cx = b.x + b.w / 2, cy = b.y + b.h / 2;
    if (!start.moved || onPlate(cx, cy)) { serve(b); return; }
    b.vx = Math.max(-2600, Math.min(2600, (p1.x - p0.x) / dt)); b.vy = Math.max(-2600, Math.min(2600, (p1.y - p0.y) / dt));
    if (cx > R.x1 || cy > R.bottom) { b.fly = true; b.vy = -Math.sqrt(2 * G * (b.y + b.h + 80)); b.vx = (R.cx - cx) * .6; }
    if (Math.hypot(b.vx, b.vy) > 1100) { b.el.classList.add("dizzy"); setTimeout(() => b.el.classList.remove("dizzy"), 1600); }
  }
  toy.addEventListener("pointerup", drop); toy.addEventListener("pointercancel", drop);
  toy.addEventListener("click", ev => { if (ev.target.closest(".stk") && !still) ev.preventDefault(); });
  document.getElementById("wb-shake").addEventListener("click", () => {
    if (still) return;
    toy.animate([{translate: "0 0"}, {translate: "-8px 0"}, {translate: "8px 0"}, {translate: "-5px 0"}, {translate: "0 0"}], {duration: 380});
    bodies.filter(free).forEach(b => { b.vy = -900 - Math.random() * 700; b.vx = (Math.random() - .5) * 900; });
  });
  setInterval(() => {
    if (still || held || document.hidden) return;
    const calm = bodies.filter(b => free(b) && Math.abs(b.vy) < 5 && Math.abs(b.vx) < 5); if (!calm.length) return;
    const b = calm[Math.floor(Math.random() * calm.length)]; b.vy = -480 - Math.random() * 260; b.vx = (Math.random() - .5) * 160;
  }, 2200);
  function begin() {
    geometry(); showCard(null);
    if (!still) { cancelAnimationFrame(raf); last = 0; raf = requestAnimationFrame(loop); }
    toy.classList.add("ask");  // nothing poured yet: the jars wiggle until one is picked
  }
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); begin(); } }, {threshold: .2});
  document.fonts.ready.then(() => io.observe(toy));
  let rw = 0; addEventListener("resize", () => { clearTimeout(rw); rw = setTimeout(() => {
    if (Math.abs(toy.clientWidth - W) < 40) return;
    const l = level; bodies.forEach(b => b.el.remove()); bodies = []; served = null; level = -1; geometry(); showCard(null); if (l >= 0) pour(l);
  }, 250); });
  }
})();
