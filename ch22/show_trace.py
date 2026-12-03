"""Print one dispute's trace as a tree: the view an operator's "it's slow" needs.

Default: the 2-13 July session closest to the fortnight's p90 duration. Repeated
ledger_lines pages are folded into one line per run of identical span names.
"""
import sys
from datetime import datetime

from traces import Forest, dur_s, load, pct, start


def label(s):
    a = s["attributes"]
    if a.get("gen_ai.operation.name") == "chat":
        inp, cr = a["gen_ai.usage.input_tokens"], a["gen_ai.usage.cache_read.input_tokens"]
        extra = f"  in {inp / 1000:.1f}k (cached {cr / 1000:.1f}k) out {a['gen_ai.usage.output_tokens']}"
        if a["kestrel.retry.count"]:
            extra += f"  429 x{a['kestrel.retry.count']} wait {a['kestrel.retry.wait_s']:.0f}s"
        return f"chat [{a['gen_ai.agent.name']}]" + extra
    if a.get("gen_ai.operation.name") == "execute_tool":
        p = f" p{a['kestrel.ledger.page']}/size {a['kestrel.ledger.page_size']}" if "kestrel.ledger.page" in a else ""
        return f"execute_tool {a['gen_ai.tool.name']}{p}"
    return s["name"]


def walk(f, s, depth, out):
    kids = sorted(f.children[s["span_id"]], key=lambda c: c["start_ns"])
    out.append((depth, s))
    i = 0
    while i < len(kids):
        k = kids[i]
        if "kestrel.ledger.page" in k["attributes"]:
            j = i
            while j < len(kids) and (kids[j]["name"] == k["name"] or kids[j]["name"].startswith("chat")) \
                    and not (kids[j]["name"].startswith("chat") and kids[j]["attributes"]["gen_ai.response.finish_reasons"] == ["stop"]):
                j += 1
            run = kids[i:j]
            pages = [x for x in run if "kestrel.ledger.page" in x["attributes"]]
            chats = [x for x in run if x["name"].startswith("chat")]
            secs = sum(dur_s(x) for x in run)
            r = sum(x["attributes"]["kestrel.retry.count"] for x in chats)
            unc = sum(x["attributes"]["gen_ai.usage.input_tokens"] - x["attributes"]["gen_ai.usage.cache_read.input_tokens"] for x in chats)
            out.append((depth + 1, {"fold": f"{len(pages)} ledger_lines pages + {len(chats)} chats, {secs:.0f}s, uncached in {unc / 1000:.0f}k, 429 x{r}"}))
            i = j
        else:
            walk(f, k, depth + 1, out)
            i += 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--fixed" in sys.argv:   # the same session replayed with all three causes removed
        from desk_sim import fixed, run
        f = Forest(run(fixed(timestamp_from=None, page50_from=None, kbg_day_from=None))[0])
    else:
        f = Forest(load())
    sys.argv = [sys.argv[0]] + args
    roots = [r for r in f.roots if datetime(2029, 7, 2) <= start(r) < datetime(2029, 7, 14)]
    if len(sys.argv) > 1:
        roots = [r for r in f.roots if r["attributes"]["kestrel.dispute.id"] == sys.argv[1]]
        target = roots[0]
    else:
        p90 = pct([dur_s(r) for r in roots], 0.9)
        target = min(roots, key=lambda r: abs(dur_s(r) - p90))
    a = target["attributes"]
    print(f"trace {target['trace_id']}  dispute {a['kestrel.dispute.id']}  customer {a['kestrel.customer.id']}  "
          f"session {a['kestrel.session']}  started {start(target):%a %d %b %H:%M}")
    out = []
    walk(f, target, 0, out)
    for depth, s in out:
        if "fold" in s:
            print(f"{'  ' * depth}{s['fold']}")
        else:
            print(f"{'  ' * depth}{label(s):<78}{dur_s(s):>7.1f}s")
