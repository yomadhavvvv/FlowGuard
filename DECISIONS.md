# Decisions

## V3 policy

Freeze the model and decision thresholds before the prospective capture. Select the robust median-deviation detector, XGBoost without history and transparent peer-relative ranking on validation. Preserve historical captures, models and reports for paired comparisons. [Selection and ablations](docs/v3_evaluation.md)

- Use a same-origin React/TypeScript console and FastAPI API. PostgreSQL is the only database. Versioned SQL migrations and psycopg keep the schema, constraints and transaction boundaries inspectable.
- Use a personal workspace per account for the private release. A separate read-only historical application opens immediately, and live labs are guest-isolated. A global DB constraint limits the worker to one active scenario.
- Use lightweight HTTP servers bound to loopback for the checkout application. They share a worker process but communicate through real sockets. Fault control stays outside the span-to-feature contract.
- Collect and freeze measured data. Hold out complete chronological runs, train CPU models and report simpler baselines even when they outperform the learned estimators.
- Use native XGBoost TreeSHAP for local class-margin contributions and separate trace-based evidence for candidate ranking. Keep HTTP status and duration inputs explicit.
- Prefer direct SVG charts and React components for the small measured series. Lucide supplies icons. PostgreSQL carries durable processing state, and SSE plus polling updates the console.
- Package one shared CPU image. Combine build steps to fit VFS storage. Optional certificate secrets support cloud proxy trust at build time. The preview's HTTPS cookie setting is separate from local HTTP development.
- Deliver source and genuine measurements privately. The original project code and generated checkout dataset use the MIT license. Reproduce the independent public experiment by downloading its pinned source rather than redistributing the raw files.

The public edition is a static, immutable benchmark replay. Full-stack registration and live controls stay within the separate Compose deployment. Ranker propagation evidence follows observed trace and parent-span identities. Keep model parameters frozen and treat the challenge ablations as hypotheses until validated independently.
