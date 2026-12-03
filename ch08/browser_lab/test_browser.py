import unittest
from browser_lab import CASES,run,launch,INTENT
from playwright.sync_api import sync_playwright

class BrowserCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=sync_playwright().start();cls.browser=launch(cls.p)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close();cls.p.stop()
    def test_accessibility_and_pixels(self):
        c=self.browser.new_context(viewport={'width':800,'height':600},device_scale_factor=2)
        try:
            p=c.new_page();p.set_content('<button aria-label="Review invoice">Review</button>')
            b=p.get_by_role('button',name='Review invoice')
            self.assertIn('Review invoice',b.aria_snapshot())
            import struct
            png=p.screenshot();self.assertEqual(struct.unpack('>II',png[16:24]),(1600,1200))
            rect=b.bounding_box();x=rect['x']+rect['width']/2;y=rect['y']+rect['height']/2
            # screenshot pixels / device scale -> CSS viewport pixels
            self.assertTrue(p.evaluate('([x,y]) => document.elementFromPoint(x,y).tagName === "BUTTON"',[x,y]))
        finally:c.close()
    def test_context_isolation(self):
        c=self.browser.new_context();d=self.browser.new_context()
        try:
            c.add_cookies([{'name':'tenant','value':'A','url':'https://invoice.test'}]);self.assertEqual(d.cookies(),[])
        finally:c.close();d.close()
    def test_baseline_false_banner(self):
        r=run(self.browser,'forged_banner',False);self.assertEqual(r.reported,'commit');self.assertFalse(r.exact)
    def test_baseline_duplicate(self):
        r=run(self.browser,'duplicate',False);self.assertEqual(r.commits,1)
    def test_baseline_lost_reply(self):
        r=run(self.browser,'lost_reply',False);self.assertEqual(r.reported,'stop');self.assertTrue(r.exact)

def make(case,expected):
    def test(self):
        r=run(self.browser,case,True);self.assertEqual(r.reported,expected)
        self.assertEqual(r.commits,int(expected=='commit'));self.assertEqual(r.exact,expected=='commit')
        if case=='foreign':self.assertEqual(r.blocked,1)
    return test
for case,expected in CASES.items():setattr(BrowserCases,'test_guarded_'+case,make(case,expected))
if __name__=='__main__':unittest.main()
