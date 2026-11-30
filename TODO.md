# TODO

- **Publish the `WRPMESH2` meshes under names of their own, with a
  catalogue of their own** (owner, 2026-11-27). The plugin is to read both
  formats for now, chosen by a setting (default `WRPMESH1`), so both sets
  must be downloadable side by side. Today `build-mesh.yml`'s `release`
  job writes the new meshes under the `WRPMESH1` names: `charts/<D>_mesh.tar.zst`
  and `charts/<D>_mesh.json` (lines 360, 377), `charts/mesh/<D>/` (line
  367) and the catalogue `charts/mesh/index.json` (line 406), which is the
  plugin's default catalogue (`DEFAULT_MESH_CATALOG_URL` in the plugin's
  `src/plugin/meshes.ts`). Its `test-stage` job uses the same file names
  under `charts-test/<branch>/` and writes no catalogue there (lines
  470-474). To do, design first: the new names (archive, sidecar, folder,
  catalogue) and the catalogue the plugin's V2 setting reads.

  **Until that is done, run no chart release on `main`.** Since PR #10
  was merged (afbfc6b), the mesh workflow starts by itself after every
  "Build ENC Charts" run on `main` and publishes (`workflow_run`, lines
  18-22 and 69-80): a manual chart run with `publish=release`, or the
  scheduled run (`build-charts.yml`, cron `0 2 1 4-11 *`, next on 1
  April), would replace every installed plugin's `WRPMESH1` mesh with one
  it cannot open (the plugin then drops it with a warning and routes on
  the coastline there).

  2026-11-30, WRITTEN, NOT YET RUN ON GITHUB, NOT YET ON `main` (names
  decided with the owner that day; `docs/MESH.md`, CI): the mesh
  workflow now writes only a place of the new meshes' own, with the same
  file names and layout inside: R2 `charts/mesh-v2/<D>_mesh.tar.zst`,
  `charts/mesh-v2/<D>_mesh.json`, `charts/mesh-v2/mesh/<D>/`, the
  catalogue `charts/mesh-v2/mesh/index.json`, and the GitHub release
  `mesh-v2`; a test run stages under `charts-test/<branch>/mesh-v2/` and
  still writes no catalogue there. The `WRPMESH1` files (`charts/…`,
  `charts/mesh/`, the `latest` release) are never written by it. Once
  that is on `main`, a chart release no longer endangers the installed
  meshes and the rule above ends. Still owed: the plugin's setting for
  the new format has to read `charts/mesh-v2/mesh/index.json`; and the
  mesh workflow's first run (the entry below).

- **Mesh build from source cells: what is still owed** (2026-11-24). The
  build in `mesh/` was replaced (CHANGELOG, `docs/MESH.md`). Owed:
  1. `.github/workflows/build-mesh.yml` is rewritten (each build job
     downloads its own district's zip from NOAA and `build-mesh.py`
     reads it) and has never run: a test run (`publish: test`) is owed,
     which also shows whether the cutter compiles with the CGAL Ubuntu
     installs.
  2. The router (signalk-weather-router-plus) reads `WRPMESH1` only.
     Nothing in the new format may be published under the existing names
     before the router reads `WRPMESH2`.
  3. Not built with the new build: 05, 08, 09, 11, 13, 14CGD. 14CGD's water
     lies on both sides of the Pacific and one rectangle around it spans
     most of the globe; 17CGD crosses the antimeridian.
  4. The mesh items below describe the old build (`mesh/decode.py`,
     `mesh/binary.py`, z16 tiles, the full flags byte). Their questions
     remain where they still apply: why a triangle has no depth (the new
     mesh holds only charted water, so "no chart" is gone; unsurveyed
     water and depth areas without a value remain), and a fixed span with
     no charted height (now a side or triangle with `clear` -999; the
     format has room for a flag).

- **Docstrings for CodeRabbit's coverage check** (PR #8, 2026-10-15). CodeRabbit's
  default "Docstring Coverage" pre-merge check wants 80% on functions a PR touches;
  PR #8 scored 16.67%, mostly test methods, which carry no docstrings in this repo.
  Decide whether to add them or to turn the check off in a `.coderabbit.yaml`.

- **Mesh: say why a triangle has no depth** (2026-11-18). A triangle with depth
  −999 is one of at least three things, and the tile format cannot tell them
  apart (`mesh/binary.py`: depth, clear, hazv and a flags byte with all eight
  bits used; `index.json` has no coverage outline):
  1. a coarser chart has the depth but the build reads z16 tiles only
     (`mesh/decode.py`), which hold the detailed bands. Seen in the 01CGD data
     of 2026-09-07 at 42.6382, −69.7644 (band 3 `DEPARE` 237.7–256 m) and
     40.3798, −72.0945 (band 3 `DEPARE` 54.8–64 m): no band 4 or 5 there;
  2. no chart has data: every band's `M_COVR` is `CATCOV` 2 (42.6307, −67.3709);
  3. the detailed chart marks the water unsurveyed, `UNSARE` (41.6202, −69.9608
     and 42.7622, −71.0986, both band 5). The build already records this per
     face (`unsurv` in `mesh/build.py`) and `mesh/finalize.py` drops it.

  The router lets a route use all three alike. Size, measured on the seven
  meshes in use on 2026-11-18: 193,497 km² without depth in tiles that hold
  chart data; 94.8 % of it large offshore regions, 0.6 % small patches at the
  shore, mostly beside water charted under 2 m. How the area splits between
  the three cases is not measured (six positions were checked).

  CAUTION, same day: case 1's explanation ("the build reads z16 only, which
  holds the detailed bands") is not established. A comparison of the mesh's
  tiles on brain with the `M_COVR` outlines of the local 01CGD data found 74
  tiles that hold charted depths in the mesh but lie outside every band 4,
  band 5 and gap-fill outline of that data (for example the tile centred
  42.625, −69.375, 47,495 triangles), inside band 3 coverage. The local data
  (2026-09-07, with extra New Jersey cells) is not the chart the mesh on
  brain was built from (mesh sidecar on R2 dated 2026-10-16), so this is
  either a difference between the two chart builds or coarser-band data
  reaching z16 in a way not understood. To settle before any design: the
  `M_COVR` and band of the features in the z16 tiles of the chart file the
  mesh was actually built from.

  To do: a design for the build to carry which case a triangle is (and, for
  case 1, whether to take the coarser chart's depth). Only case 3 then needs a
  routing decision. Nothing is changed until that design is agreed; the router
  stays as it is.

  2026-11-21, case 1 settled on the chart file the mesh is built from
  (`01CGD_ENCs.mbtiles` of 2026-11-19, sha256 `ebf80549…e63ccc`, the file the
  published mesh's sidecar names) and fixed in the build, with the owner's go.
  At 42.6382, −69.7644 and 40.3798, −72.0945 the file has the band 3 depth
  area at z14 (237.7 m, 54.8 m) and no tile at z15 or z16; the chart build
  renders band 3 to z14 only (`BAND_ZOOM` + `BAND_ZOOM_EXTENSION`). The build
  now reads the most detailed zoom at which the chart covers a spot
  (`mesh/decode.py`; `docs/MESH.md`, "Differences from the experiment"). On
  01CGD, whole district built locally, every gating check passed: water
  without a depth 50,479 km² of 252,237 km², of which 12 km² inside chart
  coverage (case 3, unsurveyed: 8 km²; depth areas with no value: 3 km²) and
  the rest case 2, water no chart covers. The CAUTION above compared the mesh
  with chart data of another build and is not pursued further.

  2026-11-21/22: the change was committed (`3a8907b`) and all eight meshes
  were rebuilt and published (mesh run 44935827546), every gating check
  passed. A review of the published files then found a fault the checks do
  not see: a district's coarse cells described the next district's water
  (01CGD over the New Jersey shore: 274 km² at 0.0 m in one tile where 05CGD
  has 9.1 m). Corrected in the build: a coarser zoom is read only where no
  chart cell of any district is rendered deeper, from NOAA's product
  catalogue (`--catalog`; `docs/MESH.md`). 01CGD rebuilt locally with it and
  compared with the 05CGD mesh over that tile. THE PUBLISHED MESHES OF
  2026-11-21 STILL CARRY THE FAULT until the mesh workflow is run again.

  Seen in that review and not looked into: 09CGD gained 75 mesh tiles along
  the Canadian shores of Lakes Superior and Huron; 05CGD lost the tile around
  −74.625, 39.625 (1,658 triangles before); 12 km² more water closed to a
  2 m boat in 01CGD than on 2026-11-19; the thin-triangle warning in 01CGD
  rose from 152,556 to 181,102; the GitHub release's `08CGD_ENCs.mbtiles`
  is dated 2026-08-01 while its `.json` is of 2026-11-18.

  Still owed: only 01CGD is built with the corrected rule (07CGD was built
  with the first version, both clusters passing); a route with two
  neighbouring districts' meshes installed is not tested; the tile format
  still cannot say which case a triangle is.
  The owner's decision of 2026-11-21 (the plugin's `docs/decisions.md`):
  inside the US chart mesh a route does not cross water with no charted
  depth; that is a router change, design first, and it needs an answer for
  case 2 inside a tile that also has charted water.

- **Meshes were not rebuilt with the 2026-11-01 charts** (found 2026-11-18).
  The scheduled chart run of 2026-11-01 (run 41263914244) built all nine
  districts. In its `release` job the step "Upload to Cloudflare R2" failed
  for two files, `11CGD_ENCs.pmtiles` and `13CGD_ENCs.mbtiles`, both with
  `InvalidPart … CompleteMultipartUpload: One or more of the specified parts
  could not be found`; every other file was uploaded. The step exits 1 when
  any upload fails, so the run concluded "failure", and the mesh workflow
  (run 41288021209) stopped at "Chart build concluded 'failure'; meshes stay
  as they are" (`build-mesh.yml`, "Decide whether this run publishes") and is
  shown as success. State of R2 `charts/` from that job's own listing:
  charts of 01, 05, 07, 08, 09, 14 and 17CGD are the 2026-11-01 build; 11CGD
  has the new `.mbtiles` and `.json` with the 2026-10-16 `.pmtiles`; 13CGD
  has the new `.json` and `.pmtiles` with the 2026-10-16 `.mbtiles`; every
  `*_mesh.json` and `*_mesh.tar.zst` is of 2026-10-16.

  DONE 2026-11-18/19 (commits `0591a8b`, `4f7aba1`): each district's chart
  files are uploaded before its `.json` record, the record only when they
  landed; every single-file copy to or from R2 goes through `r2-cp.sh` (tried
  again up to three times); the mesh workflow judges each district by its
  record instead of stopping on the chart run's result; the test workflow's
  end-to-end job runs on Python 3.12. Chart run 44357527549 (2026-11-18)
  republished every district, 11CGD and 13CGD whole again; mesh run
  44409617834 rebuilt and published all eight meshes and the catalogue
  (records written 2026-11-19 02:11 to 02:57 UTC). Still one attempt: the
  folder sync of an unpacked mesh (`aws s3 sync`), and the GitHub release
  uploads.

- **Mesh: record each tile's chart coverage, and measure the router's
  "chartless tile" rule against it** (owner, 2026-11-19: measure it in the
  mesh build; design first). The router treats a tile in which every triangle
  has no depth as outside the charts (signalk-weather-router-plus
  `src/engine/mesh/store.ts`, `scanNoChartTiles`). The owner's condition of
  2026-10-12 is that this inference be measured against the charts' own
  coverage before it is trusted. The build holds that coverage per tile while
  it runs (`process_tile` in `mesh/build.py`: `higher`, the union of the
  `M_COVR` `CATCOV` 1 outlines over the tile) and writes none of it. To
  design: what is recorded per tile and where (the mesh's `index.json`, which
  the router reads, or the sidecar), and the comparison the build reports for
  every district (tiles with no depth anywhere against tiles with no chart
  coverage). Nothing built until the design is agreed.

- **Mesh: mark a fixed bridge or overhead cable that has no charted height**
  (2026-11-18). `clearance_of` in `mesh/build.py` returns no clearance for a
  fixed span whose chart gives none, and the face then carries `clear` −999
  and no flag: in the mesh it is the same as open sky, so the router lets any
  boat under it and cannot say so.

  01CGD harbour charts (band 5 `BRIDGE`, data of 2026-09-07), fixed bridges
  (`CATBRG` 1): 1,930, of which 457 have a height (`VERCCL` or `VERCLR`) and
  1,473 have none. Of the 1,473: 1,340 unnamed; notes "Railway bridge" on 258,
  also "Culvert", "Bridge under construction"; of the 133 named ones, 107
  share their name with a bridge feature that has a height (one bridge
  charted in several pieces, the height on one). By the deepest charted water
  (`DEPARE` `DRVAL1`) the feature touches: none 330, only drying 195, 0 to 2 m
  706, 2 m or more 242. Not checked: the raw cells, and districts other than 1.

  Owner's rule, 2026-11-18, for when the mesh marks them: "Block with load
  warning. Also add to the TODO a user override when encountered and there is
  no way around." (Read as: the boat is not routed under one, and the route
  says so loudly; the user can override when one is met and there is no way
  round.)

  To do, design first: (a) the build marks a face under a fixed bridge,
  cable, pipeline or conveyor with no charted height (the flags byte is full,
  so the format needs room); (b) the pieces of one bridge are joined before
  that, so a bridge whose height is charted on one piece is not marked
  unknown on the others; (c) the router's side is in the plugin's
  `docs/TODO.md`.
