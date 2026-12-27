from __future__ import annotations

import hmac
import os

from flask import Flask, jsonify, redirect, render_template_string, request

import handle_registry
import api_hunter
import credential_cards
import credential_login
from credential_view import CREDENTIAL_HTML
import portfolio_data
import rss_funnel
import show_plan
import show_director
import sophie_approval
from primo_preview import PRIMO_PREVIEW_HTML
from auto_license_fetcher import get_data_budget, get_reusable_assets

app = Flask(__name__)

PORTFOLIO_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ data.brand }} — {{ data.project }}</title>
  <style>
    :root {
      --bg: #0c0f16;
      --surface: #141925;
      --surface-2: #1b2232;
      --border: #2a3347;
      --text: #eef2ff;
      --muted: #9aa7c2;
      --accent: #7c5cff;
      --accent-2: #2dd4bf;
      --ok-bg: rgba(45, 212, 191, 0.14);
      --ok-text: #5eead4;
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      padding: 32px 20px 56px;
      background:
        radial-gradient(circle at top left, rgba(124, 92, 255, 0.16), transparent 42%),
        radial-gradient(circle at top right, rgba(45, 212, 191, 0.10), transparent 36%),
        var(--bg);
      color: var(--text);
      font-family: Segoe UI, system-ui, -apple-system, Arial, sans-serif;
      line-height: 1.5;
    }

    .wrap {
      max-width: 980px;
      margin: 0 auto;
    }

    .header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 24px;
    }

    h1 {
      margin: 0;
      font-size: 2rem;
      letter-spacing: -0.02em;
    }

    .subtitle {
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 0.95rem;
    }

    .badge {
      display: inline-block;
      padding: 6px 12px;
      border-radius: 999px;
      background: var(--ok-bg);
      color: var(--ok-text);
      border: 1px solid rgba(94, 234, 212, 0.28);
      font-size: 0.85rem;
      font-weight: 600;
    }

    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
    }

    .card h2 {
      margin: 0 0 12px;
      font-size: 1.05rem;
      color: var(--text);
    }

    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }

    li {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 8px 0;
      border-bottom: 1px solid rgba(42, 51, 71, 0.65);
      font-size: 0.94rem;
    }

    li:last-child {
      border-bottom: none;
    }

    .tag {
      color: var(--muted);
      font-size: 0.84rem;
      background: var(--surface-2);
      padding: 2px 9px;
      border-radius: 999px;
      white-space: nowrap;
    }

    .kv-label {
      color: var(--muted);
      font-size: 0.88rem;
    }

    .kv-val {
      font-weight: 600;
      color: var(--text);
    }

    .sections-list li {
      justify-content: flex-start;
      gap: 10px;
    }

    .sections-list li::before {
      content: "";
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--accent);
      flex-shrink: 0;
    }

    .footer-links {
      margin-top: 24px;
      color: var(--muted);
      font-size: 0.88rem;
    }

    .footer-links a {
      color: var(--ok-text);
      text-decoration: none;
      margin-right: 14px;
    }

    .footer-links a:hover {
      text-decoration: underline;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div>
        <h1>{{ data.brand }}</h1>
        <p class="subtitle">Project: <strong>{{ data.project }}</strong></p>
      </div>
      <span class="badge">{{ data.status }}</span>
    </div>

    <div class="grid">
      <section class="card">
        <h2>Characters ({{ data.characters|length }})</h2>
        <ul>
          {% for c in data.characters %}
          <li>
            <span>{{ c.name }}</span>
            <span class="tag">{{ c.role }}</span>
          </li>
          {% endfor %}
        </ul>
      </section>

      <section class="card">
        <h2>Plushie Promos ({{ data.plushie_promos|length }})</h2>
        <ul>
          {% for p in data.plushie_promos %}
          <li>
            <span>{{ p.name }}</span>
            <span class="tag">{{ p.segment }}</span>
          </li>
          {% endfor %}
        </ul>
      </section>

      <section class="card">
        <h2>Pipeline Settings</h2>
        <ul>
          <li>
            <span class="kv-label">Max daily episodes / platform</span>
            <span class="kv-val">{{ data.pipeline.max_daily_episodes_per_platform }}</span>
          </li>
          <li>
            <span class="kv-label">Monthly data cap</span>
            <span class="kv-val">{{ data.pipeline.monthly_data_cap_gb }} GB</span>
          </li>
          <li>
            <span class="kv-label">Approval cutoff</span>
            <span class="kv-val">{{ data.pipeline.approval_card_cutoff }}</span>
          </li>
          <li>
            <span class="kv-label">Escalation contact</span>
            <span class="kv-val">{{ data.pipeline.escalation_contact }}</span>
          </li>
        </ul>
      </section>
    </div>

    <section class="card">
      <h2>Portfolio Sections ({{ data.sections|length }})</h2>
      <ul class="sections-list">
        {% for s in data.sections %}
        <li>{{ s }}</li>
        {% endfor %}
      </ul>
    </section>

    <div class="footer-links">
      <a href="/api/portfolio">/api/portfolio</a>
      <a href="/health">/health</a>
    </div>
  </div>
</body>
</html>
"""


def has_approval_token():
    expected = os.getenv("SOPHIE_APPROVAL_TOKEN", "")
    payload = request.get_json(silent=True)
    given = payload.get("token") if isinstance(payload, dict) else None
    if not expected or not isinstance(given, str):
        return False
    return hmac.compare_digest(given.encode("utf-8", "replace"), expected.encode("utf-8"))


@app.before_request
def block_public_sophie_actions():
    # The hosted site has no sign-in: creating or approving a draft needs the
    # approval token, and every other Sophie write action stays local only.
    if not (
        os.getenv("RAILWAY_ENVIRONMENT")
        and request.method == "POST"
        and request.path.startswith("/api/sophie/")
    ):
        return None
    if request.path not in ("/api/sophie/approve", "/api/sophie/generate"):
        return jsonify({"error": "disabled on the public site"}), 403
    if not has_approval_token():
        return jsonify({"error": "wrong or missing approval token"}), 403


@app.get("/")
def home():
    return redirect("/portfolio")


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/portfolio")
def api_portfolio():
    return jsonify(portfolio_data.get_portfolio())

@app.get("/api/top-handles")
def api_top_handles():
    platform = request.args.get("platform")
    query = request.args.get("q")
    compact = request.args.get("compact", "0") == "1"

    try:
        limit = int(request.args.get("limit", "100"))
    except ValueError:
        return jsonify({"error": "limit must be an integer"}), 400

    normalized_platform = handle_registry.normalize_platform(platform)
    if normalized_platform and normalized_platform not in handle_registry.load_registry()["sources"]:
        return jsonify({"error": "unknown platform"}), 400

    handles = handle_registry.get_handles(platform=platform, query=query, limit=limit)
    if compact:
        return jsonify([entry["handle"] for entry in handles])

    metadata = handle_registry.get_registry_metadata()
    return jsonify(
        {
            "count": len(handles),
            "selection": metadata["selection"],
            "retrieved_at": metadata["retrieved_at"],
            "sources": metadata["sources"],
            "handles": handles,
        }
    )


@app.get("/api/licenses")
def api_licenses():
    assets = get_reusable_assets()
    return jsonify({"count": len(assets), "assets": assets})


@app.get("/api/data-budget")
def api_data_budget():
    return jsonify(get_data_budget())


@app.get("/api/sophie/api-inventory")
def api_sophie_inventory():
    return jsonify(api_hunter.scan_registry())


@app.get("/sophie/credentials")
def sophie_credentials_page():
    return render_template_string(CREDENTIAL_HTML, cards=credential_cards.get_cards())


@app.post("/api/sophie/credentials")
def api_sophie_credentials():
    payload = request.get_json(silent=True) or {}
    try:
        card = credential_cards.save_card(
            payload.get("platform", ""),
            payload.get("username", ""),
            payload.get("password", ""),
        )
    except (LookupError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(card)


@app.post("/api/sophie/credentials/authorize")
def api_sophie_authorize():
    payload = request.get_json(silent=True) or {}
    try:
        card = credential_cards.authorize_card(payload.get("platform", ""))
    except (LookupError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(card)


@app.post("/api/sophie/credentials/login")
def api_sophie_login():
    payload = request.get_json(silent=True) or {}
    try:
        card = credential_login.login_and_verify(payload.get("platform", ""))
    except (LookupError, PermissionError, RuntimeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(card)


@app.get("/api/sophie/approval-card")
def api_sophie_approval_card():
    return jsonify(sophie_approval.get_current_draft())


@app.post("/api/sophie/generate")
def api_sophie_generate():
    try:
        payload = request.get_json(silent=True) or {}
        card = sophie_approval.generate_draft(once=payload.get("once") is True)
    except Exception:
        # Request errors can carry the YouTube key in their URL, so log no details.
        app.logger.error("Draft generation failed")
        return jsonify({"error": "could not create a draft"}), 502
    return jsonify(card)


@app.post("/api/sophie/approve")
def api_sophie_approve():
    payload = request.get_json(silent=True) or {}
    draft_id = payload.get("draft_id")
    if not draft_id:
        return jsonify({"error": "draft_id is required"}), 400
    try:
        card = sophie_approval.approve_draft(draft_id)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    return jsonify(card)


@app.get("/api/show-plan")
def api_show_plan():
    candidates = rss_funnel.get_reusable_candidates(limit=100)
    try:
        plan = show_plan.build_show_plan(candidates)
    except ValueError as exc:
        return jsonify({"status": "blocked", "reason": str(exc)}), 409
    return jsonify(plan)


@app.get("/api/sophie/director-runbook")
def api_sophie_director_runbook():
    candidates = rss_funnel.get_reusable_candidates(limit=100)
    try:
        plan = show_plan.build_show_plan(candidates)
    except ValueError as exc:
        return jsonify({"status": "blocked", "reason": str(exc)}), 409
    return jsonify(show_director.build_director_runbook(plan))


@app.get("/primo-preview")
def primo_preview():
    return render_template_string(PRIMO_PREVIEW_HTML)


@app.get("/sophie/approval")
def sophie_approval_page():
    card = sophie_approval.get_current_draft()
    return render_template_string(
        """
        <!doctype html><html><body>
        <h1>Sophie 8 PM Approval Card</h1>
        <p>Show date: {{ card.show_date }}</p>
        <p>Status: {{ card.status }}</p>
        {% if card.reason %}<p>{{ card.reason }}</p>{% endif %}
        {% if videos %}
        <h2>Videos to check ({{ videos|length }})</h2>
        <p>Open each one and confirm the uploader owns the footage and music.
        Approving re-checks the Creative Commons license with YouTube.</p>
        <ul>
          {% for v in videos %}
          <li><a href="https://www.youtube.com/watch?v={{ v.video_id|urlencode }}"
              target="_blank" rel="noopener">{{ v.attribution or v.title or v.video_id }}</a></li>
          {% endfor %}
        </ul>
        {% endif %}
        {% if needs_token %}
        <label>Approval token <input id="token" type="password" autocomplete="current-password"></label>
        {% endif %}
        <button onclick="send('generate')">Create new draft</button>
        {% if card.draft_id and card.status == "pending_approval" %}
        <button onclick="send('approve')">Approve final draft</button>
        {% endif %}
        <p id="result"></p>
        <script>
          async function send(action) {
            const result = document.getElementById("result");
            result.innerText = "Working...";
            const response = await fetch("/api/sophie/" + action, {
              method: "POST",
              headers: {"Content-Type": "application/json"},
              body: JSON.stringify({
                draft_id: {{ card.draft_id|default(none)|tojson }},
                token: document.getElementById("token")?.value
              })
            });
            if (!response.ok) {
              const body = await response.json().catch(() => ({}));
              result.innerText = response.status === 403
                ? "Wrong or missing token" : body.error || "That failed";
            } else if (action === "approve") {
              document.body.innerText = "Approved";
            } else {
              location.reload();
            }
          }
        </script>
        </body></html>
        """,
        card=card,
        videos=sophie_approval.draft_videos(card),
        needs_token=bool(os.getenv("RAILWAY_ENVIRONMENT")),
    )


@app.get("/portfolio")
def portfolio():
    data = portfolio_data.get_portfolio()
    return render_template_string(PORTFOLIO_HTML, data=data)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
