"use client";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  FolderKanban,
  Rocket,
  CircleCheck,
  CircleX,
  Activity,
  ArrowRight,
  Server,
} from "lucide-react";
import {
  type Project,
  type Deployment,
  type Metric,
  useResource,
  finished,
} from "@/lib/api";
import {
  Title,
  Panel,
  AppURL,
  ErrorText,
  Pending,
  State,
  NewProject,
} from "./common";
import { History } from "./history";

function Stats({ rows, count }: { rows: Deployment[]; count: number }) {
  const success = rows.filter((d) => d.status === "SUCCESS").length;
  const failed = rows.filter((d) =>
    ["FAILED", "ROLLED_BACK"].includes(d.status),
  ).length;
  const active = rows.filter((d) => !finished.includes(d.status)).length;
  const stats = [
    { name: "Projects", value: count, icon: FolderKanban, color: "#83acff" },
    { name: "Active", value: active, icon: Rocket, color: "#c499ff" },
    { name: "Successful", value: success, icon: CircleCheck, color: "#54d499" },
    {
      name: "Failed or restored",
      value: failed,
      icon: CircleX,
      color: "#fd818c",
    },
    {
      name: "Success rate",
      value:
        success + failed
          ? Math.round((100 * success) / (success + failed)) + "%"
          : "—",
      icon: Activity,
      color: "#5abdf7",
    },
  ];
  return (
    <div className="stats">
      {stats.map(({ name, value, icon: Icon, color }) => (
        <div key={name} className="panel">
          <Icon color={color} size={19} />
          <p>{name}</p>
          <b>{value}</b>
        </div>
      ))}
    </div>
  );
}
function Chart({ rows }: { rows: Deployment[] }) {
  const days = Array.from({ length: 7 }, (_, i) => {
    const time = new Date();
    time.setDate(time.getDate() - 6 + i);
    const onDay = rows.filter(
      (d) => new Date(d.started_at).toDateString() === time.toDateString(),
    );
    return {
      day: time.toLocaleDateString("en-US", { weekday: "short" }),
      Successful: onDay.filter((d) => d.status === "SUCCESS").length,
      Failed: onDay.filter((d) => d.status === "FAILED").length,
      Restored: onDay.filter((d) => d.status === "ROLLED_BACK").length,
      Other: onDay.filter(
        (d) => !["SUCCESS", "FAILED", "ROLLED_BACK"].includes(d.status),
      ).length,
    };
  });
  const colors = {
    Successful: "#34c88d",
    Failed: "#fb7185",
    Restored: "#f4b65e",
    Other: "#488bff",
  };
  return (
    <Panel title="Deployment activity" action={<p>7 days</p>}>
      <div className="chart">
        <ResponsiveContainer
          width="100%"
          height="100%"
          minWidth={0}
          initialDimension={{ width: 350, height: 180 }}
        >
          <BarChart data={days}>
            <CartesianGrid
              vertical={false}
              stroke="#233247"
              strokeDasharray="4 4"
            />
            <XAxis
              dataKey="day"
              tick={{ fill: "#94a3b8", fontSize: 12 }}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              allowDecimals={false}
              width={32}
              domain={[0, (max: number) => Math.max(max, 1)]}
              tick={{ fill: "#94a3b8", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: "#33415550" }}
              contentStyle={{
                background: "#111c30",
                borderColor: "#304260",
                borderRadius: 8,
              }}
            />
            {Object.entries(colors).map(([name, color]) => (
              <Bar
                key={name}
                dataKey={name}
                fill={color}
                stackId="runs"
                maxBarSize={32}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="legend">
        {Object.entries(colors).map(([name, color]) => (
          <span key={name}>
            <i style={{ background: color }} />
            {name}
          </span>
        ))}
      </div>
    </Panel>
  );
}
function Health({
  projects,
  detail,
}: {
  projects: Project[];
  detail: boolean;
}) {
  const { data, error, refetch } = useResource<Metric[]>("/monitoring", true);
  const names = new Map(projects.map((p) => [p.id, p.name]));
  return (
    <Panel
      title="Application health"
      action={
        detail ? (
          <Server size={17} />
        ) : (
          <Link href="/monitoring">
            Monitoring <ArrowRight size={15} />
          </Link>
        )
      }
    >
      {error || !data ? (
        <Pending error={error} retry={refetch} />
      ) : !data.length ? (
        <div className="empty">
          <Activity />
          <h3>No workloads</h3>
          <p>Connect a project to start monitoring its replicas.</p>
        </div>
      ) : (
        <div className="data-scroll">
          <table>
            <thead>
              <tr>
                <th>Project</th>
                <th>Health</th>
                {detail &&
                  [
                    "Ready / replicas",
                    "Restarts",
                    "CPU",
                    "Memory",
                    "Application",
                  ].map((k) => <th key={k}>{k}</th>)}
              </tr>
            </thead>
            <tbody>
              {data.map((m) => (
                <tr key={m.project_id}>
                  <td>
                    <Link href={"/projects/" + m.project_id}>
                      {names.get(m.project_id) || m.project_id}
                    </Link>
                  </td>
                  <td>
                    <State value={m.health} />
                  </td>
                  {detail && (
                    <>
                      <td>
                        {m.ready ?? "—"} / {m.replicas ?? "—"}
                      </td>
                      <td>{m.restarts ?? "—"}</td>
                      <td>{m.cpu ?? "—"}</td>
                      <td>{m.memory ?? "—"}</td>
                      <td>
                        <AppURL url={m.url} />
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
export function Overview({ monitor = false }: { monitor?: boolean }) {
  const projects = useResource<Project[]>("/projects", true);
  const runs = useResource<Deployment[]>("/deployments", true);
  if (!projects.data || !runs.data)
    return <Pending error={projects.error || runs.error} />;
  return (
    <>
      <Title
        title={monitor ? "Monitoring" : "Dashboard"}
        description="Latest 200 deployments · Success rate uses completed releases and excludes cancellations."
      >
        <NewProject />
      </Title>
      <ErrorText error={projects.error || runs.error} />
      <Stats count={projects.data.length} rows={runs.data} />
      <div className={monitor ? "stack" : "split"}>
        <Chart rows={runs.data} />
        <Health projects={projects.data} detail={monitor} />
      </div>
      <Panel
        title="Recent deployments"
        action={
          <Link href="/deployments">
            View all <ArrowRight size={15} />
          </Link>
        }
      >
        <History rows={runs.data.slice(0, 6)} />
      </Panel>
    </>
  );
}
