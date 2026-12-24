# Interview kit

## CV description

Built DeployGrid, a single-operator deployment console for testing, scanning, releasing and restoring containerized applications on Kubernetes. Implemented a GitHub Actions and GHCR delivery path and independently verified the Docker, Trivy and Kind release path on a local workstation.

### Evidence-backed CV bullets

- Delivered a FastAPI application by immutable image digest to Kind in 15.32 s in a cached local run. Validated the running revision over HTTP.
- Reproduced three real HTTP 503 readiness failures on Kind. Verified the restored workload in all three cases, with measured decision-to-verification times from 0.67 to 3.56 seconds.
- Integrated Trivy before image publication and resolved four high-severity Alpine findings during development. Final sample scan had zero high or critical findings.
- Verified 56 automated Python tests and exercised admin login, authorized GitHub repository selection, project creation, deployment controls and mobile navigation in Playwright.
- Validated Terraform for Azure Container Apps and measured authenticated project-list latency at 5.51 ms P95 over 100 sequential loopback requests.

## Case study

**Problem.** A developer needs to know which image actually reached a service and whether it can be restored when a probe fails. A registry tag and a successful build alone cannot answer either question.

**Architecture.** A server-side credential connects a Next.js and FastAPI console to GitHub. The local worker checks run identity and immutable scan metadata, applies one restricted Kubernetes template per project and records the result in SQLite. The dedicated exercise uses the same rollout implementation with local publication.

**Challenge.** A Docker Desktop daemon could not publish to the workstation registry over its own loopback interface. Shipping the scanned image to the cluster node and publishing over Kind's private network fixed the issue. This removed a host networking dependency. The local path requires trusted Docker access, so it is opt-in and limited to a reviewed sample. Connected source executes on GitHub-hosted runners.

**Results.** Of seven benchmark attempts, one failed during publication, two deployed healthy builds, two deliberately failed readiness and recovered, and two restored a selected digest. The restored workload returned the earlier commit from its version endpoint. The Kubernetes digest matched the verified history.

**Next iteration.** Verify private Actions and GHCR end to end. Add artifact signing, identity-bound approvals and a worker lease before expanding beyond a single operator. The Azure module can be evaluated separately within an approved budget.

## Five-minute interview demo

| Time | Action | Evidence to point out |
|---|---|---|
| 0:00 | Sign in on loopback. Show Settings and the project form. | Repository allowlist, server-side identity, branch head and environment. |
| 0:40 | Open the release workflow, then open the sample project. | Explain where GitHub tests, Trivy and GHCR would run. State whether hosted delivery has been verified. |
| 1:15 | Select Deploy on the trusted local project. | Follow Test through Publish, identify the exact SHA and digest, open the scan report. |
| 2:00 | In Monitoring open the loopback preview. | Confirm ready replicas, HTTP health and `/version`. Explain missing utilization when Metrics Server is absent. |
| 2:30 | Start a Failure drill. | Watch the new pod fail HTTP 503 while the old replica remains ready. Show the journal's rollback decision and verification. |
| 3:35 | Compare the original commit with the restored version. | Navigate to a successful release and explain explicit restoration. Distinguish the failed candidate's digest from the live digest. |
| 4:15 | Show the Terraform inputs, resource limits and validation result. | Explain approval, registry pull access, scaling to zero and cleanup. End with the measured delivery breakdown. |

[Original captures](../README.md#screenshots) · [Benchmarks](benchmarks.md) · [Setup](local-setup.md)

Watch the [64-second browser demonstration](assets/demos/deployment-demo.mp4). The [extended record](benchmarks.md#separate-recording-run) covers ten attempts with three deliberate readiness failures and three manual restorations.
