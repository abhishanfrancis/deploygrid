"use client";
import { useParams } from "next/navigation";
import { ProjectForm } from "@/components/project-form";
import { Pending } from "@/components/common";
import { type Project, useResource } from "@/lib/api";
export default function EditProjectPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, refetch } = useResource<Project>("/projects/" + id);
  return data ? (
    <ProjectForm project={data} />
  ) : (
    <Pending error={error} retry={refetch} />
  );
}
