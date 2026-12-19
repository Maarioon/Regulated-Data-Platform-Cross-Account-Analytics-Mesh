# Hands-on walkthrough: share regulated data across AWS accounts without losing control

One team (the **producer**) owns sensitive data; another team in a **different AWS account** (the **consumer**) needs to analyse it. Cross-account access in AWS fails in a very specific, frustrating way: **three separate policies must all say yes**, and "Access Denied" does not tell you which one said no. This project makes that explicit with an access explainer, and adds two other data-mesh disciplines as tested code: **schema compatibility checks** (so a producer cannot break consumers) and **small-file compaction planning** (so analytics stays fast and cheap).

Time: about 90 minutes. Python 3.11+ locally. Terraform 1.6+ and a lab AWS account for the cloud part (the consumer account ID is a placeholder).

---

## Step 1. Tests

```powershell
git clone https://github.com/Maarioon/Regulated-Data-Platform-Cross-Account-Analytics-Mesh.git
cd Regulated-Data-Platform-Cross-Account-Analytics-Mesh
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

## Step 2. The three-layer rule (`mesh/access.py`)

To read an S3 object encrypted with a customer-managed KMS key from another account, **all three** must allow:

| Layer | Lives in | Must allow |
|---|---|---|
| Bucket policy | producer account (on the bucket) | `s3:GetObject` for the consumer principal |
| Role policy | consumer account (on the analyst's role) | `s3:GetObject` on that bucket |
| KMS key policy | producer account (on the key) | `kms:Decrypt` for the consumer principal |

`explain(principal, bucket_policy, role_policy, key_policy)` evaluates simplified versions of the three and tells you which layers say no. Real outputs for the consumer role `arn:aws:iam::222222222222:role/analyst`:

```text
all three allow                         -> {'allowed': True,  'denied_by': []}
key policy missing                      -> {'allowed': False, 'denied_by': ['kms_key_policy']}
nothing granted anywhere                -> {'allowed': False, 'denied_by': ['bucket_policy', 'role_policy', 'kms_key_policy']}
```

Wildcards such as `s3:Get*` in the role policy are understood. Limits to know: this explainer handles only `Allow` statements and ignores `Deny`, conditions, `NotAction`, VPC endpoint policies and SCPs, so it teaches the model; AWS's own **IAM policy simulator** and **IAM Access Analyzer** are the authority.

## Step 3. Protect consumers from breaking changes (`mesh/schema.py`)

A producer changing a column can silently break every downstream report. `check(old, new)` takes schemas like `{"amt": {"type": "int", "required": True}}` and lists breaking changes:

- a **required** field removed,
- a field whose **type changed**,
- a **new required** field (existing producers that cannot supply it would start failing).

Real run, changing `amt` from `int` to `string` and adding a required `region`:

```text
['field amt changed type int -> string',
 'new field region is required (existing producers cannot supply it)']
```

Adding an optional field (`extra`, not required) returns `[]`: it is a safe, backward-compatible change. Put `check` in the producer's CI so a breaking schema never merges without a version bump and a deprecation plan.

## Step 4. Fix the "small files" problem (`mesh/compact.py`)

Thousands of tiny files make queries slow (every file is a request) and expensive. `plan(files, small=64 MB, target=256 MB)` ignores files already at least 64 MB and groups the small ones, in name order, into batches that stay under 256 MB. Batches of one file are dropped (nothing to merge). Real run:

```python
plan([("a",10MB),("b",20MB),("c",100MB),("d",30MB),("e",200MB),("f",5MB)])
# [['a', 'b', 'd', 'f']]          big files c and e are left alone
plan([("x",60MB),("y",63MB),("z",50MB),("w",70MB)])
# [['x', 'y', 'z']]               w is 70 MB, already big enough
```

Feed a batch to your compaction job (a Glue or Spark job that reads those files and writes one bigger Parquet file), then delete the originals only after verifying row counts.

## Step 5. The infrastructure (`terraform/main.tf`)

- **KMS key** with rotation and an explicit key policy: the producer account root administers it, and the consumer account may `Decrypt` and `GenerateDataKey`. The default consumer ID `222222222222` is a **placeholder** (never use a placeholder in production; pass `-var consumer_account_id=<real id>`).
- **S3 bucket** `regulated-lake-<producer account id>` encrypted with that key, public access fully blocked.
- **Bucket policy** denying any request not over TLS (`aws:SecureTransport = false`), and allowing the consumer account to `GetObject` and `ListBucket`.

Granting the account root of the consumer lets that account's administrators delegate to specific roles, so you still need the consumer-side **role policy** (layer 2). For regulated data, tighten this by naming specific consumer roles and adding conditions (for example `aws:PrincipalOrgID`).

```powershell
aws sso login
cd terraform
terraform init
terraform validate
terraform plan -var consumer_account_id=<consumer id> -out tfplan
```

## Step 6. Test the real access path

In the consumer account, assume the analyst role and run `aws s3 cp s3://regulated-lake-<producer id>/sample.parquet .`. When it fails, run the explainer with your actual policies to see the layer, then confirm with `aws iam simulate-principal-policy`.

## Exercises

1. Teach `explain` to honour `Deny` statements.
2. Add an `aws:PrincipalOrgID` condition to the bucket policy and the key policy.
3. Make `check` allow *widening* a type (`int` to `long`) but not narrowing.
4. Add a `Glue` Data Catalog resource-share via AWS Lake Formation for column-level access.
5. Add a compaction Glue job and wire `plan` output into it.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `AccessDenied` on GetObject with correct S3 policies | KMS key policy missing | Add `kms:Decrypt` to the key policy for the consumer |
| `explain` says allowed but AWS denies | Explainer ignores Deny, SCPs, conditions | Check with the policy simulator and Access Analyzer |
| Bucket policy rejected | Placeholder account ID | Use the real consumer account ID |

## Clean up

Empty the bucket, `terraform destroy` (the KMS key schedules deletion after 7 to 30 days).
