import unittest, random, copy
from bgsched import *
import exp_b1_scen as S
class T(unittest.TestCase):
    def run_sc(self,f,s):
        it,env=f(); return Sim(copy.deepcopy(it),env,s).run()
    def test_good_all_delivered(self):
        for s in ('fifo','prio'):
            r=self.run_sc(S.sc_good,s)
            self.assertEqual(r['ok'],r['enqueued']); self.assertEqual(r['residual'],0)
            self.assertEqual(r['cancelled'],0); self.assertEqual(r['leak'],0); self.assertLessEqual(r['peak'],WMAX)
    def test_doze_low_battery_defers(self):
        for s in ('fifo','prio'):
            r=self.run_sc(S.sc_doze_low,s)
            self.assertGreater(r['defer_ticks'],0); self.assertLess(r['ok'],r['enqueued'])
            self.assertEqual(r['crit_delivered'],r['crit_total']); self.assertEqual(r['leak'],0)
    def test_permission_revoked_mid_execution(self):
        for s in ('fifo','prio'):
            r=self.run_sc(S.sc_revoke,s)
            self.assertEqual(r['after_revoke'],0)       # nothing uploaded after the revoke tick
            self.assertGreaterEqual(r['cancelled'],1)
            self.assertGreater(r['wasted_mb'],0)         # the in-flight bulk transfer was aborted
            self.assertEqual(r['crit_delivered'],r['crit_total'])  # alert path needs no BODY_SENSORS
    def test_invariants_random(self):
        for seed in range(30):
            rng=random.Random(seed); it=gen_items(rng,80,240); env=flappy_env(rng,240,doze_from=90,b0=30)
            env.logout=200
            for s in ('fifo','prio'):
                r=Sim(copy.deepcopy(it),env,s).run()
                self.assertEqual(r['leak'],0); self.assertEqual(r['after_logout'],0); self.assertLessEqual(r['peak'],WMAX)
                self.assertEqual(r['ok']+r['cancelled']+r['residual'],r['enqueued'])
if __name__=='__main__': unittest.main(verbosity=2)
