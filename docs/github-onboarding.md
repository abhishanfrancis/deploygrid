# Connect a GitHub repository

The private target for this project is `deploygrid`. Live read access was checked with GitHub. Hosted delivery still needs a private repository, workflow permissions and package pull access. This guide also works for a trusted fork with a different owner. Keep the demonstration within your preapproved free spending allowance.

## Prepare the repository

1. Use an empty private repository with no generated initial commit. The local branch is `feat/deploygrid-mvp`. Review `git log --oneline`, `git status -sb`, staged secrets and `git remote -v`. With a verified owner, authorized Git credentials and an empty destination, run the following in PowerShell. Use a Git identity with permission to write workflow files. The initial branch must become the default branch so manual workflow dispatch is available.

```powershell
git remote add origin https://github.com/OWNER/deploygrid.git
git push -u origin feat/deploygrid-mvp
```

2. Review [deploygrid.yml](../.github/workflows/deploygrid.yml), [checks.yml](../.github/workflows/checks.yml), [the sample](../examples/sample-app) and [scan.py](../scripts/scan.py). Enable GitHub Actions for this repository. The deploy job needs contents read and packages write to create its own GHCR package. Check any existing package's repository access. Keep credentials out of the checkout.
3. Review who can update the trusted branches. Require review for Dockerfiles, workflows, sample code, scripts and dependencies before enabling push-based deploys. Only workflows reviewed by the operator should execute on the deployment branch.
4. On the API host create a repository-scoped token with read access to metadata and contents, and Actions read/write for run lookup, dispatch and cancellation. Store it in `DEPLOYGRID_GITHUB_TOKEN` through private local configuration. Set `DEPLOYGRID_REPOS=owner/deploygrid`, `DEPLOYGRID_BRANCHES=feat/deploygrid-mvp` and `DEPLOYGRID_WORKFLOW=deploygrid.yml`. An empty token in the example disables the PAT fallback. Restart the API, sign in and check Settings. A connected account alone does not prove dispatch access.
5. Open **New project**, select your repository, choose the trusted branch and check the displayed head. Use `examples/sample-app/Dockerfile`, port `8000`, probe `/health`, development and Kind. Manual dispatch is the first verification. Set up [GHCR access](../infrastructure/kubernetes/README.md) with a separate read-only package credential before verifying a private image.
6. Choose **Deploy**. Watch the run URL, SHA and job steps. Compare the published digest with the rollout log. Verify the sample via Monitoring and `/version`. Only after success, run a **Failure drill** on development. The worker checks readiness and restores the prior immutable reference.

## Automatic delivery

Enable auto-deploy on a nonproduction project. Set these GitHub **repository variables** using the reviewed repository settings. The worker adopts new matching pushes after the project begins watching. Choosing a branch alone leaves automatic publishing disabled.

| Variable | Example | Purpose |
|---|---|---|
| DEPLOYGRID_AUTO | true | Run the release job on eligible pushes |
| DEPLOYGRID_BRANCH | feat/deploygrid-mvp | Match the allowed branch exactly |
| DEPLOYGRID_ENVIRONMENT | development | Must match the project |
| DEPLOYGRID_DOCKERFILE | examples/sample-app/Dockerfile | Must match the reviewed source path |
| DEPLOYGRID_BLOCK_AT | high | Reject high and critical image findings |

Push path filters include the bundled example, scan policy and release workflow. Update those paths and the **Test** step to onboard a different service. Keep the input names, root build context, step names, commit identity, scan policy and artifact contract. The sample runner expects the reviewed workflow to be on the default branch as well as the target ref. New pushes can supersede older heads. The worker inspects up to 30 matching recent runs per poll. It rejects mismatched branch, run identity, source revision, artifact, repository or release configuration. Each environment has a different project. Never share a writable branch with untrusted code.

## Run evidence

The workflow is responsible for building the exact checkout, testing, source secret scanning, scanning the image and publishing it to `ghcr.io/owner/repository`. It returns a short-lived release artifact. The reviewed local worker polls run metadata and verifies the release before deploying. Kubernetes credentials stay local. Publishing can succeed while the local machine is offline. Check logs and the run artifact before retrying. The cancellation action is available during the remote portion. A local cancellation can race with final publication.

See the [GitHub dispatch API](https://docs.github.com/en/rest/actions/workflows), [container package permissions](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) and [workflow trigger conditions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch).
