"""Execute fixed SMT-LIB queries using the installed Z3 C library.
This is a trusted, offline teaching fixture, not a service for untrusted SMT input.
"""
import ctypes as C
import ctypes.util
import json


def available():
    return ctypes.util.find_library('z3') is not None


class Z3:
    def __init__(self):
        path = ctypes.util.find_library('z3')
        if not path:
            raise RuntimeError('native Z3 library unavailable')
        self.lib = C.CDLL(path)
        for name, args, ret in [
            ('Z3_mk_config', [], C.c_void_p),
            ('Z3_del_config', [C.c_void_p], None),
            ('Z3_mk_context', [C.c_void_p], C.c_void_p),
            ('Z3_del_context', [C.c_void_p], None),
            ('Z3_eval_smtlib2_string', [C.c_void_p, C.c_char_p], C.c_char_p),
            ('Z3_get_full_version', [], C.c_char_p),
        ]:
            fn = getattr(self.lib, name)
            fn.argtypes, fn.restype = args, ret
        self.version = self.lib.Z3_get_full_version().decode()

    def check(self, assumptions, claim, values=()):
        config = self.lib.Z3_mk_config()
        ctx = self.lib.Z3_mk_context(config)
        self.lib.Z3_del_config(config)
        try:
            program = '(set-option :timeout 5000)\n' + assumptions
            program += f'\n(assert {claim})\n(check-sat)\n'
            result = self.lib.Z3_eval_smtlib2_string(ctx, program.encode()).decode().strip()
            if result not in {'sat', 'unsat', 'unknown'}:
                raise RuntimeError('unexpected solver reply: ' + result)
            witness = None
            if result == 'sat' and values:
                witness = self.lib.Z3_eval_smtlib2_string(
                    ctx, ('(get-value (' + ' '.join(values) + '))').encode()).decode().strip()
                if '(error' in witness:
                    raise RuntimeError(witness)
            return {'status':result, 'witness':witness}
        finally:
            self.lib.Z3_del_context(ctx)


# Single referenced invoice, mathematical minor units, fictional TDS rates.
# 2%/10% chosen by Boolean, not arbitrary nonlinear multiplication.
ARITH = '''(set-logic QF_LIA)
(declare-const gross Int)
(declare-const paid Int)
(declare-const pretax Int)
(declare-const limit Int)
(declare-const high Bool)
(declare-const taxed Bool)
(assert (and (> gross 0) (> paid 0) (>= pretax 0) (<= pretax gross) (>= limit 0)))
(define-fun short () Int (- gross paid))
(define-fun tds () Int (* 100 (div (+ (ite high (* 10 pretax) (* 2 pretax)) 5000) 10000)))
(define-fun tds_match () Bool (and taxed (> short 0) (= short tds)))
(define-fun charge_match () Bool (and (> short 0) (<= short limit)))
(define-fun allocation () Int (ite (>= paid gross) gross paid))
(define-fun excess () Int (ite (> paid gross) (- paid gross) 0))
(define-fun tds_adj () Int (ite tds_match short 0))
(define-fun charge_adj () Int (ite (and charge_match (not tds_match)) short 0))
(define-fun wrong_tds_adj () Int (ite (and tds_match (not charge_match)) short 0))
(define-fun wrong_charge_adj () Int (ite charge_match short 0))
'''

# Two operations, two approvals, two tenants, epoch 0/1. An approval slot
# has immutable operation identity and tenant, not just a boolean permission.
REL = '''(set-logic QF_LIA)
(declare-const op Int)
(declare-const approval_op Int)
(declare-const tenant Int)
(declare-const approval_tenant Int)
(declare-const epoch Int)
(declare-const approval_epoch Int)
(declare-const role Bool)
(declare-const consent Bool)
(assert (and (<= 0 op) (<= op 1) (<= 0 approval_op) (<= approval_op 1)
             (<= 0 tenant) (<= tenant 1) (<= 0 approval_tenant) (<= approval_tenant 1)
             (<= 0 epoch) (<= epoch 1) (<= 0 approval_epoch) (<= approval_epoch 1)))
(define-fun permit () Bool (and role consent (= op approval_op) (= tenant approval_tenant) (= epoch approval_epoch)))
(define-fun wrong_permit () Bool (and role consent (= epoch approval_epoch)))
'''

# A lease alone is not a fence. Model one receiver write with the current
# monotonic revision and an old worker token. No network or clock assumptions.
FENCE = '''(set-logic QF_LIA)
(declare-const current Int)
(declare-const worker Int)
(declare-const lease_valid Bool)
(assert (and (>= current 0) (>= worker 0) (<= worker current)))
(define-fun commit () Bool (and lease_valid (= current worker)))
'''


def report():
    z = Z3()
    result = {'z3_version':z.version, 'queries':{}}
    tests = [
        ('arithmetic_feasible', ARITH, '(and tds_match charge_match)', ('gross','paid','pretax','limit','tds')),
        ('conservation_counterexample', ARITH, '(not (= (+ allocation excess) paid))', ()),
        ('over_settlement_counterexample', ARITH, '(> (+ allocation charge_adj tds_adj) gross)', ()),
        ('precedence_counterexample', ARITH, '(and tds_match (or (= tds_adj 0) (> charge_adj 0)))', ()),
        ('precedence_mutant', ARITH, '(and tds_match (> wrong_charge_adj 0) (= wrong_tds_adj 0))', ('gross','paid','pretax','limit','tds','high')),
        ('approval_feasible', REL, 'permit', ('op','tenant','epoch')),
        ('cross_binding_counterexample', REL, '(and permit (or (not (= op approval_op)) (not (= tenant approval_tenant))))', ()),
        ('stale_approval_counterexample', REL, '(and permit (not (= epoch approval_epoch)))', ()),
        ('cross_binding_mutant', REL, '(and wrong_permit (not (= op approval_op)) (not (= tenant approval_tenant)))', ('op','approval_op','tenant','approval_tenant','epoch')),
        ('fence_counterexample', FENCE, '(and commit (< worker current))', ()),
        ('lease_only_mutant', FENCE, '(and lease_valid (< worker current))', ('worker','current','lease_valid')),
    ]
    for name, assumptions, claim, values in tests:
        result['queries'][name] = z.check(assumptions, claim, values)
    return result


if __name__ == '__main__':
    print(json.dumps(report(), indent=2, sort_keys=True))
