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
from scipy.signal import find_peaks
from pathlib import Path
from typing import Any, Dict, List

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

# import matplotlib
# matplotlib.use("Agg")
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
    "trunk velocity norm",

    "trunk angle horizontal",
    "trunk angular displacement",
    "trunk angular velocity",

    "elbow velocity norm",
    "wrist velocity norm",
    "wrist acceleration norm",

    "elbow angular velocity",
    "elbow angular acceleration",
]

SUMMARY_NAMES = [
    # Wrist
    "wrist acc zero crossings",
    "wrist movement units",
    "wrist sparc",

    # Elbow movement smoothness
    "elbow angular acc zero crossings",
    "elbow movement units",

    # Elbow speed
    "peak elbow angular velocity deg_s",

    # Trunk linear
    "trunk max displacement norm",
    "trunk linear movement units",
    "trunk linear mu threshold",

    # Trunk angular
    "trunk max angular displacement deg",
    "trunk angular rom deg",
    "trunk angular movement units",
    "trunk angular mu threshold deg_s",
    "trunk angular sparc",

    # Shoulder flexion
    "shoulder flexion min deg",
    "shoulder flexion max deg",
    "shoulder flexion rom deg",

    # Shoulder abduction
    "shoulder abduction min deg",
    "shoulder abduction max deg",
    "shoulder abduction rom deg",

    # Elbow flexion
    "elbow flexion min deg",
    "elbow flexion max deg",
    "elbow flexion rom deg",
]


# =============================================================================
# Math helpers
# =============================================================================
def count_zero_crossings(signal: np.ndarray, eps: float = 0.0) -> int:
    """
    Count the number of times a signal crosses zero.

    Exact zeros are ignored so that sequences such as:
        +, 0, 0, -
    count as one crossing rather than multiple crossings.

    Parameters
    ----------
    signal : np.ndarray
        1D signal.
    eps : float
        Optional deadband around zero. Values with abs(x) <= eps
        are treated as zero.

    Returns
    -------
    int
        Number of zero crossings.
    """
    x = np.asarray(signal, dtype=float)

    x = x[np.isfinite(x)]

    if x.size < 2:
        return 0

    signs = np.sign(x)

    if eps > 0:
        signs[np.abs(x) <= eps] = 0

    # Ignore exact/deadband zeros
    signs = signs[signs != 0]

    if signs.size < 2:
        return 0

    return int(np.sum(signs[1:] != signs[:-1]))


def finite_min_max(signal: np.ndarray) -> tuple[float, float]:
    """
    Return finite minimum and maximum values from a 1D signal.
    """

    x = np.asarray(signal, dtype=float)
    x = x[np.isfinite(x)]

    if x.size == 0:
        return np.nan, np.nan

    return float(np.min(x)), float(np.max(x))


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


def write_results_json(
    out_dir: Path,
    sheets: Dict[str, pd.DataFrame],
    summary_df: pd.DataFrame,
    filename: str,
) -> Path:
    """
    Write the phase-normalised series and the scalar summary metrics as a
    single JSON object, for consumers that do not read Excel.

    {"kinematics": [ {phase_0to1, phase_pct, <measure>: value, ...}, ... ],
     "summary":    { <metric name>: value, ... }}
    """
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / filename

    phase_index = None
    for var_name in VARIABLE_NAMES:
        df = sheets.get(var_name)
        if df is not None:
            phase_index = df.index
            break

    records: List[Dict[str, Any]] = []
    if phase_index is not None:
        for i, phase in enumerate(phase_index):
            row: Dict[str, Any] = {
                "phase_0to1": float(phase),
                "phase_pct": float(phase) * 100.0,
            }
            for var_name in VARIABLE_NAMES:
                df = sheets.get(var_name)
                if df is None or df.shape[1] == 0:
                    continue
                multi_trial = df.shape[1] > 1
                for col in df.columns:
                    label = f"{var_name} [{col}]" if multi_trial else var_name
                    value = df[col].iloc[i]
                    row[label] = None if pd.isna(value) else float(value)
            records.append(row)

    summary: Dict[str, Any] = {}
    if summary_df is not None and not summary_df.empty:
        multi_seg = summary_df.shape[0] > 1
        for seg_name, seg in summary_df.iterrows():
            for name in SUMMARY_NAMES:
                label = f"{name} [{seg_name}]" if multi_seg else name
                if name not in seg.index:
                    summary[label] = None
                    continue
                value = seg[name]
                if value is None or pd.isna(value):
                    summary[label] = None
                else:
                    summary[label] = float(value)

    with out_path.open("w") as f:
        json.dump({"kinematics": records, "summary": summary}, f, indent=2)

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


def build_summary_sheet(
    per_trial_summary: List[List[float]],
    trial_names: List[str],
) -> pd.DataFrame:
    """
    Build one row of scalar summary metrics per trial/segment.
    """

    df = pd.DataFrame(
        per_trial_summary,
        index=trial_names,
        columns=SUMMARY_NAMES,
    )

    df.index.name = "segment"

    return df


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
def detect_movement_units(
    signal: np.ndarray,
    fs: float,
    amplitude_threshold: float,
    min_peak_interval_s: float = 0.150,
) -> dict:
    """
    Detect movement units from a velocity/speed profile.

    A candidate movement unit is defined as:
        local minimum -> next local maximum

    The difference between the minimum and maximum must exceed
    `amplitude_threshold`.

    Accepted peaks must also be separated by at least
    `min_peak_interval_s`.

    Parameters
    ----------
    signal : np.ndarray
        1D velocity/speed signal.

    fs : float
        Sampling frequency in Hz.

    amplitude_threshold : float
        Minimum increase from local minimum to subsequent local maximum.

        Must use the same units as `signal`, e.g.:
            wrist speed: mm/s
            elbow angular speed: deg/s

    min_peak_interval_s : float
        Minimum time between accepted movement-unit peaks.
        Default = 0.150 s.

    Returns
    -------
    dict
        {
            "count": int,
            "peak_indices": np.ndarray,
            "minimum_indices": np.ndarray,
            "amplitudes": np.ndarray,
        }
    """

    x = np.asarray(signal, dtype=float)

    if x.ndim != 1:
        raise ValueError("signal must be 1D")

    if x.size < 3:
        return {
            "count": 0,
            "peak_indices": np.array([], dtype=int),
            "minimum_indices": np.array([], dtype=int),
            "amplitudes": np.array([], dtype=float),
        }

    # ------------------------------------------------------------------
    # Find local maxima and minima
    # ------------------------------------------------------------------

    maxima, _ = find_peaks(x)
    minima, _ = find_peaks(-x)

    # Allow the first sample to act as the initial minimum
    # when the signal starts by increasing.
    if x.size >= 2 and x[0] <= x[1]:
        minima = np.insert(minima, 0, 0)

    candidate_peaks = []
    candidate_minima = []
    candidate_amplitudes = []

    # ------------------------------------------------------------------
    # For each local maximum, find its immediately preceding minimum
    # ------------------------------------------------------------------

    for i in range(len(maxima)):

        peak_idx = maxima[i]

        previous_minima = minima[minima < peak_idx]

        if previous_minima.size == 0:
            continue

        min_idx = previous_minima[-1]

        amplitude = x[peak_idx] - x[min_idx]

        if amplitude > amplitude_threshold:

            candidate_peaks.append(peak_idx)
            candidate_minima.append(min_idx)
            candidate_amplitudes.append(amplitude)

    if len(candidate_peaks) == 0:
        return {
            "count": 0,
            "peak_indices": np.array([], dtype=int),
            "minimum_indices": np.array([], dtype=int),
            "amplitudes": np.array([], dtype=float),
        }

    # ------------------------------------------------------------------
    # Apply minimum time separation between movement units
    # ------------------------------------------------------------------

    min_frames = int(np.ceil(min_peak_interval_s * fs))

    accepted_peaks = []
    accepted_minima = []
    accepted_amplitudes = []

    for i in range(len(candidate_peaks)):

        peak_idx = candidate_peaks[i]
        min_idx = candidate_minima[i]
        amplitude = candidate_amplitudes[i]

        if len(accepted_peaks) == 0:

            accepted_peaks.append(peak_idx)
            accepted_minima.append(min_idx)
            accepted_amplitudes.append(amplitude)

            continue

        frame_difference = peak_idx - accepted_peaks[-1]

        if frame_difference >= min_frames:

            accepted_peaks.append(peak_idx)
            accepted_minima.append(min_idx)
            accepted_amplitudes.append(amplitude)

        else:
            # Two candidate peaks occurred too close together.
            # Retain the stronger minimum -> maximum excursion.
            if amplitude > accepted_amplitudes[-1]:

                accepted_peaks[-1] = peak_idx
                accepted_minima[-1] = min_idx
                accepted_amplitudes[-1] = amplitude

    return {
        "count": len(accepted_peaks),
        "peak_indices": np.asarray(accepted_peaks, dtype=int),
        "minimum_indices": np.asarray(accepted_minima, dtype=int),
        "amplitudes": np.asarray(accepted_amplitudes, dtype=float),
    }


def compute_sparc(
    speed: np.ndarray,
    fs: float,
    max_cutoff_freq_hz: float = 10.0,
    amplitude_threshold: float = 0.05,
    padlevel: int = 4,
) -> float:
    """Compute spectral arc length (SPARC) from a speed profile.

    SPARC is calculated from the normalised Fourier magnitude spectrum of
    the speed signal. Smoother movements have SPARC values closer to zero;
    more negative values indicate a less smooth / more spectrally complex
    movement.

    Parameters
    ----------
    speed : np.ndarray
        One-dimensional speed profile. The absolute scale does not affect
        SPARC because the magnitude spectrum is normalised by its DC value.
    fs : float
        Sampling frequency in Hz.
    max_cutoff_freq_hz : float
        Maximum frequency considered when estimating the spectral arc.
        Default = 10 Hz, constrained to the Nyquist frequency.
    amplitude_threshold : float
        Normalised spectral-amplitude threshold used to identify the
        effective frequency support. Default = 0.05.
    padlevel : int
        Additional powers of two used for zero-padding the FFT.

    Returns
    -------
    float
        SPARC value. Values closer to zero are smoother; more negative
        values indicate less smooth movement. Returns NaN for degenerate
        signals.
    """
    x = np.asarray(speed, dtype=float).ravel()
    x = x[np.isfinite(x)]

    if x.size < 3 or not np.isfinite(fs) or fs <= 0:
        return np.nan

    # A constant/zero speed profile has no meaningful spectral shape.
    if np.nanmax(np.abs(x)) <= np.finfo(float).eps:
        return np.nan

    nfft = int(2 ** (np.ceil(np.log2(x.size)) + int(padlevel)))
    spectrum = np.abs(np.fft.rfft(x, n=nfft))
    freqs = np.fft.rfftfreq(nfft, d=1.0 / fs)

    # Standard SPARC normalisation uses the zero-frequency magnitude.
    dc = spectrum[0]
    if not np.isfinite(dc) or dc <= np.finfo(float).eps:
        # Fallback for an unusual near-zero-mean speed profile.
        dc = np.nanmax(spectrum)
    if not np.isfinite(dc) or dc <= np.finfo(float).eps:
        return np.nan

    spectrum = spectrum / dc

    max_freq = min(float(max_cutoff_freq_hz), 0.5 * float(fs))
    in_band = freqs <= max_freq
    freqs_band = freqs[in_band]
    spectrum_band = spectrum[in_band]

    above = np.where(spectrum_band >= float(amplitude_threshold))[0]
    if above.size < 2:
        return np.nan

    # Use the highest frequency whose normalised magnitude remains above
    # the threshold, capped by max_cutoff_freq_hz.
    last_idx = int(above[-1])
    freqs_sel = freqs_band[: last_idx + 1]
    spectrum_sel = spectrum_band[: last_idx + 1]

    if freqs_sel.size < 2 or freqs_sel[-1] <= 0:
        return np.nan

    # Normalise frequency to [0, 1] so the result does not depend directly
    # on the selected cutoff frequency.
    freq_norm = freqs_sel / freqs_sel[-1]

    arc = np.sum(
        np.sqrt(
            np.diff(freq_norm) ** 2
            + np.diff(spectrum_sel) ** 2
        )
    )

    return -float(arc)


def compute_trunk_angle_to_horizontal(
    trunk_base: np.ndarray,
    trunk_top: np.ndarray,
    vertical_axis: int = 1,
) -> np.ndarray:
    """
    Calculate trunk inclination relative to the global horizontal plane.

    0 deg  = horizontal
    90 deg = vertical/upright

    Parameters
    ----------
    trunk_base : np.ndarray
        Dynamic hip centre, shape (N, 3).

    trunk_top : np.ndarray
        Neck position, shape (N, 3).

    vertical_axis : int
        Global vertical axis:
            0 = X
            1 = Y
            2 = Z

    Returns
    -------
    np.ndarray
        Trunk inclination in degrees.
    """

    trunk_base = np.asarray(trunk_base, dtype=float)
    trunk_top = np.asarray(trunk_top, dtype=float)

    trunk_vec = trunk_top - trunk_base

    vertical_component = trunk_vec[:, vertical_axis]

    horizontal_axes = [
        i for i in range(3)
        if i != vertical_axis
    ]

    horizontal_magnitude = np.linalg.norm(
        trunk_vec[:, horizontal_axes],
        axis=1,
    )

    return np.degrees(
        np.arctan2(
            np.abs(vertical_component),
            horizontal_magnitude,
        )
    )


def compute_kinematics_for_segment(
    trial_name: str,
    pose_data: Dict[str, np.ndarray],
    fs: float,
    seg_start: int,
    seg_end: int,
) -> tuple[List[np.ndarray], List[float]]:

    dt = 1.0 / fs

    # =============================================================================
    # Movement-unit settings
    # =============================================================================

    ASSUMED_FOREARM_LENGTH_MM = 300.0
    MU_LINEAR_THRESHOLD_MM_S = 20.0
    MU_MIN_PEAK_INTERVAL_S = 0.150

    # SPARC settings. At 30 Hz, a 10-Hz upper cutoff remains below Nyquist.
    SPARC_MAX_CUTOFF_FREQ_HZ = 10.0
    SPARC_AMPLITUDE_THRESHOLD = 0.05
    SPARC_PADLEVEL = 4

    # Wrist speed is expressed in forearm lengths / second
    WRIST_MU_THRESHOLD_NORM = (
        MU_LINEAR_THRESHOLD_MM_S
        / ASSUMED_FOREARM_LENGTH_MM
    )

    # Approximate angular equivalent of 20 mm/s at a 300 mm radius
    ELBOW_MU_THRESHOLD_DEG_S = np.degrees(
        MU_LINEAR_THRESHOLD_MM_S
        / ASSUMED_FOREARM_LENGTH_MM
    )

    # =============================================================================
    # Task side
    # =============================================================================

    trial_hand = infer_trial_hand(trial_name)

    if trial_hand is None:
        logging.warning(
            f"Could not infer task hand from trial name '{trial_name}'. "
            f"Defaulting to right-hand kinematics."
        )
        task_hand = "right"
    else:
        task_hand = trial_hand

    # =============================================================================
    # Trunk / thorax
    # =============================================================================

    pose_data["Hip_Centre"] = 0.5 * (
        pose_data["Left_Hip"]
        + pose_data["Right_Hip"]
    )

    thorax_top = pose_data["Neck"]

    # IMPORTANT:
    # Keep the dynamic hip centre for trunk movement calculations.
    thorax_base_dynamic = pose_data["Hip_Centre"].copy()

    r_sh = pose_data["Right_Shoulder"]
    l_sh = pose_data["Left_Shoulder"]

    # -------------------------------------------------------------------------
    # Stable thorax coordinate system
    # -------------------------------------------------------------------------

    thorax_base = pose_data["Hip_Centre"].copy()

    midhip_const = robust_median_point(thorax_base)

    if not np.isfinite(midhip_const).all():
        midhip_const = np.nanmean(thorax_base, axis=0)

    if not np.isfinite(midhip_const).all():
        raise ValueError(
            "Mid_Hip is not finite in this segment; "
            "cannot build stable thorax coordinate system."
        )

    # Fixed base used ONLY for thorax coordinate system
    thorax_base = np.tile(
        midhip_const,
        (thorax_top.shape[0], 1),
    )

    thorax_y = biomech.unit_vector(
        thorax_top - thorax_base
    )

    thorax_temp_z = biomech.unit_vector(
        r_sh - l_sh
    )

    thorax_x = biomech.unit_vector(
        np.cross(thorax_y, thorax_temp_z)
    )

    thorax_z = biomech.unit_vector(
        np.cross(thorax_x, thorax_y)
    )

    thorax_xyz = biomech.create_xyz_matrix(
        thorax_x,
        thorax_y,
        thorax_z,
    )

    # =============================================================================
    # Task arm
    # =============================================================================

    if task_hand == "left":

        Sho = pose_data["Left_Shoulder"]
        Elb = pose_data["Left_Elbow"]
        Wri = pose_data["Left_Wrist"]

        sign_lr = 1.0

    else:

        Sho = pose_data["Right_Shoulder"]
        Elb = pose_data["Right_Elbow"]
        Wri = pose_data["Right_Wrist"]

        sign_lr = -1.0

    # =============================================================================
    # Upper-arm and forearm coordinate systems
    # =============================================================================

    upperarm_y = biomech.unit_vector(
        Sho - Elb
    )

    forearm_y = biomech.unit_vector(
        Elb - Wri
    )

    v_temp = biomech.unit_vector(
        np.cross(
            upperarm_y,
            forearm_y,
        )
    ) * -1.0

    upperarm_x = biomech.unit_vector(
        np.cross(
            upperarm_y,
            v_temp,
        )
    )

    upperarm_z = biomech.unit_vector(
        np.cross(
            upperarm_x,
            upperarm_y,
        )
    )

    upperarm_x = biomech.unit_vector(
        np.cross(
            upperarm_z,
            upperarm_y,
        )
    ) * sign_lr

    upperarm_xyz = biomech.create_xyz_matrix(
        upperarm_x,
        upperarm_y,
        upperarm_z,
    )

    forearm_z = biomech.unit_vector(
        np.cross(
            upperarm_y,
            forearm_y,
        )
    )

    forearm_x = biomech.unit_vector(
        np.cross(
            forearm_z,
            forearm_y,
        )
    )

    forearm_xyz = biomech.create_xyz_matrix(
        forearm_x,
        forearm_y,
        forearm_z,
    )

    # =============================================================================
    # Elbow angle
    # =============================================================================

    elbow = biomech.calculate_joint_euler_angles_zxy(
        upperarm_xyz,
        forearm_xyz,
    )

    if task_hand == "left":

        elbow[:, 0] *= -1
        elbow[:, 2] *= -1
        elbow[:, 2] += 180

    elbow_flexion = -elbow[:, 0]

    # =============================================================================
    # Segment
    # =============================================================================

    seg_start = int(
        max(
            0,
            seg_start,
        )
    )

    seg_end = int(
        min(
            seg_end,
            elbow_flexion.shape[0],
        )
    )

    sl = slice(
        seg_start,
        seg_end,
    )

    Sho_seg = np.asarray(
        Sho[sl],
        dtype=float,
    )

    Elb_seg = np.asarray(
        Elb[sl],
        dtype=float,
    )

    Wri_seg = np.asarray(
        Wri[sl],
        dtype=float,
    )

    trunk_top_seg = np.asarray(
        thorax_top[sl],
        dtype=float,
    )

    trunk_base_seg = np.asarray(
        thorax_base_dynamic[sl],
        dtype=float,
    )

    elbow_flexion_seg = np.asarray(
        elbow_flexion[sl],
        dtype=float,
    )

    # =============================================================================
    # Segment lengths / normalisation
    # =============================================================================

    trunk_baseline = np.linalg.norm(
        trunk_top_seg[0]
        - trunk_base_seg[0]
    )

    elbow_baseline = np.linalg.norm(
        Elb_seg[0]
        - Sho_seg[0]
    )

    wrist_baseline = np.linalg.norm(
        Wri_seg[0]
        - Elb_seg[0]
    )

    # =============================================================================
    # Elbow angular kinematics
    # =============================================================================

    elbow_angular_velocity = np.gradient(
        elbow_flexion_seg,
        dt,
    )

    # Whole-trial peak magnitude for now. When movement-phase segmentation
    # is added, this can be restricted to the reaching phase to match Murphy.
    elbow_peak_angular_velocity = np.nanmax(
        np.abs(elbow_angular_velocity)
    )

    elbow_angular_acceleration = np.gradient(
        elbow_angular_velocity,
        dt,
    )

    elbow_angular_acc_zero_crossings = (
        count_zero_crossings(
            elbow_angular_acceleration
        )
    )

    # Movement units use angular SPEED
    elbow_angular_speed = np.abs(
        elbow_angular_velocity
    )

    elbow_mu = detect_movement_units(
        signal=elbow_angular_speed,
        fs=fs,
        amplitude_threshold=ELBOW_MU_THRESHOLD_DEG_S,
        min_peak_interval_s=MU_MIN_PEAK_INTERVAL_S,
    )

    elbow_movement_units = elbow_mu["count"]

    # =============================================================================
    # Wrist linear kinematics
    # =============================================================================

    wrist_speed = compute_tangential_velocity(
        Wri_seg,
        dt,
        norm_baseline=wrist_baseline,
    )

    wrist_acceleration = np.gradient(
        wrist_speed,
        dt,
    )

    wrist_acc_zero_crossings = (
        count_zero_crossings(
            wrist_acceleration
        )
    )

    wrist_mu = detect_movement_units(
        signal=wrist_speed,
        fs=fs,
        amplitude_threshold=WRIST_MU_THRESHOLD_NORM,
        min_peak_interval_s=MU_MIN_PEAK_INTERVAL_S,
    )

    wrist_movement_units = wrist_mu["count"]

    wrist_sparc = compute_sparc(
        speed=wrist_speed,
        fs=fs,
        max_cutoff_freq_hz=SPARC_MAX_CUTOFF_FREQ_HZ,
        amplitude_threshold=SPARC_AMPLITUDE_THRESHOLD,
        padlevel=SPARC_PADLEVEL,
    )

    # =============================================================================
    # Elbow linear speed
    # =============================================================================

    elbow_speed = compute_tangential_velocity(
        Elb_seg,
        dt,
        norm_baseline=elbow_baseline,
    )

    # =============================================================================
    # Trunk linear kinematics
    # =============================================================================

    # Linear displacement of Neck from its starting position,
    # normalised to trunk length.
    thorax_displacement = (
        compute_total_displacement_from_start(
            trunk_top_seg,
            start_frame=0,
            norm_baseline=trunk_baseline,
        )
    )

    # Maximum linear displacement from starting position
    trunk_max_displacement = np.nanmax(
        thorax_displacement
    )

    # Tangential speed of trunk top / Neck.
    # Units = trunk lengths / second.
    trunk_linear_speed = (
        compute_tangential_velocity(
            trunk_top_seg,
            dt,
            norm_baseline=trunk_baseline,
        )
    )

    # -------------------------------------------------------------------------
    # Trunk linear movement units
    # -------------------------------------------------------------------------

    # PoseFormer units are approximately forearm lengths.
    # Convert the measured trunk length to approximate mm.
    trunk_length_mm = (
        trunk_baseline
        * ASSUMED_FOREARM_LENGTH_MM
    )

    if (
        np.isfinite(trunk_length_mm)
        and trunk_length_mm > 0
    ):

        # Since trunk_linear_speed is normalised by trunk length,
        # convert 20 mm/s into trunk-lengths/s.
        trunk_linear_mu_threshold = (
            MU_LINEAR_THRESHOLD_MM_S
            / trunk_length_mm
        )

    else:

        trunk_linear_mu_threshold = np.nan

    if np.isfinite(trunk_linear_mu_threshold):

        trunk_linear_mu = detect_movement_units(
            signal=trunk_linear_speed,
            fs=fs,
            amplitude_threshold=trunk_linear_mu_threshold,
            min_peak_interval_s=MU_MIN_PEAK_INTERVAL_S,
        )

        trunk_linear_movement_units = (
            trunk_linear_mu["count"]
        )

    else:

        trunk_linear_movement_units = 0

    # =============================================================================
    # Trunk angular kinematics
    # =============================================================================

    trunk_angle_horizontal = (
        compute_trunk_angle_to_horizontal(
            trunk_base=trunk_base_seg,
            trunk_top=trunk_top_seg,
            vertical_axis=1,  # Confirm Y is global vertical
        )
    )

    # -------------------------------------------------------------------------
    # Angular displacement from starting posture
    #
    # This is analogous to thorax_displacement:
    #
    #     linear:
    #         |position(t) - position(start)|
    #
    #     angular:
    #         |angle(t) - angle(start)|
    # -------------------------------------------------------------------------

    trunk_angular_displacement = np.abs(
        trunk_angle_horizontal
        - trunk_angle_horizontal[0]
    )

    # Largest deviation from starting trunk orientation
    trunk_max_angular_displacement = np.nanmax(
        trunk_angular_displacement
    )

    # Full angular ROM during the task
    trunk_angular_rom = (
        np.nanmax(
            trunk_angle_horizontal
        )
        - np.nanmin(
            trunk_angle_horizontal
        )
    )

    # -------------------------------------------------------------------------
    # Trunk angular velocity
    # -------------------------------------------------------------------------

    trunk_angular_velocity = np.gradient(
        trunk_angle_horizontal,
        dt,
    )

    # Movement-unit analysis uses magnitude of angular velocity
    trunk_angular_speed = np.abs(
        trunk_angular_velocity
    )

    # -------------------------------------------------------------------------
    # Trunk angular movement-unit threshold
    #
    # Convert 20 mm/s into equivalent angular speed:
    #
    #     omega = v / r
    #
    # where r is estimated trunk length.
    # -------------------------------------------------------------------------

    if (
        np.isfinite(trunk_length_mm)
        and trunk_length_mm > 0
    ):

        trunk_angular_mu_threshold_deg_s = (
            np.degrees(
                MU_LINEAR_THRESHOLD_MM_S
                / trunk_length_mm
            )
        )

    else:

        trunk_angular_mu_threshold_deg_s = np.nan

    if np.isfinite(
        trunk_angular_mu_threshold_deg_s
    ):

        trunk_angular_mu = detect_movement_units(
            signal=trunk_angular_speed,
            fs=fs,
            amplitude_threshold=trunk_angular_mu_threshold_deg_s,
            min_peak_interval_s=MU_MIN_PEAK_INTERVAL_S,
        )

        trunk_angular_movement_units = (
            trunk_angular_mu["count"]
        )

    else:

        trunk_angular_movement_units = 0

    trunk_angular_sparc = compute_sparc(
        speed=trunk_angular_speed,
        fs=fs,
        max_cutoff_freq_hz=SPARC_MAX_CUTOFF_FREQ_HZ,
        amplitude_threshold=SPARC_AMPLITUDE_THRESHOLD,
        padlevel=SPARC_PADLEVEL,
    )

    # =============================================================================
    # Shoulder kinematics
    # =============================================================================

    thorax_seg = np.asarray(
        thorax_xyz[sl],
        dtype=float,
    )

    upperarm_seg = np.asarray(
        upperarm_xyz[sl],
        dtype=float,
    )

    jcs = compute_shoulder_jcs(
        thorax_xyz=thorax_seg,
        upperarm_xyz=upperarm_seg,
        task_hand=task_hand,
        thorax_ref_for_axial="x",
        humerus_ref_for_axial="x",
    )

    shoulder_elev_jcs = np.asarray(
        jcs["jcs_elev"],
        dtype=float,
    )

    shoulder_plane_jcs = unwrap_deg(
        np.asarray(
            jcs["jcs_plane"],
            dtype=float,
        )
    )

    shoulder_rot_transverse_proj = unwrap_deg(
        np.asarray(
            jcs["jcs_axial_orient"],
            dtype=float,
        )
    )

    (
        shoulder_flex_proj,
        shoulder_abd_proj,
    ) = shoulder_projected_plane_angles(
        thorax_xyz=thorax_seg,
        shoulder_pos=Sho_seg,
        elbow_pos=Elb_seg,
        task_hand=task_hand,
    )

    if task_hand == "left":
        shoulder_rot_transverse_proj -= 180.0

    # =============================================================================
    # Joint angle summary metrics
    # =============================================================================

    # Shoulder flexion / extension
    shoulder_flexion_min, shoulder_flexion_max = finite_min_max(
        shoulder_flex_proj
    )

    shoulder_flexion_rom = (
            shoulder_flexion_max
            - shoulder_flexion_min
    )

    # Shoulder abduction / adduction
    shoulder_abduction_min, shoulder_abduction_max = finite_min_max(
        shoulder_abd_proj
    )

    shoulder_abduction_rom = (
            shoulder_abduction_max
            - shoulder_abduction_min
    )

    # Elbow flexion / extension
    elbow_flexion_min, elbow_flexion_max = finite_min_max(
        elbow_flexion_seg
    )

    elbow_flexion_rom = (
            elbow_flexion_max
            - elbow_flexion_min
    )

    # =============================================================================
    # Time-series output
    # =============================================================================

    time_series = [
        shoulder_elev_jcs,
        shoulder_plane_jcs,

        shoulder_flex_proj,
        shoulder_abd_proj,
        shoulder_rot_transverse_proj,

        elbow_flexion_seg,

        # Trunk linear
        thorax_displacement,
        trunk_linear_speed,

        # Trunk angular
        trunk_angle_horizontal,
        trunk_angular_displacement,
        trunk_angular_velocity,

        # Arm linear
        elbow_speed,
        wrist_speed,
        wrist_acceleration,

        # Elbow angular
        elbow_angular_velocity,
        elbow_angular_acceleration,
    ]

    # =============================================================================
    # Scalar summary output
    # =============================================================================

    summary_values = [
        # Wrist
        wrist_acc_zero_crossings,
        wrist_movement_units,
        wrist_sparc,

        # Elbow movement smoothness
        elbow_angular_acc_zero_crossings,
        elbow_movement_units,

        # Elbow speed
        elbow_peak_angular_velocity,

        # Trunk linear
        trunk_max_displacement,
        trunk_linear_movement_units,
        trunk_linear_mu_threshold,

        # Trunk angular
        trunk_max_angular_displacement,
        trunk_angular_rom,
        trunk_angular_movement_units,
        trunk_angular_mu_threshold_deg_s,
        trunk_angular_sparc,

        # Shoulder flexion
        shoulder_flexion_min,
        shoulder_flexion_max,
        shoulder_flexion_rom,

        # Shoulder abduction
        shoulder_abduction_min,
        shoulder_abduction_max,
        shoulder_abduction_rom,

        # Elbow flexion
        elbow_flexion_min,
        elbow_flexion_max,
        elbow_flexion_rom,
    ]

    if len(time_series) != len(VARIABLE_NAMES):
        raise ValueError(
            f"time_series has {len(time_series)} variables, "
            f"but VARIABLE_NAMES has {len(VARIABLE_NAMES)} names."
        )

    if len(summary_values) != len(SUMMARY_NAMES):
        raise ValueError(
            f"summary_values has {len(summary_values)} variables, "
            f"but SUMMARY_NAMES has {len(SUMMARY_NAMES)} names."
        )

    return time_series, summary_values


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

    vars_for_seg, summary_for_seg = compute_kinematics_for_segment(
        trial_name=trial_name,
        pose_data=pose_dict,
        fs=fs,
        seg_start=seg_start,
        seg_end=seg_end,
    )

    per_seg_vars = [vars_for_seg]
    per_seg_summary = [summary_for_seg]

    seg_names = [trial_name]

    out_dir = trial_dir / "pose_3d" / "kinematics"

    norm_sheets = resample_to_phase(
        per_trial_data=per_seg_vars,
        trial_names=seg_names,
        fs=fs,
        n_target=n_target,
    )

    norm_path = write_excel(
        out_dir=out_dir,
        sheets=norm_sheets,
        filename="mmc_kinematics_norm.xlsx",
    )

    raw_sheets = build_raw_sheets(
        per_trial_data=per_seg_vars,
        trial_names=seg_names,
    )

    summary_df = build_summary_sheet(
        per_trial_summary=per_seg_summary,
        trial_names=seg_names,
    )

    json_path = write_results_json(
        out_dir=out_dir,
        sheets=norm_sheets,
        summary_df=summary_df,
        filename="mmc_kinematics_norm.json",
    )
    logging.info(f"wrote {json_path}")

    raw_sheets["Summary"] = summary_df

    raw_path = write_excel(
        out_dir=out_dir,
        sheets=raw_sheets,
        filename="mmc_kinematics_raw.xlsx",
    )

    logging.info(f"✅ wrote {norm_path}")
    logging.info(f"✅ wrote {raw_path}")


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
        help=(
            "Which hand performed the task. Overrides inference from the "
            "trial folder name."
        ),
    )

    return parser.parse_args()


def main(args=None):
    if args is None:
        args = parse_args_cli()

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