"""Manual integration test: enqueue one analysis job.

Run from MARS root (with Redis, pipeline, Postgres, and the worker running):
    uv run --env-file .env python packages/worker/scripts/test_enqueue.py
"""

import sys
from pathlib import Path

from sqlalchemy import select

from shared.database import SessionLocal
from shared.models import Analysis, Visit
from worker.tasks import run_analysis

# A real video file on the host (worker reads it, POSTs to the pipeline).
VIDEO_PATH = Path("pipeline/data/drink_l_03/video/cam1_video.mp4").resolve()
ACTION = "drink"
HAND = "left"


def main() -> None:
    if not VIDEO_PATH.is_file():
        sys.exit(f"Video not found: {VIDEO_PATH}")

    with SessionLocal() as db:
        # Use any existing visit for the foreign key.
        visit = db.execute(select(Visit).limit(1)).scalar_one_or_none()
        if visit is None:
            sys.exit("No visits in the database. Create one via the app first.")

        analysis = Analysis(
            visit_id=visit.id,
            video_path=str(VIDEO_PATH),
            status="queued",
        )
        db.add(analysis)
        db.commit()
        db.refresh(analysis)
        analysis_id = str(analysis.id)
        print(f"Created Analysis {analysis_id} (visit {visit.id})")

    # Enqueue via the configured app so the Redis broker is used.
    from worker.celery_app import celery_app
    celery_app.send_task(
        "worker.run_analysis",
        kwargs={
            "analysis_id": analysis_id,
            "video_path": str(VIDEO_PATH),
            "action": ACTION,
            "hand": HAND,
        },
    )
    print(f"Enqueued run_analysis for {analysis_id}")
    print("Watch the worker terminal; then check the DB for status=complete.")


if __name__ == "__main__":
    main()
