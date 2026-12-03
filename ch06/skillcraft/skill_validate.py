"""Validate skill folders against the Agent Skills specification and common authoring rules.
Standard library only.   Run:  python3 skill_validate.py <skills-dir> [<skills-dir> ...]

Errors break the published spec (agentskills.io/specification). Warnings break authoring guidance
(Anthropic's skill-authoring best practices; Soares, Skills for AI Agents, Ch2).
"""
import os, re, sys

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
VAGUE_NAMES = {"helper", "helpers", "utils", "tools", "documents", "data", "files", "misc", "stuff"}
LINK = re.compile(r"(?<![\w/])((?:scripts|references|assets)/[\w./-]*\w)")

def frontmatter(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    meta, key = {}, None
    for line in text[4:end].splitlines():
        m = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if m:
            key = m.group(1); meta[key] = m.group(2).strip().strip('"')
        elif key and line.startswith("  "):
            meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta, text[end + 4:]

def check(folder):
    errs, warns = [], []
    dirname = os.path.basename(os.path.normpath(folder))
    path = os.path.join(folder, "SKILL.md")
    if not os.path.exists(path):
        alt = [f for f in os.listdir(folder) if f.lower() == "skill.md"]
        errs.append(f"no SKILL.md" + (f" (found {alt[0]}: the file name must be upper case)" if alt else ""))
        return errs, warns, 0
    text = open(path, encoding="utf-8").read()
    meta, body = frontmatter(text)
    if meta is None:
        return ["no YAML front matter between --- lines"], warns, 0
    name, desc = meta.get("name", ""), meta.get("description", "")
    if not name:
        errs.append("name missing")
    else:
        if len(name) > 64: errs.append("name longer than 64 characters")
        if not NAME.match(name): errs.append(f"name '{name}' must be lowercase letters, digits and single hyphens")
        if name != dirname: errs.append(f"name '{name}' does not match folder '{dirname}'")
        if any(w in name for w in ("anthropic", "claude")): warns.append("name uses a reserved word")
        if set(name.split("-")) & VAGUE_NAMES: warns.append(f"name '{name}' is vague (helper/utils/data...)")
    if not desc:
        errs.append("description missing")
    else:
        if len(desc) > 1024: errs.append(f"description is {len(desc)} characters (max 1024)")
        if re.match(r"^(I |I'm|You |We )", desc): warns.append("description not in third person")
        if not re.search(r"\b(use when|use for|use if|when the user|when asked)\b", desc, re.I):
            warns.append("description says what, not when (no 'Use when ...' trigger)")
        if len(desc.split()) < 8: warns.append(f"description has only {len(desc.split())} words")
    if "compatibility" in meta and len(meta["compatibility"]) > 500:
        errs.append("compatibility longer than 500 characters")
    lines = body.count("\n")
    toks = len(body) // 4
    if lines > 500: warns.append(f"SKILL.md body is {lines} lines (keep under 500)")
    if toks > 5000: warns.append(f"SKILL.md body is ~{toks} tokens (keep under ~5,000)")
    if "\\" in "".join(LINK.findall(body)) or re.search(r"\b(scripts|references)\\\w", body):
        warns.append("Windows-style path in SKILL.md")
    linked = set(LINK.findall(body))
    for rel in sorted(linked):
        if not os.path.exists(os.path.join(folder, rel)):
            errs.append(f"SKILL.md points to {rel}, which does not exist")
    files = []
    for root, dirs, fs in os.walk(folder):
        dirs[:] = [x for x in dirs if x != '__pycache__']
        for f in fs:
            files.append(os.path.relpath(os.path.join(root, f), folder))
    for rel in sorted(files):
        if rel == "SKILL.md": continue
        if os.path.basename(rel).lower() == "readme.md":
            warns.append(f"{rel}: no README inside a skill; put it in SKILL.md or references/")
        elif rel.count(os.sep) > 1:
            warns.append(f"{rel}: nested more than one level below SKILL.md")
        elif rel not in linked:
            warns.append(f"{rel}: never mentioned in SKILL.md, so the agent will not open it")
    return errs, warns, len(name) // 4 + len(desc) // 4 + 6

if __name__ == "__main__":
    total_meta = n = bad = 0
    for root in sys.argv[1:]:
        for d in sorted(os.listdir(root)):
            folder = os.path.join(root, d)
            if not os.path.isdir(folder): continue
            errs, warns, meta_tokens = check(folder)
            n += 1; total_meta += meta_tokens; bad += bool(errs)
            status = "FAIL" if errs else ("WARN" if warns else "OK  ")
            print(f"{status} {os.path.relpath(folder)}")
            for e in errs: print(f"     error: {e}")
            for w in warns: print(f"     warn:  {w}")
    print(f"\n{n} skills, {bad} failing the spec; always-loaded metadata ~{total_meta} tokens in total")
