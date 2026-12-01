#!/usr/bin/env python3
"""Make the file of US Coast Guard district outlines that is published
beside the WRPMESH2 meshes' catalogue, in R2 charts/mesh-v2/mesh/ under
the name districts-<sha256>.geojson (mesh-catalog.py gives it that
name), from the Coast Guard's own layer (docs/MESH-DISTRICTS.md).

    mesh-districts.py SOURCE.geojson -o districts.geojson
    mesh-districts.py --source-url

SOURCE.geojson is the layer as its server answers at the address
--source-url prints (SOURCE_URL + SOURCE_QUERY). Nothing is downloaded
here: the file is made from exactly the source it is given.

What is written: one GeoJSON FeatureCollection, one feature per
district in DistrictId order, each with the source's `DistrictId` and
`name`, the name of that district's mesh (1 -> '01CGD'). The source's
other attributes are left out. No date is written into the file: the
same source always gives the same bytes, so the file's hash says
whether the outlines changed.

The points are the source's own, every one, with one exact change. The
source ends its two districts on the date line (14 and 17) just short
of it, at one longitude on each side (DATE_LINE_EDGE). A point at
exactly that longitude is written on the line, 180 or -180, as
docs/MESH.md ("The date line") writes a corner on it. No other point of
any district is touched, and nothing is compared with a tolerance.

Refused, each named, exit 1 and nothing written: a source that is not a
FeatureCollection; a district missing, repeated or unknown; a geometry
that is not a Polygon or MultiPolygon; a ring that is not closed or has
fewer than four positions; a position that is not two finite numbers, a
longitude outside -180 to 180 or a latitude outside -90 to 90; a ring
with two neighbouring points more than 180 degrees of longitude apart
(a polygon across the date line); a source with no point at one of the
edge longitudes (its edge is no longer where the rule expects it). The
ring rules are applied twice: to each ring as the source has it, and
again to the ring as it is written, with its date-line points on the
line.
"""
import argparse
import json
import math
import sys

# The layer (Penn State's copy of the HIFLD layer USCG_Districts), its
# publication date and its licence, as established on 2026-11-30
# (docs/MESH-DISTRICTS.md, section 1). Written into the file.
SOURCE_URL = "https://mapservices.pasda.psu.edu/server/rest/services/pasda/HIFLD_FEMA/MapServer/202"
# The request that returns the whole layer as GeoJSON in WGS 84 (not written into the file).
SOURCE_QUERY = "/query?where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=geojson"
SOURCE_DATE = "2006-05-09"
LICENSE_URL = "https://www.usa.gov/government-works"

# The nine districts the layer holds, by its own record ("district 1, 5,
# 7, 8, 9, 11, 13, 14 and 17").
DISTRICT_IDS = (1, 5, 7, 8, 9, 11, 13, 14, 17)

# The longitude at which the source ends a district on each side of the
# date line, and the longitude it is written as (measured on the source,
# 2026-11-30: 92 + 53 points at the first, 93 + 53 at the second). A
# point is moved only when its longitude equals one of these exactly.
DATE_LINE_EDGE = {-179.99998854073854: -180.0, 179.9999885409385: 180.0}


def mesh_name(district_id):
    """The name of a district's mesh: 1 -> '01CGD' (the district's chart
    zip without '_ENCs', as build-mesh.yml and the catalogue name it)."""
    return f"{district_id:02d}CGD"


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def ring_problems(ring):
    """The problems with one ring of the source, as strings; empty when it passes."""
    if not isinstance(ring, list) or len(ring) < 4:
        return ["a ring with fewer than four positions"]
    for p in ring:
        if not isinstance(p, list) or len(p) != 2 or not all(_is_number(v) for v in p):
            return [f"a position that is not two finite numbers: {p!r}"]
        if not -180 <= p[0] <= 180:
            return [f"a longitude outside -180 to 180: {p[0]!r}"]
        if not -90 <= p[1] <= 90:
            return [f"a latitude outside -90 to 90: {p[1]!r}"]
    if ring[0] != ring[-1]:
        return [f"a ring that is not closed (first {ring[0]!r}, last {ring[-1]!r})"]
    for a, b in zip(ring, ring[1:]):
        # Two neighbouring points more than half a turn apart in longitude are nearer each other across the
        # date line: the ring runs across it.
        if abs(b[0] - a[0]) > 180:
            return [f"a polygon across the date line (neighbouring points at longitudes {a[0]!r} and {b[0]!r})"]
    return []


def polygons_of(geometry):
    """The polygons (each a list of rings) of a Polygon or MultiPolygon, or None for anything else."""
    if not isinstance(geometry, dict) or not isinstance(geometry.get("coordinates"), list):
        return None
    if geometry.get("type") == "Polygon":
        return [geometry["coordinates"]]
    if geometry.get("type") == "MultiPolygon":
        return geometry["coordinates"]
    return None


def on_the_line(ring, moved):
    """The ring with every point at an edge longitude written on the date
    line; `moved` counts them per edge longitude. Every other number is
    the source's own."""
    out = []
    for lon, lat in ring:
        if lon in DATE_LINE_EDGE:
            moved[lon] += 1
            lon = DATE_LINE_EDGE[lon]
        out.append([lon, lat])
    return out


def make_districts(source):
    """(the FeatureCollection to publish, problems, the points moved per
    edge longitude). The collection is complete only when problems is
    empty."""
    problems = []
    moved = {edge: 0 for edge in DATE_LINE_EDGE}
    if not isinstance(source, dict) or source.get("type") != "FeatureCollection" or not isinstance(source.get("features"), list):
        return None, ["the source is not a GeoJSON FeatureCollection"], moved
    by_id = {}
    for i, f in enumerate(source["features"]):
        props = f.get("properties") if isinstance(f, dict) else None
        did = props.get("DistrictId") if isinstance(props, dict) else None
        if not isinstance(did, int) or isinstance(did, bool) or did not in DISTRICT_IDS:
            problems.append(f"feature {i + 1}: unknown district (DistrictId {did!r})")
            continue
        if did in by_id:
            problems.append(f"district {did}: repeated")
            continue
        polygons = polygons_of(f.get("geometry"))
        if not polygons or not all(isinstance(p, list) and p for p in polygons):
            problems.append(f"district {did}: its geometry is not a Polygon or MultiPolygon with rings")
            by_id[did] = None
            continue
        bad = [b for p in polygons for r in p for b in ring_problems(r)]
        if bad:
            problems += [f"district {did}: {b}" for b in bad]
            by_id[did] = None
            continue
        rings = [[on_the_line(r, moved) for r in p] for p in polygons]
        # What is written is what is checked: the same rules again on the rings as they now are. A ring can
        # pass as the source has it and break a rule once a point is on the line (two neighbouring points
        # 179.999994 degrees apart become 180.000005 apart).
        bad = [b for p in rings for r in p for b in ring_problems(r)]
        if bad:
            problems += [f"district {did}: with its date-line points on the line: {b}" for b in bad]
            by_id[did] = None
            continue
        geometry = ({"type": "Polygon", "coordinates": rings[0]} if f["geometry"]["type"] == "Polygon"
                    else {"type": "MultiPolygon", "coordinates": rings})
        by_id[did] = {"type": "Feature", "properties": {"DistrictId": did, "name": mesh_name(did)}, "geometry": geometry}
    for did in DISTRICT_IDS:
        if did not in by_id:
            problems.append(f"district {did}: missing")
    if not problems:
        for edge, n in moved.items():
            if n == 0:
                problems.append(f"no point at the edge longitude {edge!r}: the source no longer ends at the date line "
                                f"where the rule expects it")
    collection = {"type": "FeatureCollection", "source": SOURCE_URL, "source_date": SOURCE_DATE, "license": LICENSE_URL,
                  "features": [by_id[did] for did in DISTRICT_IDS if by_id.get(did)]}
    return collection, problems, moved


def dumps(collection):
    """The file's text: the same collection always gives the same bytes."""
    return json.dumps(collection, separators=(",", ":"), allow_nan=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", help="the layer as GeoJSON, as its server answers")
    ap.add_argument("-o", "--out", help="districts.geojson to write")
    ap.add_argument("--source-url", action="store_true",
                    help="print the address the layer is downloaded from, and stop (the one place it is written)")
    a = ap.parse_args(argv)
    if a.source_url:
        print(SOURCE_URL + SOURCE_QUERY)
        return
    if not a.source or not a.out:
        ap.error("give the source file and -o (or --source-url)")
    try:
        with open(a.source) as fh:
            source = json.load(fh)
    except (OSError, ValueError) as ex:
        sys.exit(f"{a.source}: cannot be read as JSON: {ex}")
    collection, problems, moved = make_districts(source)
    if problems:
        print(f"\n{len(problems)} problem(s); {a.out} NOT written:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        sys.exit(1)
    for f in collection["features"]:
        g = f["geometry"]
        polygons = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        print(f"{f['properties']['name']}: {len(polygons)} part(s), {sum(len(p) for p in polygons)} ring(s), "
              f"{sum(len(r) for p in polygons for r in p):,} points")
    for edge, n in moved.items():
        print(f"{n} point(s) at longitude {edge!r} written at {DATE_LINE_EDGE[edge]!r}")
    text = dumps(collection)
    with open(a.out, "w") as fh:
        fh.write(text)
    print(f"\nwrote {a.out}: {len(collection['features'])} districts, {len(text.encode()):,} bytes")


if __name__ == "__main__":
    main()
