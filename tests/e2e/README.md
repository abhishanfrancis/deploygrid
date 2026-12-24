# Live browser suite

Run from the repository root against an operator-owned test workspace. Set the admin username and password locally in the ignored .env. Install the driver and Chromium as shown in [testing](../../docs/testing.md). The default run checks an invalid sign-in, signed-in navigation, responsive layout, selected deployment records and sign-out. It checks live health when the local sample exists.

Use one mutation option per invocation. `--release` builds and deploys the enabled sample, `--drill` deliberately fails readiness and checks automatic recovery, and `--restore` reapplies a known verified digest. `--github` creates a local project against the first authorized repository and branch with auto-deploy off. Use a fresh database for that case. `--capture` records the displayed application. Account masking covers the connection identity. Review the workspace before capture for sensitive repository or log text.
