/* ジャケ写シリーズ共通の部品。ジャケ写は、1枚にまとめた絵(jk/グループ名.js)から切り出して見せる */
const $ = id => document.getElementById(id), $$ = (q, e = document) => [...e.querySelectorAll(q)], clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const UI = {
  key:'jk', init(k) { this.key = k; SND.init(k); for (const g in JK) fetch(JK[g].src).then(r => r.blob()).then(b => document.documentElement.style.setProperty('--jk-' + g, `url(${URL.createObjectURL(b)})`)); $$('.snd').forEach(b => { const f = () => { b.textContent = '音 ' + (SND.on.sfx ? 'あり' : 'なし'); b.setAttribute('aria-pressed', SND.on.sfx); }; b.onclick = () => { SND.flip('sfx'); f(); }; f(); }); addEventListener('pointerdown', () => SND.wake(), true); },
  get(k, d) { try { return JSON.parse(localStorage.getItem(this.key + ':' + k)) ?? d; } catch (e) { return d; } }, set(k, v) { try { localStorage.setItem(this.key + ':' + k, JSON.stringify(v)); } catch (e) {} },
  face(e, k, g = 'tokisen') { const A = JK[g]; e.style.backgroundImage = `var(--jk-${g})`; e.style.backgroundSize = `${A.cols * 100}% ${A.rows * 100}%`; e.style.backgroundPosition = `${k % A.cols / (A.cols - 1) * 100}% ${(k / A.cols | 0) / (A.rows - 1) * 100}%`; return e; },
  /* 種類の順(シングル→アルバム→…)に並べた番号 */ order(g = 'tokisen') { const r = f => ['sin', 'al', 'mal', 'db', 'dig'].indexOf(f.split('-')[0]); return JK[g].files.map((f, i) => i).sort((a, b) => r(JK[g].files[a]) - r(JK[g].files[b]) || a - b); },
  grid(e, list, pick, name, g) { e.innerHTML = ''; for (const k of list) { const b = document.createElement('button'); b.dataset.k = k; b.title = name(k); b.setAttribute('aria-label', name(k)); this.face(b, k, g).onclick = () => pick(k); e.append(b); } },
  seg(e, v, set) { const bs = $$('button', e), f = v => bs.forEach(b => b.setAttribute('aria-pressed', b.dataset.v === String(v))); bs.forEach(b => b.onclick = () => { f(b.dataset.v); set(b.dataset.v); }); f(v); },
  say(t, ms = 1300) { $('msg').firstChild.textContent = t; $('msg').className = 'on'; clearTimeout(this.t); this.t = setTimeout(() => $('msg').className = '', ms); }, hush() { $('msg').className = ''; },
  shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; }, clock(s) { return `${s / 60 | 0}:${String(Math.floor(s) % 60).padStart(2, '0')}`; }
};
