#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Single-trial MMC kinematics pipeline from PoseFormerV2 3D pose.

Current expected input structure:

    <trial_dir>/
        pose_3d/
            pose_3d_raw.json

Outputs:

    <trial_dir>/pose_3d/kinematics/
        mmc_kinematics_norm_cam0.xlsx
        mmc_kinematics_raw_cam0.xlsx

Run from PowerShell:

    & "C:\\Users\\k2585331\\PycharmProjects\\analysis_demo\\.venvs\\poseformer_py39\\Scripts\\python.exe" `
      "C:\\Users\\k2585331\\PycharmProjects\\analysis_demo\\analysis_scripts\\3_kinematics.py"

Or with explicit arguments:

    & "C:\\Users\\k2585331\\PycharmProjects\\analysis_demo\\.venvs\\poseformer_py39\\Scripts\\python.exe" `
      "C:\\Users\\k2585331\\PycharmProjects\\analysis_demo\\analysis_scripts\\3_kinematics.py" `
      --trial_dir "C:\\Users\\k2585331\\PycharmProjects\\analysis_demo\\data\\p02\\drink_l_02" `
      --cams cam0 cam1 `
      --fs 30 `
      --n_target 101
"""

from __future__ import annotations

import os
import re
import json
import math
import logging
import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional

# -------------------------------------------------------------------------
# Make project-level imports work when script is run directly
# -------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as SciRot

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import functions.biomech_functions as biomech


# =============================================================================
# User defaults
# =============================================================================

DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

# =============================================================================
# PoseFormerV2 joint order mapping
# =============================================================================

PFV2_INDEX_17 = {
    "Hip_Centre":      0,
    "Right_Hip":       4,
    "Right_Knee":      5,
    "Right_Ankle":     6,
    "Left_Hip":        1,
    "Left_Knee":       2,
    "Left_Ankle":      3,
    "Mid_Spine":       7,
    "Thorax":          8,
    "Neck":            9,
    "Head_Top":       10,
    "Left_Shoulder":  14,
    "Left_Elbow":     15,
    "Left_Wrist":     16,
    "Right_Shoulder": 11,
    "Right_Elbow":    12,
    "Right_Wrist":    13,
}

PFV2_INDEX_13 = {
    "Hip_Centre": 0,
    "Right_Hip": 1,
    "Left_Hip": 2,
    "Mid_Spine": 3,
    "Thorax": 4,
    "Neck": 5,
    "Head_Top": 6,
    "Left_Shoulder": 7,
    "Left_Elbow": 8,
    "Left_Wrist": 9,
    "Right_Shoulder": 10,
    "Right_Elbow": 11,
    "Right_Wrist": 12,
}

VARIABLE_NAMES = [
    "shoulder elevation",
    "shoulder plane of elevation",

    "shoulder flex sagittal proj",
    "shoulder abd frontal proj",
    "shoulder rot transverse proj",

    "elbow flex-ext",

    "trunk displacement norm",
    "elbow velocity norm",
    "wrist velocity norm",
]


# =============================================================================
# Math helpers
# =============================================================================

def wrap_to_180(a):
    return (a + 180.0) % 360.0 - 180.0


def unwrap_deg(a):
    return np.degrees(np.unwrap(np.radians(a)))


def angles_between_vectors(a: np.ndarray, b: np.ndarray, degrees: bool = True) -> np.ndarray:
    if a.shape != b.shape or a.shape[1] != 3:
        raise ValueError("a and b must both be (N, 3) arrays")

    dots = np.einsum("ij,ij->i", a, b)
    na = np.linalg.norm(a, axis=1)
    nb = np.linalg.norm(b, axis=1)

    denom = na * nb
    denom[denom == 0] = np.nan

    cos_theta = np.clip(dots / denom, -1.0, 1.0)
    ang = np.arccos(cos_theta)

    return np.degrees(ang) if degrees else ang


def unit_rows(v: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v, axis=1, keepdims=True)

    out = np.zeros_like(v)
    valid = n[:, 0] > eps

    out[valid] = v[valid] / n[valid]

    return out


def project_to_plane(v: np.ndarray, plane_normal: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = unit_rows(plane_normal)

    proj = v - np.sum(v * n, axis=1, keepdims=True) * n

    return unit_rows(proj)


def signed_angle_about_axis(a: np.ndarray, b: np.ndarray, axis: np.ndarray) -> np.ndarray:
    """
    Signed angle from a to b about axis, in degrees.

    a, b, axis are all shape (N, 3).
    """
    a = unit_rows(a)
    b = unit_rows(b)
    axis = unit_rows(axis)

    cross_ab = np.cross(a, b)

    sin_term = np.sum(axis * cross_ab, axis=1)
    cos_term = np.sum(a * b, axis=1)

    return np.degrees(np.arctan2(sin_term, cos_term))


def unwrap_and_make_positive(a_deg, start_at="auto"):
    """
    Unwrap angle signal and shift it into a more readable positive range.
    """
    a = wrap_to_180(a_deg)
    u = unwrap_deg(a)

    if start_at == "auto":
        if u[0] < 0:
            u += 360.0 * np.ceil((-u[0]) / 360.0)
    else:
        k = np.round((start_at - u[0]) / 360.0)
        u = u + 360.0 * k

    return u


def compute_phase(angle: np.ndarray, fs: float) -> np.ndarray:
    angle = np.asarray(angle, dtype=float)
    vel = np.gradient(angle, 1.0 / fs)

    def safe_norm(v):
        m = np.nanmax(np.abs(v))
        return v / m if (np.isfinite(m) and not math.isclose(m, 0.0)) else np.zeros_like(v)

    angle_n = safe_norm(angle)
    vel_n = safe_norm(vel)

    return np.arctan2(vel_n, angle_n)


def compute_crp(shoulder: np.ndarray, elbow: np.ndarray, fs: float) -> np.ndarray:
    phi_sh = compute_phase(shoulder, fs)
    phi_el = compute_phase(elbow, fs)
    crp = phi_sh - phi_el

    return (crp + np.pi) % (2 * np.pi) - np.pi


def compute_vector_coding(joint1: np.ndarray, joint2: np.ndarray) -> np.ndarray:
    j1 = np.asarray(joint1, dtype=float)
    j2 = np.asarray(joint2, dtype=float)

    if j1.size < 2 or j2.size < 2:
        return np.zeros(0)

    d1 = np.diff(j1)
    d2 = np.diff(j2)

    ang = np.arctan2(d2, d1)

    return (ang + np.pi) % (2 * np.pi) - np.pi


# =============================================================================
# Shoulder helpers
# =============================================================================

def axial_rotation_projected_about_humerus(
    thorax_xyz: np.ndarray,
    upperarm_xyz: np.ndarray,
    task_hand: str = "right",
    thorax_ref: str = "x",
    humerus_ref: str = "x",
) -> np.ndarray:
    """
    Orientation-based axial angle about humerus long axis.

    Measures signed angle from projected thorax reference axis to projected
    humerus reference axis about the upper-arm y-axis.
    """
    th = np.asarray(thorax_xyz, dtype=float)
    ua = np.asarray(upperarm_xyz, dtype=float)

    th_x = unit_rows(th[:, :, 0])
    th_z = unit_rows(th[:, :, 2])

    ua_x = unit_rows(ua[:, :, 0])
    ua_y = unit_rows(ua[:, :, 1])
    ua_z = unit_rows(ua[:, :, 2])

    ref_th = th_x if thorax_ref.lower() == "x" else th_z
    ref_ua = ua_x if humerus_ref.lower() == "x" else ua_z

    a = project_to_plane(ref_th, ua_y)
    b = project_to_plane(ref_ua, ua_y)

    ang = signed_angle_about_axis(a, b, ua_y)
    ang = unwrap_deg(ang)

    if str(task_hand).lower() == "left":
        ang *= -1.0
        ang = ang - 180.0

    return ang


def compute_shoulder_jcs(
    thorax_xyz: np.ndarray,
    upperarm_xyz: np.ndarray,
    task_hand: str = "right",
    thorax_ref_for_axial: str = "x",
    humerus_ref_for_axial: str = "x",
) -> Dict[str, np.ndarray]:
    """
    Geometric humerothoracic shoulder description.
    """
    th = np.asarray(thorax_xyz, dtype=float)
    ua = np.asarray(upperarm_xyz, dtype=float)

    th_x = unit_rows(th[:, :, 0])
    th_y = unit_rows(th[:, :, 1])
    th_z = unit_rows(th[:, :, 2])

    ua_y = unit_rows(ua[:, :, 1])

    task_hand = str(task_hand).lower()

    elev = angles_between_vectors(ua_y, th_y)

    hum_plane = -ua_y
    ua_xz = project_to_plane(hum_plane, th_y)

    if task_hand == "right":
        lat_axis = th_z
    elif task_hand == "left":
        lat_axis = -th_z
    else:
        raise ValueError("task_hand must be 'right' or 'left'")

    plane = np.degrees(
        np.arctan2(
            np.sum(ua_xz * th_x, axis=1),
            np.sum(ua_xz * lat_axis, axis=1),
        )
    )

    plane = wrap_to_180(plane)

    # MMC-specific correction
    plane = wrap_to_180(-plane)

    axial_orient = axial_rotation_projected_about_humerus(
        thorax_xyz=th,
        upperarm_xyz=ua,
        task_hand=task_hand,
        thorax_ref=thorax_ref_for_axial,
        humerus_ref=humerus_ref_for_axial,
    )

    if np.mean(axial_orient) > 270:
        axial_orient = axial_orient - 360.0
    elif np.mean(axial_orient) < -270:
        axial_orient = axial_orient + 360.0

    return {
        "jcs_elev": elev,
        "jcs_plane": plane,
        "jcs_axial_orient": axial_orient,
    }


def shoulder_projected_plane_angles(
    thorax_xyz: np.ndarray,
    shoulder_pos: np.ndarray,
    elbow_pos: np.ndarray,
    task_hand: str,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Projection-based clinical shoulder angles from the humeral axis
    expressed in the thorax coordinate system.
    """
    th = np.asarray(thorax_xyz, dtype=float)
    sho = np.asarray(shoulder_pos, dtype=float)
    elb = np.asarray(elbow_pos, dtype=float)

    hum_axis = biomech.unit_vector(elb - sho)

    upperarm_T = np.einsum(
        "nij,nj->ni",
        np.transpose(th, (0, 2, 1)),
        hum_axis,
    )

    ux = upperarm_T[:, 0]
    uy = upperarm_T[:, 1]
    uz = upperarm_T[:, 2]

    shoulder_flex_sag = wrap_to_180(np.degrees(np.arctan2(ux, uy)))
    shoulder_abd_front = wrap_to_180(np.degrees(np.arctan2(uz, uy)))

    if str(task_hand).lower() == "right":
        shoulder_abd_front *= -1.0

    shoulder_flex_sag = unwrap_and_make_positive(shoulder_flex_sag, start_at="auto") - 180.0
    shoulder_abd_front = unwrap_and_make_positive(shoulder_abd_front, start_at="auto") - 180.0

    return shoulder_flex_sag, shoulder_abd_front


# =============================================================================
# Excel helpers
# =============================================================================

def excel_safe_sheet_name(name: str) -> str:
    name = re.sub(r"[:\\/?*\[\]]", "_", name)
    name = re.sub(r"\s+", " ", name).strip()

    return name[:31] if len(name) > 31 else name


def write_excel(out_dir: Path, sheets: Dict[str, pd.DataFrame], filename: str) -> Path:
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / filename

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = excel_safe_sheet_name(sheet_name)
            df.reset_index().to_excel(writer, sheet_name=safe_name, index=False)

    return out_path


def combine_sheets_to_single(
    sheets: Dict[str, pd.DataFrame],
    kind: str,
    fs: float,
) -> pd.DataFrame:
    """
    Flatten the per-measure DataFrames into ONE wide table:
    timing in the first column(s), then one column per measure.

    kind="norm": timing columns are phase_0to1 and phase_pct (0-100).
    kind="raw":  timing columns are frame and time_s.

    Only the measures in VARIABLE_NAMES are included; any extra book-keeping
    entries (e.g. the "Lengths" sheet) are skipped.
    """
    measure_cols: List[pd.Series] = []

    for var_name in VARIABLE_NAMES:
        df = sheets.get(var_name)
        if df is None:
            continue

        multi_trial = df.shape[1] > 1
        for col in df.columns:
            series = df[col]
            label = f"{var_name} [{col}]" if multi_trial else var_name
            measure_cols.append(series.rename(label))

    if not measure_cols:
        return pd.DataFrame()

    combined = pd.concat(measure_cols, axis=1)
    combined = combined.sort_index()

    timing = combined.index.to_numpy(dtype=float)

    if kind == "norm":
        combined.insert(0, "phase_pct", timing * 100.0)
        combined.insert(0, "phase_0to1", timing)
    else:  # raw
        combined.insert(0, "time_s", timing / float(fs))
        combined.insert(0, "frame", timing.astype(int))

    return combined.reset_index(drop=True)


def write_single_sheet(
    out_dir: Path,
    df: pd.DataFrame,
    filename: str,
    sheet_name: str = "kinematics",
) -> Path:
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / filename
    safe_name = excel_safe_sheet_name(sheet_name)

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=safe_name, index=False)

    return out_path


def write_results_json(out_dir: Path, df: pd.DataFrame, filename: str) -> Path:
    """
    Save the exact contents of the flattened results table as JSON
    (a list of row records, one object per row). NaNs become null.
    """
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / filename
    df.to_json(out_path, orient="records", indent=2)

    return out_path


def write_excel_with_graphs(
    out_dir: Path,
    df: pd.DataFrame,
    filename: str,
    x_col: str = "phase_0to1",
    measures: Optional[List[str]] = None,
    sheet_name: str = "kinematics",
) -> Path:
    """
    Write df to a single data sheet, then add a 'graphs' sheet containing one
    scatter plot per measure (x = x_col, y = measure), laid out in a 3-wide grid.

    Each plot's y-data points at the measure column (header cell supplies the
    series/title text), and x-data points at x_col. If x_col is absent or the
    table is empty, only the data sheet is written.
    """
    from openpyxl.chart import ScatterChart, Reference, Series
    from openpyxl.utils import get_column_letter

    if measures is None:
        measures = list(VARIABLE_NAMES)

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / filename
    data_sheet = excel_safe_sheet_name(sheet_name)

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=data_sheet, index=False)

        n_rows = len(df)
        if x_col not in df.columns or n_rows == 0:
            return out_path

        wb = writer.book
        ws_data = writer.sheets[data_sheet]
        ws_graphs = wb.create_sheet("graphs")

        x_idx = df.columns.get_loc(x_col) + 1
        present = [m for m in measures if m in df.columns]

        grid_cols = 3
        for i, measure in enumerate(present):
            y_idx = df.columns.get_loc(measure) + 1

            chart = ScatterChart()
            chart.title = measure
            # chart.style = 13
            # chart.scatterStyle = "marker"
            # chart.x_axis.title = x_col
            # chart.y_axis.title = measure
            chart.x_axis.delete = False
            chart.y_axis.delete = False
            # keep x-axis tick labels at the bottom even when y has negative values
            chart.x_axis.tickLblPos = "low"
            # default grid: keep the horizontal (y) gridlines, drop the vertical ones
            chart.x_axis.majorGridlines = None
            chart.y_axis.majorGridlines = None
            chart.legend = None
            chart.height = 7.0
            chart.width = 11

            x_ref = Reference(ws_data, min_col=x_idx, min_row=2, max_row=1 + n_rows)
            # include the header row so the column label becomes the series title
            y_ref = Reference(ws_data, min_col=y_idx, min_row=1, max_row=1 + n_rows)

            # no custom marker/line styling -> Excel's default scatter markers and color
            series = Series(y_ref, x_ref, title_from_data=True)
            chart.series.append(series)

            row = i // grid_cols
            col = i % grid_cols
            anchor = f"{get_column_letter(col * 8 + 1)}{row * 15 + 1}"
            ws_graphs.add_chart(chart, anchor)

    return out_path


# =============================================================================
# Pose I/O
# =============================================================================

def load_pose3d_raw(trial_dir: Path, use_raw: bool = True) -> np.ndarray:
    """
    Load PoseFormerV2 3D pose.

    New expected path:
        <trial_dir>/pose_3d/pose_3d_raw.json

    If use_raw=False:
        <trial_dir>/pose_3d/pose_3d.json
    """
    filename = "pose_3d_raw.json" if use_raw else "pose_3d.json"
    pose3d_path = trial_dir / "pose_3d" / filename

    if not pose3d_path.is_file():
        raise FileNotFoundError(f"Missing PoseFormerV2 3D pose file: {pose3d_path}")

    with pose3d_path.open("r") as f:
        arr = np.array(json.load(f), dtype=float)

    if arr.ndim != 3 or arr.shape[-1] != 3:
        raise ValueError(f"Unexpected pose3d shape in {pose3d_path}: {arr.shape}")

    return arr


def find_trial_dirs(data_dir: Path, use_raw: bool = True) -> list[Path]:
    """
    Find trial folders inside data_dir that contain a PoseFormerV2 output.

    Expected structure:

        data/
            drink_l_03/
                pose_3d/
                    pose_3d_raw.json
            elbow_rom_l_02/
                pose_3d/
                    pose_3d_raw.json
    """
    data_dir = Path(data_dir).resolve()

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory does not exist:\n{data_dir}")

    pose_filename = "pose_3d_raw.json" if use_raw else "pose_3d.json"

    trial_dirs = []

    for p in sorted(data_dir.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_dir():
            continue

        pose_path = p / "pose_3d" / pose_filename

        if pose_path.is_file():
            trial_dirs.append(p)

    if len(trial_dirs) == 0:
        raise FileNotFoundError(
            f"No trial folders containing pose_3d/{pose_filename} were found in:\n{data_dir}"
        )

    return trial_dirs


def build_pose_dict_poseformerv2(pose_3d_array: np.ndarray) -> Dict[str, np.ndarray]:
    J = pose_3d_array.shape[1]

    if J == 17:
        idx = PFV2_INDEX_17
    elif J == 13:
        idx = PFV2_INDEX_13
    else:
        raise ValueError(f"Unsupported joint count J={J}. Expected 13 or 17.")

    return {
        name: pose_3d_array[:, k, :]
        for name, k in idx.items()
    }


# =============================================================================
# Kinematic helper functions
# =============================================================================

def compute_tangential_velocity(
    pos: np.ndarray,
    dt: float,
    norm_baseline: float | None = None,
) -> np.ndarray:
    pos = np.asarray(pos, dtype=float)

    T = pos.shape[0]
    vel = np.zeros_like(pos)

    if T >= 3:
        vel[1:-1] = (pos[2:] - pos[:-2]) / (2.0 * dt)

    if T >= 2:
        vel[0] = (pos[1] - pos[0]) / dt
        vel[-1] = (pos[-1] - pos[-2]) / dt

    speed = np.linalg.norm(vel, axis=1)

    if norm_baseline is not None and norm_baseline > 0:
        speed = speed / norm_baseline

    return speed


def compute_total_displacement_from_start(
    pos: np.ndarray,
    start_frame: int = 0,
    norm_baseline: float | None = None,
) -> np.ndarray:
    """
    Total displacement magnitude from a chosen start frame.
    """
    pos = np.asarray(pos, dtype=float)

    if pos.ndim != 2 or pos.shape[1] != 3:
        raise ValueError(f"Expected pos shape (T,3), got {pos.shape}")

    T = pos.shape[0]

    if T == 0:
        return np.array([], dtype=float)

    start_frame = int(np.clip(start_frame, 0, T - 1))

    displacement_vec = pos - pos[start_frame]
    displacement = np.linalg.norm(displacement_vec, axis=1)

    if norm_baseline is not None and norm_baseline > 0:
        displacement = displacement / norm_baseline

    return displacement


def robust_median_point(P: np.ndarray) -> np.ndarray:
    """
    P shape:
        (T, 3)

    Returns:
        robust median point, shape (3,)
    """
    P = np.asarray(P, dtype=float)
    out = np.zeros(3, dtype=float)

    for j in range(3):
        col = P[:, j]
        col = col[np.isfinite(col)]
        out[j] = np.median(col) if col.size else np.nan

    return out


# Optional explicit override, set from the --task_hand CLI arg. When set
# ("left"/"right"), it takes precedence over name-based inference. This is
# how the upload flow specifies the assessed arm, since job folders don't
# carry the _l_/_r_ convention.
TASK_HAND_OVERRIDE: str | None = None


def infer_trial_hand(trial_name: str) -> str | None:
    if TASK_HAND_OVERRIDE in ("left", "right"):
        return TASK_HAND_OVERRIDE
    tn = trial_name.lower()

    if "_l_" in tn:
        return "left"

    if "_r_" in tn:
        return "right"

    return None


# =============================================================================
# Output sheet builders
# =============================================================================

def build_raw_sheets(
    per_trial_data: List[List[np.ndarray]],
    trial_names: List[str],
) -> Dict[str, pd.DataFrame]:
    sheets: Dict[str, pd.DataFrame] = {}

    lengths = []

    for i, name in enumerate(trial_names):
        seg_len = int(np.asarray(per_trial_data[i][0]).size) if per_trial_data[i] else 0
        lengths.append(
            {
                "segment": name,
                "n_frames": seg_len,
            }
        )

    sheets["Lengths"] = pd.DataFrame(lengths)

    for var_idx, var_name in enumerate(VARIABLE_NAMES):
        series_list: List[pd.Series] = []
        max_len = 0

        for seg_idx, seg_name in enumerate(trial_names):
            data = np.asarray(per_trial_data[seg_idx][var_idx], dtype=float)
            n = int(data.size)

            max_len = max(max_len, n)
            series_list.append(pd.Series(data, index=np.arange(n), name=seg_name))

        df = pd.concat(series_list, axis=1).reindex(np.arange(max_len))
        df.index.name = "frame"

        sheets[var_name] = df

    return sheets


def resample_to_phase(
    per_trial_data: List[List[np.ndarray]],
    trial_names: List[str],
    fs: float,
    n_target: int,
) -> Dict[str, pd.DataFrame]:
    phase_target = np.linspace(0.0, 1.0, n_target)

    sheets: Dict[str, List[pd.Series]] = {
        vn: []
        for vn in VARIABLE_NAMES
    }

    dt = 1.0 / fs

    for var_idx, var_name in enumerate(VARIABLE_NAMES):
        cols: List[pd.Series] = []

        for trial_idx, trial_name in enumerate(trial_names):
            data = np.asarray(per_trial_data[trial_idx][var_idx], dtype=float)
            n = data.size

            if n == 0 or np.all(~np.isfinite(data)):
                cols.append(
                    pd.Series(
                        [np.nan] * n_target,
                        index=phase_target,
                        name=trial_name,
                    )
                )
                continue

            if n == 1:
                cols.append(
                    pd.Series(
                        np.full(n_target, data[0]),
                        index=phase_target,
                        name=trial_name,
                    )
                )
                continue

            t = np.arange(n) * dt
            duration = t[-1] if n > 1 else 0.0

            if duration > 0:
                phase_orig = t / duration
            else:
                phase_orig = np.linspace(0.0, 1.0, n)

            valid = np.isfinite(phase_orig) & np.isfinite(data)

            x = phase_orig[valid]
            y = data[valid]

            if x.size < 2:
                cols.append(
                    pd.Series(
                        [np.nan] * n_target,
                        index=phase_target,
                        name=trial_name,
                    )
                )
                continue

            xu, idx = np.unique(x, return_index=True)
            yu = y[idx]

            if xu.size < 2:
                cols.append(
                    pd.Series(
                        [np.nan] * n_target,
                        index=phase_target,
                        name=trial_name,
                    )
                )
                continue

            f = PchipInterpolator(xu, yu, extrapolate=False)
            y_res = f(phase_target)

            if not np.isfinite(y_res[0]):
                y_res[0] = yu[0]

            if not np.isfinite(y_res[-1]):
                y_res[-1] = yu[-1]

            cols.append(
                pd.Series(
                    y_res,
                    index=phase_target,
                    name=trial_name,
                )
            )

        df = pd.concat(cols, axis=1)
        df.index.name = "phase_0to1"

        sheets[var_name] = df

    return sheets


# =============================================================================
# Kinematics core
# =============================================================================

def compute_kinematics_for_segment(
    trial_name: str,
    pose_data: Dict[str, np.ndarray],
    fs: float,
    seg_start: int,
    seg_end: int,
) -> List[np.ndarray]:
    dt = 1.0 / fs

    trial_hand = infer_trial_hand(trial_name)

    if trial_hand is None:
        logging.warning(
            f"Could not infer task hand from trial name '{trial_name}'. "
            f"Defaulting to right-hand kinematics."
        )
        task_hand = "right"
    else:
        task_hand = trial_hand

    pose_data["Hip_Centre"] = 0.5 * (
        pose_data["Left_Hip"] + pose_data["Right_Hip"]
    )

    thorax_top = pose_data["Neck"]

    r_sh = pose_data["Right_Shoulder"]
    l_sh = pose_data["Left_Shoulder"]

    thorax_base = pose_data["Hip_Centre"]

    midhip_const = robust_median_point(thorax_base)

    if not np.isfinite(midhip_const).all():
        midhip_const = np.nanmean(thorax_base, axis=0)

    if not np.isfinite(midhip_const).all():
        raise ValueError(
            "Mid_Hip is not finite in this segment; "
            "cannot build stable thorax coordinate system."
        )

    thorax_base = np.tile(midhip_const, (thorax_top.shape[0], 1))

    thorax_y = biomech.unit_vector(thorax_top - thorax_base)
    thorax_temp_z = biomech.unit_vector(r_sh - l_sh)
    thorax_x = biomech.unit_vector(np.cross(thorax_y, thorax_temp_z))
    thorax_z = biomech.unit_vector(np.cross(thorax_x, thorax_y))
    thorax_xyz = biomech.create_xyz_matrix(thorax_x, thorax_y, thorax_z)

    if task_hand == "left":
        Sho = pose_data["Left_Shoulder"]
        Elb = pose_data["Left_Elbow"]
        Wri = pose_data["Left_Wrist"]
        sign_lr = 1.0

    elif task_hand == "right":
        Sho = pose_data["Right_Shoulder"]
        Elb = pose_data["Right_Elbow"]
        Wri = pose_data["Right_Wrist"]
        sign_lr = -1.0

    else:
        Sho = pose_data["Right_Shoulder"]
        Elb = pose_data["Right_Elbow"]
        Wri = pose_data["Right_Wrist"]
        sign_lr = -1.0

    upperarm_y = biomech.unit_vector(Sho - Elb)
    forearm_y = biomech.unit_vector(Elb - Wri)

    v_temp = biomech.unit_vector(np.cross(upperarm_y, forearm_y)) * -1.0

    upperarm_x = biomech.unit_vector(np.cross(upperarm_y, v_temp))
    upperarm_z = biomech.unit_vector(np.cross(upperarm_x, upperarm_y))
    upperarm_x = biomech.unit_vector(np.cross(upperarm_z, upperarm_y)) * sign_lr
    upperarm_xyz = biomech.create_xyz_matrix(upperarm_x, upperarm_y, upperarm_z)

    forearm_z = biomech.unit_vector(np.cross(upperarm_y, forearm_y))
    forearm_x = biomech.unit_vector(np.cross(forearm_z, forearm_y))
    forearm_xyz = biomech.create_xyz_matrix(forearm_x, forearm_y, forearm_z)

    elbow = biomech.calculate_joint_euler_angles_zxy(upperarm_xyz, forearm_xyz)

    if task_hand == "left":
        elbow[:, 0] *= -1
        elbow[:, 2] *= -1
        elbow[:, 2] = elbow[:, 2] + 180

    elbow_flexion = -elbow[:, 0]

    seg_start = int(max(0, seg_start))
    seg_end = int(min(seg_end, elbow_flexion.shape[0]))

    sl = slice(seg_start, seg_end)

    trunk_baseline = np.linalg.norm(thorax_base[0] - thorax_top[0])
    elbow_baseline = np.linalg.norm(Elb[0] - Sho[0])
    wrist_baseline = np.linalg.norm(Wri[0] - Elb[0])

    thorax_displacement = compute_total_displacement_from_start(
        thorax_top,
        start_frame=seg_start,
        norm_baseline=trunk_baseline,
    )

    elbow_speed = compute_tangential_velocity(
        Elb,
        dt,
        norm_baseline=elbow_baseline,
    )

    wrist_speed = compute_tangential_velocity(
        Wri,
        dt,
        norm_baseline=wrist_baseline,
    )

    thorax_seg = np.asarray(thorax_xyz[sl], dtype=float)
    upperarm_seg = np.asarray(upperarm_xyz[sl], dtype=float)

    jcs = compute_shoulder_jcs(
        thorax_xyz=thorax_seg,
        upperarm_xyz=upperarm_seg,
        task_hand=task_hand,
        thorax_ref_for_axial="x",
        humerus_ref_for_axial="x",
    )

    shoulder_elev_jcs = np.asarray(jcs["jcs_elev"], dtype=float)
    shoulder_plane_jcs = unwrap_deg(np.asarray(jcs["jcs_plane"], dtype=float))
    shoulder_rot_transverse_proj = unwrap_deg(
        np.asarray(jcs["jcs_axial_orient"], dtype=float)
    )

    shoulder_flex_proj, shoulder_abd_proj = shoulder_projected_plane_angles(
        thorax_xyz=thorax_seg,
        shoulder_pos=np.asarray(Sho[sl], dtype=float),
        elbow_pos=np.asarray(Elb[sl], dtype=float),
        task_hand=task_hand,
    )

    if task_hand == "left":
        shoulder_rot_transverse_proj = shoulder_rot_transverse_proj - 180.0

    return [
        shoulder_elev_jcs,
        shoulder_plane_jcs,

        shoulder_flex_proj,
        shoulder_abd_proj,
        shoulder_rot_transverse_proj,

        elbow_flexion[sl],

        thorax_displacement[sl],
        elbow_speed[sl],
        wrist_speed[sl],
    ]


# =============================================================================
# Main single-trial runner
# =============================================================================

def run_kinematics_for_trial(
    trial_dir: Path,
    fs: float = 30.0,
    n_target: int = 101,
    log_level: str = "INFO",
    use_raw: bool = True,
) -> None:
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(levelname)s: %(message)s",
    )

    trial_dir = Path(trial_dir).resolve()

    if not trial_dir.is_dir():
        raise NotADirectoryError(f"Trial directory not found: {trial_dir}")

    trial_name = trial_dir.name

    logging.info("")
    logging.info("[MMC kinematics from PoseFormerV2]")
    logging.info(f"Trial dir: {trial_dir}")
    logging.info(f"Trial name: {trial_name}")
    logging.info(f"Pose file: {'pose_3d_raw.json' if use_raw else 'pose_3d.json'}")
    logging.info(f"fs: {fs}")
    logging.info(f"n_target: {n_target}")
    logging.info("")

    pose3d = load_pose3d_raw(
        trial_dir=trial_dir,
        use_raw=use_raw,
    )

    pose_dict = build_pose_dict_poseformerv2(pose3d)

    seg_start = 0
    seg_end = pose3d.shape[0]

    vars_for_seg = compute_kinematics_for_segment(
        trial_name=trial_name,
        pose_data=pose_dict,
        fs=fs,
        seg_start=seg_start,
        seg_end=seg_end,
    )

    per_seg_vars = [vars_for_seg]
    seg_names = [trial_name]

    out_dir = trial_dir / "pose_3d" / "kinematics"

    norm_sheets = resample_to_phase(
        per_trial_data=per_seg_vars,
        trial_names=seg_names,
        fs=fs,
        n_target=n_target,
    )

    norm_combined = combine_sheets_to_single(norm_sheets, kind="norm", fs=fs)

    norm_path = write_excel_with_graphs(
        out_dir=out_dir,
        df=norm_combined,
        filename="mmc_kinematics_norm.xlsx",
        x_col="phase_0to1",
    )

    norm_json_path = write_results_json(
        out_dir=out_dir,
        df=norm_combined,
        filename="mmc_kinematics_norm.json",
    )

    raw_sheets = build_raw_sheets(
        per_trial_data=per_seg_vars,
        trial_names=seg_names,
    )

    raw_combined = combine_sheets_to_single(raw_sheets, kind="raw", fs=fs)

    raw_path = write_single_sheet(
        out_dir=out_dir,
        df=raw_combined,
        filename="mmc_kinematics_raw.xlsx",
    )

    raw_json_path = write_results_json(
        out_dir=out_dir,
        df=raw_combined,
        filename="mmc_kinematics_raw.json",
    )

    logging.info(f"✅ wrote {norm_path}")
    logging.info(f"✅ wrote {norm_json_path}")
    logging.info(f"✅ wrote {raw_path}")
    logging.info(f"✅ wrote {raw_json_path}")


# =============================================================================
# CLI / IDE entrypoint
# =============================================================================

def resolve_project_path(path_like) -> Path:
    """
    Resolve either an absolute path or a path relative to PROJECT_ROOT.
    """
    p = Path(path_like)

    if not p.is_absolute():
        p = PROJECT_ROOT / p

    return p.resolve()


def parse_args_cli():
    parser = argparse.ArgumentParser(
        description="Batch MMC kinematics from PoseFormerV2 3D pose"
    )

    parser.add_argument(
        "--data_dir",
        type=str,
        default=r"data",
        help=(
            "Data folder containing trial folders. "
            "Each trial should contain pose_3d/pose_3d_raw.json. "
            "Can be absolute or relative to project root."
        ),
    )

    parser.add_argument(
        "--fs",
        type=float,
        default=30.0,
        help="Sampling rate in Hz",
    )

    parser.add_argument(
        "--n_target",
        type=int,
        default=101,
        help="Number of points for phase-normalised output",
    )

    parser.add_argument(
        "--log_level",
        type=str,
        default="INFO",
        help="Logging level, e.g. INFO, DEBUG, WARNING",
    )

    parser.add_argument(
        "--use_vis",
        action="store_true",
        help="Load pose_3d.json instead of pose_3d_raw.json.",
    )

    parser.add_argument(
        "--task_hand",
        type=str,
        choices=["left", "right"],
        default=None,
        help="Explicitly set the assessed arm. Overrides name-based inference.",
    )

    return parser.parse_args()


def main(args=None):
    if args is None:
        args = parse_args_cli()

    # Apply explicit hand override if provided.
    global TASK_HAND_OVERRIDE
    if getattr(args, "task_hand", None):
        TASK_HAND_OVERRIDE = args.task_hand

    data_dir = resolve_project_path(args.data_dir)

    run_kinematics_batch(
        data_dir=data_dir,
        fs=float(args.fs),
        n_target=int(args.n_target),
        log_level=str(args.log_level),
        use_raw=not bool(getattr(args, "use_vis", False)),
    )


def run_kinematics_batch(
    data_dir: Path,
    fs: float = 30.0,
    n_target: int = 101,
    log_level: str = "INFO",
    use_raw: bool = True,
) -> None:
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(levelname)s: %(message)s",
    )

    data_dir = Path(data_dir).resolve()

    trial_dirs = find_trial_dirs(
        data_dir=data_dir,
        use_raw=use_raw,
    )

    logging.info("")
    logging.info("[MMC kinematics batch runner]")
    logging.info(f"Data dir: {data_dir}")
    logging.info(f"Pose file: {'pose_3d_raw.json' if use_raw else 'pose_3d.json'}")
    logging.info(f"Found {len(trial_dirs)} trial folder(s)")
    logging.info("")

    for trial_idx in range(len(trial_dirs)):
        trial_dir = trial_dirs[trial_idx]

        print("")
        print("=" * 80)
        print(f"Trial {trial_idx + 1}/{len(trial_dirs)}: {trial_dir.name}")
        print("=" * 80)

        try:
            run_kinematics_for_trial(
                trial_dir=trial_dir,
                fs=fs,
                n_target=n_target,
                log_level=log_level,
                use_raw=use_raw,
            )

        except Exception as e:
            logging.exception(f"✖ Failed kinematics for {trial_dir.name}: {e}")

    print("")
    print("[DONE] Kinematics batch complete.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main()

    else:
        class Args:
            data_dir = r"data"
            fs = 30.0
            n_target = 101
            log_level = "INFO"
            use_vis = False

        main(Args())