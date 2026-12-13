# Architecture and checklist

Use a same-origin React/TypeScript dashboard and FastAPI API over PostgreSQL. A separate process runs a bounded loopback HTTP checkout workload. Benchmarks and runtime share feature extraction and inference. Correlate anomalous service windows into incidents with evidence and recovery. Keep controls separate from inference inputs.

1. Inspect environment and initialize repository.
2. Capture healthy and fault traces, train on disjoint runs and benchmark held-out runs.
3. Implement schema, ingestion, sessions, worker and evidence queries.
4. Build dashboard, investigation, explorers, settings and laboratory.
5. Verify against PostgreSQL and Chromium, package Compose, CI and documentation.
