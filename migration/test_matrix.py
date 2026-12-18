import unittest
from migration.matrix import gaps, matrix


class Coverage(unittest.TestCase):
    def test_missing_case(self):
        rows = matrix()
        self.assertEqual(sum(r["source"] == "vigente" for r in rows.values()), 444 * 4)
        report = dict.fromkeys(rows, dict(test="ejemplo", result="ok", evidence="registro"))
        omitted = next(iter(rows))
        del report[omitted]
        self.assertEqual(list(gaps(rows, report)), [omitted])
        report[omitted] = dict(result="ok", evidence="registro")
        self.assertEqual(list(gaps(rows, report)), [omitted])
