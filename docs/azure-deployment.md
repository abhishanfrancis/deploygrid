# Deploying the sample to Azure Container Apps

**Validation status** — Terraform formatting, provider initialization with the backend disabled, and configuration validation passed locally. Azure authentication, a subscription-specific plan, provisioning, image pulls, health checks and cleanup remain unverified. No Azure resources were created.

[The Terraform module](../infrastructure/terraform/main.tf) publishes a single application image. It creates a tagged resource group, Log Analytics workspace, Container Apps environment and Container App. The dashboard worker manages local Kind deployments. This cloud path is a manual Terraform operation and has its own state and revision history.

## Scope and cost before approval

The default target is `eastus`, environment `development`, resource group `rg-deploygrid-development`. The app has external HTTPS ingress, a single active revision, 0–1 replicas, 0.25 vCPU and 0.5 GiB per replica. Liveness and readiness use port 8000 and `/health`. The scaling configuration permits cold starts. The workspace uses pay-as-you-go ingestion, 30 days of retention and a 0.5 GB daily ingestion cap. The public endpoint is accessible to anyone. Only expose a workload cleared for public access.

**Illustrative East US costs in USD.** The [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) returned $0.000024 per active vCPU-second, $0.000003 per active GiB-second, $0.40 per million requests and $2.30 per billable GB of Analytics Logs ingestion. Check the current [Container Apps](https://azure.microsoft.com/en-us/pricing/details/container-apps/) and [Azure Monitor](https://azure.microsoft.com/en-us/pricing/details/monitor/) rates for your subscription before approving a run.

| Example | Estimated charge before free allowances |
| --- | ---: |
| One active replica for one hour | $0.027 |
| One active replica for 30 days (720 hours) | $19.44 |
| 100,000 billable HTTP requests | $0.04 |
| 0.5 GB of billable logs per day for 30 days | $34.50 |
| Combined 30-day example with 100,000 requests | $53.98 |

The compute estimate is `3600 × (0.25 × 0.000024 + 0.5 × 0.000003)` per active hour. These examples exclude egress, package and CI charges, taxes and discounts. Monthly [Consumption grants](https://learn.microsoft.com/en-us/azure/container-apps/billing) are shared per subscription. They cover up to 180,000 vCPU-seconds, 360,000 GiB-seconds and two million HTTP requests when available. Check remaining Azure student credit and billing terms. Local Kind avoids Azure usage. For a brief cloud demo, agree on the duration and cleanup window first. [Log ingestion can exceed the daily cap](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap), and [budget alerts do not stop spending](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets).

## Validate locally

Run the commands below from the repository root in PowerShell 7 with Terraform 1.6 or later in the 1.x series on PATH. The checked-in provider lock selects AzureRM 4.x. Initialization downloads providers.

```powershell
terraform -chdir=infrastructure/terraform fmt -check
terraform -chdir=infrastructure/terraform init -backend=false -input=false
terraform -chdir=infrastructure/terraform validate
```

## Prepare an authorized plan

Obtain permission to access the subscription. Use an isolated checkout on encrypted, access-controlled storage outside shared or synchronized folders. This configuration uses local state by default. Use separate state for each environment. Keep the state and backups until cleanup is verified. Terraform can record sensitive values in both plans and state, including private registry credentials. Exclude these from source control, screenshots, shared CI logs and artifacts. [Terraform sensitive data handling](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

Use an account authorized to manage the dedicated resource group and its resources, including resource group creation. Check for existing resources with the same names. Automatic provider registration is disabled. If either provider below is unregistered, ask the subscription administrator to review registration before proceeding. Use [Azure CLI interactive authentication](https://learn.microsoft.com/en-us/cli/azure/authenticate-azure-cli-interactively) and verify the active tenant and subscription.

```powershell
az login --tenant "<approved-tenant-id>"
az account set --subscription "<approved-subscription-id>"
az account show --query "{subscription:id,tenant:tenantId,name:name}"
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
az provider show --namespace Microsoft.App --query registrationState
az provider show --namespace Microsoft.OperationalInsights --query registrationState
```

Use the GHCR image and digest from a successful, scanned GitHub Actions release. The local Kind registry is private to Docker. Verify the source commit, package visibility, health endpoint and digest before preparing a plan. Replace the example below with an actual lowercase image reference.

```powershell
$env:TF_VAR_image = "ghcr.io/<owner>/<repository>@sha256:<64-lowercase-hex-digits>"
$env:TF_VAR_environment = "development"
$env:TF_VAR_location = "eastus"
```

For another application, set `TF_VAR_port` and `TF_VAR_health_path` to match its HTTP listener and health endpoint. For private packages only, supply both of the following values in a dedicated shell. Use a separate account with read access to the package, a classic token scoped to `read:packages` and organization SSO authorization if required. Terraform configures an app secret and a GHCR registry reference. [GitHub container registry permissions](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)

```powershell
$env:TF_VAR_ghcr_username = Read-Host "GHCR username"
$env:TF_VAR_ghcr_token = Read-Host "GHCR pull token" -MaskInput
```

```powershell
terraform -chdir=infrastructure/terraform init -input=false
terraform -chdir=infrastructure/terraform plan -out=release.tfplan
terraform -chdir=infrastructure/terraform show release.tfplan
```

Review the resource names, location, target subscription, image digest, ingress exposure, projected cost, planned lifetime and any replacements or deletions. Stop if the plan includes unrelated resources. Record explicit owner approval for that exact plan and budget before applying. Replan and renew approval if the inputs or state change.

## Apply and verify only after explicit approval

Applying a saved plan starts immediately. Run the first command alone. After success, run the remaining checks. [Saved plan behavior](https://developer.hashicorp.com/terraform/tutorials/cli/plan)

```powershell
terraform -chdir=infrastructure/terraform apply release.tfplan
```

```powershell
terraform -chdir=infrastructure/terraform output -raw image
$url = terraform -chdir=infrastructure/terraform output -raw application_url
Invoke-RestMethod "$url/health"
Invoke-RestMethod "$url/version"
```

For the sample, check for a healthy response and compare the commit with the release. Check the revision, replica health, ingress and workspace logs in Azure. For a failed revision, inspect the GHCR digest and pull access, CPU architecture, target port, probe path and startup time. To restore a version, plan the last verified digest and request approval for the replacement plan. Database changes require their own recovery procedure.

## Cleanup requires separate destructive approval

Use the same workspace, subscription and input values. Confirm the resource group contains only this demo. Inventory any resources created outside Terraform and preserve required logs before removal. Review the destruction plan, including the resource group, with the owner.

```powershell
terraform -chdir=infrastructure/terraform plan -destroy -out=cleanup.tfplan
terraform -chdir=infrastructure/terraform show cleanup.tfplan
```

Only after receiving explicit approval for that removal, run the following command.

```powershell
terraform -chdir=infrastructure/terraform apply cleanup.tfplan
```

Verify the resource group is gone in the portal and review later cost reports for residual charges. Clear any session credentials, retire the temporary GHCR token and handle saved plans, state and backups under the approved retention policy.
