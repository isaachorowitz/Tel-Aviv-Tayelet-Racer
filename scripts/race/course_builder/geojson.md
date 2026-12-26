# GeoJSON course rows

`course.py` turns one GeoJSON LineString into one row in the format of
`unreal/Content/Survey/courses.json`. It needs only Python 3.9 or later and works offline.
By default it prints one row to stdout. Use `-o` to create a new file safely.
Existing files are refused. Shell redirection with `>` can still truncate files.
Use `--array` for a standalone list. The engine expects a list at the top level.
To keep existing courses, append the single object to a copy of that list.
The tool never registers a course or builds scenery.

```bash
python3 scripts/race/course_builder/course.py scripts/race/course_builder/synthetic.geojson --id harbour --title "The Harbour" --place 0,56000,0 -o harbour.json
python3 -m unittest discover -s scripts/race/course_builder -v
```

The input is a LineString, a Feature holding one, or a FeatureCollection with
exactly one LineString feature. Positions are WGS84 `[longitude, latitude]` or
`[longitude, latitude, height]`, with the height in meters. The tool stops with
`error: ...` and exit code 1 on anything it can't turn into a course, such as a
bad position, a line across the antimeridian, a line shorter than `--min-length`
(52 m, since the finish is 26 m before the end) or one farther than
`--max-extent` (20 km) from the origin. It exits with 2 on file I/O errors.

The row has `id`, `title`, `x`, `y`, `z`, `w`, `o` and `v`, like the other
courses: meters east, meters south, meters up, half width, racing line offset
(positive is right of travel) and target speed in m/s. The first position, or
`--origin lon,lat`, becomes 0,0. Degrees become meters with the WGS84 radii at
the origin's latitude. `--place x,y,z` then moves the course to its own part of
the world. Choose a location clear of existing scenery. Samples are evenly
spaced, at most `--spacing` meters (1 m) apart along the 3D line, because
`FCourse::Along` assumes an even pitch. Width (`--half-width`, 4), line
(`--line`, 0) and speed (`--speed`, 20) are constant and can be shaped afterwards.
Output is limited to one million samples. The row has no `r`, `places` or `z0`.

`synthetic.geojson` is a made-up line near 10° E, 45° N, not a real place.
Adding the row to `courses.json` and building scenery and a surface map for it
happen elsewhere.
