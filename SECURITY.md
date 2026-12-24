# Reporting a security issue

Use private vulnerability reporting in the repository when available or contact the maintainer through a verified private channel. Include the affected revision, reproduction steps using the bundled sample, expected control, observed impact and any relevant redacted messages. Keep live credentials, raw logs, database records and kubeconfig files private.

An operator who suspects disclosure should stop new dispatches, rotate affected credentials, sign out or restart the API to clear sessions and inspect Actions history and package access. Record the verified digest and cluster events before recovery. Review [security boundaries](docs/security.md) before connecting a repository.
