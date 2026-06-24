#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run the full demo analysis pipeline (3 stages, 2 Python envs)."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"


def _venv_python(venv_name: str) -> Path:
    """Path to a venv interpreter, platform-aware and env-overridable."""
    if os.name == "nt":
        return PROJECT_ROOT / ".venvs" / venv_name / "Scripts" / "python.exe"
    return PROJECT_ROOT / ".venvs" / venv_name / "bin" / "python"


POSE2D_PYTHON = Path(
    os.environ.get("POSE2D_PYTHON", str(_venv_python("pose2d_py312")))
)
POSEFORMER_PYTHON = Path(
    os.environ.get("POSEFORMER_PYTHON", str(_venv_python("poseformer_py39")))
)

SCRIPT_2D = SCRIPT_DIR / "1_2d_pose_estimation.py"
SCRIPT_3D = SCRIPT_DIR / "2_3d_pose_estimation.py"
SCRIPT_BIOMECH = SCRIPT_DIR / "3_biomech_analysis.py"


def check_file_exists(path: Path, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found:\n{path}")


def run_step(
    step_name: str,
    python_exe: Path,
    script_path: Path,
    extra_args: list[str] | None = None,
) -> None:
    print("")
    print("=" * 80)
    print(f"Running: {step_name}")
    print("=" * 80)
    print(f"Python: {python_exe}")
    print(f"Script: {script_path}")
    print("")

    check_file_exists(python_exe, f"Python interpreter for {step_name}")
    check_file_exists(script_path, f"Script for {step_name}")

    cmd = [str(python_exe), str(script_path)]
    if extra_args:
        cmd.extend(extra_args)

    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if result.returncode != 0:
        raise RuntimeError(
            f"{step_name} failed with return code {result.returncode}"
        )
    print("")
    print(f"[OK] {step_name} complete")


def cleanup_intermediate_json(
    data_dir: Path, remove_2d: bool = True, remove_3d: bool = False
) -> None:
    if not data_dir.is_dir():
        print(f"[CLEANUP] data dir not found, skipping:\n{data_dir}")
        return

    n_removed = 0
    n_dirs_removed = 0

    def remove_dir_if_empty(d: Path) -> int:
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            return 1
        return 0

    for trial_dir in sorted(data_dir.iterdir()):
        if not trial_dir.is_dir():
            continue
        if remove_2d:
            pose_2d_dir = trial_dir / "pose_2d"
            if pose_2d_dir.is_dir():
                for json_file in pose_2d_dir.glob("*.json"):
                    json_file.unlink()
                    n_removed += 1
                n_dirs_removed += remove_dir_if_empty(pose_2d_dir)
        if remove_3d:
            pose_3d_dir = trial_dir / "pose_3d"
            for name in ("pose_3d_raw.json", "pose_3d.json"):
                json_file = pose_3d_dir / name
                if json_file.is_file():
                    json_file.unlink()
                    n_removed += 1
            n_dirs_removed += remove_dir_if_empty(pose_3d_dir)

    print("")
    print(
        f"[CLEANUP] removed {n_removed} intermediate JSON file(s) "
        f"and {n_dirs_removed} empty folder(s)"
    )


def main(args: argparse.Namespace) -> None:
    print("")
    print("[Video to 3D biomechanical analysis pipeline]")
    print(f"Script dir:   {SCRIPT_DIR}")
    print(f"Project root: {PROJECT_ROOT}")
    print("")

    data_dir = Path(args.data_dir) if args.data_dir else DATA_DIR
    data_args = ["--data_dir", str(data_dir)]
    stage1_args = list(data_args)
    if args.config_dir:
        stage1_args += ["--config_dir", str(args.config_dir)]

    try:
        run_step(
            "1. 2D pose estimation", POSE2D_PYTHON, SCRIPT_2D,
            extra_args=stage1_args,
        )
        run_step(
            "2. PoseFormerV2 3D pose estimation", POSEFORMER_PYTHON, SCRIPT_3D,
            extra_args=data_args,
        )
        biomech_args = list(data_args)
        if args.task_hand:
            biomech_args += ["--task_hand", args.task_hand]
        run_step(
            "3. Biomech analysis", POSE2D_PYTHON, SCRIPT_BIOMECH,
            extra_args=biomech_args,
        )
    except Exception as e:
        print("")
        print("=" * 80)
        print("[FAILED]")
        print("=" * 80)
        print(e)
        sys.exit(1)

    print("")
    print("=" * 80)
    print("[DONE] Full analysis pipeline complete")
    print("=" * 80)

    if args.keep_intermediate:
        print("\n[CLEANUP] skipped (--keep-intermediate set)")
    else:
        cleanup_intermediate_json(
            data_dir=data_dir, remove_2d=True, remove_3d=bool(args.clean_3d)
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the full video -> 3D biomechanical analysis pipeline"
    )
    parser.add_argument("--data_dir", default=None,
                        help="Data folder containing trial folders.")
    parser.add_argument("--config_dir", default=None,
                        help="Folder containing Config.toml (stage 1).")
    parser.add_argument("--keep-intermediate", action="store_true",
                        help="Keep all intermediate JSONs (skip cleanup).")
    parser.add_argument("--clean-3d", action="store_true",
                        help="Also delete the 3D pose JSONs.")
    parser.add_argument("--task_hand", default=None, choices=["left", "right"],
                        help="Assessed arm, forwarded to the biomech stage.")
    return parser.parse_args()


if __name__ == "__main__":
    main(parse_args())
