"""The mesh catalogue writer and validator, mesh-catalog.py (the
workflows write the WRPMESH2 meshes' catalogue with it,
charts/mesh-v2/mesh/index.json): the fields the plugin requires, the URL
check, the refusal to write a catalogue with a bad entry, and the
`districts` member with each run leaving the other's part alone."""
import copy
import datetime as dt
import hashlib
import json
import os
import tempfile
import unittest

from tests.helpers import mesh_catalog

mc = mesh_catalog()

PUB = "https://example.test/US-ENC/charts/mesh-v2"


def sidecar(name="01CGD", **over):
    s = {"name": name, "build_date": "2026-10-16T05:57:08Z", "chart_build_date": "2026-10-16T00:56:10Z",
         "format": {"magic": "WRPMESH2", "index_version": 2, "tile_deg": 0.25, "multi_cluster": False},
         "triangles": 42329633, "bytes": 3386387856,
         "clusters": [{"dir": ".", "box": [-74.749875, 39.750125, -65.749875, 45.750125]}]}
    s.update(over)
    return s


def good_head(url):
    return 200, "721491162"


class Entry(unittest.TestCase):
    def test_entry_carries_every_required_field(self):
        e = mc.entry_from_sidecar(sidecar(), PUB + "/")
        self.assertEqual(e["archive"], "01CGD_mesh.tar.zst")
        self.assertEqual(e["archive_url"], PUB + "/01CGD_mesh.tar.zst")
        self.assertEqual(e["dir"], "mesh/01CGD/")
        self.assertEqual(mc.validate_entry(e), [])

    def test_bad_values_are_named(self):
        cases = [
            ({"name": "01 CGD"}, "name"),
            ({"build_date": "yesterday"}, "build_date"),
            ({"chart_build_date": 42}, "chart_build_date"),
            ({"triangles": -1}, "triangles"),
            ({"bytes": "big"}, "bytes"),
            ({"clusters": []}, "clusters"),
            ({"clusters": [{"dir": ".", "box": [1, 2, 3]}]}, "clusters[0].box"),
            ({"clusters": [{"dir": ".", "box": [1, 2, float("nan"), 4]}]}, "clusters[0].box"),
            ({"clusters": [{"dir": ".", "box": [1, 4, 3, 2]}]}, "clusters[0].box"),
            ({"clusters": [{"dir": ".", "box": [1, 2, 1, 4]}]}, "clusters[0].box"),
            ({"clusters": [{"dir": ".", "box": [180, 10, -180, 11]}]}, "clusters[0].box"),
            ({"clusters": [{"dir": ".", "box": [165.5, 38.25, 230.5, 81.75]}]}, "clusters[0].box"),
        ]
        for over, field in cases:
            e = mc.entry_from_sidecar(sidecar(**over), PUB)
            bad = mc.validate_entry(e)
            self.assertTrue(any(b.startswith(field) for b in bad), (over, bad))

    def test_a_box_across_the_date_line_has_west_greater_than_east(self):
        e = mc.entry_from_sidecar(sidecar(clusters=[{"dir": ".", "box": [165.5, 38.25, -129.5, 81.75]}]), PUB)
        self.assertEqual(mc.validate_entry(e), [])

    def test_chart_build_date_may_be_null(self):
        e = mc.entry_from_sidecar(sidecar(chart_build_date=None), PUB)
        self.assertEqual(mc.validate_entry(e), [])

    def test_archive_must_match_name_and_url(self):
        e = mc.entry_from_sidecar(sidecar(), PUB)
        e["archive"] = "other.tar.zst"
        self.assertTrue(any(b.startswith("archive ") for b in mc.validate_entry(e)))
        e = mc.entry_from_sidecar(sidecar(), PUB)
        e["archive_url"] = "http://example.test/01CGD_mesh.tar.zst"
        self.assertTrue(any(b.startswith("archive_url") for b in mc.validate_entry(e)))


class UrlCheck(unittest.TestCase):
    def test_ok(self):
        e = mc.entry_from_sidecar(sidecar(), PUB)
        self.assertEqual(mc.check_url(e, good_head), [])

    def test_status_length_and_failure(self):
        e = mc.entry_from_sidecar(sidecar(), PUB)
        self.assertTrue(mc.check_url(e, lambda u: (404, "1")))
        self.assertTrue(mc.check_url(e, lambda u: (200, None)))
        self.assertTrue(mc.check_url(e, lambda u: (200, "512")))                 # under the minimum
        self.assertTrue(mc.check_url(e, lambda u: (200, str(e["bytes"] + 1))))  # bigger than unpacked

        def boom(u):
            raise OSError("no route")
        self.assertTrue(mc.check_url(e, boom))


class Catalog(unittest.TestCase):
    def write(self, d, *sidecars):
        paths = []
        for s in sidecars:
            p = os.path.join(d, f"{s['name']}_mesh.json")
            json.dump(s, open(p, "w"))
            paths.append(p)
        return paths

    def test_catalog_of_two_meshes(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self.write(d, sidecar("01CGD"), sidecar("09CGD", clusters=[
                {"dir": ".", "box": [-92.499875, 41.000125, -74.499875, 48.750125]}]))
            cat, problems = mc.build_catalog(paths, PUB, check_urls=True, head_fn=good_head)
        self.assertEqual(problems, [])
        self.assertEqual(cat["version"], 1)
        self.assertEqual([m["name"] for m in cat["meshes"]], ["01CGD", "09CGD"])
        self.assertEqual(cat["meshes"][1]["archive_url"], PUB + "/09CGD_mesh.tar.zst")

    def test_one_bad_entry_fails_the_whole_catalogue(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self.write(d, sidecar("01CGD"), sidecar("09CGD", clusters=[]))
            out = os.path.join(d, "index.json")
            with self.assertRaises(SystemExit) as cm:
                mc.main(["--sidecars", d, "--public-url", PUB, "-o", out])
            self.assertEqual(cm.exception.code, 1)
            self.assertFalse(os.path.exists(out))

    def test_main_writes_when_all_pass(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, sidecar("01CGD"))
            out = os.path.join(d, "index.json")
            mc.main(["--sidecars", d, "--public-url", PUB, "-o", out])
            cat = json.load(open(out))
            self.assertEqual(cat["meshes"][0]["archive_url"], PUB + "/01CGD_mesh.tar.zst")
            self.assertEqual(cat["meshes"][0]["archive"], "01CGD_mesh.tar.zst")


def outlines(*names):
    """An outlines file as mesh-districts.py writes one, with one small district per name."""
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"DistrictId": i + 1, "name": n},
         "geometry": {"type": "Polygon", "coordinates": [[[i, 0], [i + 1, 0], [i + 1, 1], [i, 0]]]}}
        for i, n in enumerate(names)]}


# A published catalogue as an outlines run finds it. Its one mesh entry is not one this writer would make
# (no archive_url, a field of its own): an outlines run has to leave it exactly so.
PUBLISHED = {"version": 1, "updated": "2026-11-19T02:57:00Z",
             "meshes": [{"name": "01CGD", "archive": "01CGD_mesh.tar.zst", "build_date": "2026-11-19T02:11:00Z",
                         "kept": ["as", "published"]}]}
THEN = dt.datetime(2026, 12, 1, 2, 0, 0, tzinfo=dt.timezone.utc)
LATER = dt.datetime(2027, 1, 1, 2, 0, 0, tzinfo=dt.timezone.utc)


class Districts(unittest.TestCase):
    """The catalogue's `districts` member, and each run leaving the other's part alone (docs/MESH-DISTRICTS.md)."""

    def file(self, d, collection=None, text=None):
        p = os.path.join(d, "made.geojson")
        with open(p, "w") as fh:
            fh.write(text if text is not None else json.dumps(collection if collection is not None
                                                              else outlines("01CGD", "05CGD")))
        return p

    def sidecars(self, d, *sidecars_):
        os.makedirs(os.path.join(d, "sidecars"))
        paths = []
        for s in sidecars_:
            p = os.path.join(d, "sidecars", f"{s['name']}_mesh.json")
            with open(p, "w") as fh:
                json.dump(s, fh)
            paths.append(p)
        return paths

    def test_the_note_carries_the_files_name_size_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            with open(p, "rb") as fh:
                raw = fh.read()
            note, problems = mc.districts_note(p, now=THEN)
        sha256 = hashlib.sha256(raw).hexdigest()
        self.assertEqual(problems, [])
        self.assertEqual(note, {"file": "districts-" + sha256 + ".geojson", "bytes": len(raw), "sha256": sha256,
                                "build_date": mc.stamp(THEN)})
        self.assertEqual(note["file"], mc.districts_file(sha256))
        self.assertTrue(mc.ISO_RE.match(note["build_date"]))

    def test_an_outlines_run_writes_the_note_and_leaves_the_meshes_exactly_as_published(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            note = mc.districts_note(p, now=THEN)[0]
            cat, problems = mc.catalog_with_districts(copy.deepcopy(PUBLISHED), p, PUB, now=THEN)
        self.assertEqual(problems, [])
        self.assertEqual(cat["districts"], note)
        self.assertEqual(cat["meshes"], PUBLISHED["meshes"])
        self.assertEqual(cat["version"], PUBLISHED["version"])
        self.assertEqual(cat["updated"], mc.stamp(THEN))
        self.assertEqual(sorted(cat), sorted([*PUBLISHED, "districts"]))

    def test_the_same_file_keeps_the_published_date_and_a_changed_file_gets_a_new_one(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            first = mc.catalog_with_districts(copy.deepcopy(PUBLISHED), p, PUB, now=THEN)[0]
            again, problems = mc.catalog_with_districts(copy.deepcopy(first), p, PUB, now=LATER)
            self.assertEqual(problems, [])
            self.assertEqual(again["districts"], first["districts"])
            self.assertEqual(again["updated"], mc.stamp(LATER))
            p = self.file(d, outlines("01CGD", "05CGD", "07CGD"))
            changed = mc.catalog_with_districts(copy.deepcopy(first), p, PUB, now=LATER)[0]
        self.assertNotEqual(changed["districts"]["sha256"], first["districts"]["sha256"])
        self.assertEqual(changed["districts"]["build_date"], mc.stamp(LATER))
        # A changed file is a new file: the published one keeps its name and is never replaced in place.
        self.assertNotEqual(changed["districts"]["file"], first["districts"]["file"])
        self.assertEqual(changed["districts"]["file"], "districts-" + changed["districts"]["sha256"] + ".geojson")

    def test_a_mesh_run_keeps_the_published_note_and_rebuilds_the_meshes(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            published = mc.catalog_with_districts(copy.deepcopy(PUBLISHED), p, PUB, now=THEN)[0]
            paths = self.sidecars(d, sidecar("05CGD"))
            cat, problems = mc.build_catalog(paths, PUB, now=LATER, previous=copy.deepcopy(published))
        self.assertEqual(problems, [])
        self.assertEqual(cat["districts"], published["districts"])
        self.assertEqual([m["name"] for m in cat["meshes"]], ["05CGD"])
        self.assertEqual(cat["meshes"][0], mc.entry_from_sidecar(sidecar("05CGD"), PUB))

    def test_a_mesh_run_with_no_published_note_writes_none(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self.sidecars(d, sidecar("01CGD"))
            for previous in (None, copy.deepcopy(PUBLISHED)):
                cat, problems = mc.build_catalog(paths, PUB, previous=previous)
                self.assertEqual(problems, [])
                self.assertEqual(sorted(cat), ["meshes", "updated", "version"])

    def test_an_outlines_file_that_is_not_one_is_refused(self):
        cases = [
            ({"text": "not json"}, "cannot be read as JSON"),
            ({"collection": {"type": "Feature"}}, "not a GeoJSON FeatureCollection"),
            ({"collection": outlines()}, "not a GeoJSON FeatureCollection"),
            ({"collection": outlines("01CGD", "01CGD")}, "01CGD: named twice"),
            ({"collection": outlines("01 CGD")}, "feature 1: name '01 CGD'"),
        ]
        no_shape = outlines("01CGD")
        no_shape["features"][0]["geometry"] = {"type": "Point", "coordinates": [0, 0]}
        cases.append(({"collection": no_shape}, "01CGD: its geometry is not a Polygon or MultiPolygon"))
        for kw, text in cases:
            with tempfile.TemporaryDirectory() as d:
                cat, problems = mc.catalog_with_districts(copy.deepcopy(PUBLISHED), self.file(d, **kw), PUB)
            self.assertIsNone(cat, kw)
            self.assertTrue(any(text in p for p in problems), (text, problems))

    def test_an_outlines_run_with_no_catalogue_yet_makes_one_and_a_mesh_run_then_fills_it(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            note = mc.districts_note(p, now=THEN)[0]
            cat, problems = mc.catalog_with_districts(None, p, PUB, now=THEN)
            self.assertEqual(problems, [])
            self.assertEqual(cat, {"version": mc.CATALOG_VERSION, "updated": mc.stamp(THEN), "meshes": [], "districts": note})
            paths = self.sidecars(d, sidecar("05CGD"))
            filled, problems = mc.build_catalog(paths, PUB, now=LATER, previous=copy.deepcopy(cat))
        self.assertEqual(problems, [])
        self.assertEqual(filled["districts"], note)
        self.assertEqual([m["name"] for m in filled["meshes"]], ["05CGD"])

    def test_a_published_catalogue_that_is_not_one_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            for previous in ([], {"version": 1}, {"meshes": "none"}):
                cat, problems = mc.catalog_with_districts(previous, p, PUB)
                self.assertIsNone(cat)
                self.assertTrue(problems)

    def test_the_published_file_must_be_there_and_be_the_notes_size(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            note = mc.districts_note(p)[0]
            asked = []

            def right(url):
                asked.append(url)
                return 200, str(note["bytes"])
            cat, problems = mc.catalog_with_districts(copy.deepcopy(PUBLISHED), p, PUB, check_urls=True, head_fn=right)
            self.assertEqual(problems, [])
            self.assertEqual(asked, [PUB + "/mesh/districts-" + note["sha256"] + ".geojson"])
            for head in (lambda u: (200, str(note["bytes"] + 1)), lambda u: (200, str(note["bytes"] - 1)),
                         lambda u: (404, str(note["bytes"])), lambda u: (200, None)):
                self.assertTrue(mc.catalog_with_districts(copy.deepcopy(PUBLISHED), p, PUB, check_urls=True, head_fn=head)[1])

            def boom(u):
                raise OSError("no route")
            self.assertTrue(mc.check_districts_url(note, PUB, boom))

    def test_main_an_outlines_run_then_a_mesh_run(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            published, out1, out2 = (os.path.join(d, n) for n in ("published.json", "after-outlines.json", "after-meshes.json"))
            with open(published, "w") as fh:
                json.dump(PUBLISHED, fh)
            mc.main(["--districts", p, "--previous", published, "--public-url", PUB, "-o", out1])
            with open(out1) as fh:
                cat1 = json.load(fh)
            self.assertEqual(cat1["meshes"], PUBLISHED["meshes"])
            self.assertEqual(cat1["districts"]["file"], "districts-" + cat1["districts"]["sha256"] + ".geojson")
            self.sidecars(d, sidecar("05CGD"))
            mc.main(["--sidecars", os.path.join(d, "sidecars"), "--previous", out1, "--public-url", PUB, "-o", out2])
            with open(out2) as fh:
                cat2 = json.load(fh)
            self.assertEqual(cat2["districts"], cat1["districts"])
            self.assertEqual([m["name"] for m in cat2["meshes"]], ["05CGD"])

    def test_main_an_outlines_run_with_no_catalogue_yet_writes_one(self):
        with tempfile.TemporaryDirectory() as d:
            p, out = self.file(d), os.path.join(d, "index.json")
            mc.main(["--districts", p, "--public-url", PUB, "-o", out])
            with open(out) as fh:
                cat = json.load(fh)
        self.assertEqual(cat["meshes"], [])
        self.assertEqual(cat["version"], mc.CATALOG_VERSION)
        self.assertEqual(cat["districts"]["file"], "districts-" + cat["districts"]["sha256"] + ".geojson")

    def test_main_refuses_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.file(d)
            bad = os.path.join(d, "bad.geojson")
            with open(bad, "w") as fh:
                fh.write("not json")
            published, out = os.path.join(d, "published.json"), os.path.join(d, "index.json")
            with open(published, "w") as fh:
                json.dump(PUBLISHED, fh)
            for argv in (["--districts", bad, "--previous", published, "--public-url", PUB, "-o", out],      # a bad file
                         ["--districts", p, "--previous", bad, "--public-url", PUB, "-o", out],              # unreadable one
                         ["--districts", p, "--sidecars", d, "--previous", published, "--public-url", PUB, "-o", out],
                         ["--public-url", PUB, "-o", out]):                                                 # neither run
                with self.assertRaises(SystemExit) as cm:
                    mc.main(argv)
                self.assertNotEqual(cm.exception.code, 0, argv)
                self.assertFalse(os.path.exists(out), argv)


if __name__ == "__main__":
    unittest.main()
