"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { Brand } from "@/components/brand";
import { Button } from "@/components/button";
import { ErrorText } from "@/components/common";
import { request } from "@/lib/api";
import "../workspace.css";

export default function Login() {
  const router = useRouter();
  const [error, setError] = useState<unknown>();
  const {
    register,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<{ username: string; password: string }>();
  async function login(data: { username: string; password: string }) {
    setError(null);
    try {
      await request("/auth/login", "POST", data);
      router.replace("/dashboard");
    } catch (e) {
      setError(e);
    }
  }
  return (
    <main className="login">
      <div>
        <Brand />
        <form onSubmit={handleSubmit(login)} className="panel">
          <LockKeyhole color="#60a5fa" size={26} />
          <h1>Sign in to DeployGrid</h1>
          <p>Use your workspace administrator account.</p>
          <label>
            Username
            <input
              {...register("username")}
              autoComplete="username"
              required
              maxLength={128}
            />
          </label>
          <label>
            Password
            <input
              type="password"
              {...register("password")}
              autoComplete="current-password"
              required
              maxLength={1024}
            />
          </label>
          <ErrorText error={error} />
          <Button disabled={isSubmitting} type="submit">
            {isSubmitting ? "Signing in…" : "Sign in"}
            <ArrowRight />
          </Button>
        </form>
        <Link href="/docs">Workspace setup guide</Link>
      </div>
    </main>
  );
}
