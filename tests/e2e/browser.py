"""Live console checks. Writes screenshots only when --capture is selected."""
import argparse
import os
import re
from pathlib import Path
from time import monotonic

from dotenv import load_dotenv
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright

OUT = Path("docs/assets/screenshots")
load_dotenv(".env", interpolate=False)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--capture", action="store_true")
parser.add_argument("--drill", action="store_true", help="Dispatch an intentional local readiness failure")
parser.add_argument("--release", action="store_true", help="Build, scan and deploy the local sample")
parser.add_argument("--restore", action="store_true", help="Redeploy last successful local release by digest")
parser.add_argument("--github", action="store_true", help="Create a trusted project using the first configured repo and branch")
args = parser.parse_args()
if args.capture:
    OUT.mkdir(exist_ok=True, parents=True)


def run(browser):
    context = browser.new_context(base_url=os.getenv("WEB_ORIGIN", "http://127.0.0.1:3000"),
                                  viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def goto(path, label=None):
        response = page.goto(path, wait_until="domcontentloaded", timeout=60000)
        assert response and response.ok, path
        if label:
            page.get_by_text(label, exact=True).first.wait_for(timeout=25000)

    def capture(name, full=False):
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(850)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), name
        if args.capture:
            page.screenshot(path=OUT / (name + ".png"), animations="disabled", full_page=full)
        print("OK", name, flush=True)

    def get(path):
        response = context.request.get("/api/v1" + path, timeout=30000)
        assert response.ok, (path, response.status)
        return response.json()

    assert context.request.get("/api/v1/projects").status == 401
    goto("/")
    capture("landing-page")
    goto("/dashboard")
    page.wait_for_url("**/login", timeout=25000)
    page.locator('input[name="username"]').fill(os.getenv("DEPLOYGRID_USERNAME", "admin"))
    password = page.locator('input[name="password"]')
    password.fill("invalid-password-for-ui-test")
    page.locator("button[type=submit]").click()
    expect(page.get_by_text("Invalid username or password.")).to_be_visible(timeout=15000)
    password.fill(os.environ["DEPLOYGRID_PASSWORD"])
    page.locator("button[type=submit]").click()
    page.wait_for_url("**/dashboard", timeout=25000)
    page.get_by_text("Recent deployments", exact=True).wait_for()
    config = get("/settings")
    print("GitHub connected:", config["connected"])
    project = next((p for p in get("/projects") if p["repository"] == "local/sample-app"), None)
    if args.release or args.drill or args.restore:
        assert project and os.getenv("DEPLOYGRID_LOCAL_SAMPLE") == "true"
        page.on("dialog", lambda dialog: dialog.accept())
        if args.restore:
            item = next(d for d in get("/deployments") if d["status"] == "SUCCESS" and d["project_id"] == project["id"])
            goto("/deployments/" + item["id"], "Release details")
            button = "Roll back to this version"
        else:
            goto("/projects/" + project["id"])
            button = "Failure drill" if args.drill else "Deploy"
        with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith(("/deploy", "/rollback"))) as event:
            page.get_by_role("button", name=button, exact=True).click()
        assert event.value.status == 202, event.value.text()
        key = event.value.json()["id"]
        page.wait_for_url("**/deployments/" + key)
        page.get_by_text("Release details", exact=True).wait_for()
        start = monotonic()
        states = []
        while monotonic() - start < 420:
            row = get("/deployments/" + key)
            if row["status"] not in states:
                states.append(row["status"])
                print(row["status"], flush=True)
                if row["status"] == "VERIFYING" and args.drill:
                    page.wait_for_timeout(5200)
                    capture("deployment-progress", True)
            if row["completed_at"]:
                break
            page.wait_for_timeout(1500)
        print(row["status"], row["duration_seconds"], row["error"])
        assert row["status"] == ("ROLLED_BACK" if args.drill else "SUCCESS")
    if project:
        metric = next(m for m in get("/monitoring") if m["project_id"] == project["id"])
        print("Kind", metric["health"], metric["ready"], metric["replicas"])
        assert metric["health"].lower() == "healthy"
        # A loopback forward may be replaced between observation and request.
        for attempt in range(3):
            try:
                assert context.request.get(metric["url"] + "/health").json() == {"status": "ok"}
                version = context.request.get(metric["url"] + "/version").json()
                break
            except (AssertionError, BrowserError):
                if attempt == 2:
                    raise
                page.wait_for_timeout(4100)
                metric = next(m for m in get("/monitoring") if m["project_id"] == project["id"])
        print("Running revision", version)
        if args.restore or args.release or args.drill:
            verified = item if args.restore else row
            if args.drill:
                verified = get("/deployments/" + row["rollback_id"])
            assert verified["sha"] == version["commit"], "Unexpected live commit after rollout"
        goto("/dashboard", "Recent deployments")
        page.locator('a[href="/projects/' + project["id"] + '"]').first.wait_for()
        capture("dashboard")
        page.set_viewport_size({"width": 390, "height": 844})
        capture("mobile-dashboard", True)
        page.get_by_role("button", name="Open menu").click()
        page.get_by_role("link", name="Projects", exact=True).first.click()
        page.wait_for_url("**/projects")
        page.set_viewport_size({"width": 1440, "height": 900})
        goto("/projects/" + project["id"], "Failure drill")
        capture("project-details", True)
        goto("/deployments")
        page.locator('a[href^="/deployments/"]').first.wait_for()
        page.get_by_label("Filter by status").select_option("SUCCESS")
        expect(page.locator("tbody tr").first).to_contain_text("success", ignore_case=True)
        page.get_by_label("Filter by status").select_option("")
        capture("deployment-history")
        runs = get("/deployments?project_id=" + project["id"])
        for state, filename in [("SUCCESS","deployment-success"), ("FAILED","deployment-failed"), ("ROLLED_BACK","rollback")]:
            item = next((d for d in runs if d["status"] == state and not d["rollback_id"]), None)
            if not item:
                item = next((d for d in runs if d["status"] == state), None)
            if item:
                goto("/deployments/" + item["id"], "Release details")
                page.locator("pre").first.wait_for()
                capture(filename, True)
                if state == "SUCCESS":
                    page.get_by_label("Search logs").fill("digest")
                    expect(page.locator("pre").first).to_contain_text("digest")
                    page.get_by_label("Search logs").fill("")
                    page.locator("pre").first.scroll_into_view_if_needed()
                    capture("deployment-logs")
                    if args.capture:
                        page.locator("section").filter(has_text="Image security scan").last.screenshot(path=OUT / "security-scan.png")
        goto("/monitoring", "Application health")
        page.get_by_text("healthy", exact=True).first.wait_for(timeout=15000)
        capture("monitoring", True)
    goto("/settings")
    page.get_by_text("GitHub", exact=False).first.wait_for()
    if config["connected"] and args.capture and args.github:
        account = page.get_by_text("Connected as ", exact=False).first
        account.wait_for()
        page.screenshot(path=OUT / "repository-connection.png", animations="disabled",
                        full_page=True, mask=[account], mask_color="#1e293b")
        print("OK GitHub connection (account hidden)")
    goto("/projects/new", "New project")
    page.locator("input[name=name]").fill("release-check")
    if args.github:
        repo = get("/repositories")[0]["full_name"].lower()
        page.locator("select[name=repository]").select_option(repo)
        branch = get("/repositories/" + repo + "/branches")[0]["name"]
        page.locator("select[name=branch]").select_option(branch)
        expect(page.get_by_role("button", name="Create project")).to_be_enabled()
    if args.github or not (OUT / "create-project.png").exists():
        capture("create-project", True)
    if args.github:
        page.get_by_role("button", name="Create project").click()
        page.wait_for_url(re.compile(r".*/projects/[0-9a-f-]{36}$"))
        expect(page.get_by_role("heading", name="release-check")).to_be_visible()
        assert any(p["name"] == "release-check" and p["repository"] == repo for p in get("/projects"))
        print("OK verified repository and branch, saved trusted project")
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url("**/login")
    assert context.request.get("/api/v1/projects").status == 401
    assert not errors, errors
    print("OK logout, authorization, no page errors")
    context.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
        run(browser)
        browser.close()
