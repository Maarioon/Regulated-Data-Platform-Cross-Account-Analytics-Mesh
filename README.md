# Regulated Data Platform & Cross-Account Analytics Mesh

Share data across accounts under encryption, audit and residency rules: a policy-alignment checker, schema-drift gate and compaction planner.

![Architecture](docs/architecture.svg)

## Problem

Finance, healthcare and telecom teams must share datasets across business units while enforcing encryption, access auditing and residency. In practice the failures are KMS/bucket/IAM mismatches, schema drift and small-file bloat.

## Architecture

- A central S3 lake bucket enforces TLS and SSE-KMS with a customer-managed key whose policy grants specific consumer roles in other accounts.
- Glue jobs and the Data Catalog serve Athena/Redshift; consumers assume cross-account roles.
- Cross-account access works only when three policies align (bucket, IAM role, KMS key). `access.py` evaluates all three and reports which layer denies.
- Producers are checked against the registered schema before ingestion; compaction plans merge small files into target-sized ones.

| Component | Role |
|---|---|
| `mesh/access.py` | Three-layer decision: bucket policy, role policy, KMS key policy |
| `mesh/schema.py` | Backward-compatibility check for producer schema changes |
| `mesh/compact.py` | Groups small files into compaction batches |
| `terraform/` | CMK with cross-account grant, lake bucket with TLS/KMS enforcement, Glue database |

## Operational challenges and how this design handles them

| Challenge | Approach |
|---|---|
| KMS/bucket/IAM mismatch | `access.explain` names the layer that blocks the request |
| Schema drift | Type changes and removed required fields are rejected; added optional fields allowed |
| Small-file bloat | Planner targets 128-512 MB outputs and lists the files to merge |

## Getting started

```bash
pip install -r requirements-dev.txt && python -m pytest
cd terraform && terraform init -backend=false && terraform validate
```

## How to prove it works

- `pytest`: each denial layer is reported; compatible/incompatible schema changes; compaction batches respect size limits.
- `terraform validate`.

## Layout

```
src dirs   mesh
terraform/  infrastructure
tests/      unit tests
```

## License

MIT
