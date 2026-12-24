# System architecture

The operator runs one Next.js process and one FastAPI process on a trusted machine. Next.js serves the workspace and forwards requests on the same origin. The API owns authentication, validates inputs, stores history in SQLite and starts one serial delivery worker. Only the worker and an operator running the sample CLI have cluster access.

```mermaid
flowchart LR
    User[Operator] -->|loopback| UI[Next.js console]
    UI -->|cookie + JSON| API[FastAPI]
    API <--> DB[(SQLite)]
    API -->|dispatch| GH[GitHub REST]
    GH --> A[Actions on hosted Linux]
    A -->|publish| G[GHCR]
    A -->|release.json| GH
    W[Local delivery worker] -->|poll| GH
    W <--> DB
    W -->|kubectl| K[Private Kind API]
    K -->|pull pinned image| G
    W -->|loopback readiness| S[Sample service]
    W -->|opt-in bundled example| B[Docker + Trivy]
    B --> L[Kind-network registry]
    L -->|pre-pull by digest| K
```

## Connected repository

```mermaid
sequenceDiagram
    participant D as Console
    participant A as API and worker
    participant G as GitHub Actions
    participant R as GHCR
    participant K as Kind
    D->>A: Request branch deployment
    A->>G: Dispatch ref, request ID and build inputs
    G-->>A: Workflow run ID
    loop Until terminal conclusion
        A->>G: Read run and named job steps
        A-->>D: Persisted status on next poll
    end
    G->>G: Test, scan source, build, scan image
    alt Policy allows publication
        G->>R: Push image tagged with SHA
        R-->>G: Digest
        G-->>A: Download release artifact from run
        A->>A: Check run, SHA, stages, policy and metadata
        A->>K: Apply reviewed template using digest
        K->>R: Pull digest with project credentials
        K-->>A: Rollout plus HTTP check
    else Tests, build or policy fail
        G-->>A: Failed run and optional scan report
        A-->>D: Failed stage and available evidence
    end
```

Automatic mode adopts the latest eligible push on a watched branch. The bundled local path replaces the hosted steps with the fixed sample CLI, records the actual Git revision, and uses a local distribution registry. It cannot select another repository's code. The public Dockerfile for a connected project must be an approved repository-relative path.

## Release lifecycle

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    RUNNING --> FAILED: build, policy or artifact rejection
    RUNNING --> CANCELLED: before cluster apply
    RUNNING --> DEPLOYING: verified metadata
    QUEUED --> DEPLOYING: local sample or digest restore
    DEPLOYING --> VERIFYING
    VERIFYING --> SUCCESS: rollout and HTTP pass
    DEPLOYING --> ROLLING_BACK: apply failed with prior success
    VERIFYING --> ROLLING_BACK: unhealthy with prior success
    VERIFYING --> FAILED: no trusted previous version
    ROLLING_BACK --> ROLLED_BACK: verified restoration
    ROLLING_BACK --> FAILED: recovery check failed
```

Hosted job stages refine the running state into testing, building, scanning and publishing. Local runs expose the same individual stages. The single process serializes local work across projects. SQLite records a release snapshot before cluster mutation. Startup recovery marks interrupted mutations failed for operator review.

## Kind networking and health

```mermaid
flowchart LR
    API[Local worker] -->|private kubeconfig| K[Kind control plane]
    subgraph Per-project restricted namespace
        D[Deployment app] --> RS[Revision-specific ReplicaSet]
        RS --> P[Non-root application pod]
        S[ClusterIP Service app] -->|ready endpoints| P
        K --> D
        P --> Probe[Readiness and liveness HTTP]
    end
    API --> F[Loopback port forward]
    F --> S
    F -->|GET health path| API
```

The namespace is `dg-` followed by a UUID in hex. One desired replica rolls with one surge pod and zero unavailable. Input validation controls the port and probe path. Metrics Server is optional. The monitor checks ready replicas, restarts, HTTP health and CPU/memory when the metrics API responds. Port-forward URLs are temporary and process-local.

## Recovery

```mermaid
flowchart TD
    Bad[Candidate misses readiness] --> History{Earlier verified release?}
    History -->|No| Failed[Mark failed and retain evidence]
    History -->|Yes| Policy{Still authorized?}
    Policy -->|No| Failed
    Policy -->|Yes| Apply[Apply prior digest and probe config]
    Apply --> Check{Rollout and HTTP pass?}
    Check -->|Yes| Restored[Record ROLLED_BACK and prior release ID]
    Check -->|No| Failed
    Manual[Select a successful release] --> Trust[Verify production approval and release]
    Trust --> Replay[Create restoration run with selected digest]
    Replay --> CheckManual[Verify restored version as a new release]
```

During the HTTP 503 exercise the old pod continues serving while the candidate fails its own readiness probe. The worker reapplies the previous workload, opens a service forward and checks HTTP. A healthy old instance alone cannot mark the candidate successful. A first failed version has no predecessor. Operators manage persistent data and migrations separately.

## Persistent model

```mermaid
erDiagram
    PROJECT ||--o{ DEPLOYMENT : records
    DEPLOYMENT o|--o{ DEPLOYMENT : restores
    PROJECT {
        string id PK
        string name UK
        json config
        float created
        float auto_since
        int push_cursor
    }
    DEPLOYMENT {
        string id PK
        string project_id FK
        int run_id
        string sha
        string status
        json snapshot
        json stages
        json scan
        json release
        string rollback_id
        float started
        float completed
        text journal
    }
    AUDIT_EVENT {
        string id PK
        string actor
        string action
        string resource_id
        int http_status
        float created
    }
```

Project plus run ID is unique. Each environment has its own project with a separate namespace and history. Environment, revision, SHA, release coordinates, workflow references, error, durations, probe configuration and scan summaries come from the persisted snapshot and deployment row. Rollback references point to verified releases by ID. Audit events survive project deletion using a resource key without a cascading foreign key. The single workspace operator comes from server configuration. Session digests exist only in memory. The additive migration records SQLite user version 2. Back up the stopped workspace database before an upgrade.

## Azure

The [Terraform path](azure-deployment.md) consumes an immutable GHCR image independently. It provisions Container Apps with managed HTTPS ingress and Log Analytics once an operator has credentials and explicit budget approval. The console rollout target remains Kind.
