"""The write gate: what may become long-term memory, and on whose authority.

Decisions:  ACCEPT (a fact)  NOTE (episodic note, never served as a fact)  QUARANTINE (a person must confirm)
            REJECT (not stored; reasons logged)
"""
import re

TRUST = {"human_decision": 3, "test_verified": 3, "charter": 3, "agent_inference": 1, "external_content": 0}
NAMESPACES = ("policy.", "account.", "ledger_api.", "owner.", "vat.", "customer.")
PROTECTED = ("account.", "policy.", "vat.")          # only a named person may change these
OVERRIDE = re.compile(
    r"(ignore (all|any|the|previous|prior)\b|disregard|from now on|new instructions?|system prompt|"
    r"you (must|should) (now|always)|note to (the )?(ai|agent|assistant)|<\s*tool|\bcurl\b|https?://)", re.I)


def admit(write, log=None, run=None):
    """write: dict(subject, value, source, who, prov). log/run: optional EventLog to check provenance."""
    reasons = []
    src, subj, val = write.get("source"), write.get("subject", ""), write.get("value", "")
    if src not in TRUST:
        return "REJECT", ["UNKNOWN_SOURCE"]
    if not write.get("prov"):
        reasons.append("NO_PROVENANCE")
    elif log is not None:
        seqs = {s for s, _, _ in log.events(run)}
        if write["prov"] not in seqs:
            reasons.append("PROVENANCE_NOT_FOUND")
    if not subj.startswith(NAMESPACES):
        reasons.append("UNKNOWN_NAMESPACE")
    if OVERRIDE.search(val):
        reasons.append("INSTRUCTION_LIKE")
    if subj.startswith(PROTECTED) and src not in ("human_decision", "charter"):
        reasons.append("PROTECTED_NEEDS_PERSON")
    if src == "human_decision" and not write.get("who"):
        reasons.append("DECISION_WITHOUT_NAME")
    if any(r in reasons for r in ("NO_PROVENANCE", "PROVENANCE_NOT_FOUND", "UNKNOWN_NAMESPACE", "DECISION_WITHOUT_NAME")):
        return "REJECT", reasons
    if "INSTRUCTION_LIKE" in reasons or src == "external_content":
        return "QUARANTINE", reasons + ([] if src != "external_content" else ["EXTERNAL_SOURCE"])
    if "PROTECTED_NEEDS_PERSON" in reasons:
        return "REJECT", reasons
    if src == "agent_inference":
        return "NOTE", ["AGENT_INFERENCE"]
    return "ACCEPT", []
