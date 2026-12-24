"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Rocket, Undo2, Ban, TriangleAlert, Trash2 } from "lucide-react";
import {
  request,
  type Deployment,
  type Project,
  local,
  finished,
} from "@/lib/api";
import { Button } from "./button";
import { ErrorText } from "./common";

type Action = "deploy" | "broken" | "cancel" | "rollback" | "delete";
export function Actions({
  project,
  run,
}: {
  project?: Project;
  run?: Deployment;
}) {
  const router = useRouter();
  const client = useQueryClient();
  const action = useMutation({
    mutationFn: async (kind: Action) => {
      if (run) {
        return request<Deployment>(
          "/deployments/" + run.id + "/" + kind,
          "POST",
          { confirm_production: run.environment === "production" },
        );
      }
      if (project) {
        if (kind === "delete") {
          await request("/projects/" + project.id, "DELETE");
          return;
        }
        return request<Deployment>(
          "/projects/" + project.id + "/deploy",
          "POST",
          {
            broken: kind === "broken",
            confirm_production: project.environment === "production",
          },
        );
      }
    },
    onSuccess: (result) => {
      client.invalidateQueries();
      router.push(result ? "/deployments/" + result.id : "/projects");
    },
  });
  function perform(kind: Action) {
    const prompts = {
      deploy:
        project && local(project)
          ? "Build, scan and deploy the local sample to Kind?"
          : "Deploy the latest commit from " +
            project?.branch +
            " to " +
            project?.environment +
            "?",
      broken:
        "Deploy an intentionally unhealthy release to test automatic recovery? A healthy release must already exist.",
      cancel: "Cancel this deployment?",
      rollback:
        "Restore this verified release (" +
        run?.sha.slice(0, 7) +
        ") to " +
        run?.environment +
        "?",
      delete:
        "Delete " +
        project?.name +
        " and its deployment history? This is permanent. Kubernetes resources remain in the cluster.",
    };
    if (window.confirm(prompts[kind])) action.mutate(kind);
  }
  const busy = action.isPending;
  const active =
    project?.latest_status && !finished.includes(project.latest_status);
  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {project && !active && (
          <>
            <Button disabled={busy} onClick={() => perform("deploy")}>
              <Rocket />
              Deploy
            </Button>
            {project.environment !== "production" && project.latest_status && (
              <Button
                disabled={busy}
                variant="outline"
                onClick={() => perform("broken")}
              >
                <TriangleAlert />
                Failure drill
              </Button>
            )}
            <Button
              disabled={busy}
              variant="destructive"
              onClick={() => perform("delete")}
            >
              <Trash2 />
              Delete project
            </Button>
          </>
        )}
        {run?.status === "SUCCESS" && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => perform("rollback")}
          >
            <Undo2 />
            Roll back to this version
          </Button>
        )}
        {run &&
          ![...finished, "DEPLOYING", "VERIFYING", "ROLLING_BACK"].includes(
            run.status,
          ) && (
            <Button
              disabled={busy}
              variant="destructive"
              onClick={() => perform("cancel")}
            >
              <Ban />
              Cancel deployment
            </Button>
          )}
      </div>
      <ErrorText error={action.error} />
    </div>
  );
}
