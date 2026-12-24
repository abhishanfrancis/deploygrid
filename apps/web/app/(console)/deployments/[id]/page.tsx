"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ExternalLink, Download } from "lucide-react";
import {
  useResource,
  date,
  duration,
  type Deployment,
  finished,
} from "@/lib/api";
import { Actions } from "@/components/actions";
import {
  Title,
  Panel,
  Pending,
  ErrorText,
  State,
  Fields,
  AppURL,
} from "@/components/common";
import { Button } from "@/components/button";

function Logs({ id, active }: { id: string; active: boolean }) {
  const [runtime, setRuntime] = useState(false);
  const [query, setQuery] = useState("");
  const [level, setLevel] = useState("");
  const [follow, setFollow] = useState(true);
  const { data, error, refetch } = useResource<{
    logs: string;
    runtime: string;
    notice: string;
  }>("/deployments/" + id + "/logs", active || runtime);
  if (error || !data) return <Pending error={error} retry={refetch} />;
  const raw = runtime ? data.runtime : data.logs;
  const matches = raw
    .split("\n")
    .filter(
      (line) =>
        line.toLowerCase().includes(query.toLowerCase()) &&
        line.toLowerCase().includes(level),
    )
    .join("\n");
  return (
    <Panel
      title="Logs"
      action={
        <Button asChild variant="outline" size="sm">
          <a
            href={"data:text/plain;charset=utf-8," + encodeURIComponent(raw)}
            download={id + (runtime ? "-runtime" : "-workflow") + ".log"}
          >
            <Download />
            Download
          </a>
        </Button>
      }
    >
      <div className="log-controls">
        <select
          aria-label="Log source"
          value={runtime ? "runtime" : "workflow"}
          onChange={(e) => setRuntime(e.target.value === "runtime")}
        >
          <option value="workflow">Pipeline</option>
          <option value="runtime">Application</option>
        </select>
        <input
          type="search"
          aria-label="Search logs"
          placeholder="Search logs"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          aria-label="Severity"
          value={level}
          onChange={(e) => setLevel(e.target.value)}
        >
          <option value="">All levels</option>
          <option value="info">Info</option>
          <option value="warn">Warning</option>
          <option value="error">Error</option>
        </select>
        <label className="flex gap-2 items-center">
          <input
            type="checkbox"
            checked={follow}
            onChange={(e) => setFollow(e.target.checked)}
          />
          Auto-scroll
        </label>
      </div>
      <p className="px-5 pb-3">{data.notice}</p>
      <pre
        className="journal"
        tabIndex={0}
        ref={(el) => {
          if (el && follow) el.scrollTop = el.scrollHeight;
        }}
      >
        {matches || "No matching log output."}
      </pre>
    </Panel>
  );
}

export default function DeploymentDetail() {
  const { id } = useParams<{ id: string }>();
  const {
    data: d,
    error,
    refetch,
  } = useResource<Deployment>("/deployments/" + id, true);
  if (!d || error) return <Pending error={error} retry={refetch} />;
  return (
    <>
      <Title
        title={"Deployment · " + id.slice(0, 8)}
        description={d.project_name + " / " + d.environment + " / " + d.branch}
      >
        {d.run_url && (
          <Button variant="outline" asChild>
            <a href={d.run_url} target="_blank" rel="noreferrer">
              GitHub Actions
              <ExternalLink />
            </a>
          </Button>
        )}
        <Actions run={d} />
      </Title>
      <ErrorText error={d.error} />
      <div className="split">
        <Panel
          title={
            d.repository === "local/sample-app"
              ? "Local pipeline"
              : "Deployment pipeline"
          }
          action={<State value={d.status} />}
        >
          <ol className="stages">
            {d.stages.map((stage) => (
              <li key={stage.name}>
                {stage.name}
                <State value={stage.status} />
              </li>
            ))}
          </ol>
        </Panel>
        <div className="stack">
          <Panel
            title="Release details"
            action={
              <Link href={"/projects/" + d.project_id}>View project</Link>
            }
          >
            <Fields
              data={{
                Project: d.project_name,
                Repository: d.repository,
                Commit: d.sha.slice(0, 7) + " · " + d.message,
                Started: date(d.started_at),
                Finished: date(d.completed_at),
                Duration: duration(d.duration_seconds),
                Target: "Kubernetes (Kind)",
                Application: <AppURL url={d.url} />,
                Image: d.image,
                Digest: d.digest,
                ...(d.rollback_id
                  ? {
                      "Rollback source": (
                        <Link href={"/deployments/" + d.rollback_id}>
                          {d.rollback_id}
                        </Link>
                      ),
                    }
                  : {}),
              }}
            />
          </Panel>
          <Panel
            title="Image security scan"
            action={
              d.scan && <State value={d.scan.passed ? "Passed" : "Blocked"} />
            }
          >
            {d.scan ? (
              <div className="findings">
                {(["critical", "high", "medium", "low"] as const).map((k) => (
                  <div key={k}>
                    <p>{k}</p>
                    <b>{d.scan?.[k]}</b>
                  </div>
                ))}
              </div>
            ) : (
              <p className="p-5">
                Scan results unavailable. Inspect the pipeline logs for details.
              </p>
            )}
          </Panel>
        </div>
      </div>
      <Logs key={id} id={id} active={!finished.includes(d.status)} />
    </>
  );
}
