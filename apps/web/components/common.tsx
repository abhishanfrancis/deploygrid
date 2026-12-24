import {
  AlertCircle,
  LoaderCircle,
  Plus,
  CircleCheck,
  CircleX,
  CircleDashed,
  CirclePause,
  RotateCcw,
} from "lucide-react";
import Link from "next/link";
import { Button } from "./button";

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <div className="error" role="alert">
      <AlertCircle size={17} />
      {error instanceof Error ? error.message : String(error)}
    </div>
  );
}
export function Pending({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  if (error)
    return (
      <div>
        <ErrorText error={error} />
        {retry && (
          <Button variant="outline" onClick={retry}>
            Retry
          </Button>
        )}
      </div>
    );
  return (
    <div className="flex p-7 gap-2 justify-center text-slate-400" role="status">
      <LoaderCircle className="animate-spin" size={19} />
      Loading…
    </div>
  );
}

export function NewProject() {
  return (
    <Button asChild>
      <Link href="/projects/new">
        <Plus />
        New project
      </Link>
    </Button>
  );
}
export function Title({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      <div className="flex gap-2 flex-wrap">{children}</div>
    </div>
  );
}
export function State({ value }: { value: string | null }) {
  const status = value?.toUpperCase() || "NOT_DEPLOYED";
  const states: Record<string, [string, typeof CircleCheck]> = {
    SUCCESS: ["green", CircleCheck],
    HEALTHY: ["green", CircleCheck],
    PASSED: ["green", CircleCheck],
    FAILED: ["red", CircleX],
    UNHEALTHY: ["red", CircleX],
    BLOCKED: ["red", CircleX],
    CANCELLED: ["gray", CirclePause],
    ROLLED_BACK: ["amber", RotateCcw],
    NOT_DEPLOYED: ["gray", CircleDashed],
    UNKNOWN: ["gray", CircleDashed],
    SKIPPED: ["gray", CircleDashed],
    PENDING: ["gray", CircleDashed],
  };
  const [color, Icon] = states[status] ?? ["blue", LoaderCircle];
  return (
    <span className={`state ${color}`}>
      <Icon size={14} className={color === "blue" ? "animate-spin" : ""} />
      {status.toLowerCase().replaceAll("_", " ")}
    </span>
  );
}

export function Panel({
  title,
  action,
  children,
}: {
  title: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Fields({ data }: { data: Record<string, React.ReactNode> }) {
  return (
    <dl className="fields">
      {Object.entries(data).map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}
export function AppURL({ url }: { url: string | null }) {
  return url ? (
    <a href={url} target="_blank" rel="noreferrer">
      {url}
    </a>
  ) : (
    "—"
  );
}
