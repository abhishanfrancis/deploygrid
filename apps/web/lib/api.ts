import { useQuery } from "@tanstack/react-query";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const result = await fetch("/api/v1" + path, {
    method,
    cache: "no-store",
    credentials: "same-origin",
    ...(body === undefined
      ? {}
      : {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }),
  }).catch(() => {
    throw new ApiError("Cannot reach the server. Check your connection.", 0);
  });
  const data = await result.json().catch(() => null);
  if (!result.ok) {
    if (result.status === 401 && location.pathname !== "/login")
      location.replace("/login");
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((e) => e.msg).join(". ")
      : detail;
    throw new ApiError(
      typeof message === "string"
        ? message
        : "The API could not complete the request. Check the DeployGrid service.",
      result.status,
    );
  }
  return data as T;
}
export function useResource<T>(path: string, poll = false) {
  return useQuery({
    queryKey: [path],
    queryFn: () => request<T>(path),
    retry: false,
    refetchInterval: poll ? 5000 : false,
    enabled: !!path,
  });
}

export type Settings = {
  connected: boolean;
  login: string | null;
  trusted_repos: string[];
  trusted_branches: string[];
  workflow: string;
  allow_production: boolean;
  error?: string;
  sync_errors: Record<string, string>;
};
export type Project = {
  id: string;
  name: string;
  repository: string;
  branch: string;
  dockerfile: string;
  port: number;
  health_path: string;
  environment: string;
  target: string;
  auto_deploy: boolean;
  latest_status: string | null;
  last_deployed_at: string | null;
  created_at: string;
};
export type Deployment = {
  id: string;
  project_id: string;
  project_name: string;
  repository: string;
  branch: string;
  sha: string;
  message: string;
  status: string;
  environment: string;
  target: string;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  image: string | null;
  digest: string | null;
  url: string | null;
  error: string | null;
  run_url: string | null;
  stages: { name: string; status: string }[];
  scan: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    passed: boolean;
  } | null;
  rollback_id: string | null;
};
export type Metric = {
  project_id: string;
  health: string;
  replicas: number | null;
  ready: number | null;
  restarts: number | null;
  cpu: string | number | null;
  memory: string | number | null;
  url: string | null;
};
export const finished = ["SUCCESS", "FAILED", "CANCELLED", "ROLLED_BACK"];
export const local = (p: Project) => p.repository === "local/sample-app";
export function date(value: string | null) {
  return value
    ? new Date(value).toLocaleString("en-US", {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
      })
    : "—";
}
export function duration(s: number | null) {
  return s === null
    ? "—"
    : s < 60
      ? Math.round(s) + "s"
      : Math.floor(s / 60) + "m " + Math.floor(s % 60) + "s";
}
