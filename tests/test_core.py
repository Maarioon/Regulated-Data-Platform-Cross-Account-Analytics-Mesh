from mesh.access import explain
from mesh.compact import MB, plan
from mesh.schema import check

ROLE = "arn:aws:iam::222222222222:role/analyst"
BUCKET = {"Statement": [{"Effect": "Allow", "Principal": {"AWS": ROLE}, "Action": "s3:GetObject"}]}
ROLEPOL = {"Statement": [{"Effect": "Allow", "Action": ["s3:GetObject"]}]}
KEY = {"Statement": [{"Effect": "Allow", "Principal": {"AWS": ROLE}, "Action": ["kms:Decrypt", "kms:GenerateDataKey"]}]}


def test_all_layers_allow():
    assert explain(ROLE, BUCKET, ROLEPOL, KEY) == {"allowed": True, "denied_by": []}


def test_each_layer_can_deny_and_is_named():
    assert explain(ROLE, {"Statement": []}, ROLEPOL, KEY)["denied_by"] == ["bucket_policy"]
    assert explain(ROLE, BUCKET, {"Statement": []}, KEY)["denied_by"] == ["role_policy"]
    assert explain(ROLE, BUCKET, ROLEPOL, {"Statement": []})["denied_by"] == ["kms_key_policy"]


def test_schema_compatibility():
    old = {"id": {"type": "string", "required": True}, "amt": {"type": "int", "required": False}}
    assert check(old, dict(old, note={"type": "string", "required": False})) == []
    assert len(check(old, {"amt": {"type": "string", "required": False}})) == 2
    assert check(old, dict(old, x={"type": "int", "required": True}))


def test_compaction_batches():
    files = [(f"f{i}", 20 * MB) for i in range(30)] + [("big", 300 * MB)]
    batches = plan(files)
    assert all(sum(20 for _ in b) * MB <= 256 * MB + 20 * MB for b in batches)
    assert "big" not in sum(batches, [])
    assert sum(len(b) for b in batches) >= 28
