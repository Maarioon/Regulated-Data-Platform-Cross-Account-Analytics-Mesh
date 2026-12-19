# Regulated Data Platform & Cross-Account Analytics Mesh

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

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

Full detail, with Windows and macOS/Linux commands, expected output and troubleshooting, is in the [step-by-step guide](docs/STEP-BY-STEP.md). The short version:

1. Install Git and Python 3.11+ (add Docker Desktop and Terraform if the guide's prerequisites list them).
2. Clone and enter the repo: `git clone https://github.com/Maarioon/Regulated-Data-Platform-Cross-Account-Analytics-Mesh.git` then `cd` into it.
3. Create and activate a virtual environment: `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (macOS/Linux).
4. Install and test:

```bash
pip install -r requirements-dev.txt && python -m pytest
cd terraform && terraform init -backend=false && terraform validate
```

5. Continue with *Build and understand it, step by step* in the guide to run the stack, deploy and adapt it.

## How to prove it works

- `pytest`: each denial layer is reported; compatible/incompatible schema changes; compaction batches respect size limits.
- `terraform validate`.

## Layout

Every tracked file and what it is for (the step-by-step guide explains each one in depth):

| Path | What it is |
|---|---|
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `mesh/access.py` | Evaluate whether a cross-account principal can read an object. |
| `mesh/compact.py` | Plan compaction: bundle small files into batches near a target size. |
| `mesh/schema.py` | Backward-compatibility rules for producer schema changes. |
| `requirements-dev.txt` | Python dependencies |
| `terraform/main.tf` | Terraform configuration (6 resources, 1 variables) |
| `terraform/versions.tf` | Terraform and provider version pins |
| `tests/test_core.py` | Unit tests (4 test functions) |

## License

MIT
