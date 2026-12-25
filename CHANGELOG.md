# Changelog

## Verified public development release

- Published an owner-approved GitHub push through the tested Trivy policy and GHCR. Verified the digest and revision on Kind.
- Added a development-only failing probe and captured [automatic restoration](docs/testing.md#hosted-recovery) after a real HTTP 503.
- Added a live platform checks badge and documented how to trigger a reviewed sample release.

## Local MVP

- Added a FastAPI delivery service, single-admin authentication, trusted source policy, deployment history, health checks and release restoration in Kind.
- Added Docker builds, a trusted local sample path, Trivy gates, GitHub workflows for GHCR and Terraform for Azure Container Apps.
- Added the Next.js console, browser verification, operator guides and captured deployment evidence.
- Fixed publication on Docker Desktop by moving the push into the Kind network. Fixed stale monitoring URLs after loopback forwarding changes.
- See [verification](docs/testing.md) for connected service coverage.
