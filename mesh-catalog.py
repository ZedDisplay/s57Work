#!/usr/bin/env python3
"""Write and validate a mesh catalogue: the file `mesh/index.json` under
the folder a set of meshes is published in, of the kind the
signalk-weather-router-plus plugin downloads meshes from. The workflows
write one catalogue with it, the WRPMESH2 meshes' at R2
charts/mesh-v2/mesh/index.json (the folder is --public-url, …/charts/mesh-v2).
The WRPMESH1 meshes' catalogue, charts/mesh/index.json, is not written
by the workflows any more.

    mesh-catalog.py --sidecars DIR --public-url https://host/US-ENC/charts/mesh-v2 -o index.json [--previous PUBLISHED.json] [--check-urls]
    mesh-catalog.py --districts districts.geojson --public-url https://host/US-ENC/charts/mesh-v2 -o index.json [--previous PUBLISHED.json] [--check-urls]

The catalogue holds two things, each written by its own workflow
(docs/MESH-DISTRICTS.md): `meshes`, the list of published meshes (the
mesh workflow, --sidecars), and `districts`, the note that says where
the file of Coast Guard district outlines is (the outlines workflow,
--districts). A run changes only its own part: the other part comes
from the published catalogue (--previous) exactly as it was published,
unchecked and unchanged. Either run may be the first: without
--previous a mesh run writes a catalogue with no `districts`, and an
outlines run one with an empty list of meshes.

One entry per `<name>_mesh.json` sidecar in DIR. Every entry carries,
and is checked for, the fields the plugin requires (it sets aside an
entry that fails any of these):

  name              letters, digits, '-' and '_' only
  archive           '<name>_mesh.tar.zst', relative to the catalogue's parent folder
                    (kept for older plugin versions)
  archive_url       the absolute HTTPS URL of that archive
  build_date        ISO date
  chart_build_date  ISO date or null
  bytes, triangles  non-negative numbers
  clusters          non-empty; each with box [west, south, east, north], finite,
                    south < north, longitudes between -180 and 180; west greater
                    than east is a box across the date line

The archive's top folder is '<name>_mesh/' (build-mesh.py --archive
writes it so; the plugin unpacks from that folder). With --check-urls
every archive_url must answer HEAD with 200 and a Content-Length of at
least MIN_ARCHIVE_BYTES and no more than the unpacked `bytes`. Any
failure exits 1 and nothing is written.

The `districts` member, written from the outlines file mesh-districts.py
makes. The file is published beside the catalogue under a name that
carries its own hash (districts_file): a changed file is a new file, the
published one is never replaced in place, so the file a catalogue names
and the hash it gives for it cannot disagree, whatever step of a run
fails.

  file        the bare file name, 'districts-<sha256>.geojson', in the
              catalogue's own folder
  bytes       its size
  sha256      its hash: a reader is to download the file again when this
              differs from the hash of its own copy (the plugin does not
              read this member yet; docs/MESH-DISTRICTS.md)
  build_date  when the content last changed (a file with the published hash
              keeps the published date)

Without a published `districts` member and without --districts the
catalogue has none. With --check-urls the published outlines file must
answer HEAD with 200 and a Content-Length equal to `bytes`.

Catalogue version 1: `archive_url` and `districts` are additive, so a
reader of version 1 without them keeps working; the version is unchanged.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import math
import os
import re
import sys
import urllib.request

CATALOG_VERSION = 1
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})?)?$")
MIN_ARCHIVE_BYTES = 1_000_000


def districts_file(sha256):
    """The outlines file's name in the catalogue's own folder: it carries
    the file's hash, so two different files never share a name."""
    return f"districts-{sha256}.geojson"


def entry_from_sidecar(s, public_url):
    """The catalogue entry of one mesh sidecar; `public_url` is the
    absolute URL of the folder holding the archives (for the WRPMESH2
    meshes …/charts/mesh-v2)."""
    name = s["name"]
    return {
        "name": name,
        "dir": f"mesh/{name}/",
        "archive": f"{name}_mesh.tar.zst",
        "archive_url": f"{public_url.rstrip('/')}/{name}_mesh.tar.zst",
        "sidecar": f"{name}_mesh.json",
        "build_date": s["build_date"],
        "chart_build_date": s.get("chart_build_date"),
        "format": s["format"],
        "triangles": s["triangles"],
        "bytes": s["bytes"],
        "clusters": [{"dir": c["dir"], "box": c["box"]} for c in s["clusters"]],
    }


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_entry(e):
    """The problems with one entry, as strings; empty when it passes."""
    bad = []
    name = e.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        bad.append(f"name {name!r}: letters, digits, '-' and '_' only")
    archive = e.get("archive")
    if not isinstance(archive, str) or not archive.endswith(".tar.zst"):
        bad.append(f"archive {archive!r}: must end with .tar.zst")
    elif isinstance(name, str) and archive != f"{name}_mesh.tar.zst":
        bad.append(f"archive {archive!r}: must be {name}_mesh.tar.zst (its top folder is {name}_mesh/)")
    url = e.get("archive_url")
    if not isinstance(url, str) or not url.startswith("https://") or (isinstance(archive, str) and not url.endswith("/" + archive)):
        bad.append(f"archive_url {url!r}: must be an https URL ending in /{archive}")
    if not isinstance(e.get("build_date"), str) or not ISO_RE.match(e["build_date"]):
        bad.append(f"build_date {e.get('build_date')!r}: ISO date")
    cbd = e.get("chart_build_date")
    if cbd is not None and (not isinstance(cbd, str) or not ISO_RE.match(cbd)):
        bad.append(f"chart_build_date {cbd!r}: ISO date or null")
    for k in ("bytes", "triangles"):
        if not _is_number(e.get(k)) or e[k] < 0:
            bad.append(f"{k} {e.get(k)!r}: non-negative number")
    cl = e.get("clusters")
    if not isinstance(cl, list) or not cl:
        bad.append("clusters: non-empty array")
    else:
        for i, c in enumerate(cl):
            box = c.get("box") if isinstance(c, dict) else None
            # west greater than east is a box across the date line (west eastwards to east), as the router reads it.
            if (not isinstance(box, list) or len(box) != 4 or not all(_is_number(v) for v in box)
                    or not (box[1] < box[3] and -180 <= box[0] <= 180 and -180 <= box[2] <= 180
                            # some width going east: west < east, or across the date line with more than
                            # nothing between them (180 eastwards to -180 is the same meridian: no width)
                            and (box[0] < box[2] or box[2] + 360 - box[0] > 0) and box[0] != box[2])):
                bad.append(f"clusters[{i}].box {box!r}: [west, south, east, north], four finite numbers, longitudes "
                           f"between -180 and 180 and not equal (west > east: across the date line), south < north")
    return bad


def head(url, timeout=30):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "s57Work-mesh-catalog"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get("Content-Length")


def head_problems(url, size_problems, head_fn=head):
    """The problems with a published file, as strings: it must answer
    HEAD with 200 and a Content-Length, and `size_problems(length)` says
    what is wrong with that length (strings; empty when it is right).
    The one place a published file is asked for: an archive and the
    outlines file differ only in their size rule."""
    try:
        status, length = head_fn(url)
    except Exception as ex:                                   # HTTPError, URLError, timeout
        return [f"{url}: HEAD failed: {ex}"]
    bad = []
    if status != 200:
        bad.append(f"{url}: HEAD {status}, expected 200")
    try:
        n = int(length)
    except (TypeError, ValueError):
        return bad + [f"{url}: no Content-Length"]
    return bad + [f"{url}: {p}" for p in size_problems(n)]


def check_url(e, head_fn=head):
    """The problems with an entry's archive_url, as strings: a plausible
    archive is at least MIN_ARCHIVE_BYTES and no bigger than the mesh
    unpacked."""
    def size_problems(n):
        bad = []
        if n < MIN_ARCHIVE_BYTES:
            bad.append(f"Content-Length {n:,} under {MIN_ARCHIVE_BYTES:,}")
        if _is_number(e.get("bytes")) and n > e["bytes"]:
            bad.append(f"Content-Length {n:,} exceeds the unpacked size {e['bytes']:,}")
        return bad
    return head_problems(e["archive_url"], size_problems, head_fn)


def stamp(now=None):
    return (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_catalog(sidecar_paths, public_url, check_urls=False, head_fn=head, now=None, previous=None):
    """(catalogue dict, problems) of a mesh run: `meshes` from the
    sidecars; the `districts` member of the published catalogue
    (`previous`), when it has one, exactly as published. The catalogue
    is complete only when problems is empty."""
    meshes, problems = [], []
    for p in sorted(sidecar_paths):
        try:
            s = json.load(open(p))
            if os.path.basename(p) != f"{s['name']}_mesh.json":
                problems.append(f"{os.path.basename(p)}: sidecar name {s['name']!r} does not match its filename")
                continue
            e = entry_from_sidecar(s, public_url)
        except (KeyError, TypeError, ValueError, OSError) as ex:
            problems.append(f"{os.path.basename(p)}: unreadable sidecar: {ex!r}")
            continue
        bad = validate_entry(e)
        if not bad and check_urls:
            bad = check_url(e, head_fn)
        problems += [f"{e['name']}: {b}" for b in bad]
        meshes.append(e)
    cat = {"version": CATALOG_VERSION, "updated": stamp(now), "meshes": meshes}
    if isinstance(previous, dict) and "districts" in previous:
        cat["districts"] = previous["districts"]
    return cat, problems


def validate_districts(collection):
    """The problems with an outlines file as the catalogue names it, as
    strings: one feature per district, each named as its mesh. (The
    outlines themselves are checked where the file is made,
    mesh-districts.py.)"""
    if (not isinstance(collection, dict) or collection.get("type") != "FeatureCollection"
            or not isinstance(collection.get("features"), list) or not collection["features"]):
        return ["not a GeoJSON FeatureCollection with features"]
    bad, seen = [], set()
    for i, f in enumerate(collection["features"]):
        props = f.get("properties") if isinstance(f, dict) else None
        name = props.get("name") if isinstance(props, dict) else None
        if not isinstance(name, str) or not NAME_RE.match(name):
            bad.append(f"feature {i + 1}: name {name!r}: letters, digits, '-' and '_' only")
            continue
        if name in seen:
            bad.append(f"{name}: named twice")
        seen.add(name)
        geometry = f.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            bad.append(f"{name}: its geometry is not a Polygon or MultiPolygon")
    return bad


def districts_note(path, now=None):
    """(the catalogue's `districts` member for the outlines file at
    `path`, problems). Size and hash are of the file's own bytes."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        collection = json.loads(raw)
    except (OSError, ValueError) as ex:
        return None, [f"the outlines file {path} cannot be read as JSON: {ex}"]
    sha256 = hashlib.sha256(raw).hexdigest()
    note = {"file": districts_file(sha256), "bytes": len(raw), "sha256": sha256, "build_date": stamp(now)}
    return note, [f"the outlines file {path}: {b}" for b in validate_districts(collection)]


def check_districts_url(note, public_url, head_fn=head):
    """The problems with the published outlines file, as strings: it
    must be there and be exactly as long as the note says."""
    def size_problems(n):
        return [] if n == note["bytes"] else [f"Content-Length {n:,} is not the file's {note['bytes']:,}"]
    return head_problems(f"{public_url.rstrip('/')}/mesh/{note['file']}", size_problems, head_fn)


def catalog_with_districts(previous, districts_path, public_url, check_urls=False, head_fn=head, now=None):
    """(catalogue dict, problems) of an outlines run: the published
    catalogue (`previous`) with its `districts` member written from the
    outlines file; everything else in it, the list of meshes above all,
    exactly as published. With no catalogue published yet (`previous`
    None) the catalogue is new, its list of meshes empty: a mesh run
    fills it and keeps the member. A file with the published name, size
    and hash keeps the published `build_date`: the date says when the
    content last changed."""
    if previous is None:
        previous = {"version": CATALOG_VERSION, "updated": None, "meshes": []}
    if not isinstance(previous, dict) or not isinstance(previous.get("meshes"), list):
        return None, ["the published catalogue is not a mesh catalogue (no meshes[])"]
    note, problems = districts_note(districts_path, now)
    if problems:
        return None, problems
    old = previous.get("districts")
    if (isinstance(old, dict) and all(old.get(k) == note[k] for k in ("file", "bytes", "sha256"))
            and isinstance(old.get("build_date"), str)):
        note["build_date"] = old["build_date"]
    if check_urls:
        problems = check_districts_url(note, public_url, head_fn)
    cat = dict(previous)
    cat["updated"] = stamp(now)
    cat["districts"] = note
    return cat, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sidecars", help="a mesh run: directory of <name>_mesh.json sidecars")
    ap.add_argument("--districts", help="an outlines run: the outlines file mesh-districts.py made")
    ap.add_argument("--previous", help="the published catalogue: the part this run does not write is taken from it "
                                       "(leave it out only when no catalogue is published yet)")
    ap.add_argument("--public-url", required=True,
                    help="absolute URL of the folder holding the archives (for the WRPMESH2 meshes …/charts/mesh-v2); "
                         "the catalogue and the outlines file are in its mesh/ folder")
    ap.add_argument("-o", "--out", required=True, help="index.json to write")
    ap.add_argument("--check-urls", action="store_true",
                    help="HEAD every archive_url (200, plausible Content-Length), or the published outlines file (200, its exact size)")
    a = ap.parse_args(argv)
    if bool(a.sidecars) == bool(a.districts):
        ap.error("give --sidecars (a mesh run) or --districts (an outlines run), one of them")
    if not a.public_url.startswith("https://"):
        sys.exit(f"--public-url must be https: {a.public_url}")
    previous = None
    if a.previous:
        try:
            with open(a.previous) as fh:
                previous = json.load(fh)
        except (OSError, ValueError) as ex:
            sys.exit(f"--previous {a.previous}: cannot be read as JSON: {ex}")
        if not isinstance(previous, dict):
            sys.exit(f"--previous {a.previous}: not a mesh catalogue")
    if a.districts:
        cat, problems = catalog_with_districts(previous, a.districts, a.public_url, check_urls=a.check_urls)
    else:
        paths = glob.glob(os.path.join(a.sidecars, "*_mesh.json"))
        if not paths:
            sys.exit(f"no *_mesh.json under {a.sidecars}")
        cat, problems = build_catalog(paths, a.public_url, check_urls=a.check_urls, previous=previous)
    if problems:
        print(f"\n{len(problems)} problem(s); index.json NOT written:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        sys.exit(1)
    if a.districts:
        n = cat["districts"]
        print(f"{n['file']}: {n['bytes']:,} bytes, sha256 {n['sha256']}, content of {n['build_date']}")
    else:
        for e in cat["meshes"]:
            print(f"{e['name']}: {e['triangles']:,} triangles, {e['bytes']/1e9:.2f} GB unpacked, "
                  f"built {e['build_date']} from chart {e['chart_build_date']}, {len(e['clusters'])} cluster(s), {e['archive_url']}")
    with open(a.out, "w") as fh:
        json.dump(cat, fh, indent=1)
    print(f"\nwrote {a.out}: version {cat.get('version')}, {len(cat['meshes'])} meshes, "
          f"{'with' if 'districts' in cat else 'no'} district outlines")


if __name__ == "__main__":
    main()
