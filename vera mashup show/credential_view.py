from __future__ import annotations

CREDENTIAL_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sophie Credential Cards</title>
  <style>
    body { background:#0c0f16; color:#eef2ff; font-family:Segoe UI,sans-serif; margin:0; padding:32px; }
    main { max-width:900px; margin:auto; }
    .card { background:#141925; border:1px solid #2a3347; border-radius:14px; padding:18px; margin:16px 0; }
    input,button { font:inherit; padding:10px; margin:6px 0; }
    input { width:min(440px,100%); }
    button { cursor:pointer; }
    .status { color:#5eead4; }
  </style>
</head>
<body>
  <main>
    <h1>Sophie Credential Cards</h1>
    <p>Passwords are encrypted with Windows DPAPI. Sophie cannot use a card until you authorize it.</p>
    {% for card in cards %}
    <section class="card">
      <h2>{{ card.label }}</h2>
      <p class="status">Status: {{ card.status }}</p>
      <form onsubmit="saveCard(event, '{{ card.platform }}')">
        <input name="username" value="{{ card.username }}" placeholder="Username or email" required>
        <input name="password" type="password" placeholder="Password" required>
        <button type="submit">Save encrypted card</button>
      </form>
      <button onclick="authorizeCard('{{ card.platform }}')">Authorize Sophie</button>
      <button onclick="loginCard('{{ card.platform }}')">Login and verify</button>
    </section>
    {% endfor %}
  </main>
  <script>
    async function saveCard(event, platform) {
      event.preventDefault();
      const form = event.target;
      await fetch("/api/sophie/credentials", {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body:JSON.stringify({ platform, username:form.username.value, password:form.password.value })
      });
      location.reload();
    }
    async function authorizeCard(platform) {
      await fetch("/api/sophie/credentials/authorize", {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body:JSON.stringify({ platform })
      });
      location.reload();
    }
    async function loginCard(platform) {
      const response = await fetch("/api/sophie/credentials/login", {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body:JSON.stringify({ platform })
      });
      alert(response.ok ? "Login and verification complete" : "Login needs attention");
      location.reload();
    }
  </script>
</body>
</html>
"""
