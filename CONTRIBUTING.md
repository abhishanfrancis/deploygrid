# Contributing

Work in a feature branch. Read [AGENTS.md](AGENTS.md), [local setup](docs/local-setup.md) and the [API reference](docs/api-reference.md). Keep build changes within the reviewed repository and never run a contributor's fork with registry write or cluster access.

1. Explain the user-visible change and any effect on the release schema or trust checks.
2. Run [the relevant checks](docs/testing.md) from the repository root. Include a regression test for a failure that current coverage misses.
3. Update the release contract, operator instructions and real captures when behavior changes.
4. Stage specific paths. Review the diff and secret scan before a conventional commit. Include the exact verification commands and any external gaps in the review description.

Keep application removal, cloud changes and destructive cleanup separate from ordinary review work. This repository currently has no selected distribution license.
