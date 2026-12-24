# Kind deployment access

Run `kind create cluster --name deploygrid --config infrastructure/kubernetes/kind.yaml` once on a dedicated local Docker host. The API server binds to loopback. The worker explicitly selects `kind-deploygrid` (override with `DEPLOYGRID_CONTEXT`, restricted to `kind-*`). Verify the context and server address before granting the worker access. Use a dedicated cluster and keep the admin kubeconfig outside Git. The worker needs permission to create project namespaces and manage deployments and services, read pods, events, usage and logs, and open port forwards. It never needs to read registry Secrets.

The API renders `workload.yaml` with a validated digest, port, probe and environment. Each project owns namespace `dg-` plus its UUID without hyphens. The namespace enforces the restricted Pod Security Standard. Images must use a numeric nonzero user, tolerate a read-only root filesystem with writable `/tmp`, and return 2xx at the health path. The only Service is a ClusterIP. The local worker runs a loopback port forward, and the monitoring page can reopen it after an API restart. URLs are temporary. Without a metrics server, CPU and memory are unavailable.

For a manual check use the namespace printed in the deployment log:

```sh
kubectl --context kind-deploygrid -n <namespace> rollout status deployment/app
kubectl --context kind-deploygrid -n <namespace> get deployment,service,pods
kubectl --context kind-deploygrid -n <namespace> port-forward --address 127.0.0.1 service/app 18080:80
```

Visit [the sample health endpoint](http://127.0.0.1:18080/health) in a second terminal or browser. For an intentional failure, the bundled local sample returns HTTP 503 when its fault flag is set. Other workloads receive a closed readiness port during the drill. With zero unavailable replicas permitted, the prior ready pod can continue serving. After a timeout the worker reapplies the last successful digest and reruns readiness and HTTP checks. Without a previous release it records failure. Diagnose the first rollout before retrying. Set `DEPLOYGRID_TIMEOUT_SECONDS` to 5–900 seconds (default 90, capped at 30 for a controlled failure).

## Private GHCR packages

Public packages require no pull credential. For a private package, create a separate [classic GitHub token](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) with only `read:packages` for an account with package read access. Authorize it for organization SSO if required. The dashboard token and GitHub Actions publishing token serve different purposes.

1. Create the DeployGrid project. Copy the project UUID from the project details URL or `GET /api/v1/projects`.
2. In the **API** environment set `DEPLOYGRID_PULL_SECRET=ghcr-pull` and restart the API. Only the secret name belongs there.
3. From the repository root, use a separate shell with the project virtual environment active. Supply the private token through a masked prompt or an environment injection tool. This PowerShell example requires version 7.

```powershell
$env:DEPLOYGRID_PULL_SECRET = "ghcr-pull"
$env:DEPLOYGRID_GHCR_USERNAME = Read-Host "GitHub username"
$env:DEPLOYGRID_GHCR_TOKEN = Read-Host "GHCR read-only token" -MaskInput
try {
    python -m infrastructure.kubernetes.configure_pull <project-uuid>
} finally {
    Remove-Item Env:DEPLOYGRID_GHCR_TOKEN
    Remove-Item Env:DEPLOYGRID_GHCR_USERNAME
}
```

Replace `<project-uuid>` before running the command. Set the same `DEPLOYGRID_CONTEXT` in this shell if overriding the Kind default. Repeat per project and when rotating the token. The helper creates the restricted namespace if missing and sends a `kubernetes.io/dockerconfigjson` Secret through standard input. It writes no manifest to disk. The Secret remains readable by cluster administrators and others with equivalent access. Keep the local cluster private. Revoke an obsolete token in GitHub once its replacement is verified.
