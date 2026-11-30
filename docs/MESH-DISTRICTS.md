# Coast Guard district outlines beside the mesh catalogue

**Designed with the owner and built on 2026-11-30:** `mesh-districts.py`
(makes the file), the `districts` member in `mesh-catalog.py`,
`.github/workflows/build-districts.yml` (publishes it), and
`build-mesh.yml` keeping the member when it rewrites the catalogue.
Tested here: the script and the catalogue writer
(`tests/test_mesh_districts.py`, `tests/test_mesh_catalog.py`), and the
script on the real layer. **NOT YET RUN: either workflow. Nothing is
published.** The line numbers of other files quoted below are those of
2026-11-30, before these changes.

s57Work publishes one file of the US Coast Guard district outlines
beside the catalogue of the `WRPMESH2` meshes
(`charts/mesh-v2/mesh/index.json` on R2; `docs/MESH.md`, CI). The router
plugin (signalk-weather-router-plus) fetches it with that catalogue and
uses it to decide which installed district mesh speaks at a spot: the
district the spot lies in. The `WRPMESH1` meshes' catalogue,
`charts/mesh/index.json`, carries no outlines and is not touched.

Decided and not part of this design: the mesh files stay exactly as they
are (nothing about bands, ranks or boxes goes into a mesh or its
`index.json`); the outlines are one file about all districts, not a file
inside each mesh and not part of the plugin package; NOAA's product
catalogue is not the router's source for this.

## 1. Source, date, licence

- **The layer:** `USCG_Districts`, layer 202 of Penn State's `HIFLD_FEMA`
  map service:
  `https://mapservices.pasda.psu.edu/server/rest/services/pasda/HIFLD_FEMA/MapServer/202`
  (query: `…/202/query?where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=geojson`).
  Nine polygons, one per district (`DistrictId` 1, 5, 7, 8, 9, 11, 13,
  14, 17), WGS 84.
- **Originator:** "United States Coast Guard Districts C5ISC
  Kearneysville" (the Coast Guard's GIS team). Publication date
  2006-05-09; metadata last updated 2020-10-16. Its stated purpose: one
  layer of the nine districts "contained in the Code of Federal
  Regulation documentation", by 33 CFR Part 3. Record:
  `https://www.datacommons.psu.edu/metadata/USCG%20Districts-metadata.html`.
- **Publisher:** HIFLD, Department of Homeland Security. Federal record:
  `https://catalog.data.gov/dataset/uscg-districts`, identifier
  `MGMT-GMO-HIFLD-185561`, `accessLevel` `public`, `rights` `null`,
  last updated 2022-10-24.
- **Licence:** that record gives `https://www.usa.gov/government-works`,
  which leads to `https://www.usa.gov/government-copyright`: the data is
  designated a U.S. government work. That page's conditions: no use that
  implies endorsement by a government agency; no agency logos or
  trademarks without permission; the U.S. government may assert
  copyright outside the United States. The record asks for no
  attribution text. The page does not use the words "public domain".
- **Penn State's copy:** made 2025-09-17 (the layer's own metadata). It
  carries no licence and no copyright text (`licenseInfo`,
  `accessInformation` and `copyrightText` are empty). The Data Rescue
  Project lists HIFLD's own copy as archived on 26 Aug 2025. The owner's
  decision, 2026-11-30: with nothing restrictive on Penn State's copy
  the licence is settled, and Penn State's copy is not compared with
  the archived one.
- **The source's own caution:** "Limitations of use: Not recommended for
  navigation".
- **Checked against the regulation, District 1 only (2026-11-30):** the
  five corner points 33 CFR § 3.05-1 names lie on the District 1
  outline (0 to about 70 m off; the regulation's text was read from
  Cornell's copy). The other eight districts were not checked.

## 2. The published file

- **Place:** `charts/mesh-v2/mesh/`, the folder of the `WRPMESH2`
  meshes' catalogue.
- **Name:** `districts-<sha256>.geojson`, the SHA-256 of the file's own
  bytes (`districts_file` in `mesh-catalog.py`). A changed file is a new
  file; the one already published is never replaced in place. So the
  file a catalogue names and the hash it gives for it cannot disagree,
  whatever step of a run fails. (Until a review of 2026-11-30 the name
  was fixed, `districts.geojson`, and a failed check after the upload
  would have left the new file beside the old catalogue's hash.) The
  file a changed one supersedes stays on R2; nothing deletes it.
- **Format:** GeoJSON, one `FeatureCollection`, one feature per
  district, written in `DistrictId` order.
- **Attributes:** `DistrictId` (the source's) and `name`, the mesh's
  name: `DistrictId` as two digits plus `CGD` (1 → `01CGD`). Mesh names
  are formed that way already: the district's zip stem without `_ENCs`
  (`build-mesh.yml:149-150`), which is the catalogue entry's `name`
  (`mesh-catalog.py:50-52`). The plugin matches by equal strings. The
  source's other attributes (office, zones and so on) are left out.
- **Provenance in the file:** the source's address, its publication
  date and the licence address. **No date of fetching or writing**: the
  file must come out byte for byte the same whenever the source is the
  same (section 5).
- **The date line:** as `docs/MESH.md`, "The date line": longitudes
  between −180 and 180, no polygon across the line, a district on both
  sides written as separate parts that end on the line (180 on the
  western part, −180 on the eastern).

On the plugin's side (the owner's to fix): the plugin treats every entry
of `<data dir>/mesh/` whose name does not start with a dot as a mesh and
deletes those not in its download list (`src/plugin/meshes.ts:796-801`,
`632-640`), so the outlines file cannot sit there under a plain name.

## 3. The points: the source's own, with one exact change

The file is not reduced. Every point of every district is written as the
source has it, except the points on the source's edge at the date line.

Measured on the source, 2026-11-30:

- Districts 14 and 17 are each two parts, one on each side of the line;
  no polygon crosses it. The other seven districts have no point within
  0.01° of the line.
- The source stops just short of the line, at one exact longitude on
  each side:

  | District and part | Edge longitude | Points on it | Latitudes |
  |---|---|---|---|
  | 14, east part | −179.99998854073854 | 92 | −5 to 40 |
  | 14, west part | 179.9999885409385 | 93 | −5 to 40 |
  | 17, east part | −179.99998854073854 | 53 | 40 to 65.0273532 |
  | 17, west part | 179.9999885409385 | 53 | 40 to 65.0273468 |

  That leaves a strip 0.000023° wide along the line in no district.

**The rule (owner, 2026-11-30), with no tolerance:** a point whose
longitude is exactly −179.99998854073854 is written −180; a point whose
longitude is exactly 179.9999885409385 is written 180; nothing else
changes.

- **What it moves:** 291 points, each by 0.0000115° of longitude and
  nothing in latitude (by arithmetic 1.28 m at the equator, 0.98 m at
  40° N, 0.54 m at 65° N).
- **What it must not move:** 17 ordinary outline points of District 17's
  western part that come within 0.01° of the line near 65.02° N. They
  are not at the edge longitude.
- **Why:** between 40° N and 51° N both 14CGD and 17CGD hold water on
  the date line; with the strip open, water there would lie in no
  district.
- After the move the two sides lie on the line but do not carry the
  same points (92 against 93 for District 14; the two sides of
  District 17 end at slightly different latitudes).
- **What is written is what is checked:** the ring rules (closed, at
  least four positions, longitudes and latitudes in range, no two
  neighbouring points more than 180° of longitude apart) are applied to
  each ring as the source has it and again to the ring as it is
  written. A ring can pass the first and fail the second: two
  neighbouring points 179.999994° apart become 180.000005° apart once
  one of them is on the line.

Size, the owner's figures of 2026-11-30 with every attribute: 6,851,153
bytes as GeoJSON, about 168,000 points. Reducing it was rejected: it
moves the outlines, and the file is downloaded only when it changes
(section 4).

## 4. How the catalogue tells the plugin

The `WRPMESH2` meshes' catalogue has one top-level member beside
`meshes`:

```json
"districts": {
  "file": "districts-<sha256>.geojson",
  "bytes": 0,
  "sha256": "…",
  "build_date": "…"
}
```

- **Exists:** the member is there. No member: no outlines file.
- **Where:** `file` is a bare file name beside the catalogue, never a
  path or a URL, the plugin's existing rule for a mesh's `archive`
  (`meshes.ts:177-179`).
- **Changed:** the plugin compares `sha256` with the hash of its own
  copy and downloads when they differ; the hash also verifies the
  download. `build_date` is for people: set when the content changed.
  (Meshes are downloaded again when `build_date` differs,
  `meshes.ts:667`; for the outlines that would send the whole file to
  every plugin on every rewrite of identical content.)
- **Readers that do not know it:** the plugin's catalogue reader
  requires only `meshes[]` and carries the rest of the object along
  (`meshes.ts:708-709`, `729`). The catalogue's `version` is unchanged.

## 5. The workflow, the test run, the tests

**A workflow of its own** (owner, 2026-11-30), not a step of the mesh
workflow: `.github/workflows/build-districts.yml`, "Build District
Outlines". It builds and publishes no mesh. It runs on the 1st of every
month at 01:00 UTC, and by hand with the same `publish` test/release
input as the other workflows (`release` only from the default branch;
scheduled runs publish).

Each run:

1. downloads the layer from the address `mesh-districts.py --source-url`
   prints (the one place it is written), then `mesh-districts.py
   source.geojson -o districts.geojson` applies the date-line rule and
   the checks and writes the file;
2. finds out whether a catalogue is published, from listings (one folder
   at a time, each only of a folder already seen to exist, so "none
   yet" is never read from a listing that failed), and downloads it
   when there is one;
3. compares the file's SHA-256 with `districts.sha256` in that
   catalogue;
4. the same: stops; nothing is uploaded, the catalogue is not touched;
5. different, or no `districts` member, or no catalogue yet: uploads the
   file under its hashed name, then the catalogue (written by
   `mesh-catalog.py --districts`, with `--check-urls`: the file must be
   at its public address and exactly the member's size), the catalogue
   last.

**After a run that fails**, the published catalogue and the file it
names always agree; which pair is published depends on where the run
failed:

- **before the catalogue is uploaded** (the download of the layer, the
  checks, the listing, the upload of the file, the check of the
  published file): the file and the catalogue published before the run
  are exactly as they were. A new file that was uploaded before the
  failure may be left on R2 under its own name; nothing names it, and
  the next run uploads the same bytes to the same name;
- **after the catalogue is uploaded** (the only step left is writing the
  run's summary): the new catalogue and the new file are published, and
  the run is marked failed although it published. The next run finds the
  hashes equal and does nothing.

The upload of the catalogue itself is one object written to R2; whether
a failed upload can leave anything but the old or the new catalogue is
not established here.

**Two workflows, one catalogue** (owner, 2026-11-30): the mesh workflow
changes only the list of meshes; the outlines workflow changes only the
`districts` member; each leaves the other's part as it found it.
`mesh-catalog.py` stays the only writer and is given the published
catalogue (`--previous`) to take the other part from, exactly as
published: a mesh run is `--sidecars DIR [--previous PUBLISHED]`, an
outlines run `--districts FILE [--previous PUBLISHED]`. **Either may be
the first**: without a published catalogue a mesh run writes one with no
`districts`, and an outlines run one with an empty list of meshes (the
plugin requires only that the list be there, `meshes.ts:709`); whichever
comes second keeps the first one's part. A workflow leaves `--previous`
out only when its listing shows there is no catalogue; when it cannot
list or cannot download, it stops.

The two jobs that write the catalogue (the mesh workflow's `release`
job, the outlines workflow's job) share the concurrency group
`mesh-catalogue` with `queue: max`: one runs at a time and the other
waits its turn. (GitHub's default lets only one job wait in a group and
cancels it when another arrives; `queue: max` keeps up to 100 waiting.
Read on GitHub's page "Control the concurrency of workflows and jobs",
2026-11-30.)

**Test run:** by hand with `publish: test`: the file and a catalogue go
under `charts-test/<branch>/mesh-v2/mesh/`, whether or not the outlines
changed; nothing under `charts/` is touched. GitHub starts a workflow by
hand only when its file is on the default branch, so the first test run
comes after the merge. The workflow has no unit test; a test run is its
first proof.

**Tests** (expected values computed in the tests, never typed in):

- the script that makes the file, on small hand-made outlines: the
  names; the date-line points moved and nothing else; the same input
  (also with its features in another order) gives the same bytes; no
  point lost, only `DistrictId` and `name` kept; bad input refused and
  nothing written (not nine districts; a district missing, repeated or
  unknown; a longitude outside −180 to 180; a polygon across the line,
  also one that crosses it only once its points are moved; a ring not
  closed);
- the catalogue (`tests/test_mesh_catalog.py`): the `districts` member
  with the file's hashed name, size and hash; a changed file gets a new
  name; a mesh run keeps a published member unchanged; an outlines run
  keeps the published list of meshes exactly; with no catalogue yet an
  outlines run makes one and a mesh run then fills it; no member when
  there is no file; a published file whose size differs from the member
  fails the URL check.

**Measured on 2026-11-30:**

- the server returned the same bytes on two requests minutes apart
  (6,851,153 bytes, one SHA-256), so the hash comparison does not
  publish when nothing changed;
- `mesh-districts.py` on the real layer: nine districts, 167,945
  points, 145 written at −180 and 146 at 180, no other point and no
  latitude changed (compared with the source point by point); the made
  file is 6,593,766 bytes, SHA-256 `01cd7be4…662a67` (the same after
  the second ring check was added).

**Not proven until the workflows run on GitHub:**

- neither workflow file has run (their YAML loads and every step's
  script parses; nothing more); the first proof is a manual test run of
  "Build District Outlines";
- `queue: max` has not been seen working in this repo;
- that the folder lines of an `aws s3 ls` listing read as the "is there
  a catalogue" check expects.

## 6. What is known to be wrong with these outlines for this purpose

The plugin deals with these; s57Work publishes the outlines as they are.
The areas are the plugin session's measurements of 2026-11-30.

- Off New Jersey, around 39.6° N 73° W, the outline gives 2,241 km² to
  District 5 where only District 1 has a detailed chart.
- Large areas of mesh water lie in no district at all: 123,763 km² in
  the 01/05 overlap box and 1,049,120 km² in the 05/07 one.
- The source dates from 2006 and says "Not recommended for navigation".
