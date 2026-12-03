"""A file-backed stand-in for the code host and the tracker. Two calls with side effects: open a pull request and
post a comment. Lookups by branch let a harness ask 'did my last call land?' after a crash."""
import json, os

class CodeHost:
    def __init__(self, path):
        self.path = path
        if not os.path.exists(path): self._save({"prs": [], "comments": []})
    def _load(self):
        with open(self.path) as f: return json.load(f)
    def _save(self, d):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f: json.dump(d, f, indent=1)
        os.replace(tmp, self.path)   # atomic on POSIX
    def open_pr(self, branch, title):
        d = self._load(); n = len(d["prs"]) + 1
        d["prs"].append({"number": n, "branch": branch, "title": title}); self._save(d); return n
    def comment(self, ticket, text):
        d = self._load(); d["comments"].append({"ticket": ticket, "text": text}); self._save(d); return len(d["comments"])
    def find_pr(self, branch):
        return next((p["number"] for p in self._load()["prs"] if p["branch"] == branch), None)
    def find_comment(self, ticket, text):
        return next((i + 1 for i, c in enumerate(self._load()["comments"]) if c["ticket"] == ticket and c["text"] == text), None)
    def summary(self):
        d = self._load(); by = {}
        for p in d["prs"]: by[p["branch"]] = by.get(p["branch"], 0) + 1
        return len(d["prs"]), {b: n for b, n in by.items() if n > 1}, len(d["comments"])
