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
