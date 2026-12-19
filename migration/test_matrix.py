import unittest
from migration.matrix import gaps, matrix


class Coverage(unittest.TestCase):
    def test_missing_case(self):
        rows = matrix()
        self.assertEqual(sum(r["source"] == "vigente" for r in rows.values()), 444 * 2)
        self.assertEqual({r["view"] for r in rows.values()}, {"escritorio", "cli"})
        for view in ("escritorio", "cli"):
            keys = {lang: {(r["source"], tuple(r["key"])) for r in rows.values()
                           if r["view"] == view and r["language"] == lang} for lang in ("es", "en")}
            self.assertEqual(keys["es"], keys["en"])
        report = dict.fromkeys(rows, dict(test="ejemplo", result="ok", evidence="registro"))
        omitted = next(iter(rows))
        del report[omitted]
        self.assertEqual(list(gaps(rows, report)), [omitted])
        report[omitted] = dict(result="ok", evidence="registro")
        self.assertEqual(list(gaps(rows, report)), [omitted])

    def test_failed_route_keeps_other_evidence(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from migration.compare import record

        rows = {"first": {}, "second": {}, "other": {}}
        with redirect_stderr(StringIO()), record([rows["first"], rows["second"]], "editor"):
            raise AssertionError("conflicto")
        with record([rows["other"]], "clone"):
            rows["other"].update(result="ok", evidence={"opened": True})
        self.assertEqual(list(gaps(rows, rows)), ["first", "second"])
        for key in ("first", "second"):
            self.assertEqual(rows[key]["result"], "failed")
            self.assertEqual(rows[key]["evidence"]["detail"], "conflicto")
