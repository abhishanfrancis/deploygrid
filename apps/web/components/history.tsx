"use client";
import { useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Rocket, GitBranch, Search } from "lucide-react";
import { date, duration, type Deployment, useResource } from "@/lib/api";
import { Panel, State, Pending } from "./common";
import { Button } from "./button";

export function History({ rows }: { rows: Deployment[] }) {
  return rows.length === 0 ? (
    <div className="empty">
      <Rocket />
      <h3>No deployments yet</h3>
      <p>Your deployment history will appear here after the first run.</p>
    </div>
  ) : (
    <div className="data-scroll">
      <table>
        <thead>
          <tr>
            <th>Project</th>
            <th>Status</th>
            <th>Commit</th>
            <th>Duration</th>
            <th>Started</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((d) => (
            <tr key={d.id}>
              <td>
                <Link href={"/deployments/" + d.id}>
                  {d.project_name}
                  <ArrowUpRight size={15} />
                </Link>
                <p>{d.environment}</p>
              </td>
              <td>
                <State value={d.status} />
              </td>
              <td>
                <Link href={"/deployments/" + d.id}>
                  <code>{d.sha.slice(0, 7)}</code>{" "}
                  <span className="truncate block max-w-56">{d.message}</span>
                </Link>
                <p className="flex items-center gap-1">
                  <GitBranch size={13} />
                  {d.branch}
                </p>
              </td>
              <td>{duration(d.duration_seconds)}</td>
              <td>{date(d.started_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Filter({
  statuses,
  onChange,
}: {
  statuses: (string | null)[];
  onChange: (search: string, status: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  return (
    <div className="filters">
      <label>
        <Search size={17} />
        <input
          type="search"
          aria-label="Search projects and repositories"
          placeholder="Search projects and repositories"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            onChange(e.target.value, status);
          }}
        />
      </label>
      <select
        aria-label="Filter by status"
        value={status}
        onChange={(e) => {
          setStatus(e.target.value);
          onChange(search, e.target.value);
        }}
      >
        <option value="">All statuses</option>
        {Array.from(
          new Set(
            [...statuses.map((x) => x || "NOT_DEPLOYED"), status].filter(
              Boolean,
            ),
          ),
        ).map((value) => (
          <option key={value} value={value}>
            {value.toLowerCase().replaceAll("_", " ")}
          </option>
        ))}
      </select>
    </div>
  );
}

export function DeploymentList({ project }: { project?: string }) {
  const [page, setPage] = useState(0);
  const [filter, setFilter] = useState({ search: "", status: "" });
  const path =
    "/deployments?limit=21&offset=" +
    page * 20 +
    (project ? "&project_id=" + project : "");
  const { data, error, refetch } = useResource<Deployment[]>(path, true);
  if (error || !data) return <Pending error={error} retry={refetch} />;
  const rows = data.slice(0, 20);
  const visible = rows.filter(
    (d) =>
      (!filter.status || filter.status === d.status) &&
      [d.project_name, d.repository, d.sha, d.message]
        .join(" ")
        .toLowerCase()
        .includes(filter.search.toLowerCase()),
  );
  return (
    <Panel title="Deployment history">
      {rows.length > 0 && (
        <Filter
          statuses={rows.map((d) => d.status)}
          onChange={(search, status) => setFilter({ search, status })}
        />
      )}
      {visible.length || !rows.length ? (
        <History rows={visible} />
      ) : (
        <p className="p-5">No matches on this page.</p>
      )}
      {(page > 0 || data.length > 20) && (
        <div className="panel-head">
          <Button
            disabled={!page}
            variant="outline"
            size="sm"
            onClick={() => setPage(page - 1)}
          >
            Previous
          </Button>
          Page {page + 1}
          <Button
            disabled={data.length <= 20}
            variant="outline"
            size="sm"
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </Panel>
  );
}
