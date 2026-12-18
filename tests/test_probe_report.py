import unittest
from sp_ms.probe_report import report


class ProbeReportTest(unittest.TestCase):
    def test_oracles_and_uniform_alternative(self):
        def result(clean, loss):
            return dict(clean=clean, teamLoss=loss, ownLoss=0, leaks=1-clean)
        row = dict(target=12, baseline=result(0, 3), verified='ok',
                   variants=[dict(result=result(1, 4)), dict(result=result(0, 0))])
        summary = report([row, dict(skip='not_reached', target=14)], dict(normal=1, beast=1))
        normal = summary['normal']
        self.assertEqual(normal['clean']['oracle'], 1)
        self.assertEqual(normal['clean']['joint_oracle'], 0)
        self.assertEqual(normal['teamLoss']['uniform_alternative'], 2)
        self.assertEqual(normal['teamLoss']['improvement'], 3)
        self.assertEqual(summary['beast']['rooms'], 0)
        self.assertEqual(summary['skipped']['not_reached'], 1)

    def test_oracle_includes_baseline(self):
        row = dict(target=14, baseline=dict(kill=1,damage=1,teamLp=5,maxHp=1950000),
                   variants=[dict(result=dict(kill=0,damage=0.8,teamLp=0))])
        stats = report([row], {})['beast']['kill']
        self.assertEqual(stats['oracle'], 1)
        self.assertEqual(stats['improvement'], 0)
        self.assertEqual(stats['uniform_alternative'], 0)
