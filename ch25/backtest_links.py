"""Listing 25.4: the unit tests pass on both releases; the backtest replays links already in customers' inboxes.
usage: python3 backtest_links.py"""
import random, datetime, collections, unittest, io
import links

SECRET = "not-a-real-secret"
def issued_archive(seed=25):
    """Links issued in the 30 days before the hop (synthetic; valid for 30 days, as in ledgerd)."""
    rnd = random.Random(seed); out = []
    start = datetime.date(2030, 6, 1)
    for n in range(1260):
        day = start + datetime.timedelta(days=rnd.randrange(30))
        out.append((day, links.make_link(f"C{rnd.randrange(1, 900):04d}", f"INV-{rnd.randrange(10**5):05d}",
                                         (day + datetime.timedelta(days=30)).isoformat(), SECRET, "6.2")))
    return out

class RoundTrip(unittest.TestCase):           # the kind of test ledgerd had: make and check in the same release
    version = "6.2"
    def test_round_trip(self):
        t = links.make_link("C0001", "INV-00001", "2030-07-31", SECRET, self.version)
        self.assertEqual(links.check_link(t, "2030-07-01", SECRET, self.version), "ok")
    def test_tamper(self):
        t = links.make_link("C0001", "INV-00001", "2030-07-31", SECRET, self.version).replace("C0001", "C0002")
        self.assertEqual(links.check_link(t, "2030-07-01", SECRET, self.version), "bad signature")
class RoundTrip2028(RoundTrip): version = "2028"

def suite_result():
    r = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.TestLoader().loadTestsFromTestCase(RoundTrip))
    r2 = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.TestLoader().loadTestsFromTestCase(RoundTrip2028))
    return r.testsRun - len(r.failures) - len(r.errors), r.testsRun, r2.testsRun - len(r2.failures) - len(r2.errors), r2.testsRun

def backtest(archive, today, version, accept):
    return collections.Counter(links.check_link(t, today, SECRET, version, accept) for _, t in archive)

if __name__ == "__main__":
    a, b, c, d = suite_result()
    print(f"unit tests: {a}/{b} pass on 6.2, {c}/{d} pass on 2028")
    arch = issued_archive(); today = "2030-07-01"
    print(f"backtest: {len(arch)} links issued 1-30 June 2030 on 6.2, checked on {today}")
    for label, version, accept in [("on 6.2 (today)", "6.2", (None,)),
                                   ("on 2028, default algorithm", "2028", (None,)),
                                   ("on 2028, accept sha256 then sha1", "2028", (None, "sha1"))]:
        c = backtest(arch, today, version, accept)
        print(f"  {label:<34} ok {c['ok']:>5}  bad signature {c['bad signature']:>5}  expired {c['expired']:>3}")
    last = max(d for d, _ in arch) + datetime.timedelta(days=30)
    print(f"sha1 fallback can be removed after {last.isoformat()} (last pre-hop link expires); "
          f"after that date the backtest with sha256 only: {dict(backtest(arch, (last + datetime.timedelta(days=1)).isoformat(), '2028', (None,)))}")
