import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from clipcheck import inspect

ROOT = Path(__file__).resolve().parent
CLEAN = "1\n00:00:00,000 --> 00:00:02,000\n<i>Qué tal</i>\n"
EXAMPLE = ROOT / "short.srt"


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "clipcheck.py"), *map(str, args)],
                          capture_output=True, text=True, check=False)


class InspectTests(unittest.TestCase):
    def test_basic_spanish_cue(self):
        self.assertEqual(inspect(CLEAN), (1, []))

    def test_sample_flags(self):
        count, issues = inspect(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(count, 3)
        self.assertEqual({f.code for f in issues}, {"overlap", "line_too_long", "fast_reading"})
        self.assertEqual(next(f.line for f in issues if f.code == "overlap"), 6)

    def test_equal_end_and_start_do_not_overlap(self):
        source = CLEAN + "\n2\n00:00:02,000 --> 00:00:04,000\nHi\n"
        self.assertEqual(inspect(source), (2, []))

    def test_out_of_order_and_contained_cue(self):
        source = (
            "1\n00:00:01,000 --> 00:00:05,000\nLong\n\n"
            "2\n00:00:02,000 --> 00:00:03,000\nShort\n\n"
            "3\n00:00:00,000 --> 00:00:04,000\nEarlier\n"
        )
        _, findings = inspect(source)
        self.assertEqual(sum(f.code == "overlap" for f in findings), 2)
        self.assertIn("out_of_order", {f.code for f in findings})

    def test_malformed_timing_and_empty_file(self):
        _, issues = inspect("one\n00:00:00.000 --> 00:00:01,000\nText\n")
        self.assertEqual({f.code for f in issues}, {"bad_timestamp", "bad_index"})
        self.assertEqual(inspect(" \n\n")[1][0].code, "empty_file")

    def test_blank_formatted_cue_and_reversed_duration(self):
        src = "1\n00:00:02,000 --> 00:00:01,000\n<i>&nbsp;</i>\n"
        _, issues = inspect(src)
        self.assertEqual({f.code for f in issues}, {"nonpositive_duration", "missing_text"})

    def test_missing_separator_is_flagged(self):
        src = CLEAN + "2\n00:00:02,000 --> 00:00:03,000\nHi\n"
        self.assertIn("missing_separator", {f.code for f in inspect(src)[1]})

    def test_threshold_limits(self):
        src = "1\n00:00:00,000 --> 00:00:08,000\na\nb\nc\n"
        self.assertEqual({f.code for f in inspect(src)[1]}, {"long_duration", "too_many_lines"})
        self.assertEqual(inspect(src, max_duration=8, max_lines=3), (1, []))


class CommandTests(unittest.TestCase):
    def test_json_sample(self):
        p = cli(EXAMPLE, "--json")
        self.assertEqual(p.returncode, 1)
        report = json.loads(p.stdout)
        self.assertEqual((report["schema_version"], report["cues"], report["errors"], report["warnings"]), (1, 3, 1, 2))

    def test_clean_srt_with_bom_and_crlf(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "subtitle.srt"
            path.write_bytes(CLEAN.replace("\n", "\r\n").encode("utf-8-sig"))
            p = cli(path)
            self.assertEqual(p.returncode, 0)
            self.assertIn("0 error(s), 0 warning(s)", p.stdout)

    def test_invalid_args_and_missing_file(self):
        self.assertEqual(cli(EXAMPLE, "--max-cps", "NaN").returncode, 2)
        with tempfile.TemporaryDirectory() as d:
            p = cli(Path(d) / "missing.srt")
            self.assertEqual(p.returncode, 2)
            self.assertIn("clipcheck:", p.stderr)


if __name__ == "__main__":
    unittest.main()
