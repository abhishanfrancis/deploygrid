"use client";
import Link from "next/link";
import { RefreshCw } from "lucide-react";
import {
  Title,
  Panel,
  Pending,
  ErrorText,
  Fields,
  NewProject,
} from "@/components/common";
import { Button } from "@/components/button";
import { type Settings, useResource } from "@/lib/api";

export default function SettingsPage() {
  const { data, error, refetch, isFetching } =
    useResource<Settings>("/settings");
  if (!data) return <Pending error={error} retry={refetch} />;
  return (
    <>
      <Title
        title="Settings"
        description="Current workspace configuration from the API server."
      >
        <Button
          variant="outline"
          disabled={isFetching}
          onClick={() => refetch()}
        >
          <RefreshCw />
          Refresh
        </Button>
        <NewProject />
      </Title>
      <ErrorText error={error || data.error} />
      <Panel
        title="GitHub connection"
        action={<Link href="/docs">Setup guide</Link>}
      >
        <Fields
          data={{
            Account: data.connected
              ? "Connected as " + data.login
              : "Disconnected",
            "Trusted repositories":
              data.trusted_repos.join(", ") || "None configured",
            "Allowed branches":
              data.trusted_branches.join(", ") || "None configured",
            Workflow: data.workflow,
          }}
        />
        <p className="p-5">
          Set DEPLOYGRID_GITHUB_TOKEN and DEPLOYGRID_REPOS on the API server,
          then restart it to change access.
        </p>
      </Panel>
      {Object.entries(data.sync_errors).map(([id, issue]) => (
        <ErrorText key={id} error={issue} />
      ))}
      <Panel title="Deployment policy">
        <Fields
          data={{
            Cluster: "Local Kubernetes (Kind)",
            Environments: "Development, staging and production",
            Production: data.allow_production
              ? "Manual approval required"
              : "Disabled",
            "Security checks": "Trivy source and image scans in GitHub Actions",
            Recovery: "Restore the last healthy version after a failed rollout",
          }}
        />
      </Panel>
    </>
  );
}
