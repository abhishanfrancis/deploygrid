import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  Activity,
  ShieldCheck,
  Workflow,
  GitBranch,
  PackageCheck,
  ScanLine,
  CloudUpload,
  HeartPulse,
} from "lucide-react";
import {
  siGithubactions,
  siDocker,
  siKubernetes,
  siTerraform,
  siTrivy,
} from "simple-icons";
import { Brand, PublicHeader } from "@/components/brand";
import { Button } from "@/components/button";
import { Infrastructure, BrandIcon } from "@/components/infrastructure";

const benefits = [
  {
    icon: Workflow,
    title: "Automated pipelines",
    body: "Run tests and build a Docker image from a single commit with GitHub Actions.",
  },
  {
    icon: ShieldCheck,
    title: "Security scanning",
    body: "Check source and images with Trivy and block releases that violate your vulnerability policy.",
  },
  {
    icon: Activity,
    title: "Health monitoring",
    body: "Watch Kubernetes rollouts and restore the previous healthy image when verification fails.",
  },
];
const steps = [
  {
    icon: GitBranch,
    title: "Connect",
    text: "Select a trusted GitHub repository and branch.",
  },
  {
    icon: PackageCheck,
    title: "Build",
    text: "Test the code and package the application.",
  },
  {
    icon: ScanLine,
    title: "Scan",
    text: "Check the image before publishing to GHCR.",
  },
  {
    icon: CloudUpload,
    title: "Deploy",
    text: "Roll out the verified image by digest.",
  },
  {
    icon: HeartPulse,
    title: "Verify",
    text: "Check readiness and recover on failure.",
  },
];
export default function Landing() {
  return (
    <>
      <PublicHeader />
      <main>
        <section className="hero">
          <div className="wrap hero-inner">
            <div className="hero-copy">
              <div className="eyebrow">
                <span /> Cloud deployment platform
              </div>
              <h1>
                Build. Deploy.
                <br />
                <span>Scale.</span>
              </h1>
              <p>
                Deploy from GitHub to Kubernetes with automated tests, security
                scans, and rollbacks when health checks fail.
              </p>
              <div className="flex gap-3 items-center">
                <Button asChild size="lg">
                  <Link href="/login">
                    Get started <ArrowRight />
                  </Link>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link href="/docs">
                    <BookOpen />
                    View docs
                  </Link>
                </Button>
              </div>
            </div>
            <Infrastructure />
          </div>
        </section>
        <div className="tech">
          <div className="wrap">
            {[
              siGithubactions,
              siDocker,
              siKubernetes,
              siTerraform,
              siTrivy,
            ].map((icon) => (
              <div key={icon.slug}>
                <BrandIcon icon={icon} />
                {icon.title}
              </div>
            ))}
          </div>
        </div>
        <section id="features" className="wrap benefits">
          {benefits.map(({ icon: Icon, title, body }) => (
            <div key={title}>
              <Icon />
              <h2>{title}</h2>
              <p>{body}</p>
            </div>
          ))}
        </section>
        <section id="workflow">
          <div className="wrap">
            <h2>From commit to cluster</h2>
            <ol>
              {steps.map(({ icon: Icon, title, text }) => (
                <li key={title}>
                  <Icon />
                  <h3>{title}</h3>
                  <p>{text}</p>
                </li>
              ))}
            </ol>
            <Button asChild>
              <Link href="/docs">
                Set up DeployGrid <ArrowRight />
              </Link>
            </Button>
          </div>
        </section>
      </main>
      <footer>
        <div className="wrap flex justify-between items-center">
          <Brand />
          <Link href="/login">Sign in</Link>
        </div>
      </footer>
    </>
  );
}
