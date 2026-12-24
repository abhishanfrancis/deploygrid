# Run DeployGrid locally

Use a trusted Git checkout in a private directory outside cloud synchronization. Open PowerShell in the repository root. Use Python 3.11, Node 24, pnpm 11.25.0, Git, Docker Desktop in Linux container mode, kubectl, Kind and Trivy. Terraform is optional for local delivery. The examples assume Windows and a single-node cluster. Linux users can substitute `.venv/bin/python` for `.venv/Scripts/python`. Keep one API process per database.

## Prepare

Given a published private copy with appropriate access, clone it with `git clone --branch feat/deploygrid-mvp https://github.com/OWNER/deploygrid.git`, then `cd deploygrid`. The delivered local checkout already contains Git history. Inspect it with `git status -sb`. A ZIP without Git history needs a local Git commit before delivery.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r apps/api/requirements.txt
pnpm --dir apps/web install --frozen-lockfile
.venv/Scripts/python scripts/configure.py --local-sample
docker version
kubectl version --client
trivy --version
kind get clusters
```

Run the configuration helper once. It generates a random admin password in the ignored root `.env`. If you already have a configuration, set `DEPLOYGRID_LOCAL_SAMPLE=true` there for this exercise. Keep this permission restricted to the trusted bundled checkout. The server reads `.env` at startup. Existing process variables take precedence. Review [all variables](../README.md#configuration) and [the trust policy](security.md). Do not place any API secrets in the frontend directory.

With `deploygrid` absent from the cluster list, initialize the dedicated cluster once. If it exists, inspect the context and confirm this is your private test cluster before proceeding.

```powershell
kind create cluster --name deploygrid --config infrastructure/kubernetes/kind.yaml
kubectl --context kind-deploygrid get nodes
```

You can check the standalone sample separately with `docker compose up -d --build --wait sample` and `Invoke-RestMethod http://127.0.0.1:8088/health`. The Compose service and the workload in Kind have different addresses.

## Start the control plane

In a terminal at the repository root run:

```powershell
.venv/Scripts/python -m uvicorn grid.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

SQLite initializes automatically. The API starts a single worker. Leave this process running. In another terminal at the root:

```powershell
pnpm --dir apps/web build
pnpm --dir apps/web start --hostname 127.0.0.1 --port 3000
```

The Next.js proxy uses http://127.0.0.1:8000 by default. Set `API_ORIGIN` before building if that address changes. For frontend changes, use `pnpm --dir apps/web dev --hostname 127.0.0.1` after stopping your production web process. Visit [the console](http://127.0.0.1:3000/login) and use the credentials in your local configuration.

## Deploy the included sample

With the API running and the sample and scan policy committed, open a third terminal at the same root. Ensure Trivy is on PATH. This checkout also supports an ignored Windows install at `.tools/trivy/trivy.exe`.

```powershell
.venv/Scripts/python -m scripts.local_release
```

This registers `sample-app` once. It runs tests, scans sample source, builds the Docker image, checks the Trivy policy, imports the scanned image into the Kind node, pushes it to a local Docker Distribution registry on the private Kind network and pre-pulls by digest. The namespace and workload are created automatically. Use the **Monitoring** page to get a current loopback URL. The CLI owns a temporary port forward while it runs. Open Monitoring to establish an API-owned forward after the CLI exits.

Check `/health` for `{"status":"ok"}` and `/version` for the recorded commit. From the project view, choose **Deploy** to repeat the path. Use **Failure drill** only after a healthy release exists, or run `.venv/Scripts/python -m scripts.local_release --broken`. Read the verification and restoration messages in the release journal. Confirm the prior version is active through Monitoring. Keep API restarts and concurrent CLI mutations away from active rollouts.

The workstation needs access to the Kind Docker network. This method expects the node `deploygrid-control-plane` and reserves `kind-registry`. The first release can create a registry with no public port. The node pre-pulls via private HTTP. Local images require a repeat release if that node cache is lost. Enable local builds only while exercising the bundled sample. Trusted remote projects use [Actions and GHCR](github-onboarding.md).

See [Kind access and image pull setup](../infrastructure/kubernetes/README.md), [testing](testing.md) and [troubleshooting](troubleshooting.md).
