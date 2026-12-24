# DeployGrid security model

DeployGrid assumes a single trusted operator, a trusted checkout and a dedicated local Kind cluster. Anyone who controls the workspace account can trigger deployments, inspect private source metadata and logs, and delete project history. Keep the API and console on loopback. Treat access to this machine, Docker, kubeconfig, the project database and the workspace files as privileged.

## Workspace access

- Set a unique random `DEPLOYGRID_PASSWORD` of at least 12 characters. The API reads the password from its environment and compares credentials using constant-time comparison. Use OS access controls for the process environment and any local `.env` file.
- The browser receives an opaque HTTP-only, SameSite Strict cookie scoped to `/api/v1`. The server retains a fingerprint for up to eight hours. Logout revokes that session. Restarting the API invalidates all sessions. The workspace throttles logins after eight failures in a rolling minute. Restarting also clears this throttle.
- Keep `DEPLOYGRID_ORIGINS` limited to the exact web origins. The API rejects untrusted browser origins, cross-site writes and unsupported write media types. CLI clients can omit Origin and still need valid authentication. Use HTTPS and `DEPLOYGRID_SECURE_COOKIE=true` when using a TLS proxy.
- `DEPLOYGRID_ALLOW_PRODUCTION` defaults to false. Enabling it still requires explicit confirmation on each production deployment and restoration. Production disables automatic pushes and readiness drills. Every environment here runs on the configured local Kind cluster. This control offers no independent second-person authorization.

## GitHub access and CI

Use a short-lived fine-grained token restricted to the selected repositories. Grant **Contents read** for branch heads, **Actions write** for dispatch and cancellation, and repository metadata access. Enter the token only on the server through `DEPLOYGRID_GITHUB_TOKEN`. An explicitly empty value disables fallback to `GITHUB_PAT_TOKEN`. Use a different credential for registry pulls, with read-only package access. [GitHub branch permissions](https://docs.github.com/en/rest/branches/branches) · [Workflow permissions](https://docs.github.com/en/rest/actions/workflows)

List trusted repositories in `DEPLOYGRID_REPOS` and reviewed branches in `DEPLOYGRID_BRANCHES`. Protect those branches and require review of workflow, Dockerfile, dependencies, tests and policy changes. The trusted release workflow itself generates the metadata that authorizes a rollout. A malicious committer who controls that workflow can falsify its summary. There is no independent artifact signing or external attestation verification.

Connected builds run on GitHub-hosted runners. The release job reads contents and writes packages with the job token. Checkout disables credential persistence. Publication supplies the token through standard input and logs out on exit. The runner receives no local kubeconfig. Keep privileged self-hosted runners and cluster credentials out of pull request jobs. [Release workflow](../.github/workflows/deploygrid.yml) · [Pull request checks](../.github/workflows/checks.yml)

The worker verifies the run ID, branch, exact commit, repository, event, display title, workflow path and first-attempt number. It requires successful named steps and a single unexpired release artifact. It validates the expected image, immutable digest format, commit, Dockerfile, environment, drill flag and scan result before applying the workload. Automatic restoration checks that the previous connected source is still trusted. [GitHub boundary](../apps/api/grid/github.py) · [Worker](../apps/api/grid/worker.py)

## Scan policy

| Check | Hosted release | Local sample |
| --- | --- | --- |
| Secret scan | Trivy scans the checkout and skips `.git`. | Trivy scans `examples/sample-app`. |
| Vulnerability scan | Trivy examines the built Docker image before GHCR publication. | Trivy examines the built Docker image before local registry publication. |
| Blocking threshold | GitHub variable `DEPLOYGRID_BLOCK_AT`, default `high` | Server variable `DEPLOYGRID_BLOCK_AT`, default `high` |

The secret scanner exits with code 1 on findings. The image policy counts findings at the selected severity and higher. The default blocks high and critical findings. A missing report, missing results, missing artifact name or invalid threshold fails the policy. Release validation also requires a passing scan and zero critical findings. The worker trusts the publisher's policy result for other severities. Changing a threshold affects future scans. Rollback reuses the saved scan. [Policy code](../scripts/scan.py) · [Trivy exit codes](https://github.com/aquasecurity/trivy/blob/main/docs/guide/configuration/others.md)

The hosted secret scan follows tests and covers the checked-out files. It cannot protect credentials already committed to history. Keep secrets out of build inputs, test fixtures, commit messages and application output. Review any finding before sharing or publishing logs.

## Local execution and workload boundaries

- `DEPLOYGRID_LOCAL_SAMPLE=true` enables host-side commands for the reserved `local/sample-app` project. This path checks the expected Kind context, sample defaults, Git revision and sample/policy cleanliness. Only enable it in a checkout whose entire source tree and executable search path you trust. It invokes Docker, Trivy, Git and Python on the operator machine. Disable it after local demonstrations.
- The local registry uses plain HTTP on the Kind Docker network. Other workloads sharing that network can reach it. Use a dedicated development network and trust all connected containers. The local digest verifies image identity within this environment.
- The worker checks the Kind context name, builds the namespace from the project UUID and uses a fixed manifest. Verify the actual kubeconfig endpoint before enabling access. The context name alone cannot establish cluster identity. Limit the worker's permissions to the required namespace provisioning, workload, probe, metrics, log and forwarding operations. The operator owns cluster access and namespace cleanup.
- Each namespace enforces restricted pod security. The container runs as non-root with a read-only root filesystem, dropped capabilities, resource limits and runtime-default seccomp. The pod disables automatic service account token mounting. The service uses ClusterIP and local port forwarding binds to `127.0.0.1`. Network egress remains available. These controls assume trusted workloads. [Workload template](../infrastructure/kubernetes/workload.yaml)
- For private GHCR images, provision a read-only pull secret in each project namespace and configure only its name in `DEPLOYGRID_PULL_SECRET`. Protect local kubeconfig and registry credentials separately. The worker removes selected credential environment prefixes before launching child processes. Other inherited environment values, mounted files and host credentials can still be accessible to local tools.

## Operational evidence and incident response

The API masks configured credentials and common token, bearer, URL and private-key patterns in returned logs. Masking can miss transformed, fragmented or application-specific values. Docker, scanner and CI diagnostics can still appear in operator terminals and upstream logs. Restrict access to SQLite files, backups, terminal transcripts and screenshots. [GitHub secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use)

`GET /api/v1/audit` records successful API writes, including login and logout. The workspace username, route template, related project or deployment ID where available, HTTP status and time survive deletion of the related project. Request bodies, query strings and raw resource paths are excluded. Failed logins, background transitions and direct CLI actions fall outside this record. Audit inserts use a separate transaction and share the application database. A database administrator can modify them.

If a credential appears in logs or history, revoke and rotate it at its issuer, restrict access to affected records, review Actions runs and image digests, and restart the API with fresh credentials. If a release source becomes untrusted, disable automatic delivery, remove it from the allowlist and review running workloads. Obtain operator approval before deleting infrastructure or rewriting shared Git history.
