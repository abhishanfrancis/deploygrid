# DeployGrid API reference

Use `/api/v1` on the web origin or `http://127.0.0.1:8000/api/v1` on the API host. The running service exposes [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). The examples below use PowerShell with the API bound to loopback. Use a single API process per workspace.

## Sign in and inspect access

`GET /health` and `POST /auth/login` are public. Other routes below require an active session. Send JSON for writes. Browser clients should use the same-origin web proxy and include cookies. Keep the password out of shell history.

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$credentials = Get-Credential -UserName admin -Message "DeployGrid workspace sign-in"
$body = @{ username = $credentials.UserName; password = $credentials.GetNetworkCredential().Password } | ConvertTo-Json
Invoke-RestMethod "$api/auth/login" -Method Post -ContentType application/json -Body $body -SessionVariable workspace
Remove-Variable body, credentials
Invoke-RestMethod "$api/auth/me" -WebSession $workspace
Invoke-RestMethod "$api/settings" -WebSession $workspace
```

The default username produces `{"username":"admin"}` on successful login. The response sets an eight-hour `deploygrid_session` cookie. An API restart invalidates in-memory sessions.

| Method and path | Response |
| --- | --- |
| GET /health | `{"status":"ok"}` checks the API process. |
| POST /auth/login | Send `username` and `password`. Returns the username. |
| GET /auth/me | Current workspace username. |
| POST /auth/logout | Send `{}`. Revokes this session and clears the cookie. |
| GET /settings | GitHub connection, login, allowlists, workflow, production policy and project sync errors. Inspect `connected` and `error` even on HTTP 200. |
| GET /repositories | Allowlisted repositories readable with the server token. Each includes `full_name` and `private`. |
| GET /repositories/{owner}/{repo}/branches | Accessible allowed branches with `name`, `sha` and commit `message`. Missing branches are omitted. |

## Projects

A project binds one repository, branch and environment to a Kind namespace. Discover the exact repository and branch through the endpoints above. Use an onboarded repository with the release workflow for this example. The bundled local sample has its own bootstrap script and reserved repository name.

```powershell
$project = @{
  name = "sample-dev"
  repository = "owner/repository"
  branch = "main"
  dockerfile = "examples/sample-app/Dockerfile"
  port = 8000
  health_path = "/health"
  environment = "development"
  target = "kind"
  auto_deploy = $false
}
$created = Invoke-RestMethod "$api/projects" -Method Post -ContentType application/json -Body ($project | ConvertTo-Json) -WebSession $workspace
Invoke-RestMethod "$api/projects/$($created.id)" -WebSession $workspace
```

Only `name`, `repository` and `branch` are required. The optional fields above show their defaults. Names must be unique and contain 1–63 characters. Supply a repository-relative Dockerfile, a port from 1 to 65535, and an absolute HTTP probe path. Use `development`, `staging` or `production` as the environment. Production requires server authorization and manual confirmation.

| Method and path | Behavior |
| --- | --- |
| GET /projects | Newest first. Includes `id`, `created_at`, `latest_status` and `last_deployed_at`. |
| POST /projects | Validates the allowed GitHub branch and returns the project with HTTP 201. |
| GET /projects/{id} | One project's configuration and latest state. |
| PATCH /projects/{id} | Accepts a subset of creation fields. Repository and environment become fixed after the first deployment record. |
| DELETE /projects/{id} | HTTP 204. Removes metadata, deployment history and the preview tunnel. The operator retains the Kubernetes resources and registry images. |
| POST /projects/{id}/deploy | HTTP 202 with a deployment. Send `{}` for a normal release or `{"broken":true}` for a controlled readiness failure outside production. |

Active deployments block project updates, deletion and parallel deployments for that project. Use a distinct project for each environment. The server refuses automatic production delivery and production readiness drills. Send `{"confirm_production":true}` on each authorized production deploy or rollback request.

## Deployments and rollback

The following request starts a real deployment using the selected project's configured route. The server can persist an immediate dispatch failure as a terminal deployment, so inspect `status` even on HTTP 202.

```powershell
$run = Invoke-RestMethod "$api/projects/$($created.id)/deploy" -Method Post -ContentType application/json -Body '{}' -WebSession $workspace
Invoke-RestMethod "$api/deployments/$($run.id)" -WebSession $workspace
Invoke-RestMethod "$api/deployments/$($run.id)/logs" -WebSession $workspace
```

| Method and path | Behavior |
| --- | --- |
| GET /deployments | Newest first. Optional `project_id`, `limit` (default 200, range 1–500) and zero-based `offset`. |
| GET /deployments/{id} | The source snapshot, stage states, timing, scan, image, digest, URLs, error and rollback reference. |
| POST /deployments/{id}/cancel | Send `{}`. HTTP 202 records local cancellation and requests cancellation of a correlated Actions run where applicable. Check GitHub for its final conclusion. Active cluster mutations and finished records reject cancellation. |
| POST /deployments/{id}/rollback | Select a previous `SUCCESS` deployment. HTTP 202 creates a new restoration attempt linked to the selected ID. The worker uses the saved release digest and configuration. |
| GET /deployments/{id}/logs | Returns `logs` for the deployment journal and available completed Actions output, `runtime` for the current workload, and a `notice` describing availability. |
| GET /monitoring | Per-project health, replicas, ready count, current pod restart counts, CPU, memory and preview URL. Values can be null when unavailable. |

Poll deployment detail every five seconds until `SUCCESS`, `FAILED`, `CANCELLED` or `ROLLED_BACK`. A successful automatic restoration records `ROLLED_BACK` on the failed attempt. Its `digest` belongs to the attempted release. Follow `rollback_id` for the restored release. A successful manual restoration creates a `SUCCESS` row with `rollback_id` pointing to its source. Inspect current availability through monitoring because loopback URLs can change. Times use UTC and durations use seconds.

## Audit history and errors

`GET /audit?limit=100&offset=0` lists the newest successful API writes first. The default page size is 100 and the maximum is 500. Each entry includes `id`, `actor`, `action`, `resource_id`, `status` and `timestamp`. The action uses the HTTP method and route template. The resource ID identifies the route key and contains the new project UUID at creation and is null for login and logout. HTTP 202 means the API accepted the request. Check deployment history for the outcome. Events survive project deletion.

```powershell
Invoke-RestMethod "$api/audit?limit=10" -WebSession $workspace
Invoke-RestMethod "$api/auth/logout" -Method Post -ContentType application/json -Body '{}' -WebSession $workspace
```

Application errors use a string `detail`, for example `{"detail":"Project not found."}`.

| HTTP status | Operator action |
| --- | --- |
| 401 | Sign in again or check the workspace credentials. |
| 403 | Check the request origin, repository and branch allowlists, sample mode or production policy. |
| 404 | Verify the project, deployment, branch or workflow exists and is accessible. |
| 409 | Resolve duplicate names, active runs, locked configuration or ineligible rollback selections. |
| 415 / 422 | Check the JSON media type, body, pagination and configured workflow inputs. |
| 429 | Wait for the login failure window to clear. |
| 502 / 503 | Check server-side GitHub credentials, permissions, connectivity and API limits. |

See [security controls](security.md) and [the API implementation](../apps/api/grid/app.py).
