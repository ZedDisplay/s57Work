"""The district outlines published beside the mesh catalogue,
mesh-districts.py (docs/MESH-DISTRICTS.md): the names, the date-line
rule and nothing else changed, the same source always the same bytes,
and the sources it refuses. On small hand-made outlines."""
import contextlib
import copy
import io
import json
import os
import tempfile
import unittest

from tests.helpers import mesh_districts

md = mesh_districts()

# The source's edge on each side of the date line, from the script's own rule: the eastern part of a district
# ends at the negative one, the western part at the positive one.
EDGE_EAST = min(md.DATE_LINE_EDGE)
EDGE_WEST = max(md.DATE_LINE_EDGE)
# A point near the edge that is not on it (an ordinary outline point: District 17 has such points in the source).
NEAR_WEST = EDGE_WEST - 0.001


def square(west, south, east, north):
    return [[west, south], [east, south], [east, north], [west, north], [west, south]]


def feature(district_id, geometry):
    # The source carries more attributes than the file keeps.
    return {"type": "Feature", "geometry": geometry,
            "properties": {"DistrictId": district_id, "DistrictNa": f"District {district_id:2d}", "Office": "an office"}}


def source():
    """Nine hand-made districts: seven plain squares (one with a hole), and
    14 and 17 each in two parts that end at the source's edge on either
    side of the date line."""
    plain = {1: (-75, 37, -63, 47), 5: (-84, 31, -75.5, 42), 7: (-89, 8, -43, 30), 8: (-111, 25, -90, 49),
             9: (-97, 41.5, -85, 49), 11: (-150, -5, -112, 39), 13: (-149, 40, -112, 54)}
    features = [feature(d, {"type": "Polygon", "coordinates": [square(*box)]}) for d, box in plain.items()]
    features[1]["geometry"]["coordinates"].append(square(-80, 35, -79, 36))          # a hole in district 5
    features.append(feature(14, {"type": "MultiPolygon", "coordinates": [
        [square(EDGE_EAST, -5, -152, 39)],
        [square(130, -5, EDGE_WEST, 39)]]}))
    features.append(feature(17, {"type": "MultiPolygon", "coordinates": [
        [square(EDGE_EAST, 40, -151, 85)],
        [[[158, 40], [EDGE_WEST, 40], [EDGE_WEST, 65], [NEAR_WEST, 65.02], [158, 65], [158, 40]]]]}))
    return {"type": "FeatureCollection", "features": features}


def positions(collection):
    """Every position of a collection, in order: (DistrictId, part, ring, index, [lon, lat])."""
    out = []
    for f in collection["features"]:
        g = f["geometry"]
        for pi, poly in enumerate([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
            for ri, ring in enumerate(poly):
                for i, p in enumerate(ring):
                    out.append((f["properties"]["DistrictId"], pi, ri, i, p))
    return out


def by_district(collection):
    return sorted(collection["features"], key=lambda f: f["properties"]["DistrictId"])


class Made(unittest.TestCase):
    def setUp(self):
        self.src = source()
        self.out, self.problems, self.moved = md.make_districts(copy.deepcopy(self.src))

    def test_the_hand_made_source_passes(self):
        self.assertEqual(self.problems, [])

    def test_each_district_is_named_as_its_mesh(self):
        self.assertEqual(md.mesh_name(1), "01CGD")
        self.assertEqual(md.mesh_name(17), "17CGD")
        self.assertEqual([(f["properties"]["DistrictId"], f["properties"]["name"]) for f in self.out["features"]],
                         [(d, md.mesh_name(d)) for d in md.DISTRICT_IDS])

    def test_only_the_district_and_its_name_are_kept(self):
        for f in self.out["features"]:
            self.assertEqual(sorted(f["properties"]), ["DistrictId", "name"])

    def test_points_at_the_edge_go_onto_the_line_and_nothing_else_moves(self):
        before = positions({"features": by_district(self.src)})
        after = positions(self.out)
        self.assertEqual(len(after), len(before))                                   # no point lost or added
        at_edge = {edge: 0 for edge in md.DATE_LINE_EDGE}
        for (d0, p0, r0, i0, was), (d1, p1, r1, i1, now) in zip(before, after):
            self.assertEqual((d0, p0, r0, i0), (d1, p1, r1, i1))
            self.assertEqual(now[1], was[1])                                        # no latitude changes
            if was[0] in md.DATE_LINE_EDGE:
                at_edge[was[0]] += 1
                self.assertEqual(now[0], md.DATE_LINE_EDGE[was[0]])
            else:
                self.assertEqual(now[0], was[0])
        self.assertEqual(self.moved, at_edge)
        self.assertTrue(all(n > 0 for n in at_edge.values()))
        self.assertEqual(md.DATE_LINE_EDGE[EDGE_EAST], -180.0)                      # the eastern part ends at -180,
        self.assertEqual(md.DATE_LINE_EDGE[EDGE_WEST], 180.0)                       # the western part at 180

    def test_a_point_near_the_edge_but_not_on_it_stays(self):
        d17 = by_district(self.out)[-1]
        self.assertEqual(d17["properties"]["DistrictId"], 17)
        self.assertIn([NEAR_WEST, 65.02], d17["geometry"]["coordinates"][1][0])

    def test_geometry_types_and_holes_are_kept(self):
        want = {f["properties"]["DistrictId"]: (f["geometry"]["type"],
                                               [len(p) for p in ([f["geometry"]["coordinates"]]
                                                                 if f["geometry"]["type"] == "Polygon"
                                                                 else f["geometry"]["coordinates"])])
                for f in self.src["features"]}
        got = {f["properties"]["DistrictId"]: (f["geometry"]["type"],
                                              [len(p) for p in ([f["geometry"]["coordinates"]]
                                                                if f["geometry"]["type"] == "Polygon"
                                                                else f["geometry"]["coordinates"])])
               for f in self.out["features"]}
        self.assertEqual(got, want)

    def test_the_file_names_its_source_and_carries_no_date_of_its_own(self):
        self.assertEqual(sorted(self.out), ["features", "license", "source", "source_date", "type"])
        self.assertEqual((self.out["source"], self.out["source_date"], self.out["license"]),
                         (md.SOURCE_URL, md.SOURCE_DATE, md.LICENSE_URL))


class SameBytes(unittest.TestCase):
    def test_the_same_source_gives_the_same_bytes(self):
        a = md.dumps(md.make_districts(source())[0])
        b = md.dumps(md.make_districts(source())[0])
        self.assertEqual(a, b)

    def test_the_order_of_the_source_features_does_not_matter(self):
        turned = source()
        turned["features"].reverse()
        self.assertEqual(md.dumps(md.make_districts(turned)[0]), md.dumps(md.make_districts(source())[0]))

    def test_the_text_reads_back_as_the_collection(self):
        out = md.make_districts(source())[0]
        self.assertEqual(json.loads(md.dumps(out)), out)


class Refused(unittest.TestCase):
    def problems_of(self, change):
        src = source()
        change(src)
        return md.make_districts(src)[1]

    def assert_named(self, change, text):
        problems = self.problems_of(change)
        self.assertTrue(any(text in p for p in problems), (text, problems))

    def test_not_a_feature_collection(self):
        self.assertTrue(md.make_districts({"type": "Feature"})[1])
        self.assertTrue(md.make_districts([])[1])

    def test_a_district_missing(self):
        self.assert_named(lambda s: s["features"].pop(0), "district 1: missing")

    def test_a_district_repeated(self):
        self.assert_named(lambda s: s["features"].append(copy.deepcopy(s["features"][0])), "district 1: repeated")

    def test_a_district_unknown(self):
        def change(s):
            s["features"][0]["properties"]["DistrictId"] = 2
        self.assert_named(change, "unknown district")
        self.assert_named(change, "district 1: missing")

    def test_a_geometry_that_is_not_a_polygon(self):
        def change(s):
            s["features"][0]["geometry"] = {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}
        self.assert_named(change, "district 1: its geometry is not a Polygon or MultiPolygon")

    def test_a_ring_not_closed(self):
        def change(s):
            s["features"][0]["geometry"]["coordinates"][0][-1] = [-74, 38]
        self.assert_named(change, "district 1: a ring that is not closed")

    def test_a_ring_too_short(self):
        def change(s):
            s["features"][0]["geometry"]["coordinates"][0] = [[-75, 37], [-63, 37], [-75, 37]]
        self.assert_named(change, "district 1: a ring with fewer than four positions")

    def test_a_longitude_or_latitude_out_of_range(self):
        def east(s):
            s["features"][0]["geometry"]["coordinates"][0][1][0] = 181
        self.assert_named(east, "district 1: a longitude outside -180 to 180")

        def north(s):
            s["features"][0]["geometry"]["coordinates"][0][1][1] = 91
        self.assert_named(north, "district 1: a latitude outside -90 to 90")

    def test_a_position_that_is_not_two_finite_numbers(self):
        def nan(s):
            s["features"][0]["geometry"]["coordinates"][0][1][0] = float("nan")
        self.assert_named(nan, "district 1: a position that is not two finite numbers")

        def three(s):
            s["features"][0]["geometry"]["coordinates"][0][1].append(0)
        self.assert_named(three, "district 1: a position that is not two finite numbers")

    def test_a_polygon_across_the_date_line(self):
        def change(s):
            s["features"][0]["geometry"]["coordinates"][0] = square(170, 10, -170, 20)
        self.assert_named(change, "district 1: a polygon across the date line")

    def test_a_ring_that_crosses_the_line_only_once_its_points_are_moved(self):
        # From the source's edge to just east of Greenwich: under half a turn apart as the source has it,
        # over half a turn once the edge point is on the line.
        ring = square(EDGE_EAST, -5, 0.000005, 39)
        self.assertEqual(md.ring_problems(ring), [])
        self.assertLess(0.000005 - EDGE_EAST, 180)
        self.assertGreater(0.000005 - md.DATE_LINE_EDGE[EDGE_EAST], 180)

        def change(s):
            s["features"][-2]["geometry"]["coordinates"][0] = [ring]
        self.assertEqual(source()["features"][-2]["properties"]["DistrictId"], 14)
        self.assert_named(change, "district 14: with its date-line points on the line: a polygon across the date line")

    def test_a_source_whose_edge_has_moved(self):
        def change(s):
            for f in s["features"]:
                g = f["geometry"]
                for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
                    for ring in poly:
                        for p in ring:
                            if p[0] == EDGE_WEST:
                                p[0] = NEAR_WEST
        self.assert_named(change, f"no point at the edge longitude {EDGE_WEST!r}")


class Main(unittest.TestCase):
    def test_writes_the_file_when_the_source_passes(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "source.geojson"), os.path.join(d, "districts.geojson")
            with open(src, "w") as fh:
                json.dump(source(), fh)
            md.main([src, "-o", out])
            with open(out) as fh:
                written = fh.read()
            self.assertEqual(written, md.dumps(md.make_districts(source())[0]))

    def test_a_refused_source_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "source.geojson"), os.path.join(d, "districts.geojson")
            bad = source()
            bad["features"].pop()
            with open(src, "w") as fh:
                json.dump(bad, fh)
            with self.assertRaises(SystemExit) as cm:
                md.main([src, "-o", out])
            self.assertEqual(cm.exception.code, 1)
            self.assertFalse(os.path.exists(out))

    def test_source_url_prints_the_layers_address_and_nothing_else(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            md.main(["--source-url"])
        self.assertEqual(out.getvalue(), md.SOURCE_URL + md.SOURCE_QUERY + "\n")
        self.assertTrue(out.getvalue().startswith("https://"))

    def test_without_a_source_and_an_output_it_stops(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "source.geojson")
            with open(src, "w") as fh:
                json.dump(source(), fh)
            for argv in ([], [src], ["-o", os.path.join(d, "districts.geojson")]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                    md.main(argv)
                self.assertNotEqual(cm.exception.code, 0, argv)
            self.assertEqual(os.listdir(d), ["source.geojson"])

    def test_a_source_that_is_not_json_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "source.geojson"), os.path.join(d, "districts.geojson")
            with open(src, "w") as fh:
                fh.write("not json")
            with self.assertRaises(SystemExit):
                md.main([src, "-o", out])
            self.assertFalse(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
