from __future__ import annotations

PRIMO_PREVIEW_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Primo Promo Corner Preview</title>
  <style>
    body { margin:0; background:#05070c; color:#eef2ff; font-family:Segoe UI,sans-serif; overflow:hidden; }
    .stage { min-height:100vh; display:grid; place-items:center; background:radial-gradient(circle,#281b55,#05070c 65%); }
    .corner { width:min(860px,92vw); border:2px solid #7c5cff; border-radius:24px; padding:28px; text-align:center; background:rgba(12,15,22,.94); box-shadow:0 0 48px #7c5cff55; }
    .hosts { display:flex; justify-content:center; gap:48px; align-items:end; margin:24px 0; }
    .host { width:210px; height:230px; display:grid; place-items:end center; padding-bottom:24px; border-radius:120px 120px 28px 28px; font-size:1.35rem; font-weight:800; }
    .hawk { background:linear-gradient(#2dd4bf,#0f766e); }
    .shark { background:linear-gradient(#7c5cff,#3b2d8f); }
    .sting { color:#5eead4; font-size:1.45rem; letter-spacing:.08em; text-transform:uppercase; }
    .tag { color:#9aa7c2; }
  </style>
</head>
<body>
  <div class="stage">
    <section class="corner">
      <div class="sting">Primo Promo Corner</div>
      <div class="hosts">
        <div class="host hawk">Hawkee<br><small>Fly CT</small></div>
        <div class="host shark">Shark Shark<br><small>SWEM</small></div>
      </div>
      <p>Opening sting • Halftime cameo • Outro</p>
      <p class="tag">Hunt • Mashup • React • Dance!</p>
    </section>
  </div>
</body>
</html>
"""
