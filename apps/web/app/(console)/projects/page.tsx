"use client";
import Link from "next/link";
import { useState } from "react";
import { GitBranch, FolderKanban, ArrowUpRight } from "lucide-react";
import { date, type Project, useResource, local } from "@/lib/api";
import { Panel, Title, NewProject, Pending, State } from "@/components/common";
import { Filter } from "@/components/history";
export default function Projects() {
  const { data, error, refetch } = useResource<Project[]>("/projects", true);
  const [filter, setFilter] = useState({ search: "", status: "" });
  if (error || !data) return <Pending error={error} retry={refetch} />;
  const visible = data.filter(
    (p) =>
      (!filter.status ||
        filter.status === (p.latest_status ?? "NOT_DEPLOYED")) &&
      [p.name, p.repository]
        .join(" ")
        .toLowerCase()
        .includes(filter.search.toLowerCase()),
  );
  return (
    <>
      <Title
        title="Projects"
        description="Manage connected repositories and deployment targets."
      >
        <NewProject />
      </Title>
      <Panel title={"All projects (" + data.length + ")"}>
        {data.length ? (
          <>
            <Filter
              statuses={data.map((p) => p.latest_status)}
              onChange={(search, status) => setFilter({ search, status })}
            />
            {visible.length ? (
              <div className="data-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Latest deployment</th>
                      <th>Branch</th>
                      <th>Target</th>
                      <th>Last deployment</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visible.map((p) => (
                      <tr key={p.id}>
                        <td>
                          <Link href={"/projects/" + p.id}>
                            {p.name} <ArrowUpRight size={15} />
                          </Link>
                          <p>
                            {local(p) ? "Local · " : null}
                            {p.repository}
                          </p>
                        </td>
                        <td>
                          <State value={p.latest_status} />
                        </td>
                        <td>
                          <div className="flex items-center gap-1">
                            <GitBranch size={14} />
                            {p.branch}
                          </div>
                        </td>
                        <td>Kind · {p.environment}</td>
                        <td>{date(p.last_deployed_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="p-6">No projects match your filters.</p>
            )}
          </>
        ) : (
          <div className="empty">
            <FolderKanban />
            <h3>Create your first project</h3>
            <p>Connect a trusted GitHub repository to configure a pipeline.</p>
            <Link href="/settings">Review GitHub connection</Link>
          </div>
        )}
      </Panel>
    </>
  );
}
