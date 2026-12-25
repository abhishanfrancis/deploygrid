# Measurements from the local workspace

## Delivery records

The recorded environment was Windows 11 x64, Docker Desktop with Linux containers, single-node Kind, one ready replica, Trivy with a populated cache, one Uvicorn worker and a production Next.js server. The desktop and Kind workload shared a host. Durations include orchestration and local process startup. The first seven persisted attempts are counted. The record spans debugging and intentional failures.

| Attempt | Result | Seconds | What changed |
|---|---|---:|---|
| 1 | Failed | 6.13 | Docker Desktop could not reach the host loopback registry |
| 2 | Success | 16.95 | Built, scanned, published inside Kind, deployed and verified |
| 3 | Rolled back | 35.23 | Probe returned 503, previous release verified |
| 4 | Success | 0.94 | Restore selected digest. Initial browser assertion hit an expired port |
| 5 | Success | 0.78 | Repeat restoration, health and browser checks passed |
| 6 | Success | 15.32 | New source revision, build through health verification from the console |
| 7 | Rolled back | 34.11 | Controlled readiness failure and verified restoration |

Runs 2 and 6 are normal builds. Runs 4 and 5 reuse the last verified digest. The workspace calculation is 4 successful runs / 7 terminal runs = 57.1%. Two of three healthy-build attempts succeeded including the early registry failure. Both intentional drills recovered. The sample was reachable and the live Kind pod matched the expected release digest after the second drill.

The second healthy release journal recorded Test 1.91 s, Source scan 0.72 s, Build 1.36 s, Image scan 0.27 s and Publish 2.33 s. These were cached builds. The chart uses actual timestamps. The second candidate spent about 26 seconds waiting for readiness. The interval from the worker's restoration decision to verified HTTP access was **0.87 s**. That interval excludes detection time. The first recovery took 0.67 s on the same cluster. The first drill exercised a different digest and the second one tested a failed configuration with a rebuilt image.

## Response times

One warm-up and 100 sequential GETs per endpoint with an HTTPX connection pool. Sign-in and discovery are outside the timer. Each request was timed with a monotonic clock. P95 is the inclusive 95th percentile. Monitoring supplied the loopback port to the live service.

| Route | Mean | Median | P95 | Successful |
|---|---:|---:|---:|---:|
| Authenticated GET /api/v1/projects | 4.01 ms | 3.85 ms | 5.51 ms | 100/100 |
| Kind sample GET /health | 4.76 ms | 3.87 ms | 9.30 ms | 100/100 |

Run `python -m scripts.benchmark` from the repository root with the virtual environment active after completing the [sample](local-setup.md). The script checks the current commit against the most recent successful run. Use a fresh workspace to compare results. The timings describe a single operator on loopback. Metrics Server was unavailable, so no CPU or memory samples were recorded. Hosted runner queue time, GHCR transfer time, cloud latency, concurrency and peak throughput were outside this measurement.


## Separate recording run

Capturing the [live demonstration](assets/demos/deployment-demo.mp4) added two runs to the same database after the benchmark window. The build-to-health run took 41.35 seconds and the drill took 60.56 seconds. The failed candidate returned HTTP 503 and the worker verified the restored digest 3.56 seconds after making the recovery decision. Playwright checked the application commit. Video playback is accelerated. All durations here come from backend timestamps.

Across the nine attempts, five finished successfully, three intentionally broken configurations automatically recovered and one registry push failed before deployment. The UI counts restorations as failed candidates. Its success rate now reflects five of nine attempts (55.6%). The screenshots show the earlier seven-attempt window.

A final manual restore on the updated API took 1.74 seconds. Playwright verified the health path and commit after the loopback address changed. The database then contained 10 attempts, six successful operations including the three manual restorations, three failed candidates with verified recovery and the initial registry failure. The seven-attempt chart and response-time sample above are a fixed benchmark window.


## Connected project

The [GitHub delivery record](testing.md#hosted-recovery) belongs to a second project. The verified build took 104.52 seconds, including GitHub scheduling and operator polling. Hosted logs gave 17 seconds for Test, 16 seconds for Build, 10 seconds for Scan and 7 seconds for Publish. Those step timestamps have one-second precision. The tagged GHCR release was deployed by matching the immutable digest.

For the next candidate GitHub completed the release job. Kubernetes issued a readiness failure after the candidate returned HTTP 503. The worker restored the previous healthy image in 0.66 seconds from the decision to verified recovery. The full delivery took 100.18 seconds. The healthy pod stayed ready during the failed rollout. This is one development observation on Kind, with a warm previous image.

The three hosted builds produced one registry rejection, one healthy rollout and one successful publication with an intentionally rejected candidate. Two of three published to GHCR and one of three candidates became the verified release. The hosted population and earlier local timing study have different execution paths.
