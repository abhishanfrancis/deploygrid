import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "./globals.css";
export const metadata: Metadata = {
  title: "DeployGrid — Build. Deploy. Scale.",
  description:
    "Manage GitHub Actions and Kubernetes deployments in one workspace. Inspect security scans, track rollouts, and restore healthy versions.",
  icons: { icon: "/logo.svg" },
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
