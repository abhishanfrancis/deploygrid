import { DeploymentList } from "@/components/history";
import { Title } from "@/components/common";
export default function Deployments() {
  return (
    <>
      <Title
        title="Deployments"
        description="Inspect pipeline stages, logs, and verified releases."
      />
      <DeploymentList />
    </>
  );
}
