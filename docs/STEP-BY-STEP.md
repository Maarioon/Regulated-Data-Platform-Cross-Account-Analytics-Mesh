# Regulated Data Platform & Cross-Account Analytics Mesh: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Deploy the infrastructure](#deploy-the-infrastructure)
8. [Verify it works](#verify-it-works)
9. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
10. [Make it your own](#make-it-your-own)
11. [Troubleshooting](#troubleshooting)
12. [Clean up](#clean-up)
13. [Further reading](#further-reading)

## What you are building

Share data across accounts under encryption, audit and residency rules: a policy-alignment checker, schema-drift gate and compaction planner.

**The problem it solves.** Finance, healthcare and telecom teams must share datasets across business units while enforcing encryption, access auditing and residency. In practice the failures are KMS/bucket/IAM mismatches, schema drift and small-file bloat.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Intermediate |
| Time to reproduce | 3 to 5 hours including cloud deployment |
| What you need | Git, Python 3.11+, Terraform 1.5+, AWS CLI v2 |
| Cloud cost | Deploying the Terraform creates billable AWS resources; see [Clean up](#clean-up). Running the tests costs nothing. |

**How much has been verified.** The unit tests pass (4 tests on the last run). `terraform validate` passes for the Terraform in this repo, but it has **not** been applied to a real AWS account by the author, so read the plan carefully before you apply. Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |
| Terraform 1.6.0+ | `winget install --id Hashicorp.Terraform -e` | `brew install hashicorp/tap/terraform` | `terraform version` |
| AWS CLI v2 | `winget install --id Amazon.AWSCLI -e` | `brew install awscli` | `aws --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

**An AWS account** is also required for the deployment steps. Create one at <https://aws.amazon.com>, then create an IAM user or SSO profile for yourself (do not use the root user for daily work), and configure it:

```bash
aws configure sso        # recommended: short-lived credentials
# or: aws configure         # access key + secret for an IAM user
aws sts get-caller-identity   # prints the account you are about to change
```
Always run that last command before `terraform apply`. It prints the account ID and ARN that Terraform will act on. **Never paste that account ID into a public repository, issue or screenshot.**

## Get the code

```bash
git clone https://github.com/Maarioon/Regulated-Data-Platform-Cross-Account-Analytics-Mesh.git
cd Regulated-Data-Platform-Cross-Account-Analytics-Mesh
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `mesh/__init__.py` | Package marker |
| `mesh/access.py` | Evaluate whether a cross-account principal can read an object. |
| `mesh/compact.py` | Plan compaction: bundle small files into batches near a target size. |
| `mesh/schema.py` | Backward-compatibility rules for producer schema changes. |
| `requirements-dev.txt` | Python dependencies |
| `terraform/.terraform.lock.hcl` | Pinned provider checksums (commit this file) |
| `terraform/main.tf` | Terraform configuration (6 resources, 1 variables) |
| `terraform/versions.tf` | Terraform and provider version pins |
| `tests/__init__.py` | Package marker |
| `tests/test_core.py` | Unit tests (4 test functions) |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
4 passed, 1 warning in 0.06s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. A central S3 lake bucket enforces TLS and SSE-KMS with a customer-managed key whose...

**What and why.** A central S3 lake bucket enforces TLS and SSE-KMS with a customer-managed key whose policy grants specific consumer roles in other accounts.

**Implemented in Terraform.** This step is infrastructure, so it is built by these resources (see the full variable and resource tables in [Deploy the infrastructure](#deploy-the-infrastructure)):

| Resource | Name | Purpose |
|---|---|---|
| `aws_kms_key` | `lake` | Customer-managed encryption key (rotation on) used to encrypt data at rest |
| `aws_s3_bucket` | `lake` | S3 bucket |
| `aws_s3_bucket_server_side_encryption_configuration` | `lake` | Default encryption for a bucket |
| `aws_s3_bucket_public_access_block` | `lake` | Blocks all public access to a bucket |
| `aws_s3_bucket_policy` | `lake` | Bucket policy (who may do what) |

To build this step yourself: copy the resource blocks into your own `.tf` file, change the names, run `terraform validate`, then `terraform plan` and read the plan before applying.

**Checkpoint 1.** Re-read the files above and confirm you can explain what each one does before moving on. If a test fails, the failure message names the exact function and the expected value.

### Step 2. Glue jobs and the Data Catalog serve Athena/Redshift; consumers assume cross-account...

**What and why.** Glue jobs and the Data Catalog serve Athena/Redshift; consumers assume cross-account roles.

**Implemented in Terraform.** This step is infrastructure, so it is built by these resources (see the full variable and resource tables in [Deploy the infrastructure](#deploy-the-infrastructure)):

| Resource | Name | Purpose |
|---|---|---|
| `aws_glue_catalog_database` | `mesh` | Glue Data Catalog database |

To build this step yourself: copy the resource blocks into your own `.tf` file, change the names, run `terraform validate`, then `terraform plan` and read the plan before applying.

**Checkpoint 2.** Re-read the files above and confirm you can explain what each one does before moving on. If a test fails, the failure message names the exact function and the expected value.

### Step 3. Cross-account access works only when three policies align (bucket, IAM role, KMS key).

**What and why.** Cross-account access works only when three policies align (bucket, IAM role, KMS key). `access.py` evaluates all three and reports which layer denies.

**Files for this step:** `mesh/access.py`

`mesh/access.py` explained: Evaluate whether a cross-account principal can read an object. All three layers must allow.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `_allows` | def | `(policy: dict, principal: str, action: str) -> bool` | see source |
| `explain` | def | `(principal: str, bucket_policy: dict, role_policy: dict, key_policy: dict) -> dict` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `_allows` (line 5)
  - **Takes** `policy` (`dict`), `principal` (`str`), `action` (`str`)
  - **Decides on** `st.get('Effect') != 'Allow'`; `(principal in pr or '*' in pr or (not pr)) and (action in acts or '*' in acts or`
  - **Calls** `any`
  - **Returns** `False`; `True`
- `explain` (line 19)
  - **Takes** `principal` (`str`), `bucket_policy` (`dict`), `role_policy` (`dict`), `key_policy` (`dict`)
  - **Calls** `_allows`
  - **Returns** `{'allowed': not denied, 'denied_by': denied}`

<details>
<summary><code>mesh/access.py</code> (26 lines) &mdash; click to read the full file</summary>

```python
"""Evaluate whether a cross-account principal can read an object. All three layers must allow."""
from __future__ import annotations


def _allows(policy: dict, principal: str, action: str) -> bool:
    for st in policy.get("Statement", []):
        if st.get("Effect") != "Allow":
            continue
        pr = st.get("Principal", {}).get("AWS", st.get("Principal"))
        pr = [pr] if isinstance(pr, str) else (pr or [])
        acts = st.get("Action", [])
        acts = [acts] if isinstance(acts, str) else acts
        if (principal in pr or "*" in pr or not pr) and (action in acts or "*" in acts or any(
                a.endswith("*") and action.startswith(a[:-1]) for a in acts)):
            return True
    return False


def explain(principal: str, bucket_policy: dict, role_policy: dict, key_policy: dict) -> dict:
    layers = {
        "bucket_policy": _allows(bucket_policy, principal, "s3:GetObject"),
        "role_policy": _allows(role_policy, principal, "s3:GetObject"),
        "kms_key_policy": _allows(key_policy, principal, "kms:Decrypt"),
    }
    denied = [k for k, v in layers.items() if not v]
    return {"allowed": not denied, "denied_by": denied}
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 4. Producers are checked against the registered schema before ingestion; compaction plans...

**What and why.** Producers are checked against the registered schema before ingestion; compaction plans merge small files into target-sized ones.

**Status of this step.** This repository documents the step as part of the design, but does not ship a separate source file for it. To build it yourself: write the smallest module or script that does exactly this one job, give it a unit test in `tests/` that fails first, then connect it to the neighbouring steps using the data shapes shown in the surrounding code.

### Step 5. Supporting files that wire the pieces together

**What and why.** Supporting files that wire the pieces together

**Files for this step:** `mesh/compact.py`, `mesh/schema.py`

`mesh/compact.py` explained: Plan compaction: bundle small files into batches near a target size.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `plan` | def | `(files: list[tuple[str, int]], small: int=64 * MB, target: int=256 * MB) -> list[list[str]]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `plan` (line 7)
  - **Takes** `files` (`list[tuple[str, int]]`), `small` (`int`), `target` (`int`)
  - **Decides on** `len(cur) > 1`; `sz >= small`; `size + sz > target and cur`
  - **Returns** `[b for b in batches if len(b) > 1]`

<details>
<summary><code>mesh/compact.py</code> (19 lines) &mdash; click to read the full file</summary>

```python
"""Plan compaction: bundle small files into batches near a target size."""
from __future__ import annotations

MB = 1024 * 1024


def plan(files: list[tuple[str, int]], small: int = 64 * MB, target: int = 256 * MB) -> list[list[str]]:
    batches, cur, size = [], [], 0
    for name, sz in sorted(files):
        if sz >= small:
            continue
        if size + sz > target and cur:
            batches.append(cur)
            cur, size = [], 0
        cur.append(name)
        size += sz
    if len(cur) > 1:
        batches.append(cur)
    return [b for b in batches if len(b) > 1]
```

</details>

`mesh/schema.py` explained: Backward-compatibility rules for producer schema changes.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `check` | def | `(old: dict, new: dict) -> list[str]` | schema: {field: {"type": str, "required": bool}} |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `check` (line 5): schema: {field: {"type": str, "required": bool}}
  - **Takes** `old` (`dict`), `new` (`dict`)
  - **Decides on** `f not in new`; `new[f]['type'] != spec['type']`; `f not in old and spec.get('required')`; `spec.get('required')`
  - **Returns** `problems`

<details>
<summary><code>mesh/schema.py</code> (18 lines) &mdash; click to read the full file</summary>

```python
"""Backward-compatibility rules for producer schema changes."""
from __future__ import annotations


def check(old: dict, new: dict) -> list[str]:
    """schema: {field: {"type": str, "required": bool}}"""
    problems = []
    for f, spec in old.items():
        if f not in new:
            if spec.get("required"):
                problems.append(f"required field {f} removed")
            continue
        if new[f]["type"] != spec["type"]:
            problems.append(f"field {f} changed type {spec['type']} -> {new[f]['type']}")
    for f, spec in new.items():
        if f not in old and spec.get("required"):
            problems.append(f"new field {f} is required (existing producers cannot supply it)")
    return problems
```

</details>

**Checkpoint 5.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

## Deploy the infrastructure

> **Read this first.** The commands below create real AWS resources in your account, and some of them cost money while they exist. `terraform plan` is free and changes nothing, so always run it and read it before `apply`. When you finish experimenting run `terraform destroy` (see [Clean up](#clean-up)).

### Terraform root: `terraform`

Files: `main.tf`, `versions.tf`. Providers: aws.

**Variables you can set**

| Variable | Type | Default | Meaning |
|---|---|---|---|
| `consumer_account_id` | `string` | `"222222222222"` | see the file |

**Resources it creates and why each exists**

| Resource | Name | Purpose |
|---|---|---|
| `aws_kms_key` | `lake` | Customer-managed encryption key (rotation on) used to encrypt data at rest |
| `aws_s3_bucket` | `lake` | S3 bucket |
| `aws_s3_bucket_server_side_encryption_configuration` | `lake` | Default encryption for a bucket |
| `aws_s3_bucket_public_access_block` | `lake` | Blocks all public access to a bucket |
| `aws_s3_bucket_policy` | `lake` | Bucket policy (who may do what) |
| `aws_glue_catalog_database` | `mesh` | Glue Data Catalog database |

**Step 1. Move into the folder and download the providers**

```bash
cd terraform
terraform init
```
`init` downloads the provider plugins and prepares the working directory. It is safe to run repeatedly.

**Step 2. Format and validate** (catches typos and wrong argument names without touching AWS)

```bash
terraform fmt -check
terraform validate
```
You should see `Success! The configuration is valid.`

**Step 3. (Optional) override variables.** Create `terraform.tfvars` next to the `.tf` files. It is git-ignored, so values stay private:

```hcl
consumer_account_id = "222222222222"
```
**Step 4. Preview the changes**

```bash
terraform plan -out tfplan
```
Read the list. `+` means create, `~` update in place, `-` destroy. On a first run you should see only `+` lines. If you see anything you do not understand, stop and ask before continuing.

**Step 5. Apply exactly the plan you reviewed**

```bash
terraform apply tfplan
```
**Step 6. Confirm the result**

```bash
terraform output
terraform state list
```
<details>
<summary><code>terraform/main.tf</code> (95 lines) &mdash; click to read the full file</summary>

```hcl
provider "aws" {
  region = "us-east-1"
}

data "aws_caller_identity" "me" {}

variable "consumer_account_id" {
  type    = string
  default = "222222222222"
}

data "aws_iam_policy_document" "key" {
  statement {
    sid       = "Admin"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.me.account_id}:root"]
    }
  }
  statement {
    sid       = "ConsumerDecrypt"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${var.consumer_account_id}:root"]
    }
  }
}

resource "aws_kms_key" "lake" {
  description         = "regulated data lake"
  enable_key_rotation = true
  policy              = data.aws_iam_policy_document.key.json
}

resource "aws_s3_bucket" "lake" {
  bucket = "regulated-lake-${data.aws_caller_identity.me.account_id}"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.lake.arn
    }
  }
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

data "aws_iam_policy_document" "bucket" {
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.lake.arn, "${aws_s3_bucket.lake.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
  statement {
    sid       = "ConsumerRead"
    actions   = ["s3:GetObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.lake.arn, "${aws_s3_bucket.lake.arn}/*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${var.consumer_account_id}:root"]
    }
  }
}

resource "aws_s3_bucket_policy" "lake" {
  bucket = aws_s3_bucket.lake.id
  policy = data.aws_iam_policy_document.bucket.json
}

resource "aws_glue_catalog_database" "mesh" {
  name = "mesh"
}
```

</details>

<details>
<summary><code>terraform/versions.tf</code> (9 lines) &mdash; click to read the full file</summary>

```hcl
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}
```

</details>

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_core.py` | `test_all_layers_allow` | All layers allow. |
| `tests/test_core.py` | `test_each_layer_can_deny_and_is_named` | Each layer can deny and is named. |
| `tests/test_core.py` | `test_schema_compatibility` | Schema compatibility. |
| `tests/test_core.py` | `test_compaction_batches` | Compaction batches. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

**Further checks suggested by the project:**

- `pytest`: each denial layer is reported; compatible/incompatible schema changes; compaction batches respect size limits.
- `terraform validate`.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (28 lines) &mdash; click to read the full file</summary>

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest -q

  terraform:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.9.8 }
      - run: terraform -chdir=terraform fmt -check -recursive
      - run: terraform -chdir=terraform init -backend=false -input=false
      - run: terraform -chdir=terraform validate
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Set your own values.** Put your region, domain names and sizing in `terraform.tfvars`; nothing account-specific is committed. Never commit state files or credentials.
4. **Change one resource at a time.** Edit a `.tf` file, run `terraform plan`, read the diff, apply, and commit. Small steps are easy to roll back.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

### Design decisions you should understand before changing anything

| Challenge | Approach |
|---|---|
| KMS/bucket/IAM mismatch | `access.explain` names the layer that blocks the request |
| Schema drift | Type changes and removed required fields are rejected; added optional fields allowed |
| Small-file bloat | Planner targets 128-512 MB outputs and lists the files to merge |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |
| `Error: No valid credential sources found` | AWS credentials missing or expired | `aws sso login` or `aws configure`, then `aws sts get-caller-identity` |
| `AccessDenied` during apply | The IAM identity lacks permission | Attach the permissions the failing service needs; the message names the action |
| `BucketAlreadyExists` / name taken | S3 and some other names are global | Add a unique suffix variable to the name |
| `Error acquiring the state lock` | A previous run was interrupted | Confirm nobody else is running, then `terraform force-unlock <ID>` |
| Plan wants to destroy something unexpectedly | Resource renamed or moved | Use `terraform state mv` or a `moved` block instead of recreating |
| Provider download fails (`PROTOCOL_ERROR`, timeout) | Flaky network | Re-run `terraform init`; set `TF_PLUGIN_CACHE_DIR` to cache providers |

## Clean up

Destroy cloud resources as soon as you finish so they stop costing money:

```bash
terraform destroy
```
Review the list, type `yes`, and wait. Afterwards check the AWS console (or `terraform state list`, which should be empty). Some resources such as KMS keys are scheduled for deletion after a waiting period; that is normal.

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Terraform AWS provider docs](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [pytest documentation](https://docs.pytest.org/)
- [AWS documentation](https://docs.aws.amazon.com/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)

