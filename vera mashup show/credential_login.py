from __future__ import annotations

import credential_cards
import secret_lockbox


SELECTORS = {
    "youtube": {
        "username": "input[type=email]",
        "password": "input[type=password]",
        "submit": "button",
    },
    "twitch": {
        "username": "input#login-username",
        "password": "input#password-input",
        "submit": "button[data-a-target=passport-login-button]",
    },
    "instagram": {
        "username": "input[name=username]",
        "password": "input[name=password]",
        "submit": "button[type=submit]",
    },
    "facebook": {
        "username": "input[name=email]",
        "password": "input[name=pass]",
        "submit": "button[name=login]",
    },
    "x": {
        "username": "input[autocomplete=username]",
        "password": "input[autocomplete=current-password]",
        "submit": "button",
    },
    "reddit": {
        "username": "input[name=username]",
        "password": "input[name=password]",
        "submit": "button[type=submit]",
    },
}


def login_and_verify(platform: str) -> dict:
    spec = credential_cards.PLATFORM_SPECS.get(platform)
    if not spec:
        raise ValueError("Unknown platform")
    card = credential_cards.get_card(platform)
    if not card["authorized"]:
        raise PermissionError("User authorization is required")
    if not card["secret_present"]:
        raise LookupError("Password secret is missing")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed") from exc

    password = secret_lockbox.get_secret(card["secret_name"])
    selectors = SELECTORS[platform]
    profile_dir = credential_cards.BASE_DIR / "browser_profiles" / platform
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(profile_dir),
            headless=True,
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(spec["login_url"], wait_until="domcontentloaded", timeout=30_000)
        page.locator(selectors["username"]).fill(card["username"])
        page.locator(selectors["submit"]).first.click()
        page.locator(selectors["password"]).fill(password)
        page.locator(selectors["submit"]).first.click()
        page.wait_for_timeout(3_000)

        current_url = page.url.lower()
        login_failure = "login" in current_url or "signin" in current_url
        if login_failure:
            status = "login_failed"
            verified = False
        else:
            page.goto(spec["verify_url"], wait_until="domcontentloaded", timeout=30_000)
            status = "verified"
            verified = True
        context.close()

    return credential_cards.mark_verification(platform, status, verified)
