#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
PoseFormerV2 batch runner for single-camera 2D pose output.

Inputs expected:

    data/
        drink_l_03/
            video/
                cam1_video.mp4
            pose_2d/
                cam1_video_000000.json
                cam1_video_000001.json
                    ...

Outputs:

    data/
        drink_l_03/
            pose_3d/
                pose_3d_raw.json
                pose_3d.json
                pose_3d_vid.mp4
                debug_frame0_labeled.png
"""

import os
import sys
import argparse
from pathlib import Path

# =============================================================================
# Project paths and import setup
# =============================================================================

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
POSE3D_REQ_ROOT = PROJECT_ROOT / "functions" / "pose_3d_req"

for p in [PROJECT_ROOT, POSE3D_REQ_ROOT]:
    p = str(p)
    if p not in sys.path:
        sys.path.insert(0, p)


# =============================================================================
# Ensure this script runs in the PoseFormer Python 3.9 environment
# =============================================================================

# REQUIRED_PYTHON = PROJECT_ROOT / ".venvs" / "poseformer_py39" / "Scripts" / "python.exe"

def _default_poseformer_python() -> Path:
    """Platform-appropriate default path to the PoseFormer venv interpreter."""
    if os.name == "nt":  # Windows
        return PROJECT_ROOT / ".venvs" / "poseformer_py39" / "Scripts" / "python.exe"
    return PROJECT_ROOT / ".venvs" / "poseformer_py39" / "bin" / "python"

# Allow the container (or any caller) to override via env var; else use default.
REQUIRED_PYTHON = Path(
    os.environ.get("POSEFORMER_PYTHON", str(_default_poseformer_python()))
)


def ensure_poseformer_venv() -> None:
    """
    If this script is accidentally launched from the wrong Python environment,
    re-launch it using the PoseFormer Python 3.9 environment.

    This must run before importing torch, cv2, scipy, numpy, etc.
    """
    current_python = Path(sys.executable).resolve()
    required_python = REQUIRED_PYTHON.resolve()

    if current_python == required_python:
        return

    if not required_python.is_file():
        raise FileNotFoundError(
            "PoseFormer Python interpreter not found:\n"
            f"{required_python}\n\n"
            "Expected environment:\n"
            "analysis_demo/.venvs/poseformer_py39"
        )

    print("")
    print("[INFO] Wrong Python environment detected.")
    print(f"Current Python:  {current_python}")
    print(f"Required Python: {required_python}")
    print("[INFO] Re-launching this script with the PoseFormer environment...")
    print("")

    import subprocess

    result = subprocess.run(
        [str(required_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        cwd=str(PROJECT_ROOT),
    )

    sys.exit(result.returncode)


ensure_poseformer_venv()


# =============================================================================
# Standard imports
# =============================================================================

import json
import glob
from types import SimpleNamespace


# =============================================================================
# Third-party imports
# =============================================================================

import numpy as np
from tqdm import tqdm

import torch
import cv2

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from scipy.signal import butter, sosfiltfilt


# =============================================================================
# Project imports
# =============================================================================

from functions.pose_3d_req.common.camera import normalize_screen_coordinates
from functions.pose_3d_req.common.model_poseformer import PoseTransformerV2

# =============================================================================
# User settings
# =============================================================================

DATA_DIR = PROJECT_ROOT / "data"

VIDEO_REL_PATH = Path("video") / "cam1_video.mp4"
POSE2D_JSON_FOLDER_SUFFIX = "_json"

CHECKPOINT_FILE = "27_243_45.2.bin"
CHECKPOINT_PATH = POSE3D_REQ_ROOT / "checkpoint" / CHECKPOINT_FILE

# Use "auto" to read FPS from the video.
# Use 30.0 to force 30 Hz.
FPS_2D = "auto"

LOW_PASS_HZ = 3.0

# No timestamps.csv now, so crop is applied by converting ms to frame number.
# Set to 1700.0 if you still want to skip the first 1.7 seconds.
CROP_START_MS = 0.0
END_MARGIN_MS = 0.0

# Always rerun PoseFormer and overwrite any existing output, so results are
# regenerated fresh on every run regardless of previous runs.
SKIP_IF_OUTPUT_EXISTS = False
DO_LR_SWAP_FOR_VIS = True
FORCE_CPU = True


# =============================================================================
# Skeleton definition
# =============================================================================

VALID_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}

JOINT_NAMES_17 = [
    "hip_centre",
    "rhip", "rknee", "rankle",
    "lhip", "lknee", "lankle",
    "mid_spine",
    "thorax",
    "neck",
    "head",
    "lshoulder", "lelbow", "lwrist",
    "rshoulder", "relbow", "rwrist",
]

EDGES_17 = [
    (0, 1), (1, 2), (2, 3),
    (0, 4), (4, 5), (5, 6),
    (0, 7), (7, 8), (8, 9), (9, 10),
    (8, 11), (11, 12), (12, 13),
    (8, 14), (14, 15), (15, 16),
]

JOINTS_LEFT = [4, 5, 6, 11, 12, 13]
JOINTS_RIGHT = [1, 2, 3, 14, 15, 16]


# =============================================================================
# Output helpers
# =============================================================================

def poseformer_out_dir(trial_dir: str) -> str:
    return os.path.join(trial_dir, "pose_3d")


def poseformer_outputs_exist(trial_dir: str) -> bool:
    out_dir = poseformer_out_dir(trial_dir)

    if not os.path.isdir(out_dir):
        return False

    expected_files = [
        "pose_3d_raw.json",
        "pose_3d.json",
    ]

    return any(
        os.path.isfile(os.path.join(out_dir, fname))
        for fname in expected_files
    )


# =============================================================================
# Plotting / animation
# =============================================================================

def plot_first_frame_debug(out_3d: np.ndarray, save_path: str):
    """
    Save labelled 3D plot for frame 0.
    """
    if out_3d.ndim != 3 or out_3d.shape[1:] != (17, 3):
        raise ValueError(f"Expected out_3d shape (T,17,3), got {out_3d.shape}")

    pts = out_3d[0].astype(float)
    xyz = pts[:, [0, 2, 1]]

    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, projection="3d")

    ax.set_title("Frame 0 PoseFormerV2 output")

    ax.scatter(xyz[:, 0], xyz[:, 1], xyz[:, 2])

    for a, b in EDGES_17:
        seg = xyz[[a, b]]
        ax.plot(seg[:, 0], seg[:, 1], seg[:, 2])

    for j, name in enumerate(JOINT_NAMES_17):
        ax.text(
            xyz[j, 0],
            xyz[j, 1],
            xyz[j, 2],
            f"{j}:{name}",
            fontsize=8,
        )

    ax.set_xlabel("X")
    ax.set_ylabel("Z")
    ax.set_zlabel("Y")

    mins = xyz.min(axis=0)
    maxs = xyz.max(axis=0)
    centre = (mins + maxs) / 2.0
    radius = max((maxs - mins).max() / 2.0, 1.0)

    ax.set_xlim(centre[0] - radius, centre[0] + radius)
    ax.set_ylim(centre[1] - radius, centre[1] + radius)
    ax.set_zlim(centre[2] - radius, centre[2] + radius)

    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def animate_poses3d(
    poses_3d: np.ndarray,
    edges,
    out_path: str,
    fps: float,
    flip_z: bool = False,
    annotate: bool = False,
    dpi: int = 150,
):
    """
    Save a simple 3D pose animation as mp4.
    """
    poses = np.asarray(poses_3d)

    if poses.ndim != 3:
        raise ValueError(f"poses_3d must be (T,N,3), got {poses.shape}")

    if poses.shape[-1] == 3:
        poses_xyz = poses.astype(float)
    elif poses.shape[1] == 3:
        poses_xyz = np.transpose(poses, (0, 2, 1)).astype(float)
    else:
        raise ValueError(f"poses_3d must be (T,N,3) or (T,3,N), got {poses.shape}")

    if flip_z:
        poses_xyz[..., 2] *= -1.0

    poses_xyz = poses_xyz[..., [0, 2, 1]]

    finite = np.isfinite(poses_xyz).all(axis=-1)
    pts = poses_xyz[finite]

    if pts.size:
        centre = pts.mean(axis=0)
        radius = max(np.ptp(pts, axis=0).max() * 0.6, 1e-6)
    else:
        centre = np.zeros(3)
        radius = 1.0

    fig = plt.figure(figsize=(7, 7), dpi=dpi)
    ax = fig.add_subplot(111, projection="3d")

    ax.set_title("3D Pose Animation")
    ax.set_xlabel("X")
    ax.set_ylabel("Z")
    ax.set_zlabel("Y")

    ax.set_xlim(centre[0] - radius, centre[0] + radius)
    ax.set_ylim(centre[1] - radius, centre[1] + radius)
    ax.set_zlim(centre[2] - radius, centre[2] + radius)

    lines = [ax.plot([], [], [])[0] for _ in edges]
    scatter = ax.scatter([], [], [])

    texts = []
    if annotate:
        texts = [ax.text(0, 0, 0, "", fontsize=8) for _ in range(poses_xyz.shape[1])]

    def draw_frame(t):
        xyz = poses_xyz[t]

        for ln, (i, j) in zip(lines, edges):
            seg = xyz[[i, j]]
            ln.set_data(seg[:, 0], seg[:, 1])
            ln.set_3d_properties(seg[:, 2])

        scatter._offsets3d = (xyz[:, 0], xyz[:, 1], xyz[:, 2])

        if annotate:
            for k, txt in enumerate(texts):
                x, y, z = xyz[k]
                txt.set_position((x, y))
                txt.set_3d_properties(z, zdir="z")
                txt.set_text(str(k))

        return (*lines, scatter, *texts)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()

    writer = cv2.VideoWriter(
        out_path,
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (w, h),
    )

    def grab_frame_bgr():
        fig.canvas.draw()
        buf = np.frombuffer(fig.canvas.tostring_rgb(), dtype=np.uint8)
        return buf.reshape(h, w, 3)[:, :, ::-1]

    for t in range(poses_xyz.shape[0]):
        draw_frame(t)
        writer.write(grab_frame_bgr())

    writer.release()
    plt.close(fig)


# =============================================================================
# Timestamp / filtering helpers
# =============================================================================

def _interp_nans_1d(x: np.ndarray) -> np.ndarray:
    x = x.astype(float, copy=True)

    n = x.shape[0]
    idx = np.arange(n)
    mask = np.isfinite(x)

    if mask.all() or (~mask).all():
        return x

    x[~mask] = np.interp(idx[~mask], idx[mask], x[mask])

    return x


def butterworth_lowpass_2d_positions(
    kps_2d: np.ndarray,
    fs: float,
    cutoff_hz: float = 3.0,
    order: int = 4,
    treat_zeros_as_missing: bool = True,
) -> np.ndarray:
    """
    kps_2d shape:
        (T, J, 2)
    """
    kps = np.asarray(kps_2d, dtype=float)

    if kps.ndim != 3 or kps.shape[-1] != 2:
        raise ValueError(f"Expected shape (T,J,2), got {kps.shape}")

    T, J, _ = kps.shape

    missing = np.zeros((T, J), dtype=bool)

    if treat_zeros_as_missing:
        missing = (kps[..., 0] == 0) & (kps[..., 1] == 0)
        kps = kps.copy()
        kps[missing] = np.nan

    flat = kps.reshape(T, -1)

    for col in range(flat.shape[1]):
        flat[:, col] = _interp_nans_1d(flat[:, col])

    nyq = 0.5 * fs
    wn = cutoff_hz / nyq

    if not (0 < wn < 1):
        raise ValueError(f"Bad cutoff_hz={cutoff_hz}, fs={fs}, nyq={nyq}")

    sos = butter(order, wn, btype="low", output="sos")
    flat_f = sosfiltfilt(sos, flat, axis=0)

    out = flat_f.reshape(T, J, 2)

    if treat_zeros_as_missing:
        out = out.copy()
        out[missing] = 0.0

    return out


# =============================================================================
# 2D OpenPose JSON import and H36M-17 mapping
# =============================================================================

def read_openpose_body_any_xyc(json_path: str) -> np.ndarray:
    """
    Read pose_keypoints_2d from OpenPose-style JSON.

    Returns:
        (K, 3), where columns are x, y, confidence.
    """
    with open(json_path, "r") as f:
        data = json.load(f)

    people = data.get("people", [])

    if not people:
        return np.zeros((25, 3), dtype=np.float32)

    flat = np.asarray(
        people[0].get("pose_keypoints_2d", []),
        dtype=np.float32,
    )

    if flat.size == 0 or flat.size % 3 != 0:
        return np.zeros((25, 3), dtype=np.float32)

    return flat.reshape((-1, 3))


def to_h36m17_from_openpose_standard_lr(kps_xyc: np.ndarray) -> np.ndarray:
    """
    Map OpenPose-style body keypoints to the 17-joint input expected by PoseFormer.

    This assumes the same index convention you used previously:
        0 nose
        5 right shoulder-ish / one side shoulder
        6 other shoulder
        7 elbow
        8 elbow
        9 wrist
        10 wrist
        11 hip
        12 hip
        13 knee
        14 knee
        15 ankle
        16 ankle

    It is compatible with your existing working version.
    """
    def safe_xy(i: int) -> np.ndarray:
        if i < kps_xyc.shape[0]:
            return kps_xyc[i, :2]
        return np.zeros((2,), dtype=np.float32)

    hip_centre = (safe_xy(11) + safe_xy(12)) / 2.0
    mid_shoulder = (safe_xy(5) + safe_xy(6)) / 2.0
    mid_spine = (hip_centre + mid_shoulder) / 2.0
    head_bottom = mid_shoulder

    pose17 = np.asarray(
        [
            hip_centre,
            safe_xy(11),
            safe_xy(13),
            safe_xy(15),
            safe_xy(12),
            safe_xy(14),
            safe_xy(16),
            mid_spine,
            mid_shoulder,
            head_bottom,
            safe_xy(0),
            safe_xy(6),
            safe_xy(8),
            safe_xy(10),
            safe_xy(5),
            safe_xy(7),
            safe_xy(9),
        ],
        dtype=np.float32,
    )

    return pose17


def swap_lr_17(pose17: np.ndarray) -> np.ndarray:
    """
    Swap left/right joints in (...,17,C).
    """
    p = np.array(pose17, copy=True)

    swap_pairs = [
        (1, 4),
        (2, 5),
        (3, 6),
        (11, 14),
        (12, 15),
        (13, 16),
    ]

    for a, b in swap_pairs:
        p[..., [a, b], :] = p[..., [b, a], :]

    return p


# =============================================================================
# PoseFormer windowing
# =============================================================================

def make_windows(seq_TJ2: np.ndarray, center_idx: int, window: int) -> np.ndarray:
    """
    Return one centred temporal window.

    Input:
        seq_TJ2 shape (T,J,2)

    Output:
        window shape (window,J,2)
    """
    T, J, _ = seq_TJ2.shape

    pad = (window - 1) // 2

    start = max(0, center_idx - pad)
    end = min(T - 1, center_idx + pad)

    win = seq_TJ2[start:end + 1]

    left_pad = pad - center_idx if center_idx < pad else 0
    right_pad = center_idx + pad - (T - 1) if center_idx > (T - 1 - pad) else 0

    if left_pad > 0 or right_pad > 0:
        win = np.pad(
            win,
            ((left_pad, right_pad), (0, 0), (0, 0)),
            mode="edge",
        )

    return win


def natural_sort_key_local(s):
    """
    Natural sort key so names like trial2 come before trial10.
    Avoids importing functions.common, which requires toml.
    """
    import re

    return [
        int(text) if text.isdigit() else text.lower()
        for text in re.split(r"(\d+)", str(s))
    ]


# =============================================================================
# File helpers
# =============================================================================
def find_trial_dirs(data_dir: Path) -> list[Path]:
    """
    Find trial folders inside data_dir.

    Expected structure:

        data/
            drink_l_03/
                video/
                    cam1_video.mp4
            elbow_rom_l_02/
                video/
                    cam1_video.mp4
    """
    data_dir = Path(data_dir).resolve()

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory does not exist:\n{data_dir}")

    trial_dirs = []

    for p in sorted(data_dir.iterdir(), key=lambda x: natural_sort_key_local(x.name)):
        if not p.is_dir():
            continue

        video_path = p / VIDEO_REL_PATH

        if video_path.is_file():
            trial_dirs.append(p)

    if len(trial_dirs) == 0:
        raise FileNotFoundError(
            f"No trial folders containing {VIDEO_REL_PATH} were found in:\n{data_dir}"
        )

    return trial_dirs


def get_video_info(video_path: str) -> tuple[int, int, float, int]:
    """
    Returns:
        width, height, fps, total_frames
    """
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Could not open video:\n{video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    cap.release()

    if fps <= 0:
        fps = 30.0

    return width, height, fps, total_frames


def get_pose_json_files_for_video(trial_dir: str, video_path: str) -> list[str]:
    """
    The 2D script saves JSONs directly into:

        trial_dir/pose_2d/*.json

    For video/cam1_video.mp4, JSONs are named:

        cam1_video_000000.json
        cam1_video_000001.json
        ...
    """
    video_stem = Path(video_path).stem

    pose_json_dir = os.path.join(trial_dir, "pose_2d")

    if not os.path.isdir(pose_json_dir):
        raise FileNotFoundError(f"Missing pose JSON folder:\n{pose_json_dir}")

    pose_files = sorted(
        glob.glob(os.path.join(pose_json_dir, f"{video_stem}_*.json"))
    )

    if not pose_files:
        raise FileNotFoundError(
            f"No JSON files matching {video_stem}_*.json found in:\n{pose_json_dir}"
        )

    return pose_files


# =============================================================================
# Model loading
# =============================================================================

def load_poseformer_model(device: torch.device) -> tuple[PoseTransformerV2, int]:
    """
    Load the PoseFormerV2 model and checkpoint.

    Checkpoint expected:
        checkpoint/27_243_45.2.bin
    """
    if not os.path.isfile(CHECKPOINT_PATH):
        raise FileNotFoundError(f"Checkpoint not found:\n{CHECKPOINT_PATH}")

    receptive_field = 243
    kept = 27

    args = SimpleNamespace()
    args.embed_dim_ratio = 32
    args.depth = 4
    args.number_of_kept_frames = kept
    args.number_of_kept_coeffs = kept

    model = PoseTransformerV2(
        num_frame=receptive_field,
        num_joints=17,
        in_chans=2,
        num_heads=8,
        mlp_ratio=2.0,
        qkv_bias=True,
        drop_path_rate=0.0,
        args=args,
    ).to(device)

    model.eval()

    print(f"[INFO] Loading checkpoint:\n{CHECKPOINT_PATH}")

    checkpoint = torch.load(CHECKPOINT_PATH, map_location="cpu")

    if isinstance(checkpoint, dict) and "model_pos" in checkpoint:
        state = checkpoint["model_pos"]
    else:
        state = checkpoint

    if any(k.startswith("module.") for k in state.keys()):
        state = {
            k.replace("module.", "", 1): v
            for k, v in state.items()
        }

    model.load_state_dict(state, strict=True)

    print("[OK] Checkpoint loaded")

    return model, receptive_field


# =============================================================================
# Per-camera processing
# =============================================================================

def process_trial_single_view(
    model: PoseTransformerV2,
    device: torch.device,
    trial_dir: str,
    video_path: str,
    receptive_field: int,
    fps_2d=30.0,
    low_pass_hz: float = 3.0,
    crop_start_ms: float = 0.0,
    end_margin_ms: float = 0.0,
    do_lr_swap_for_vis: bool = True,
    skip_if_output_exists: bool = True,
):
    """
    Run PoseFormerV2 for one trial using one 2D pose JSON sequence.

    Expected input:

        trial_dir/
            video/
                cam1_video.mp4
            pose_2d/
                cam1_video_json/
                    cam1_video_000000.json
                    ...

    Output:

        trial_dir/
            pose_3d/
                cam1_video/
                    pose_3d_raw.json
                    pose_3d.json
                    pose_3d_vid.mp4
                    debug_frame0_labeled.png
    """
    trial_dir = str(Path(trial_dir).resolve())
    video_path = str(Path(video_path).resolve())

    view_name = Path(video_path).stem

    if skip_if_output_exists and poseformer_outputs_exist(trial_dir):
        print(f"[SKIP] {Path(trial_dir).name}: existing PoseFormer output found")
        return

    pose_files = get_pose_json_files_for_video(trial_dir, video_path)

    img_w, img_h, video_fps, total_video_frames = get_video_info(video_path)

    if fps_2d == "auto":
        fps = float(video_fps)
    else:
        fps = float(fps_2d)

    print("")
    print(f"[INFO] Processing trial: {Path(trial_dir).name}")
    print(f"       View/video:     {view_name}")
    print(f"       Video:          {video_path}")
    print(f"       2D JSON frames: {len(pose_files)}")
    print(f"       Video frames:   {total_video_frames}")
    print(f"       Video size:     {img_w} x {img_h}")
    print(f"       FPS used:       {fps}")

    out_dir = poseformer_out_dir(trial_dir)
    os.makedirs(out_dir, exist_ok=True)

    out_json_raw = os.path.join(out_dir, "pose_3d_raw.json")
    out_json_vis = os.path.join(out_dir, "pose_3d.json")

    # -------------------------------------------------------------------------
    # Load 2D keypoints and convert to H36M-17
    # -------------------------------------------------------------------------

    seq = []

    for json_file in pose_files:
        kps_xyc = read_openpose_body_any_xyc(json_file)
        pose17 = to_h36m17_from_openpose_standard_lr(kps_xyc)
        seq.append(pose17)

    seq = np.stack(seq, axis=0)  # (T,17,2)

    # -------------------------------------------------------------------------
    # Crop using frame numbers rather than timestamps.csv
    # -------------------------------------------------------------------------

    start_frame = int(round((float(crop_start_ms) / 1000.0) * fps))
    end_margin_frames = int(round((float(end_margin_ms) / 1000.0) * fps))

    start_frame = max(0, start_frame)

    if end_margin_frames > 0:
        end_frame = max(start_frame + 1, seq.shape[0] - end_margin_frames)
    else:
        end_frame = seq.shape[0]

    seq = seq[start_frame:end_frame]

    if seq.shape[0] < 10:
        raise RuntimeError(
            f"Too few frames after cropping for {Path(trial_dir).name}: "
            f"T={seq.shape[0]}, start_frame={start_frame}, end_frame={end_frame}"
        )

    # -------------------------------------------------------------------------
    # Filter 2D keypoints
    # -------------------------------------------------------------------------

    seq = butterworth_lowpass_2d_positions(
        seq,
        fs=fps,
        cutoff_hz=low_pass_hz,
        order=4,
        treat_zeros_as_missing=True,
    )

    # -------------------------------------------------------------------------
    # Normalize 2D coordinates for PoseFormer
    # -------------------------------------------------------------------------

    seq_norm = normalize_screen_coordinates(seq, w=img_w, h=img_h)

    # -------------------------------------------------------------------------
    # PoseFormer inference
    # -------------------------------------------------------------------------

    out_3d = []

    for i in tqdm(range(seq_norm.shape[0]), desc=f"PoseFormer {Path(trial_dir).name}"):
        win = make_windows(seq_norm, i, receptive_field)

        # Test-time horizontal flip augmentation
        win_flip = win.copy()
        win_flip[:, :, 0] *= -1
        win_flip[:, JOINTS_LEFT + JOINTS_RIGHT] = win_flip[:, JOINTS_RIGHT + JOINTS_LEFT]

        x0 = torch.from_numpy(win.astype(np.float32)).unsqueeze(0).to(device)
        x1 = torch.from_numpy(win_flip.astype(np.float32)).unsqueeze(0).to(device)

        with torch.no_grad():
            y0 = model(x0)
            y1 = model(x1)

        # Undo flip
        y1[..., 0] *= -1
        y1[:, :, JOINTS_LEFT + JOINTS_RIGHT, :] = y1[:, :, JOINTS_RIGHT + JOINTS_LEFT, :]

        post = ((y0 + y1) / 2.0)[0, 0].cpu().numpy()

        # Keep your existing orientation convention
        post[:, 1] *= -1
        post[:, 2] *= -1

        out_3d.append(post)

    out_3d = np.stack(out_3d, axis=0)  # (T,17,3)

    # -------------------------------------------------------------------------
    # Save outputs
    # -------------------------------------------------------------------------

    with open(out_json_raw, "w") as f:
        json.dump(out_3d.tolist(), f)

    if do_lr_swap_for_vis:
        out_vis = swap_lr_17(out_3d)
    else:
        out_vis = out_3d

    with open(out_json_vis, "w") as f:
        json.dump(out_vis.tolist(), f)

    print(f"[OK] saved PoseFormer outputs to:\n{out_dir}")




def resolve_project_path(path_like) -> Path:
    """
    Resolve either an absolute path or a path relative to PROJECT_ROOT.
    """
    p = Path(path_like)

    if not p.is_absolute():
        p = PROJECT_ROOT / p

    return p.resolve()


def parse_args():
    parser = argparse.ArgumentParser(
        description="PoseFormerV2 batch runner for one-camera 2D pose output"
    )

    parser.add_argument(
        "--data_dir",
        default=r"data",
        help="Folder containing trial folders. Can be absolute or relative to project root.",
    )

    parser.add_argument(
        "--video_rel_path",
        default=str(VIDEO_REL_PATH),
        help="Video path relative to each trial folder. Default: video/cam1_video.mp4",
    )

    parser.add_argument(
        "--force_cpu",
        action="store_true",
        default=FORCE_CPU,
        help="Force CPU inference.",
    )

    return parser.parse_args()


def main(args=None):
    global VIDEO_REL_PATH

    if args is None:
        args = parse_args()

    data_dir = resolve_project_path(args.data_dir)
    VIDEO_REL_PATH = Path(args.video_rel_path)

    if bool(args.force_cpu):
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        device = torch.device("cpu")
    else:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    print("")
    print("[PoseFormerV2 batch runner - single camera view]")
    print(f"Project root:    {PROJECT_ROOT}")
    print(f"Data dir:        {data_dir}")
    print(f"Video rel path:  {VIDEO_REL_PATH}")
    print(f"Device:          {device}")
    print("")

    if not data_dir.is_dir():
        raise FileNotFoundError(f"data_dir does not exist:\n{data_dir}")

    trial_dirs = find_trial_dirs(data_dir)

    print(f"[INFO] Found {len(trial_dirs)} trial folder(s):")
    for trial_dir in trial_dirs:
        print(f"       - {trial_dir}")

    model, receptive_field = load_poseformer_model(device)

    for trial_idx in range(len(trial_dirs)):
        trial_dir = trial_dirs[trial_idx]
        video_path = trial_dir / VIDEO_REL_PATH

        print("")
        print("=" * 80)
        print(f"Trial {trial_idx + 1}/{len(trial_dirs)}: {trial_dir.name}")
        print("=" * 80)

        try:
            process_trial_single_view(
                model=model,
                device=device,
                trial_dir=str(trial_dir),
                video_path=str(video_path),
                receptive_field=receptive_field,
                fps_2d=FPS_2D,
                low_pass_hz=LOW_PASS_HZ,
                crop_start_ms=CROP_START_MS,
                end_margin_ms=END_MARGIN_MS,
                do_lr_swap_for_vis=DO_LR_SWAP_FOR_VIS,
                skip_if_output_exists=SKIP_IF_OUTPUT_EXISTS,
            )

        except Exception as e:
            print(f"[ERROR] {trial_dir.name}: {e}")

    print("")
    print("[DONE] PoseFormerV2 complete.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main()

    else:
        class Args:
            data_dir = r"data"
            video_rel_path = r"video\cam1_video.mp4"
            force_cpu = FORCE_CPU

        main(Args())