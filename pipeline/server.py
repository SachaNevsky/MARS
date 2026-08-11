"""Minimal HTTP server for the MARS analysis pipeline.

Receives a video + action label + assessed hand, runs the three-stage
pipeline in a temporary working directory, returns the kinematics JSON,
and cleans up (the video is never persisted).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
import base64

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

PIPELINE_ROOT = Path(__file__).resolve().parent
ORCHESTRATOR = PIPELINE_ROOT / "analysis_scripts" / "run_full_pipeline.py"
SERVER_PYTHON = PIPELINE_ROOT / ".venvs" / "server" / "bin" / "python"

ALLOWED_HANDS = {"left", "right"}

app = FastAPI(title="MARS Analysis Pipeline")

def _probe(path: Path, label: str) -> None:
    """Log basic video properties so odd inputs are easy to diagnose."""
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-count_frames",
            "-select_streams", "v:0",
            "-show_entries",
            "stream=codec_name,width,height,r_frame_rate,nb_frames,nb_read_frames,duration",
            "-show_entries", "format=duration,size,format_name",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    print(f"--- {label}: {path.name} ---", flush=True)
    print(probe.stdout.strip() or probe.stderr.strip(), flush=True)

def _frame_count(path: Path) -> int | None:
    """Count actual decoded frames (reliable even with a broken timeline)."""
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-count_frames",
            "-select_streams", "v:0",
            "-show_entries", "stream=nb_read_frames",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(
    video: UploadFile = File(...),
    action: str = Form(...),
    hand: str = Form(...),
    duration_ms: float | None = Form(None),
    return_video: bool = Form(False),
) -> dict:
    action = action.strip().lower()
    hand = hand.strip().lower()
    if not action or not action.replace("_", "").isalnum():
        raise HTTPException(
            status_code=400,
            detail="action must be a non-empty alphanumeric label",
        )
    if hand not in ALLOWED_HANDS:
        raise HTTPException(
            status_code=400,
            detail=f"hand must be one of {sorted(ALLOWED_HANDS)}",
        )

    work_dir = Path(tempfile.mkdtemp(prefix="mars_job_"))
    try:
        trial = f"{action}_{uuid.uuid4().hex[:8]}"
        video_dir = work_dir / "data" / trial / "video"
        video_dir.mkdir(parents=True, exist_ok=True)
        video_path = video_dir / "cam1_video.mp4"

        # Save the upload as-is first, then transcode to mp4/H.264. Browsers
        # record WebM (Chrome/Android) or MP4 (Safari); the pipeline requires
        # cam1_video.mp4 specifically, so normalise everything here.
        raw_path = video_dir / f"raw_upload{Path(video.filename or '').suffix}"
        with raw_path.open("wb") as f:
            shutil.copyfileobj(video.file, f)

        _probe(raw_path, "UPLOADED (pre-ffmpeg)")

        # Browser recordings have a broken timeline (variable/absurd frame
        # rates, no duration). When the client tells us the real wall-clock
        # duration, derive the true fps from the actual frame count and force
        # it on the input, rebuilding a correct timeline. A normally-recorded
        # file (camera/phone upload) has a valid timeline, so leave it alone.
        input_args: list[str] = []
        if duration_ms and duration_ms > 0:
            frames = _frame_count(raw_path)
            if frames:
                true_fps = frames / (duration_ms / 1000.0)
                # Guard against nonsense values.
                if 1.0 <= true_fps <= 240.0:
                    input_args = ["-r", f"{true_fps:.4f}"]
                    print(
                        f"[timeline] {frames} frames / "
                        f"{duration_ms / 1000:.2f}s -> {true_fps:.2f} fps",
                        flush=True,
                    )

        ffmpeg = subprocess.run(
            [
                "ffmpeg", "-y",
                *input_args,          # forced input fps for browser recordings
                "-i", str(raw_path),
                "-c:v", "libx264",
                "-preset", "fast",
                "-pix_fmt", "yuv420p",
                "-fps_mode", "cfr",
                "-an",
                str(video_path),
            ],
            capture_output=True,
            text=True,
        )

        raw_path.unlink(missing_ok=True)

        if ffmpeg.returncode != 0 or not video_path.is_file():
            raise HTTPException(
                status_code=400,
                detail=(
                    "Could not decode the uploaded video.\n"
                    f"{ffmpeg.stderr[-1000:]}"
                ),
            )

        _probe(video_path, "TRANSCODED (post-ffmpeg)")

        result = subprocess.run(
            [
                str(SERVER_PYTHON),
                str(ORCHESTRATOR),
                "--data_dir", str(work_dir / "data"),
                "--config_dir", str(PIPELINE_ROOT / "configs"),
                "--task_hand", hand,
            ],
            cwd=str(PIPELINE_ROOT),
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Pipeline failed.\n"
                    f"stdout:\n{result.stdout[-2000:]}\n"
                    f"stderr:\n{result.stderr[-2000:]}"
                ),
            )

        kinematics_path = (
            work_dir / "data" / trial / "pose_3d"
            / "kinematics" / "mmc_kinematics_norm.json"
        )
        if not kinematics_path.is_file():
            raise HTTPException(
                status_code=500,
                detail=f"Expected output not found: {kinematics_path.name}",
            )

        with kinematics_path.open() as f:
            output = json.load(f)

        if isinstance(output, dict):
            kinematics = output.get("kinematics", [])
            summary = output.get("summary", {})
        else:
            kinematics = output
            summary = {}

        return {
            "action": action,
            "hand": hand,
            "trial": trial,
            "kinematics": kinematics,
            "summary": summary,
            "video_base64": (
                base64.b64encode(video_path.read_bytes()).decode()
                if return_video
                else None
            ),
        }

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
