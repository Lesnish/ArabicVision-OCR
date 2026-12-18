import unittest
from scripts.check_results import check_run, check_tables, SIZES


class ResultsTest(unittest.TestCase):
    def setUp(self):
        self.weights = check_tables()
        self.run = {}
        for split in ("large", "adapt"):
            n = SIZES[split]
            hashes = {**self.weights, "Базовая": "a" * 64}
            self.run[split] = dict(size=n, seed=61, manifest_sha256="b" * 64, weights=hashes,
                                   review=0, metrics={k: dict(lines=n, exact=0, CER=1, WER=1.2)
                                                      for k in [*hashes, "hybrid"]})

    def test_complete(self):
        check_run(self.run, self.weights)

    def test_partial(self):
        del self.run["adapt"]
        self.assertRaises(ValueError, check_run, self.run, self.weights)

    def test_wrong_weights(self):
        self.run["large"]["weights"]["V3"] = "0"*64
        self.assertRaises(ValueError, check_run, self.run, self.weights)

    def test_bad_metric(self):
        self.run["adapt"]["metrics"]["hybrid"]["CER"] = float("nan")
        self.assertRaises(ValueError, check_run, self.run, self.weights)
