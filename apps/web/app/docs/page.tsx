import Link from "next/link";
import { ArrowRight, BookOpen } from "lucide-react";
import { PublicHeader } from "@/components/brand";
import { Button } from "@/components/button";
import "../workspace.css";

export default function Docs() {
  return (
    <>
      <PublicHeader />
      <main className="guide">
        <div className="eyebrow">
          <BookOpen size={15} /> Getting started
        </div>
        <h1>Deploy the sample app</h1>
        <p>
          Prepare a trusted repository, start a private Kubernetes cluster, and
          verify a release from your workspace. The local sample uses a FastAPI
          service on port 8000.
        </p>
        <h2>1. Configure GitHub</h2>
        <p>
          Keep the supplied <code>.github/workflows/deploygrid.yml</code> on the
          default branch and your release branch. Review its tests and scan
          policy before enabling Actions. Give the workflow permission to
          publish packages to GHCR. Configure read access to the published
          package for your cluster.
        </p>
        <p>
          In the API server’s environment, set <code>DEPLOYGRID_REPOS</code> to
          your trusted owner/repository names and{" "}
          <code>DEPLOYGRID_BRANCHES</code> to approved branches. Use
          comma-separated lists. Store a fine-grained token with repository
          contents read and Actions read/write access in{" "}
          <code>DEPLOYGRID_GITHUB_TOKEN</code>. Set a unique{" "}
          <code>DEPLOYGRID_PASSWORD</code> of at least 12 characters. Restart
          the API after changes.
        </p>
        <h2>2. Check infrastructure</h2>
        <p>
          Use the repository’s local setup guide to prepare Docker, Kind,
          kubectl and registry access on the API host. The API worker connects
          directly to your private cluster. Keep the worker running throughout
          verification.
        </p>
        <h2>3. Create a project</h2>
        <p>
          Sign in and open <Link href="/settings">Settings</Link> to check
          GitHub access. Choose <Link href="/projects/new">New project</Link>,
          select a repository and branch, and enter a project name. For the
          sample, use <code>examples/sample-app/Dockerfile</code>, port{" "}
          <code>8000</code> and <code>/health</code>. Choose development for the
          first run.
        </p>
        <h2>4. Verify the release</h2>
        <p>
          Open the project and choose Deploy. Confirm the branch and
          environment. Follow the tests, Trivy scans, image publication and
          rollout in Deployments. When verification passes, open the application
          URL on the machine running the worker.
        </p>
        <p>
          To enable pushes, set the GitHub repository variables{" "}
          <code>DEPLOYGRID_AUTO=true</code>, <code>DEPLOYGRID_BRANCH</code> and{" "}
          <code>DEPLOYGRID_ENVIRONMENT</code> to match the project. Enable
          auto-deploy on the project. Review the workflow’s push path filters
          and Dockerfile before pushing.
        </p>
        <h2>5. Test recovery</h2>
        <p>
          After a successful development release, choose Failure drill to deploy
          a version that fails readiness checks. Inspect the pipeline logs and
          check Monitoring for the restored workload. To select a version
          manually, open a successful deployment and choose Roll back to this
          version.
        </p>
        <Button asChild>
          <Link href="/dashboard">
            Open dashboard <ArrowRight />
          </Link>
        </Button>
      </main>
    </>
  );
}
