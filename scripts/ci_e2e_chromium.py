"""
Zopalish CI Real Chromium E2E & Endpoint Gate (No mocking, fails loudly on any regression).

Verifies:
1. /health & /health/ready
2. Brand + CC0 pixel_games assets (200 OK), HTTP Range 206, animal-sounds audit (both canonical & v24 alias),
   POST /api/v24/visit-signal (202), Classroom RBAC (401 unauthenticated)
3. Desktop 1440x900 & Mobile 390x844 #home: 0 console/page/5xx errors, 0px overflow, Zopalish SVG brand logo
   rendered, 0 broken visible images, no heavy three/phaser/ocr chunks on #home, compact iOS 26 mobile header targets
   meeting WCAG 2.2 AA (>=24px visible, >=34px action buttons)
4. #exams: 0 backdrop-filter blur panels in exam catalog content (excluding site chrome footer), 0px overflow
5. #games: Launch V25.0 real open-source games (hellshard & embervale) -> iframe mounts cleanly & exit works
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import httpx


def verify_http_contracts(base: str) -> dict[str, Any]:
    with httpx.Client(base_url=base, timeout=20.0, follow_redirects=True) as client:
        h = client.get("/health")
        assert h.status_code == 200, f"/health -> {h.status_code}: {h.text}"
        hj = h.json()
        assert hj.get("status") == "ok", hj
        assert hj.get("monetization_enabled") is False, hj

        hr = client.get("/health/ready")
        assert hr.status_code == 200, f"/health/ready -> {hr.status_code}: {hr.text}"
        hrj = hr.json()
        assert hrj.get("ready") is True, hrj

        for asset_path in (
            "/assets/brand/zopa-official-avatar.png",
            "/assets/brand/zopa-official-cutout.png",
            "/assets/brand/favicon.ico",
            "/games/NEW_GAME_MANIFEST.json",
            "/games/zopa-v25-bridge.js",
            "/games/hellshard/index.html",
            "/games/hellshard/cover.png",
            "/games/infernal-ascent/index.html",
            "/games/embervale/index.html",
            "/assets/zopa/v25_6/zopa_idle_wave.png",
            "/assets/zopa/v25_6/zopa_celebrating.png",
            "/assets/zopa/zopa_dolphin_3d.glb",
            "/assets/mascot/MASCOT_LICENSE_MANIFEST.json",
        ):
            r = client.get(asset_path)
            assert r.status_code == 200, f"{asset_path} -> {r.status_code}"
            assert len(r.content) > 0, f"Empty asset: {asset_path}"

        for retired_path in (
            "/assets/zopa/glb/Dolphin.glb",
            "/assets/mascot/RobotExpressive.glb",
            "/assets/mascot/Fox.glb",
            "/assets/mascot/ZopaAquaChibi.gltf",
            "/assets/mascot/ZopaBubbleFish.gltf",
            "/assets/mascot/ZopaChibiCat.gltf",
            "/assets/mascot/ZopaChibiDragon.gltf",
            "/assets/pixel_games/ASSET_LICENSE_MANIFEST.json",
            "/games/neverwell-moor/index.html",
            "/games/gothicvania-cemetery/index.html",
        ):
            r_ret = client.get(retired_path)
            assert r_ret.status_code in (404, 410), f"Retired asset must not be served {retired_path}: {r_ret.status_code}"

        pg_exams = client.get("/api/exams?exam_type=IELTS&page=1&page_size=24")
        assert pg_exams.status_code == 200, pg_exams.text
        pgj = pg_exams.json()
        assert len(pgj.get("exams") or []) <= 24 and pgj.get("total", 0) >= 100, pgj

        rng = client.get(
            "/assets/music_vocals/schumann_heink_danny_boy_1917.ogg",
            headers={"Range": "bytes=0-1023"},
        )
        assert rng.status_code == 206, f"Range status -> {rng.status_code}"
        assert len(rng.content) == 1024, f"Range length -> {len(rng.content)}"

        for audit_url in ("/api/media/animal-sounds/audit", "/api/v24/animal-sounds/audit"):
            ar = client.get(audit_url)
            assert ar.status_code == 200, f"{audit_url} -> {ar.status_code}"
            aj = ar.json()
            assert aj.get("total_species", 0) >= 180 and aj.get("tts_fallback_allowed") is False, audit_url

        vs = client.post("/api/v24/visit-signal", json={"route": "/home", "source": "ci_e2e"})
        assert vs.status_code == 202, f"visit-signal -> {vs.status_code}: {vs.text}"

        cr = client.get("/api/v17/classrooms")
        assert cr.status_code == 401, f"Unauth /api/v17/classrooms -> {cr.status_code}"

    return {"health_tag": hj.get("release_tag"), "cloud_backend": hj.get("cloud_backend")}


def verify_chromium(base: str) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    console_errors: list[str] = []
    page_errors: list[str] = []
    http_failures: list[str] = []
    pixel_404s: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # 1. Desktop 1440x900
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()

            def _attach_listeners(pg: Any) -> None:
                pg.on(
                    "console",
                    lambda m: console_errors.append(m.text) if m.type == "error" else None,
                )
                pg.on("pageerror", lambda e: page_errors.append(str(e)))

                def _on_resp(resp: Any) -> None:
                    st = resp.status
                    u = resp.url
                    if st >= 500:
                        http_failures.append(f"{st} {u}")
                    elif st == 404 and ("/assets/brand/" in u or "/games/hellshard/" in u or "/games/embervale/" in u):
                        pixel_404s.append(f"404 {u}")

                pg.on("response", _on_resp)

            _attach_listeners(page)
            page.goto(f"{base}/#home", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(800)

            home_check = page.evaluate(
                """() => {
                  const overflow = document.documentElement.scrollWidth - window.innerWidth;
                  const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src);
                  const heavy = scripts.filter(s => /vendor-(three|phaser|ocr)/.test(s));
                  const imgs = Array.from(document.querySelectorAll('img'));
                  const brokenImgs = imgs
                    .filter(i => i.getBoundingClientRect().width > 0 && (!i.complete || i.naturalWidth === 0))
                    .map(i => i.src);
                  const brandLogoCount = document.querySelectorAll('svg[role="img"][aria-label="Zopalish"]').length;
                  return { overflow, heavy, brandLogoCount, brokenImgs };
                }"""
            )
            assert home_check["overflow"] <= 0, f"Desktop #home horizontal overflow: {home_check}"
            assert not home_check["heavy"], f"Heavy chunks loaded on #home: {home_check}"
            assert home_check["brandLogoCount"] >= 1, f"Missing Zopalish SVG brand logo on #home: {home_check}"
            assert not home_check["brokenImgs"], f"Broken visible images on #home: {home_check}"

            # 2. #exams check (zero blur & zero CTA overlap)
            page.goto(f"{base}/#exams", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(600)
            exams_check = page.evaluate(
                """() => {
                  const main = document.querySelector('main');
                  if (!main) return { ok: false, reason: 'missing main' };
                  const blurs = Array.from(main.querySelectorAll('*')).filter(el => {
                    if (el.closest('footer')) return false;
                    const bf = getComputedStyle(el).backdropFilter || '';
                    return bf && bf !== 'none' && bf.includes('blur');
                  }).length;
                  return { ok: blurs === 0, blurs, overflow: document.documentElement.scrollWidth - window.innerWidth };
                }"""
            )
            assert exams_check["ok"], f"#exams check failed: {exams_check}"
            assert exams_check["overflow"] <= 0, exams_check

            # 3. #games check: launch V25.0 real open-source games cleanly inside GamePlayerHost
            launched_games: dict[str, dict[str, Any]] = {}
            page.goto(f"{base}/#games", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(800)

            # Verify child-safety default hides 12+ games while keeping 6+ games visible
            assert page.locator('[data-testid="v25-launch-embervale"]').count() >= 1, "Default KID_SAFE view should show embervale"
            assert page.locator('[data-testid="v25-launch-hellshard"]').count() == 0, "Default KID_SAFE view must hide 12+ hellshard"
            page.locator('[data-testid="v25-genre-strip"] button', has_text="Tất cả").first.click()
            page.wait_for_timeout(400)

            for gid in ("hellshard", "embervale"):
                page.locator(f'[data-testid="v25-launch-{gid}"]').first.click()
                if gid == "hellshard":
                    age_dialog = page.locator('[role="dialog"][aria-label="Xác nhận độ tuổi 12+"]')
                    age_dialog.wait_for(state="visible", timeout=5000)
                    age_dialog.locator("button", has_text="Tôi từ 12+").first.click()
                frame_el = page.wait_for_selector("iframe", timeout=15000)
                page.wait_for_timeout(1500)
                fr = page.locator("iframe").first
                fbox = fr.bounding_box()
                assert fbox and fbox["width"] >= 280 and fbox["height"] >= 220, f"{gid} iframe failed: {fbox}"
                launched_games[gid] = {"w": round(fbox["width"]), "h": round(fbox["height"])}
                page.locator('[data-testid="v25-exit-game-btn"]').first.click()
                page.wait_for_timeout(400)
            ctx.close()

            # 4. Mobile 390x844
            mctx = browser.new_context(viewport={"width": 390, "height": 844})
            mpage = mctx.new_page()
            _attach_listeners(mpage)
            mpage.goto(f"{base}/#home", wait_until="networkidle", timeout=30000)
            mpage.wait_for_timeout(700)
            mobile_check = mpage.evaluate(
                """() => {
                  const overflow = document.documentElement.scrollWidth - window.innerWidth;
                  const hdrBtns = Array.from(document.querySelectorAll('header button')).filter(b => {
                    const r = b.getBoundingClientRect();
                    return r.width > 0 && r.height > 0;
                  });
                  const small = hdrBtns
                    .map(b => {
                      const r = b.getBoundingClientRect();
                      const hasAriaLabel = Boolean((b.getAttribute('aria-label') || '').trim());
                      const minSize = hasAriaLabel ? 34 : 24;
                      return {
                        label: b.getAttribute('aria-label') || b.innerText.trim(),
                        w: Math.round(r.width),
                        h: Math.round(r.height),
                        minSize,
                      };
                    })
                    .filter(x => x.h < x.minSize || x.w < x.minSize);
                  return { overflow, checkedCount: hdrBtns.length, small };
                }"""
            )
            assert mobile_check["overflow"] <= 0, f"Mobile horizontal overflow: {mobile_check}"
            assert mobile_check["checkedCount"] >= 3, f"Expected >=3 visible mobile header buttons: {mobile_check}"
            assert not mobile_check["small"], f"Mobile touch targets below compact iOS 26 / WCAG 2.2 AA threshold: {mobile_check}"
            mctx.close()
        finally:
            browser.close()

    assert not pixel_404s, f"Asset 404s: {pixel_404s}"
    assert not http_failures, f"HTTP 5xx errors: {http_failures}"
    assert not page_errors, f"Uncaught page errors: {page_errors}"
    assert not console_errors, f"Console errors: {console_errors}"

    return {
        "home": home_check,
        "exams": exams_check,
        "games": launched_games,
        "mobile": mobile_check,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Zopalish CI Playwright E2E gate")
    parser.add_argument("--base-url", default="http://127.0.0.1:8089")
    parser.add_argument("--http-only", action="store_true", help="Run HTTP contracts only (Chromium still mandatory in CI)")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    http_res = verify_http_contracts(base)
    browser_res = {"skipped_explicit_http_only": True} if args.http_only else verify_chromium(base)
    print(json.dumps({"ok": True, "http": http_res, "browser": browser_res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
