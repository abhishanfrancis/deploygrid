"""Record one trusted onboarding or sample recovery exercise on the real console."""
import argparse
import os
from pathlib import Path
from time import monotonic

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv(".env", interpolate=False)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("part", choices=["onboard", "deliver"])
args = parser.parse_args()
base = "http://127.0.0.1:3000"
work = Path(".local/recording")
work.mkdir(parents=True, exist_ok=True)


def record(browser):
    session = browser.new_context(base_url=base, viewport={"width": 1440, "height": 900},
                                  record_video_dir=work, record_video_size={"width": 1440, "height": 900})
    # Log in before opening the recorded page so the password is never on screen.
    response = session.request.post("/api/v1/auth/login", data={
        "username": os.getenv("DEPLOYGRID_USERNAME", "admin"), "password": os.environ["DEPLOYGRID_PASSWORD"]
    })
    assert response.ok
    page = session.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    page.set_default_timeout(30000)
    video = page.video

    def get(endpoint):
        reply = session.request.get("/api/v1" + endpoint)
        assert reply.ok, (endpoint, reply.status)
        return reply.json()

    def click(label):
        button = page.get_by_role("button", name=label, exact=True)
        button.hover()
        page.wait_for_timeout(650)
        button.click()

    def delivery(key, broken=False):
        page.goto("/projects/" + key)
        page.wait_for_timeout(1850)
        with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/deploy")) as ev:
            click("Failure drill" if broken else "Deploy")
        assert ev.value.status == 202
        run = ev.value.json()["id"]
        page.wait_for_url("**/deployments/" + run)
        page.get_by_text("Release details", exact=True).wait_for()
        end = monotonic() + 300
        stages = []
        while monotonic() < end:
            result = get("/deployments/" + run)
            if result["status"] not in stages:
                print(result["status"], flush=True)
                stages.append(result["status"])
            if result["completed_at"]:
                break
            if monotonic() > end - 290:
                page.locator("pre").first.scroll_into_view_if_needed()
            page.wait_for_timeout(1400)
        print(result["duration_seconds"], result["status"], flush=True)
        assert result["status"] == ("ROLLED_BACK" if broken else "SUCCESS")
        page.wait_for_timeout(5500)
        page.mouse.wheel(0, -1200)
        page.wait_for_timeout(3200)
        page.goto("/monitoring")
        page.get_by_text("healthy", exact=True).first.wait_for()
        current = next(item for item in get("/monitoring") if item["project_id"] == key)
        assert current["url"].startswith("http://127.0.0.1:")
        page.wait_for_timeout(2300)
        page.goto(current["url"] + "/version")
        page.wait_for_timeout(2200)
        return result

    if args.part == "onboard":
        assert not get("/projects"), "Use a fresh operator-owned database for onboarding"
        assert get("/settings")["connected"]
        repo = get("/repositories")[0]["full_name"].lower()
        branch = get("/repositories/" + repo + "/branches")[0]["name"]
        page.goto("/projects/new")
        repo_input = page.locator('select[name="repository"]')
        repo_input.hover()
        page.wait_for_timeout(1350)
        repo_input.select_option(repo)
        page.wait_for_timeout(1200)
        page.locator("select[name=branch]").select_option(branch)
        page.wait_for_timeout(1000)
        page.locator("input[name=name]").press_sequentially("release-check", delay=95)
        page.wait_for_timeout(1100)
        click("Create project")
        page.get_by_role("heading", name="release-check", exact=True).wait_for()
        page.wait_for_timeout(2300)
        assert get("/projects")[0]["repository"] == repo
    else:
        assert os.getenv("DEPLOYGRID_LOCAL_SAMPLE") == "true"
        sample = next(item for item in get("/projects") if item["repository"] == "local/sample-app")
        page.goto("/dashboard")
        page.get_by_text("Recent deployments", exact=True).wait_for()
        page.wait_for_timeout(1700)
        release = delivery(sample["id"])
        recovery = delivery(sample["id"], broken=True)
        assert recovery["rollback_id"] == release["id"]
        assert session.request.get(page.url).json()["commit"] == release["sha"]
        page.goto("/deployments/" + recovery["id"])
        page.locator("pre").first.wait_for()
        page.locator("pre").first.scroll_into_view_if_needed()
        page.wait_for_timeout(3400)
        page.mouse.wheel(0, -1600)
        page.wait_for_timeout(2800)
    page.close()
    session.request.post("/api/v1/auth/logout", data={})
    session.close()
    video.save_as(work / (args.part + ".webm"))
    print("Recorded", args.part)


with sync_playwright() as driver:
    browser = driver.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
    record(browser)
    browser.close()
