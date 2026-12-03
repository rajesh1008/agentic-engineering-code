"""Render the seven-section handoff from folded state, so the note cannot disagree with the log."""
import re

SECTIONS = ["Goal", "Done", "In progress", "Decisions", "Next", "Verify", "Least sure about"]
VAGUE = re.compile(r"\b(nearly|mostly|most tests|a few|should be|basically|almost|good progress)\b", re.I)


def render(run, goal, state):
    f = state["features"]
    done = [k for k in sorted(f) if f[k].get("status") == "passing"]
    prog = [k for k in sorted(f) if f[k].get("status") == "in_progress"]
    out = [f"# HANDOFF {run} (after session {state['session']}, branch {state['branch']})", "## Goal", goal, "## Done"]
    out += [f"- {k} {f[k]['title']}: {state['commits'][k]}" for k in done] or ["- (none)"]
    out += ["## In progress"] + ([f"- {k} {f[k]['title']}: started, not committed" for k in prog] or ["- (none)"])
    out += ["## Decisions"] + [f"- {d} {v['subject']}: {v['value']} ({v['who']}, {v['when']})"
                               for d, v in sorted(state["decisions"].items())]
    out += ["## Next", state["next"] or "(not recorded)", "## Verify", f"`{state['verify']}`" if state["verify"] else "(not recorded)"]
    out += ["## Least sure about"] + ([f"- {u}" for u in state["unsure"]] or ["(not recorded)"])
    return "\n".join(out) + "\n"


def check(text, known_commits):
    """Structural failures (block) and vague phrases (warn)."""
    fails, warns = [], []
    heads = re.findall(r"^## (.+)$", text, re.M)
    missing = [s for s in SECTIONS if s not in heads]
    if missing:
        fails.append("missing sections: " + ", ".join(missing))
    body = text.split("## Done", 1)[1].split("## ", 1)[0] if "## Done" in text else ""
    for ln in body.splitlines():
        if ln.startswith("- ") and ln != "- (none)":
            m = re.search(r"\b([0-9a-f]{7,40})\b", ln)
            if not m:
                fails.append("done item without a commit: " + ln[2:40])
            elif m.group(1) not in known_commits:
                fails.append("commit not in the log: " + m.group(1))
    for s in ("Next", "Verify", "Least sure about"):
        if re.search(rf"^## {s}\n\(not recorded\)", text, re.M):
            fails.append(f"{s}: not recorded")
    warns += [f"vague: '{m.group(0)}'" for m in VAGUE.finditer(text)]
    return fails, warns
