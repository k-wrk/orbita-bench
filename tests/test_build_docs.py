import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("build_docs", Path(__file__).resolve().parent.parent / "scripts" / "build_docs.py")
bd = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bd)


def stack(rps):
    sc = {sid: {"rps": rps, "p50_ms": 1.0, "p95_ms": 2.0, "p99_ms": 3.0, "err_pct": 0.0, "peak_mem_mib": 10.0} for sid, _ in bd.SCENARIOS}
    return {"footprint": {"image_size": "1MB", "cold_start_ms": 50, "idle_mem_mib": 3, "peak_mem_mib": 20}, "scenarios": sc}


class BuildDocs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for tag, rps in (("v0.9.19", 1000), ("v0.9.20", 1100), ("v0.10.0", 1210)):
            d = self.tmp / "results" / tag
            d.mkdir(parents=True)
            (d / "summary.json").write_text(json.dumps({"orbita": stack(rps)}))
            (d / "meta.json").write_text(json.dumps({"host": "Darwin arm64", "docker_cpus": "8", "date": "d", "orbita": "ob " + tag}))
        (self.tmp / "docs").mkdir()
        (self.tmp / "zensical.toml").write_text('nav = [\n    # BEGIN VERSIONS\n    # END VERSIONS\n]\n')
        bd.ROOT, bd.RESULTS, bd.DOCS = self.tmp, self.tmp / "results", self.tmp / "docs"

    def test_releases_are_ordered_as_versions_not_as_text(self):
        self.assertEqual(bd.releases(), ["v0.10.0", "v0.9.20", "v0.9.19"])

    def test_pages_nav_and_change_against_the_previous_release(self):
        bd.main()
        index = (self.tmp / "docs/trend.md").read_text()
        lst = (self.tmp / "docs/versions/index.md").read_text()
        self.assertIn("[v0.9.20](v0.9.20.md)", lst)
        self.assertNotIn("<svg", lst)
        self.assertIn("1,210 (+10%)", index)  # 0.10.0 against 0.9.20, same machine
        self.assertIn("1,100 (+10%)", index)
        page = (self.tmp / "docs/versions/v0.9.19.md").read_text()
        self.assertIn("ob v0.9.19", page)
        self.assertIn("| Baseline (ping and user lookup) | 1,000 |", page)
        nav = (self.tmp / "zensical.toml").read_text()
        self.assertLess(nav.index("v0.10.0"), nav.index("v0.9.19"))
        self.assertIn("# BEGIN VERSIONS", nav)

    def test_no_change_is_claimed_across_different_machines(self):
        meta = self.tmp / "results/v0.9.20/meta.json"
        meta.write_text(json.dumps({"host": "Linux x86_64", "docker_cpus": "2"}))
        bd.main()
        index = (self.tmp / "docs/trend.md").read_text()
        row = next(l for l in index.splitlines() if l.startswith("| [v0.9.20]"))
        self.assertNotIn("(+", row, "no percentage across machines")

    def test_a_release_without_meta_still_renders(self):
        (self.tmp / "results/v0.9.19/meta.json").unlink()
        bd.main()
        self.assertIn("No `meta.json`", (self.tmp / "docs/versions/v0.9.19.md").read_text())


if __name__ == "__main__":
    unittest.main()
