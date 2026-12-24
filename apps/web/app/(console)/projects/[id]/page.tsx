"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Pencil } from "lucide-react";
import { date, type Project, type Metric, useResource, local } from "@/lib/api";
import {
  Panel,
  Title,
  Pending,
  State,
  Fields,
  AppURL,
  ErrorText,
} from "@/components/common";
import { Button } from "@/components/button";
import { Actions } from "@/components/actions";
import { DeploymentList } from "@/components/history";

export default function ProjectDetail() {
  const { id } = useParams<{ id: string }>();
  const {
    data: p,
    error,
    refetch,
  } = useResource<Project>("/projects/" + id, true);
  const metrics = useResource<Metric[]>("/monitoring", true);
  const m = metrics.data?.find((item) => item.project_id === id);
  if (!p || error) return <Pending error={error} retry={refetch} />;
  return (
    <>
      <Title
        title={p.name}
        description={
          local(p)
            ? "Local sample · Docker build, Trivy scan and Kind rollout on this machine."
            : p.repository + " · " + p.branch
        }
      >
        {!local(p) && (
          <Button asChild variant="outline">
            <Link href={"/projects/" + id + "/edit"}>
              <Pencil />
              Edit project
            </Link>
          </Button>
        )}
        <Actions project={p} />
      </Title>
      <ErrorText error={metrics.error} />
      <div className="split">
        <Panel
          title="Application"
          action={<State value={m?.health ?? "Unknown"} />}
        >
          <Fields
            data={{
              Environment: p.environment,
              Target: "Kind",
              URL: <AppURL url={m?.url ?? null} />,
              "Ready replicas": m?.ready,
              "Latest run": <State value={p.latest_status} />,
              "Last deployment": date(p.last_deployed_at),
            }}
          />
        </Panel>
        <Panel title="Configuration">
          <Fields
            data={{
              Repository: p.repository,
              Branch: p.branch,
              Dockerfile: p.dockerfile,
              Port: p.port,
              "Health check": p.health_path,
              "Auto-deploy": p.auto_deploy ? "Enabled" : "Disabled",
              Created: date(p.created_at),
              "Project ID": p.id,
            }}
          />
        </Panel>
      </div>
      <DeploymentList project={id} />
    </>
  );
}
