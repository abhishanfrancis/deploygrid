# Verification record

## Automated checks

Use a disposable workspace for delivery drills. The UI and sample tests mutate that workspace. The GitHub onboarding option saves a new project on the local server. Keep the GitHub token on the server. Browser checks read the workspace username and password from the ignored root configuration.

```powershell
.venv/Scripts/python -m pytest -q apps/api/tests examples/sample-app tests/test_policy.py
pnpm --dir apps/web typecheck
pnpm --dir apps/web build
.venv/Scripts/python -m pip install -r tests/e2e/requirements.txt
.venv/Scripts/python -m playwright install chromium
.venv/Scripts/python tests/e2e/browser.py
```

Run the browser check after starting both servers and deploying a healthy sample. With the local checkout trusted and local mode enabled you can test these release actions independently:

```powershell
.venv/Scripts/python tests/e2e/browser.py --release --capture
.venv/Scripts/python tests/e2e/browser.py --drill --capture
.venv/Scripts/python tests/e2e/browser.py --restore
```

Use `BROWSER_CHANNEL=msedge` for the installed Edge browser on Windows. Set `WEB_ORIGIN` only to a trusted loopback server. The screenshot directory contains captures of the real console. For `--github --capture` use a fresh scratch SQLite path and a single authorized repository and branch. It creates a project called `release-check` with automatic delivery off. Use the test only once on an empty test database. [Browser runner](../tests/e2e/browser.py)

| Check | Result and scope |
|---|---|
| Pytest | 57 passed, 0 failed in the final combined run. One Starlette TestClient dependency deprecation warning. |
| UI | Next production build and TypeScript passed. Playwright in headless Edge verified authorization, invalid login, navigation, mobile menu, status filtering, rollout polling, logs, monitoring, release creation, manual digest restoration, drill and logout. |
| GitHub | Real account check, public repository metadata, branch selection and project persistence passed with the public actions/checkout repository in an isolated workspace. Its repository and branch were read only. Automated tests used mocked HTTP responses. Live push adoption, job polling, log retrieval and artifact download subsequently passed. The token denied manual dispatch with HTTP 403 and cancellation remains externally unverified. |
| Docker | The bundled sample built and the standalone Compose service became healthy. A local private registry accepted the image and the Kind node pulled the returned digest. |
| Trivy | Source secret checks passed. Scanning the original Alpine base reported 4 high findings. The Dockerfile upgrades Alpine packages. The final sample scan reported 0 critical, 0 high, 5 medium and 1 low. An Alpine end-of-life metadata warning limits lifecycle conclusions. High and critical block publication by default. |
| Kind | Kubernetes accepted the workload template. Ready 1/1, live health and version checks passed. Three injected readiness failures returned 503 and all three restored a previously verified deployment. The final live digest matched the SQLite success record. |
| Actions | actionlint 1.7.12 passed both workflows. GitHub release commit references and Linux Trivy archive SHA-256 were cross-checked. Gitleaks scanned the first 11 commits. Local and GitHub HEAD matched after the public push. [Workflow runs](https://github.com/abhishanfrancis/deploygrid/actions) track hosted delivery. |
| Terraform | Formatting, backend-disabled init and validation passed with the locked AzureRM provider. No Azure plan, apply, destroy or billable resources. |

The original 56-test suite took 12.34 seconds. The expanded 57-test suite passed in 13.88 seconds after adding the development probe. The production frontend dependency audit returned no known advisories. The Trivy filesystem secret scan returned zero findings within its source scope. Terraform used the provider lock under infrastructure/terraform. The cluster had no registered resource metrics API.

## Regression evidence

The first local deployment failed before Kubernetes during publication. Docker Desktop attempted to push through its own loopback. The corrected worker streams the scanned image to the node and publishes over the private Docker network. The failed row remains visible.

The first manual restore succeeded but a Playwright health request used an expired preview port. The regression test now covers cache invalidation on a new release or status. The browser check re-queries monitoring for an interrupted forward, then checks the real commit. A backend test also caught local dispatch returning 409 instead of 403 with sample mode disabled. An explicit opt-in check fixed the behavior.

## Independent verification

Copy the actual namespace, verified digest and commit from the release view.

```powershell
kubectl --context kind-deploygrid -n <namespace> get deployment/app -o jsonpath='{.spec.template.spec.containers[0].image}'
kubectl --context kind-deploygrid -n <namespace> get pods -o wide
kubectl --context kind-deploygrid -n <namespace> get events --sort-by=.metadata.creationTimestamp
Invoke-RestMethod '<current-loopback-url>/health'
Invoke-RestMethod '<current-loopback-url>/version'
```

Confirm the release journal captured readiness failure, the prior digest, the second verification and the restored version. A rollback success records a failed candidate. Source, workflow and credentials are not replayed. [Measurements](benchmarks.md) · [Evidence gallery](../README.md#screenshots)


## Live screen recording

[64-second console recording](assets/demos/deployment-demo.mp4) · [Playwright capture source](../tests/e2e/record.py)

Two recordings share the same production frontend. The first selected the public GitHub repository in a new local database, resolved main and created a local project with auto-deployment off. The second recorded the actual bundled sample build, Kind rollout, event logs, application revision and failure drill in the main development workspace. GitHub repository onboarding uses metadata only. No code from the public repository entered the local build. The browser accepted each confirmation, waited for terminal states and verified the restored commit.

On Windows, set BROWSER_CHANNEL to msedge. Use a separate fresh database with one authorized read-only repository for onboarding. Restart the API against the trusted local workspace with a healthy sample for delivery. Run python tests/e2e/record.py onboard and python tests/e2e/record.py deliver against the corresponding workspaces. Use a local Playwright browser installation with FFmpeg support. The two WebM recordings are under the ignored .local/recording directory. The published H.264 MP4 concatenates the sessions at 1.2× and 2.75× speed respectively, with no audio.


The authenticated console restored the last verified release again after recording. Playwright checked readiness, the serving commit, status filtering, logs, mobile navigation, logout and browser errors. This run passed in the application with a measured 1.74-second rollout. The separate Playwright journey took longer because it also traversed the rest of the workspace.


## Hosted recovery

The development workspace allowlisted [abhishanfrancis/deploygrid](https://github.com/abhishanfrancis/deploygrid) and `feat/deploygrid-mvp`. Push delivery was enabled before each build. GitHub Actions ran the tests, source scan, container build, image scan and publication. The local worker downloaded the release from the matching run, checked its identity and digest, and connected to Kind privately.

| Hosted run | Worker result | End-to-end seconds | Evidence |
|---|---|---:|---|
| [7326bc2](https://github.com/abhishanfrancis/deploygrid/actions/runs/51674453194) | Failed | 56.53 | GHCR denied the first manifest push following login. The worker recorded the failure before cluster mutation. |
| [ebfdd68](https://github.com/abhishanfrancis/deploygrid/actions/runs/51674853752) | Success | 104.52 | Added repository and revision OCI labels. Tests, Trivy, image publication, rollout and HTTP checks passed on retry. |
| [17eb7dc](https://github.com/abhishanfrancis/deploygrid/actions/runs/51735843813) | Rolled back | 100.18 | Build and publication succeeded. The readiness check returned HTTP 503. Automatic restoration reverified the previous digest. |

Elapsed time runs from GitHub workflow creation to the final local state and includes polling. Recovery finished **0.66 seconds** after the rollback decision. Readiness timeout and failure detection precede that interval. Platform checks passed for both hosted images. The two reports each contained zero critical, zero high, five medium and one low finding. One readiness drill verified recovery in the connected path. These three delivery outcomes are separate from the earlier [local benchmark](benchmarks.md).

- Healthy version `ebfdd68e7b8d29565c3eaeaa14da58d67b774000` used `sha256:00f2dab9c1ba75abc15f91beee42e5ddf68c88cc67d20bb513f93decc8aa1412`.
- Candidate `17eb7dc7c751fb19d733cc8f7d90ca4b70017207` used `sha256:039df0a5d2713940c8b5fc01d1a89a9afe0eb40506c8336351b418e27a91119a`.
- The worker accepted the Actions image and scan, then applied the candidate to the development namespace. The Kubernetes pod event recorded HTTP 503. The Deployment returned to its prior digest and 1/1 ready. An independent `/health` request succeeded and `/version` returned the prior commit. The operator reset the development probe to `/health`.

![Connected release and published container digest](assets/screenshots/github-success.png)

![Rejected candidate and verified rollback reference](assets/screenshots/github-recovery.png)

### Reproducing a development recovery drill

Use a dedicated bundled sample project with a healthy verified digest, automatic push delivery and no other pending changes. Record the current health path. Set that project's path to `/health/drill` before a reviewed development release. This endpoint deliberately returns 503 in development. Confirm the new candidate fails readiness, inspect the pod event and confirm the earlier version is live. Restore the original probe after the run finishes. The first failed release of an empty project has no verified fallback.

For a manually dispatched drill supply a token with repository-scoped Actions write permission. The hosted run can succeed even when the worker reports ROLLED_BACK. The worker alone verifies cluster readiness.
