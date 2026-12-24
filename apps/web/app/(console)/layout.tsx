"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from "@tanstack/react-query";
import {
  LayoutDashboard,
  FolderKanban,
  Rocket,
  Activity,
  Settings,
  BookOpen,
  LogOut,
  Menu,
  X,
  ChevronRight,
} from "lucide-react";
import { Brand } from "@/components/brand";
import { Button } from "@/components/button";
import { ErrorText, Pending } from "@/components/common";
import { request, useResource } from "@/lib/api";
import "../workspace.css";

const navigation = [
  { href: "/dashboard", name: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", name: "Projects", icon: FolderKanban },
  { href: "/deployments", name: "Deployments", icon: Rocket },
  { href: "/monitoring", name: "Monitoring", icon: Activity },
  { href: "/settings", name: "Settings", icon: Settings },
];
function Workspace({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const client = useQueryClient();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<unknown>();
  const {
    data,
    error: authError,
    refetch,
  } = useResource<{ username: string }>("/auth/me", true);
  async function logout() {
    try {
      await request("/auth/logout", "POST", {});
      client.clear();
      router.replace("/login");
    } catch (e) {
      setError(e);
    }
  }
  if (!data || authError) return <Pending error={authError} retry={refetch} />;
  const current = navigation.find((item) => path.startsWith(item.href));
  return (
    <div
      className="workspace"
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      {open && (
        <button
          aria-label="Dismiss menu"
          className="scrim"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={open ? "shown" : ""}>
        <div className="flex items-center justify-between">
          <Brand />
          <button
            className="mobile"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
          >
            <X />
          </button>
        </div>
        <nav>
          {navigation.map(({ name, icon: Icon, href }) => (
            <Link
              key={href}
              aria-current={current?.href === href ? "page" : undefined}
              href={href}
              onClick={() => setOpen(false)}
            >
              <Icon />
              {name}
            </Link>
          ))}
        </nav>
        <div className="mt-auto">
          <Link href="/docs">
            <BookOpen />
            Documentation
          </Link>
          <button onClick={logout}>
            <LogOut />
            Sign out
          </button>
          <div className="account">
            <span>{data.username[0].toUpperCase()}</span>
            <div className="min-w-0">
              <b className="block truncate">{data.username}</b>
              <p>Administrator</p>
            </div>
          </div>
        </div>
      </aside>
      <div className="content">
        <header>
          <button
            className="mobile"
            aria-label="Open menu"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>
          <span>Workspace</span>
          <ChevronRight size={15} />
          <Link href={current?.href ?? "/dashboard"}>{current?.name}</Link>
        </header>
        <main>
          <ErrorText error={error} />
          {children}
        </main>
      </div>
    </div>
  );
}
export default function Layout({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={client}>
      <Workspace>{children}</Workspace>
    </QueryClientProvider>
  );
}
