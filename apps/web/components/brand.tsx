import Link from "next/link";
import Image from "next/image";
import { ArrowRight } from "lucide-react";
import { Button } from "./button";

export function Brand() {
  return (
    <Link className="brand" href="/">
      <Image src="/logo.svg" alt="" width="35" height="35" priority />
      DeployGrid
    </Link>
  );
}
export function PublicHeader() {
  return (
    <header className="nav-bar">
      <div className="wrap nav-inner">
        <Brand />
        <nav className="flex items-center">
          <Link href="/#features">Features</Link>
          <Link href="/#workflow">Workflow</Link>
          <Link href="/docs">Documentation</Link>
        </nav>
        <div className="flex items-center gap-6">
          <Link href="/login">Sign in</Link>
          <Button asChild>
            <Link href="/login">
              Get started <ArrowRight />
            </Link>
          </Button>
        </div>
      </div>
    </header>
  );
}
