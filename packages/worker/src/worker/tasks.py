import uuid
from datetime import datetime, timezone
from pathlib import Path
import base64
import httpx
from celery import shared_task
from celery.utils.log import get_task_logger

from shared.config import settings
from shared.database import SessionLocal
from shared.models import Analysis, Result

logger = get_task_logger(__name__)

# Transient errors worth retrying (pipeline starting up, network blips).
_RETRYABLE = (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout)


@shared_task(
    name="worker.run_analysis",
    bind=True,
    max_retries=3,
    default_retry_delay=10,  # seconds; backoff applied below
    acks_late=True,
)
def run_analysis(
    self,
    analysis_id: str,
    video_path: str,
    action: str,
    hand: str,
    duration_ms: float | None = None,
) -> None:
    """Run one analysis: call the pipeline, store results, update status."""
    with SessionLocal() as db:
        analysis = db.get(Analysis, uuid.UUID(analysis_id))
        if analysis is None:
            logger.error("Analysis %s not found; abandoning.", analysis_id)
            return

        analysis.status = "processing"
        db.commit()

        video = Path(video_path)
        if not video.is_file():
            analysis.status = "failed"
            analysis.error_message = f"Video not found: {video_path}"
            db.commit()
            return

        try:
            with video.open("rb") as f:
                response = httpx.post(
                    f"{settings.pipeline_url}/analyze",
                    files={"video": (video.name, f, "video/mp4")},
                    data={
                        "action": action,
                        "hand": hand,
                        "return_video": str(analysis.keep_video).lower(),
                        **(
                            {"duration_ms": str(duration_ms)}
                            if duration_ms is not None
                            else {}
                        ),
                    },
                    timeout=900.0,  # pipeline is slow on CPU
                )
        except _RETRYABLE as exc:
            # Transient - retry with exponential backoff (10s, 20s, 40s).
            logger.warning("Pipeline unreachable (%s); retrying.", exc)
            raise self.retry(exc=exc, countdown=10 * (2**self.request.retries))

        if response.status_code != 200:
            analysis.status = "failed"
            analysis.error_message = (
                f"Pipeline returned {response.status_code}: "
                f"{response.text[:500]}"
            )
            db.commit()
            return

        payload = response.json()
        kinematics = payload.get("kinematics")
        if kinematics is None:
            analysis.status = "failed"
            analysis.error_message = "Pipeline response missing 'kinematics'."
            db.commit()
            return

        # Store the result and mark complete.
        result = Result(
            analysis_id=analysis.id,
            kinematics_json=kinematics,
            summary_json=payload.get("summary"),
        )
        db.add(result)
        analysis.status = "complete"
        analysis.completed_at = datetime.now(timezone.utc)
        db.commit()
        encoded = payload.get("video_base64")
        if analysis.keep_video and encoded:
            try:
                video.write_bytes(base64.b64decode(encoded))
                logger.info("Stored normalised video for %s.", analysis_id)
            except OSError as exc:
                logger.warning("Could not store video %s: %s", video, exc)
        if not analysis.keep_video:
            try:
                video.unlink(missing_ok=True)
                logger.info("Deleted video for %s.", analysis_id)
            except OSError as exc:
                logger.warning("Could not delete %s: %s", video, exc)
        logger.info("Analysis %s complete.", analysis_id)
