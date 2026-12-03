"""Signed remittance-upload links, written the way ledgerd's links/ module uses a framework helper.
salted() mirrors the shape of a salted HMAC helper whose default algorithm changes between framework releases
(Django's deprecation timeline: salted_hmac default sha1 -> sha256 in 2028). This is a model, not Django's code."""
import hashlib, hmac

DEFAULT_ALGORITHM = {"6.2": "sha1", "2028": "sha256", "2029": "sha256"}

def salted(key_salt, value, secret, version, algorithm=None):
    algo = algorithm or DEFAULT_ALGORITHM[version]
    key = hashlib.new(algo, (key_salt + secret).encode()).digest()
    return hmac.new(key, value.encode(), algo).hexdigest()

def make_link(customer, invoice, expires, secret, version, algorithm=None):
    value = f"{customer}:{invoice}:{expires}"
    return f"{value}:{salted('kestrel.links', value, secret, version, algorithm)}"

def check_link(token, today, secret, version, accept=(None,)):
    """accept: algorithms to try; None means the framework default for `version`."""
    customer, invoice, expires, sig = token.rsplit(":", 3)
    if expires < today: return "expired"
    value = f"{customer}:{invoice}:{expires}"
    for algo in accept:
        if hmac.compare_digest(sig, salted("kestrel.links", value, secret, version, algo)): return "ok"
    return "bad signature"
