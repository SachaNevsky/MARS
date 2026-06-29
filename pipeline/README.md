# Analysis Demo Pose Pipeline

Single-trial, single-camera pipeline that goes from a video to biomechanical
kinematics. Three stages:

1. **2D pose estimation** - Pose2Sim / RTMLib
2. **3D pose estimation** - PoseFormerV2 (monocular lifting)
3. **Biomechanical analysis** - kinematics from the 3D pose

Two Python environments are used because stages 1/3 and stage 2 need different
Python versions.

---

## Quick start

### 1. Install Python

Install **Python 3.12** and **Python 3.9** (the `py` launcher must be available):

```powershell
py -3.12 --version
py -3.9 --version
```

### 2. Set up the environments

From the project root:

```powershell
.\setup_envs_windows.bat
```

This creates `.venvs/pose2d_py312` and `.venvs/poseformer_py39`.

### 3. Run the full pipeline

```powershell
.\run_full_pipeline.bat
```

---

## Project structure

```text
analysis_demo/
├── analysis_scripts/
│   ├── 1_2d_pose_estimation.py
│   ├── 2_3d_pose_estimation.py
│   ├── 3_biomech_analysis.py
│   └── run_full_pipeline.py
├── configs/
│   └── Config.toml                 # 2D pose model settings only
├── data/
│   └── drink_l_03/                 # one trial folder, direct child of data/
│       └── video/
│           └── cam1_video.mp4
├── functions/
│   ├── biomech_functions.py
│   └── pose_3d_req/
│       ├── common/                 # camera.py, model_poseformer.py, utils.py
│       └── checkpoint/
│           └── 27_243_45.2.bin     # PoseFormerV2 checkpoint (required)
├── requirements/
│   ├── requirements_pose2d_py312.txt
│   └── requirements_poseformer_py39.txt
├── setup_envs_windows.bat
├── run_full_pipeline.bat
└── README.md
```

`.venvs/` is created during setup and should not be shared.

---

## Input data

One video per trial, at:

```text
data/<trial>/video/cam1_video.mp4
```

Each trial is a direct child of `data/`. No image folders or `timestamps.csv`
are needed. `data/` may contain multiple trial folders; all are processed.

---

## Pipeline stages

| Stage | Script | Environment | Input | Output |
|---|---|---|---|---|
| 1 | `1_2d_pose_estimation.py` | `pose2d_py312` | `video/cam1_video.mp4`, `configs/Config.toml` | per-frame 2D keypoint JSONs in `pose_2d/` |
| 2 | `2_3d_pose_estimation.py` | `poseformer_py39` | `pose_2d/` JSONs + the checkpoint | `pose_3d/pose_3d_raw.json`, `pose_3d/pose_3d.json` |
| 3 | `3_biomech_analysis.py` | `pose2d_py312` | `pose_3d/pose_3d_raw.json` | kinematics files (below) |

**Stage 2** always reruns and overwrites any existing 3D output, so each run
produces fresh results.

`pose_3d_raw.json` holds the raw 3D joint coordinates and is the input to the
biomech stage. `pose_3d.json` is a left/right-swapped copy and is not used by
default. (The pipeline no longer produces a 3D render video or debug image.)

---

## Outputs

For each trial, the final results land in `data/<trial>/pose_3d/kinematics/`:

```text
mmc_kinematics_norm.xlsx    # sheets: "kinematics" + "graphs"
mmc_kinematics_raw.xlsx     # sheet:  "kinematics"
mmc_kinematics_norm.json    # JSON copy of the norm table
mmc_kinematics_raw.json     # JSON copy of the raw table
```

- **kinematics sheet**: timing in the first column(s) (`phase_0to1` + `phase_pct`
  for norm; `frame` + `time_s` for raw), then one column per measure.
- **graphs sheet** (norm file only): a scatter plot per measure, x = `phase_0to1`,
  laid out in a 3×3 grid.
- **norm** = 101-point phase-normalised traces; **raw** = frame-by-frame traces.

Measures:

```text
shoulder elevation
shoulder plane of elevation
shoulder flex sagittal proj
shoulder abd frontal proj
shoulder rot transverse proj
elbow flex-ext
trunk displacement norm
elbow velocity norm
wrist velocity norm
```

### Intermediate file cleanup

After a successful full run, the per-frame 2D JSONs are deleted and the now-empty
`pose_2d/` folder is removed. The kinematics files are never touched. Flags
(when calling `run_full_pipeline.py` directly):

```text
--keep-intermediate   keep all intermediate JSONs
--clean-3d            also delete pose_3d_raw.json / pose_3d.json
```

---

## Running stages individually

From the project root:

```powershell
.venvs\pose2d_py312\Scripts\python.exe   analysis_scripts\1_2d_pose_estimation.py
.venvs\poseformer_py39\Scripts\python.exe analysis_scripts\2_3d_pose_estimation.py
.venvs\pose2d_py312\Scripts\python.exe   analysis_scripts\3_biomech_analysis.py
```

`run_full_pipeline.py` can run under `pose2d_py312`; it calls stage 2 with the
`poseformer_py39` interpreter internally.

---

## Checking the environments

```powershell
.venvs\pose2d_py312\Scripts\python.exe -c "import torch, torchvision, cv2, rtmlib, numpy, pandas, scipy, openpyxl; print('pose2d env OK')"
.venvs\poseformer_py39\Scripts\python.exe -c "import torch, torchvision, cv2, numpy, scipy, matplotlib; print('poseformer env OK')"
```

Both environments are CPU-compatible.

---

## Troubleshooting

- **`py` not found** - install Python from python.org with the launcher option.
- **3.12 / 3.9 missing** - check with `py -3.12 --version` / `py -3.9 --version`.
- **`cv2` missing** - reinstall: `.venvs\pose2d_py312\Scripts\python.exe -m pip install -r requirements\requirements_pose2d_py312.txt`.
- **Checkpoint missing** - confirm `functions/pose_3d_req/checkpoint/27_243_45.2.bin` exists.
- **Stage 2 can't find 2D JSONs** - confirm stage 1 produced files in `data/<trial>/pose_2d/`.
- **Stage 3 can't find 3D pose** - confirm `data/<trial>/pose_3d/pose_3d_raw.json` exists.

---

## Recommended `.gitignore`

```gitignore
.venvs/
__pycache__/
*.pyc
.idea/
.vscode/
.DS_Store
```