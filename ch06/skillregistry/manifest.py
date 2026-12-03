"""Skill bundles, content digests, canonical JSON and signed envelopes.

A bundle is the skill folder as a mapping {relative_path: text}. The manifest carries the
bundle's digest, so a signature over the manifest also covers every file in the folder."""
import hashlib, json, copy
import ed25519

REQUIRED = ("name", "version", "publisher", "description", "provides", "requires",
            "compat", "dependencies", "tests", "digest")


def canonical(obj) -> bytes:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8. Signatures are over these bytes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def bundle_digest(bundle: dict) -> str:
    """sha256 over the sorted (path, file-hash) list, so renaming, adding or editing any file changes it."""
    h = hashlib.sha256()
    for path in sorted(bundle):
        h.update(path.encode("utf-8") + b"\x00" + hashlib.sha256(bundle[path].encode("utf-8")).digest())
    return "sha256:" + h.hexdigest()


def key_id(public: bytes) -> str:
    return hashlib.sha256(public).hexdigest()[:16]


def make_manifest(bundle, **fields):
    m = {"dependencies": {}, "requires": {"capabilities": [], "permissions": []}}
    m.update(copy.deepcopy(fields))
    m["digest"] = bundle_digest(bundle)
    missing = [k for k in REQUIRED if k not in m]
    if missing:
        raise ValueError(f"manifest missing {missing}")
    return m


def sign_manifest(manifest, *secrets):
    """Return an envelope {manifest, signatures}; each signature names the key that made it."""
    msg = canonical(manifest)
    sigs = [{"keyid": key_id(ed25519.public_key(s)), "sig": ed25519.sign(s, msg).hex()} for s in secrets]
    return {"manifest": copy.deepcopy(manifest), "signatures": sigs}
