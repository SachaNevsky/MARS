#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pose2Sim 2D pose-only script

What this script does
---------------------
- Loads pose settings from Config.toml.
- Forces project_dir to a single trial folder.
- Processes each camera folder inside:

    <trial_dir>/rgb/cam0
    <trial_dir>/rgb/cam1

- Saves OpenPose-style 2D pose JSONs to:

    <trial_dir>/pose_2d/cam0_json
    <trial_dir>/pose_2d/cam1_json

- Optionally saves annotated videos/images depending on Config.toml.

"""

from __future__ import annotations

# -------------------------------------------------------------------------
# Make sure imports resolve correctly when this script is inside Pose2Sim
# -------------------------------------------------------------------------

import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# -------------------------------------------------------------------------
# Standard imports
# -------------------------------------------------------------------------

import ast
import glob
import json
import logging
import argparse
from functools import partial
from typing import Tuple

import cv2
from tqdm import tqdm
from anytree.importer import DictImporter


# -------------------------------------------------------------------------
# Pose2Sim / RTMLib imports
# -------------------------------------------------------------------------

from functions.pose2sim_core import read_config_files
from functions.common import (
    natural_sort_key,
    sort_people_sports2d,
    colors,
    thickness,
    draw_bounding_box,
    draw_keypts,
    draw_skel,
)
from functions.skeletons import *

from rtmlib import (
    PoseTracker,
    BodyWithFeet,
    Wholebody,
    Body,
    Hand,
    Custom,
    draw_skeleton,
)


# -------------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------------
VIDEO_EXTENSIONS = [".mp4", ".mov", ".avi", ".mkv", ".m4v"]


def find_single_video_file(trial_dir: Path, video_file=None) -> Path:
    """
    Find the video file for one trial directory.

    Default expected structure:

        trial_dir/
            video/
                cam1_video.mp4
    """
    trial_dir = Path(trial_dir).resolve()

    if video_file is not None:
        p = Path(video_file)

        if not p.is_absolute():
            p = trial_dir / p

        p = p.resolve()

        if not p.is_file():
            raise FileNotFoundError(f"Video file does not exist:\n{p}")

        return p

    preferred_video = trial_dir / "video" / "cam1_video.mp4"

    if preferred_video.is_file():
        return preferred_video.resolve()

    raise FileNotFoundError(
        f"Could not find expected video:\n{preferred_video}"
    )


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

    Returns only folders that contain video/cam1_video.mp4.
    """
    data_dir = Path(data_dir).resolve()

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory does not exist:\n{data_dir}")

    trial_dirs = []

    for p in sorted(data_dir.iterdir(), key=lambda x: natural_sort_key(x.name)):
        if not p.is_dir():
            continue

        video_path = p / "video" / "cam1_video.mp4"

        if video_path.is_file():
            trial_dirs.append(p)

    if len(trial_dirs) == 0:
        raise FileNotFoundError(
            f"No trial folders containing video/cam1_video.mp4 were found in:\n{data_dir}"
        )

    return trial_dirs


def normalise_extension(ext: str) -> str:
    """
    Accepts 'png' or '.png' and returns '.png'.
    """
    ext = str(ext).strip()
    if not ext.startswith("."):
        ext = "." + ext
    return ext


def parse_save_options(save_video_setting):
    """
    Config.toml may contain:
        save_video = "none"
        save_video = "to_video"
        save_video = "to_images"
        save_video = ["to_video", "to_images"]

    Returns:
        save_video, save_images
    """
    if save_video_setting is None:
        return False, False

    if isinstance(save_video_setting, str):
        return "to_video" in save_video_setting, "to_images" in save_video_setting

    if isinstance(save_video_setting, list):
        return "to_video" in save_video_setting, "to_images" in save_video_setting

    return False, False


def trial_has_existing_pose(trial_dir: Path) -> bool:
    """
    Returns True if any JSON file already exists under trial_dir/pose/.
    """
    pose_dir = trial_dir / "pose_2d"

    if not pose_dir.is_dir():
        return False

    for _ in pose_dir.rglob("*.json"):
        return True

    return False


def setup_backend_device(backend: str = "auto", device: str = "auto") -> Tuple[str, str]:
    """
    Choose backend/device.

    If both are explicitly set in Config.toml, use them.
    Otherwise try CUDA first, then fall back to OpenVINO CPU.
    """
    backend = str(backend).lower()
    device = str(device).lower()

    if backend != "auto" and device != "auto":
        return backend, device

    try:
        import torch
        import onnxruntime as ort

        providers = set(ort.get_available_providers())

        if torch.cuda.is_available() and "CUDAExecutionProvider" in providers:
            logging.info("Using ONNXRuntime + CUDA.")
            return "onnxruntime", "cuda"

        if torch.cuda.is_available() and "ROCMExecutionProvider" in providers:
            logging.info("Using ONNXRuntime + ROCm.")
            return "onnxruntime", "rocm"

    except Exception:
        pass

    try:
        import onnxruntime as ort

        providers = set(ort.get_available_providers())

        if {"MPSExecutionProvider", "CoreMLExecutionProvider"} & providers:
            logging.info("Using ONNXRuntime + MPS/CoreML.")
            return "onnxruntime", "mps"

    except Exception:
        pass

    logging.info("Using OpenVINO + CPU.")
    return "openvino", "cpu"


def setup_pose_tracker(
    model_class,
    det_frequency: int,
    mode,
    backend: str,
    device: str,
) -> PoseTracker:
    backend, device = setup_backend_device(backend=backend, device=device)

    return PoseTracker(
        model_class,
        det_frequency=det_frequency,
        mode=mode,
        backend=backend,
        device=device,
        tracking=False,
        to_openpose=False,
    )


def save_to_openpose(json_file_path: str, keypoints, scores) -> None:
    """
    Save RTMLib keypoints to OpenPose-style JSON.
    """
    people = []

    for i in range(len(keypoints)):
        flat = []

        for kp, sc in zip(keypoints[i], scores[i]):
            x = kp[0].item() if hasattr(kp[0], "item") else float(kp[0])
            y = kp[1].item() if hasattr(kp[1], "item") else float(kp[1])
            c = sc.item() if hasattr(sc, "item") else float(sc)

            flat.extend([x, y, c])

        people.append(
            {
                "person_id": [-1],
                "pose_keypoints_2d": flat,
                "face_keypoints_2d": [],
                "hand_left_keypoints_2d": [],
                "hand_right_keypoints_2d": [],
                "pose_keypoints_3d": [],
                "face_keypoints_3d": [],
                "hand_left_keypoints_3d": [],
                "hand_right_keypoints_3d": [],
            }
        )

    out_dir = os.path.dirname(os.path.abspath(json_file_path))
    os.makedirs(out_dir, exist_ok=True)

    with open(json_file_path, "w") as f:
        json.dump({"version": 1.3, "people": people}, f)


def select_model_from_config(config_dict: dict):
    """
    Convert Config.toml pose_model setting into RTMLib model class and
    Pose2Sim skeleton object.
    """
    pose_model_name = config_dict["pose"]["pose_model"]

    if pose_model_name.upper() in ("HALPE_26", "BODY_WITH_FEET"):
        model_name = "HALPE_26"
        model_class = BodyWithFeet
        logging.info("Using HALPE_26 / Body_with_feet.")

    elif pose_model_name.upper() in ("COCO_133", "WHOLE_BODY", "WHOLE_BODY_WRIST"):
        model_name = "COCO_133"
        model_class = Wholebody
        logging.info("Using COCO_133 / Whole_body.")

    elif pose_model_name.upper() in ("COCO_17", "BODY"):
        model_name = "COCO_17"
        model_class = Body
        logging.info("Using COCO_17 / Body.")

    elif pose_model_name.upper() == "HAND":
        model_name = "HAND_21"
        model_class = Hand
        logging.info("Using HAND_21.")

    else:
        model_name = pose_model_name.upper()
        model_class = None
        logging.info(f"Using custom model name: {model_name}")

    try:
        pose_model = eval(model_name)
    except Exception:
        try:
            pose_model = DictImporter().import_(config_dict.get("pose").get(pose_model_name))

            if getattr(pose_model, "id", None) == "None":
                pose_model.id = None

        except Exception as e:
            raise NameError(
                f"{pose_model_name} was not found in skeletons.py or Config.toml."
            ) from e

    return pose_model_name, pose_model, model_class


def parse_custom_mode_if_needed(config_dict: dict, model_class, backend: str, device: str):
    """
    Allows mode to be:
        'lightweight'
        'balanced'
        'performance'

    or a custom RTMLib model dictionary.
    """
    mode = config_dict["pose"]["mode"]

    if mode in ["lightweight", "balanced", "performance"] and model_class is not None:
        return mode, model_class

    try:
        if isinstance(mode, str):
            mode_dict = ast.literal_eval(mode)
        else:
            mode_dict = mode

        det_class = mode_dict.get("det_class")
        det = mode_dict.get("det_model")
        det_input_size = mode_dict.get("det_input_size")
        pose_class = mode_dict.get("pose_class")
        pose = mode_dict.get("pose_model")
        pose_input_size = mode_dict.get("pose_input_size")

        model_class = partial(
            Custom,
            det_class=det_class,
            det=det,
            det_input_size=det_input_size,
            pose_class=pose_class,
            pose=pose,
            pose_input_size=pose_input_size,
            backend=backend,
            device=device,
        )

        return mode_dict, model_class

    except Exception:
        logging.warning("Invalid custom mode. Falling back to mode='balanced'.")
        return "balanced", model_class


# -------------------------------------------------------------------------
# Image processing
# -------------------------------------------------------------------------

def process_images(
    image_folder_path: str,
    vid_img_extension: str,
    pose_tracker: PoseTracker,
    pose_model,
    output_format: str,
    fps: int,
    save_video: bool,
    save_images: bool,
    display_detection: bool,
    frame_range,
    multi_person: bool,
    tracking_mode: str,
) -> None:
    """
    Process one camera image folder, e.g.:

        trial/rgb/cam0
        trial/rgb/cam1
    """
    image_folder_path = os.path.abspath(image_folder_path)

    pose_dir = os.path.abspath(os.path.join(image_folder_path, "..", "..", "pose_2d"))
    os.makedirs(pose_dir, exist_ok=True)

    cam_name = os.path.basename(image_folder_path)

    json_output_dir = os.path.join(pose_dir, f"{cam_name}_json")
    output_video_path = os.path.join(pose_dir, f"{cam_name}_pose.mp4")
    img_output_dir = os.path.join(pose_dir, f"{cam_name}_img")

    image_files = sorted(
        glob.glob(os.path.join(image_folder_path, "*" + vid_img_extension)),
        key=natural_sort_key,
    )

    if not image_files:
        raise FileNotFoundError(
            f"No images with extension {vid_img_extension} found in:\n"
            f"{image_folder_path}"
        )

    if frame_range in ("all", "auto", [], None):
        start_f = 0
        end_f = len(image_files)
    else:
        start_f = int(frame_range[0])
        end_f = int(frame_range[1])
        start_f = max(0, start_f)
        end_f = min(len(image_files), end_f)

    out = None

    if save_video:
        first_frame = cv2.imread(image_files[start_f])

        if first_frame is None:
            raise RuntimeError(f"Could not read first image:\n{image_files[start_f]}")

        height, width = first_frame.shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))

    if display_detection:
        cv2.namedWindow(f"Pose Estimation {cam_name}", cv2.WINDOW_NORMAL)

    prev_keypoints = None

    selected_images = image_files[start_f:end_f]

    for rel_idx, image_file in enumerate(tqdm(selected_images, desc=f"Processing {cam_name}")):
        frame_idx = start_f + rel_idx

        frame = cv2.imread(image_file)

        if frame is None:
            raise RuntimeError(f"Could not read image:\n{image_file}")

        keypoints, scores = pose_tracker(frame)

        if multi_person and tracking_mode == "sports2d":
            if prev_keypoints is None:
                prev_keypoints = keypoints

            prev_keypoints, keypoints, scores = sort_people_sports2d(
                prev_keypoints,
                keypoints,
                scores=scores,
            )

        if "openpose" in output_format.lower():
            image_stem = os.path.splitext(os.path.basename(image_file))[0]
            json_file_path = os.path.join(
                json_output_dir,
                f"{image_stem}_{frame_idx:06d}.json",
            )

            save_to_openpose(json_file_path, keypoints, scores)

        if display_detection or save_video or save_images:
            try:
                img_show = frame.copy()
                img_show = draw_skeleton(img_show, keypoints, scores, kpt_thr=0.1)

            except Exception:
                valid_X = []
                valid_Y = []
                valid_scores = []

                for person_keypoints, person_scores in zip(keypoints, scores):
                    valid_X.append(person_keypoints[:, 0])
                    valid_Y.append(person_keypoints[:, 1])
                    valid_scores.append(person_scores)

                img_show = frame.copy()
                img_show = draw_bounding_box(
                    img_show,
                    valid_X,
                    valid_Y,
                    colors=colors,
                    fontSize=2,
                    thickness=thickness,
                )
                img_show = draw_keypts(
                    img_show,
                    valid_X,
                    valid_Y,
                    valid_scores,
                    cmap_str="RdYlGn",
                )
                img_show = draw_skel(
                    img_show,
                    valid_X,
                    valid_Y,
                    pose_model,
                )

            if display_detection:
                cv2.imshow(f"Pose Estimation {cam_name}", img_show)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            if save_video and out is not None:
                out.write(img_show)

            if save_images:
                os.makedirs(img_output_dir, exist_ok=True)

                image_stem = os.path.splitext(os.path.basename(image_file))[0]
                out_img = os.path.join(img_output_dir, f"{image_stem}_{frame_idx:06d}.png")

                cv2.imwrite(out_img, img_show)

    if out is not None:
        out.release()
        logging.info(f"Saved annotated video to: {output_video_path}")

    if save_images:
        logging.info(f"Saved annotated images to: {img_output_dir}")

    if display_detection:
        cv2.destroyAllWindows()


# -------------------------------------------------------------------------
# Video processing
# -------------------------------------------------------------------------

def process_video(
    video_path: str,
    participant_dir: str,
    pose_tracker: PoseTracker,
    pose_model,
    output_format: str,
    save_video: bool,
    save_images: bool,
    display_detection: bool,
    frame_range,
    multi_person: bool,
    tracking_mode: str,
) -> None:
    """
    Process one video file from within a participant directory.

    Outputs are saved to:

        participant_dir/pose_2d/<video_name>_json
        participant_dir/pose_2d/<video_name>_pose.mp4
        participant_dir/pose_2d/<video_name>_img

    This does not require timestamps.csv.
    """
    video_path = Path(video_path).resolve()
    participant_dir = Path(participant_dir).resolve()

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Could not open video:\n{video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)

    if fps is None or fps <= 0:
        fps = 30

    fps = float(fps)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    pose_dir = participant_dir / "pose_2d"
    pose_dir.mkdir(parents=True, exist_ok=True)

    base = video_path.stem

    # Save OpenPose JSONs directly into pose_2d, not pose_2d/<camera>_json.
    json_output_dir = pose_dir

    # Keep optional annotated outputs separate so they do not clutter the JSON sequence.
    output_video_path = pose_dir / f"{base}_pose.mp4"
    img_output_dir = pose_dir / f"{base}_img"

    if frame_range in ("all", "auto", [], None):
        start_f = 0
        end_f = total_frames
    else:
        start_f = int(frame_range[0])
        end_f = int(frame_range[1])
        start_f = max(0, start_f)
        end_f = min(total_frames, end_f)

    out = None

    if save_video:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))

    if display_detection:
        cv2.namedWindow(f"Pose Estimation {base}", cv2.WINDOW_NORMAL)

    cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)

    prev_keypoints = None

    with tqdm(total=end_f - start_f, desc=f"Processing {base}") as pbar:
        for frame_idx in range(start_f, end_f):
            ok, frame = cap.read()

            if not ok:
                break

            keypoints, scores = pose_tracker(frame)

            if multi_person and tracking_mode == "sports2d":
                if prev_keypoints is None:
                    prev_keypoints = keypoints

                prev_keypoints, keypoints, scores = sort_people_sports2d(
                    prev_keypoints,
                    keypoints,
                    scores=scores,
                )

            if "openpose" in output_format.lower():
                json_file_path = json_output_dir / f"{base}_{frame_idx:06d}.json"
                save_to_openpose(str(json_file_path), keypoints, scores)

            if display_detection or save_video or save_images:
                try:
                    img_show = frame.copy()
                    img_show = draw_skeleton(img_show, keypoints, scores, kpt_thr=0.1)

                except Exception:
                    valid_X = []
                    valid_Y = []
                    valid_scores = []

                    for person_keypoints, person_scores in zip(keypoints, scores):
                        valid_X.append(person_keypoints[:, 0])
                        valid_Y.append(person_scores)

                    img_show = frame.copy()
                    img_show = draw_bounding_box(
                        img_show,
                        valid_X,
                        valid_Y,
                        colors=colors,
                        fontSize=2,
                        thickness=thickness,
                    )
                    img_show = draw_keypts(
                        img_show,
                        valid_X,
                        valid_Y,
                        valid_scores,
                        cmap_str="RdYlGn",
                    )
                    img_show = draw_skel(
                        img_show,
                        valid_X,
                        valid_Y,
                        pose_model,
                    )

                if display_detection:
                    cv2.imshow(f"Pose Estimation {base}", img_show)

                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break

                if save_video and out is not None:
                    out.write(img_show)

                if save_images:
                    img_output_dir.mkdir(parents=True, exist_ok=True)
                    out_img = img_output_dir / f"{base}_{frame_idx:06d}.jpg"
                    cv2.imwrite(str(out_img), img_show)

            pbar.update(1)

    cap.release()

    if out is not None:
        out.release()
        logging.info(f"Saved annotated video to: {output_video_path}")

    if save_images:
        logging.info(f"Saved annotated images to: {img_output_dir}")

    if display_detection:
        cv2.destroyAllWindows()


# -------------------------------------------------------------------------
# Main pose estimation function
# -------------------------------------------------------------------------

def estimate_pose_for_trial(config_dict: dict) -> None:
    """
    Run 2D pose estimation for one trial folder.

    Expected structure:

        trial_dir/
            rgb/
                cam0/
                cam1/
            pose/
                cam0_json/
                cam1_json/
    """
    project_dir = Path(config_dict["project"]["project_dir"])
    rgb_dir = project_dir / "rgb"
    pose_dir = project_dir / "pose_2d"

    if not rgb_dir.is_dir():
        raise FileNotFoundError(f"Could not find rgb folder:\n{rgb_dir}")

    frame_range = config_dict["project"].get("frame_range", "all")
    multi_person = bool(config_dict["project"].get("multi_person", False))
    frame_rate = config_dict["project"].get("frame_rate", 30)

    pose_cfg = config_dict["pose"]

    vid_img_extension = normalise_extension(pose_cfg.get("vid_img_extension", "png"))
    output_format = pose_cfg.get("output_format", "openpose")
    display_detection = bool(pose_cfg.get("display_detection", False))
    overwrite_pose = bool(pose_cfg.get("overwrite_pose", False))
    det_frequency = int(pose_cfg.get("det_frequency", 1))
    tracking_mode = pose_cfg.get("tracking_mode", "sports2d")

    save_video, save_images = parse_save_options(pose_cfg.get("save_video", "none"))

    backend = pose_cfg.get("backend", "auto")
    device = pose_cfg.get("device", "auto")

    if det_frequency < 1:
        raise ValueError("pose.det_frequency must be >= 1")

    if tracking_mode not in ["none", "sports2d"]:
        logging.warning(
            f"tracking_mode='{tracking_mode}' is not supported in this stripped script. "
            f"Using tracking_mode='sports2d'."
        )
        tracking_mode = "sports2d"

    if not overwrite_pose and trial_has_existing_pose(project_dir):
        print(
            "\nPose JSONs already exist. Skipping because overwrite_pose=false.\n"
            f"Existing pose folder:\n{pose_dir}\n\n"
            "Set overwrite_pose=true in Config.toml to recompute."
        )
        return

    pose_model_name, pose_model, model_class = select_model_from_config(config_dict)

    backend, device = setup_backend_device(backend=backend, device=device)
    mode, model_class = parse_custom_mode_if_needed(config_dict, model_class, backend, device)

    if model_class is None:
        raise RuntimeError(
            f"Could not select RTMLib model class for pose_model='{pose_model_name}'."
        )

    pose_tracker = setup_pose_tracker(
        model_class=model_class,
        det_frequency=det_frequency,
        mode=mode,
        backend=backend,
        device=device,
    )

    logging.info("")
    logging.info("2D pose estimation settings")
    logging.info(f"Trial dir:       {project_dir}")
    logging.info(f"RGB dir:         {rgb_dir}")
    logging.info(f"Pose output dir: {pose_dir}")
    logging.info(f"Pose model:      {pose_model_name}")
    logging.info(f"Mode:            {mode}")
    logging.info(f"Backend/device:  {backend}/{device}")
    logging.info(f"Image/video ext: {vid_img_extension}")
    logging.info(f"Frame range:     {frame_range}")
    logging.info(f"Multi person:    {multi_person}")
    logging.info(f"Tracking mode:   {tracking_mode}")
    logging.info(f"Save video:      {save_video}")
    logging.info(f"Save images:     {save_images}")
    logging.info("")

    # Case 1: videos directly inside trial/rgb, e.g. rgb/cam0.mp4
    video_files = sorted(glob.glob(str(rgb_dir / f"*{vid_img_extension}")), key=natural_sort_key)

    if video_files:
        logging.info(f"Found {len(video_files)} video/file(s) directly inside rgb/.")

        for video_file in video_files:
            pose_tracker.reset()

            process_video(
                video_path=video_file,
                pose_tracker=pose_tracker,
                pose_model=pose_model,
                output_format=output_format,
                save_video=save_video,
                save_images=save_images,
                display_detection=display_detection,
                frame_range=frame_range,
                multi_person=multi_person,
                tracking_mode=tracking_mode,
            )

        return

    # Case 2: image folders inside trial/rgb, e.g. rgb/cam0, rgb/cam1
    camera_folders = sorted(
        [p for p in rgb_dir.iterdir() if p.is_dir()],
        key=lambda p: natural_sort_key(p.name),
    )

    if not camera_folders:
        raise FileNotFoundError(
            f"No camera folders found inside:\n{rgb_dir}\n\n"
            f"Expected:\n{rgb_dir / 'cam0'}\n{rgb_dir / 'cam1'}"
        )

    logging.info(f"Found {len(camera_folders)} camera folder(s):")
    for cam_folder in camera_folders:
        logging.info(f"  - {cam_folder}")

    for cam_folder in camera_folders:
        pose_tracker.reset()

        process_images(
            image_folder_path=str(cam_folder),
            vid_img_extension=vid_img_extension,
            pose_tracker=pose_tracker,
            pose_model=pose_model,
            output_format=output_format,
            fps=int(frame_rate) if frame_rate != "auto" else 30,
            save_video=save_video,
            save_images=save_images,
            display_detection=display_detection,
            frame_range=frame_range,
            multi_person=multi_person,
            tracking_mode=tracking_mode,
        )


def estimate_pose_for_participant_video(
    config_dict: dict,
    participant_dir: Path,
    video_file=None,
) -> None:
    """
    Run 2D pose estimation on one video file inside a participant directory.

    This does not require:
        - rgb/cam0 folders
        - extracted image frames
        - timestamps.csv
    """
    participant_dir = Path(participant_dir).resolve()
    video_path = find_single_video_file(participant_dir, video_file=video_file)

    pose_dir = participant_dir / "pose_2d"

    frame_range = config_dict["project"].get("frame_range", "all")
    multi_person = bool(config_dict["project"].get("multi_person", False))

    pose_cfg = config_dict["pose"]

    output_format = pose_cfg.get("output_format", "openpose")
    display_detection = bool(pose_cfg.get("display_detection", False))
    overwrite_pose = bool(pose_cfg.get("overwrite_pose", False))
    det_frequency = int(pose_cfg.get("det_frequency", 1))
    tracking_mode = pose_cfg.get("tracking_mode", "sports2d")

    save_video, save_images = parse_save_options(pose_cfg.get("save_video", "none"))

    backend = pose_cfg.get("backend", "auto")
    device = pose_cfg.get("device", "auto")

    if det_frequency < 1:
        raise ValueError("pose.det_frequency must be >= 1")

    if tracking_mode not in ["none", "sports2d"]:
        logging.warning(
            f"tracking_mode='{tracking_mode}' is not supported in this stripped script. "
            f"Using tracking_mode='sports2d'."
        )
        tracking_mode = "sports2d"

    if not overwrite_pose and trial_has_existing_pose(participant_dir):
        print(
            "\nPose JSONs already exist. Skipping because overwrite_pose=false.\n"
            f"Existing pose folder:\n{pose_dir}\n\n"
            "Set overwrite_pose=true in Config.toml to recompute."
        )
        return

    pose_model_name, pose_model, model_class = select_model_from_config(config_dict)

    backend, device = setup_backend_device(backend=backend, device=device)
    mode, model_class = parse_custom_mode_if_needed(config_dict, model_class, backend, device)

    if model_class is None:
        raise RuntimeError(
            f"Could not select RTMLib model class for pose_model='{pose_model_name}'."
        )

    pose_tracker = setup_pose_tracker(
        model_class=model_class,
        det_frequency=det_frequency,
        mode=mode,
        backend=backend,
        device=device,
    )

    logging.info("")
    logging.info("2D pose estimation settings")
    logging.info(f"Participant dir: {participant_dir}")
    logging.info(f"Video file:      {video_path}")
    logging.info(f"Pose output dir: {pose_dir}")
    logging.info(f"Pose model:      {pose_model_name}")
    logging.info(f"Mode:            {mode}")
    logging.info(f"Backend/device:  {backend}/{device}")
    logging.info(f"Frame range:     {frame_range}")
    logging.info(f"Multi person:    {multi_person}")
    logging.info(f"Tracking mode:   {tracking_mode}")
    logging.info(f"Save video:      {save_video}")
    logging.info(f"Save images:     {save_images}")
    logging.info("")

    pose_tracker.reset()

    process_video(
        video_path=str(video_path),
        participant_dir=str(participant_dir),
        pose_tracker=pose_tracker,
        pose_model=pose_model,
        output_format=output_format,
        save_video=save_video,
        save_images=save_images,
        display_detection=display_detection,
        frame_range=frame_range,
        multi_person=multi_person,
        tracking_mode=tracking_mode,
    )


# -------------------------------------------------------------------------
# Pipeline wrapper
# -------------------------------------------------------------------------

def resolve_project_path(path_like) -> Path:
    """
    Resolve either an absolute path or a path relative to PROJECT_ROOT.
    """
    p = Path(path_like)

    if not p.is_absolute():
        p = PROJECT_ROOT / p

    return p.resolve()


def run_pipeline(args) -> None:
    config_dir = resolve_project_path(args.config_dir)
    data_dir = resolve_project_path(args.data_dir)

    if not config_dir.exists():
        raise FileNotFoundError(f"Config path does not exist:\n{config_dir}")

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory does not exist:\n{data_dir}")

    level, config_dicts = read_config_files(str(config_dir))
    base_config_dict = config_dicts[0]

    trial_dirs = find_trial_dirs(data_dir)

    logging.info("")
    logging.info(f"Found {len(trial_dirs)} trial folder(s):")

    for trial_dir in trial_dirs:
        logging.info(f"  - {trial_dir}")

    logging.info("")

    for trial_idx in range(len(trial_dirs)):
        trial_dir = trial_dirs[trial_idx]

        print("")
        print("=" * 80)
        print(f"Processing trial {trial_idx + 1}/{len(trial_dirs)}")
        print(f"Trial dir: {trial_dir}")
        print("=" * 80)
        print("")

        # Use a fresh copy of the config for each trial.
        # This avoids project_dir/session_dir carrying over between trials.
        import copy
        config_dict = copy.deepcopy(base_config_dict)

        config_dict["project"]["project_dir"] = str(trial_dir)
        config_dict["project"]["session_dir"] = str(trial_dir)

        estimate_pose_for_participant_video(
            config_dict=config_dict,
            participant_dir=trial_dir,
            video_file=getattr(args, "video_file", None),
        )


# -------------------------------------------------------------------------
# CLI / IDE entry points
# -------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Pose2Sim 2D pose-only batch script for trial videos"
    )

    parser.add_argument(
        "--config_dir",
        default="configs",
        help="Folder containing Config.toml. Can be absolute or relative to project root.",
    )

    parser.add_argument(
        "--data_dir",
        default="data",
        help="Data folder containing trial folders. Can be absolute or relative to project root.",
    )

    parser.add_argument(
        "--video_file",
        default=None,
        help=(
            "Optional video filename/path relative to each trial folder. "
            "Default is video/cam1_video.mp4."
        ),
    )

    parser.add_argument(
        "--log_level",
        default="INFO",
        help="Logging level, e.g. DEBUG, INFO, WARNING",
    )

    return parser.parse_args()


def main(args=None):
    if args is None:
        args = parse_args()

    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(levelname)s: %(message)s",
    )

    print("")
    print("[pose2d only - batch trial video mode]")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Config dir:   {resolve_project_path(args.config_dir)}")
    print(f"Data dir:     {resolve_project_path(args.data_dir)}")
    print(f"Video file:   {getattr(args, 'video_file', None)}")
    print("")

    run_pipeline(args)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main()

    else:
        class Args:
            data_dir = r"data"
            video_file = None
            config_dir = r"configs"
            log_level = "INFO"

        main(Args())