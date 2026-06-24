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

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

PIPELINE_ROOT = Path(__file__).resolve().parent
ORCHESTRATOR = PIPELINE_ROOT / "analysis_scripts" / "run_full_pipeline.py"
SERVER_PYTHON = PIPELINE_ROOT / ".venvs" / "server" / "bin" / "python"

ALLOWED_ACTIONS = {"drink", "fugla", "shoulder_rom"}
ALLOWED_HANDS = {"left", "right"}

app = FastAPI(title="MARS Analysis Pipeline")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(
    video: UploadFile = File(...),
    action: str = Form(...),
    hand: str = Form(...),
) -> dict:
    action = action.strip().lower()
    hand = hand.strip().lower()
    if action not in ALLOWED_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"action must be one of {sorted(ALLOWED_ACTIONS)}",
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

        with video_path.open("wb") as f:
            shutil.copyfileobj(video.file, f)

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
            kinematics = json.load(f)

        return {
            "action": action,
            "hand": hand,
            "trial": trial,
            "kinematics": kinematics,
        }

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
