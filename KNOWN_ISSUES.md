# Scope and limitations

## V3 evidence limits

All prospective scores are from one four-service checkout topology. Four of 40 first-fault windows omitted the primary root. The ranker missed four additional visible roots. HTTP 409 rejection follows an explicit observed-status rule. Calibration on development slightly worsened validation log loss. External RCAEval captures lacked usable HTTP status fields. Production generalization, public live operation and end-to-end alerting latency remain unverified.

## Historical release limitations

- The verified deployment is the private cloud preview plus local Compose. Public hosting and public GitHub publication are outside the selected delivery scope. Remote CI, disaster recovery, long-duration load and multi-host deployment have no verification results.
- Accounts own personal workspaces. Guests operate private labs and visitors read the common replay. Team invitations and fine-grained administrator/operator/viewer assignments are pending.
- The sampling topology is small. Class weights are uncalibrated. Drift detection, external validation of the trained checkout models, optional temporal deep learning and deployment-aware RCA weighting are pending.
- Connected analysis uses spans. Standalone metrics, logs and deployment records are persisted and queryable. They do not independently trigger the trace-trained detector. Latest related logs and deployment records are available in the incident detail API.
- The single worker checks one connected bucket per cycle. Each bucket contributes at most 2,048 spans to inference. Late and excess spans stay searchable. A high-volume rollout needs capacity measurements and partitioned workers.
- Explorer filters, direct-edge topology and a bounded overview are implemented. Arbitrary graph traversal, advanced drift dashboards, saved searches and organization-wide dashboards are pending.
- Retention runs periodically and rate limits are in memory. Sustained write quotas, multi-instance limits, distributed rate limiting and a formal external security review are pending.
- Unit and browser tests ran locally. The installed Starlette version emitted an upstream TestClient deprecation warning; the tested requests completed successfully.
- The frozen replay ends at its last recorded window. A final open incident can remain in that historical view. Live lab runs continue capturing recovery for 12 seconds.

The later challenge reduced detector F1 to .532 and RCA Top-1 to .48. A fixed-limit detector gave fewer false positives. The frozen classifier often assigns a known class to unseen failures. External trace status fields lacked the required HTTP evidence. Candidate rankings can change during recovery and related symptoms can yield more than one incident. Use the new challenge results alongside the original controlled benchmark.
