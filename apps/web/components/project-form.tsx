"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Save, GitBranch } from "lucide-react";
import {
  request,
  useResource,
  type Project,
  type Settings,
  local,
} from "@/lib/api";
import { Button } from "./button";
import { Panel, Title, ErrorText, Pending } from "./common";

const schema = z.object({
  name: z
    .string()
    .trim()
    .regex(
      /^[a-zA-Z0-9][a-zA-Z0-9 _.\-]{0,62}$/,
      "Enter a name up to 63 characters starting with a letter or digit.",
    ),
  repository: z.string().min(1, "Select a repository."),
  branch: z.string().min(1, "Select a branch."),
  dockerfile: z
    .string()
    .regex(
      /^[a-zA-Z0-9_.-][a-zA-Z0-9_./-]{0,199}$/,
      "Enter a relative Dockerfile path.",
    ),
  port: z.number().int().min(1).max(65535),
  health_path: z
    .string()
    .regex(
      /^\/[a-zA-Z0-9_./-]{0,199}$/,
      "Enter a health path starting with /.",
    ),
  environment: z.enum(["development", "staging", "production"]),
  target: z.literal("kind"),
  auto_deploy: z.boolean(),
});
type Input = z.infer<typeof schema>;

export function ProjectForm({ project }: { project?: Project }) {
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Input>({
    resolver: zodResolver(schema),
    defaultValues: project
      ? schema.parse(project)
      : {
          name: "",
          repository: "",
          branch: "",
          dockerfile: "examples/sample-app/Dockerfile",
          port: 8000,
          health_path: "/health",
          environment: "development",
          target: "kind",
          auto_deploy: false,
        },
  });
  const router = useRouter();
  const client = useQueryClient();
  const settings = useResource<Settings>("/settings");
  const repos =
    useResource<{ full_name: string; private: boolean }[]>("/repositories");
  const repo = watch("repository");
  const environment = watch("environment");
  const branch = watch("branch");
  const branches = useResource<
    { name: string; sha: string; message: string }[]
  >(repo ? "/repositories/" + repo + "/branches" : "");
  const head = branches.data?.find((b) => b.name === branch);
  const locked = !!project?.latest_status;
  const cancel = project ? "/projects/" + project.id : "/projects";
  async function save(data: Input) {
    try {
      const result = await request<Project>(
        project ? "/projects/" + project.id : "/projects",
        project ? "PATCH" : "POST",
        data,
      );
      client.invalidateQueries();
      router.push("/projects/" + result.id);
    } catch (error) {
      setError("root", { message: (error as Error).message });
    }
  }
  if (project && local(project))
    return <p>Local verification projects use the CLI for configuration.</p>;
  return (
    <>
      <Title
        title={project ? "Edit project" : "New project"}
        description="Configure a trusted GitHub repository for Kubernetes deployment."
      />
      <form className="stack" onSubmit={handleSubmit(save)}>
        <Panel
          title="Source repository"
          action={<Link href="/settings">GitHub settings</Link>}
        >
          <div className="form-grid">
            <label>
              Repository
              <select
                {...register("repository", {
                  onChange: () => setValue("branch", ""),
                })}
                value={repo}
                aria-readonly={locked}
              >
                {!locked && <option value="">Select repository</option>}
                {repos.data
                  ?.filter((r) => !locked || r.full_name.toLowerCase() === repo)
                  .map((r) => (
                    <option key={r.full_name} value={r.full_name.toLowerCase()}>
                      {r.full_name}
                      {r.private ? " (private)" : ""}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Branch
              <select
                {...register("branch")}
                value={branch}
                disabled={!repo || branches.isPending}
              >
                <option value="">Select branch</option>
                {branches.data?.map((b) => (
                  <option key={b.name} value={b.name}>
                    {b.name}
                  </option>
                ))}
              </select>
            </label>
            {head && (
              <p className="col-span-full flex items-center gap-2">
                <GitBranch size={16} />
                <code>{head.sha.slice(0, 7)}</code> {head.message}
              </p>
            )}
            {repos.isPending && <p>Retrieving repositories…</p>}
            {repos.data?.length === 0 && (
              <p className="col-span-full">
                No trusted repositories.{" "}
                <Link href="/docs">Configure GitHub access</Link> and refresh.
              </p>
            )}
            {branches.data?.length === 0 && (
              <p className="col-span-full">
                No trusted branch found. Check DEPLOYGRID_BRANCHES.
              </p>
            )}
          </div>
          <ErrorText error={repos.error || branches.error || settings.error} />
        </Panel>
        <Panel title="Project configuration">
          <div className="form-grid">
            <label>
              Project name
              <input
                {...register("name")}
                placeholder="sample-app"
                required
                maxLength={63}
              />
            </label>
            <label>
              Dockerfile path
              <input {...register("dockerfile")} required />
            </label>
            <label>
              Application port
              <input
                type="number"
                min={1}
                max={65535}
                {...register("port", { valueAsNumber: true })}
                required
              />
            </label>
            <label>
              Health check endpoint
              <input {...register("health_path")} required />
            </label>
            <label>
              Deployment target
              <select {...register("target")}>
                <option value="kind">Kubernetes (Kind)</option>
              </select>
            </label>
            <label>
              Environment
              <select
                {...register("environment", {
                  onChange: (e) => {
                    if (e.target.value === "production")
                      setValue("auto_deploy", false);
                  },
                })}
              >
                {["development", "staging", "production"]
                  .filter((v) => !locked || v === project?.environment)
                  .map((v) => (
                    <option
                      key={v}
                      value={v}
                      disabled={
                        v === "production" && !settings.data?.allow_production
                      }
                    >
                      {v}
                    </option>
                  ))}
              </select>
            </label>
            <label className="col-span-full">
              <span className="flex items-center gap-2">
                <input
                  type="checkbox"
                  {...register("auto_deploy")}
                  disabled={environment === "production"}
                />
                Auto-deploy verified pushes
              </span>
              <p>
                Production requires manual confirmation. Push builds use the
                repository workflow configuration.
              </p>
            </label>
          </div>
        </Panel>
        {Object.entries(errors).map(([key, err]) => (
          <ErrorText key={key} error={err?.message} />
        ))}
        <div className="flex gap-3 justify-end">
          <Button asChild variant="outline">
            <Link href={cancel}>Cancel</Link>
          </Button>
          <Button type="submit" disabled={isSubmitting || !head}>
            <Save />
            {isSubmitting
              ? "Saving…"
              : project
                ? "Save changes"
                : "Create project"}
          </Button>
        </div>
      </form>
    </>
  );
}
