"""Install a namespace-local, read-only GHCR credential without a secret on argv."""

import argparse
import os
from base64 import b64encode
from json import dumps
from uuid import UUID

from apps.api.grid import cluster


def encode(value: str) -> str:
    return b64encode(value.encode("utf-8")).decode("ascii")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id", type=UUID, help="Project UUID from DeployGrid")
    args = parser.parse_args()
    ns = cluster.namespace({"id": str(args.project_id)})
    name = cluster.pull_secret()
    username = os.environ.pop("DEPLOYGRID_GHCR_USERNAME", "").strip()
    token = os.environ.pop("DEPLOYGRID_GHCR_TOKEN", "").strip()
    if not name or not username or not token:
        parser.error("Set DEPLOYGRID_PULL_SECRET, DEPLOYGRID_GHCR_USERNAME and DEPLOYGRID_GHCR_TOKEN.")
    auth = encode(f"{username}:{token}")
    config = dumps({"auths": {"ghcr.io": {"auth": auth}}})
    manifest = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"namespace": ns, "name": name},
        "type": "kubernetes.io/dockerconfigjson",
        "data": {".dockerconfigjson": encode(config)},
    }
    try:
        cluster.ensure_namespace(ns)
        cluster._kubectl(ns, "apply", "--server-side", "--field-manager=deploygrid", "-f", "-", data=manifest)
    except cluster.RolloutError as exc:
        parser.exit(1, str(exc) + "\n")
    print(f"Configured GHCR pull secret {name} in {ns}.")


if __name__ == "__main__":
    main()
