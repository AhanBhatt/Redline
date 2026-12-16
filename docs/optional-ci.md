# Optional CAD checks

Both workflows use generated data, read-only repository permissions and temporary Linux runners. Start them from **Actions → Run workflow** on a trusted revision after the files are on the default branch. They can also be dispatched with the [GitHub CLI](https://cli.github.com/manual/gh_workflow_run).

```sh
gh workflow run occt.yml --ref main
gh workflow run comparison.yml --ref main
gh run list --workflow occt.yml
gh run list --workflow comparison.yml
```

Use `gh run watch RUN_ID --exit-status` and `gh run download RUN_ID -D local/results` with the relevant ID. Artifacts expire in 14 days. A green workflow proves the checks ran to completion. Read the results before drawing any performance conclusion.

## Open CASCADE

[Verify STEP interoperability](../.github/workflows/occt.yml) runs on Ubuntu 24.04 with Python 3.11. [CadQuery 2.6.1](https://github.com/CadQuery/cadquery/blob/v2.6.1/setup.py) requires `cadquery-ocp` from 7.8.1 through the 7.8 series. [7.8.1.1.post1](https://pypi.org/project/cadquery-ocp/7.8.1.1.post1/#files) supplies compatible Linux wheels. In a fresh virtual environment with the workflow's graphics libraries installed, run the following from the repository root.

```sh
python -m pip install 'cadquery==2.6.1' 'cadquery-ocp==7.8.1.1.post1' 'pytest==8.3.5'
python -m pip check
REDLINE_KERNEL=occt python -m pytest -v \
  tests/test_geometry.py::test_bidirectional_cadquery_interoperability \
  tests/test_geometry.py::test_volume_evidence_when_hole_matching_cannot_clear_a_part \
  tests/test_geometry.py::test_mp104_measurements \
  tests/test_geometry.py::test_flange_without_holes_and_rigid_rotation
```

The `occt-interoperability` artifact contains package versions and JUnit XML. A skipped test fails the job. The tests include an independently exported STEP, both directed Boolean cuts and a deliberately inconsistent reconstruction. The [geometry contract](geometry.md) describes the additional analytical checks.

## Matched CLI comparison

[Compare STEP tools](../.github/workflows/comparison.yml) separates the Python environments. [CADelta's package](https://github.com/meellm/CADelta/blob/05e3798ba6a1b5b0cd9e2b9e047d5dbb770444de/pyproject.toml) needs Python 3.11 or newer and Open CASCADE bindings. The [caddiff installation](https://github.com/angel291592/caddiff/blob/6a04141f3d8e0b86227820f99cf0147e2cc1197b/deploy/Dockerfile) uses Ubuntu's system interpreter for the FreeCAD module, NumPy and Pillow. The FreeCAD GUI launcher cannot substitute for that interpreter. Rendering requires Xvfb and a graphics driver.

The workflow uses the FreeCAD maintainers' stable PPA on Ubuntu 24.04. Package versions in that archive can change. After installing the listed system packages on a disposable Ubuntu runner, reproduce the comparison with these commands.

```sh
/usr/bin/python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'cadquery-ocp==7.8.1.1.post1' \
  'cadelta @ git+https://github.com/meellm/CADelta.git@05e3798ba6a1b5b0cd9e2b9e047d5dbb770444de' \
  'caddiff @ git+https://github.com/angel291592/caddiff.git@6a04141f3d8e0b86227820f99cf0147e2cc1197b'
python -m pip check
export FREECAD_PYTHON=/usr/bin/python3
export PYTHONPATH=/usr/lib/freecad/lib
export LIBGL_ALWAYS_SOFTWARE=1
xvfb-run -a -s '-screen 0 1280x1024x24' python -m eval.compare --repeats 3 --out local/competitors.json
```

The runner checks the installed commit IDs against [the benchmark pins](../eval/compare.py). The `step-comparison` artifact includes the input hashes, per-trial outcomes and times, and installed package versions. Each tool gets eight identical pairs, three times in shuffled order. Incomplete runs fail the job. An incorrect answer remains a scored observation. Compare coverage and failures before comparing the cold command timings. Required rendering and report generation differ by tool. See the [evaluation protocol](evaluation.md) for interpretation.
