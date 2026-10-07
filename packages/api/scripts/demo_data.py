"""Seed a demo patient with back-dated visits and completed analyses.

Usage:
    uv run --env-file .env python packages/api/scripts/seed_demo_data.py
    uv run --env-file .env python packages/api/scripts/seed_demo_data.py --reset
"""

import argparse
import asyncio
import math
import random
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.config import settings
from shared.database import AsyncSessionLocal
from shared.models import Analysis, Patient, Result, User, Visit

PARTICIPANT_CODE = "DEMO-001"
FIRST_NAME = "Eleanor"
LAST_NAME = "Hayes"
DATE_OF_BIRTH = date(1956, 3, 14)
WARD = "Stroke Rehabilitation"

VISIT_DAYS_AGO = [21, 18, 16, 13, 11, 8, 5, 2]
EXTRA_ACTIONS = ("elbow_extension", "shoulder_extension")
HANDS = ("left", "right")

MAX_GAP_CLOSED = 0.7
LEFT_NOISE = 0.02
RIGHT_NOISE = 0.025
NOISE_CLIP = 2.0
CENTRE_JITTER_DEG = 0.5
KINEMATIC_SAMPLES = 101

JOINTS = ("shoulder flexion", "shoulder abduction", "elbow flexion")

JOINT_COLUMNS = {
    "shoulder flexion": "shoulder flex sagittal proj",
    "shoulder abduction": "shoulder abd frontal proj",
    "elbow flexion": "elbow flex-ext",
}

RANGE_SHRINK = {
    "shoulder flexion": 0.55,
    "shoulder abduction": 0.6,
    "elbow flexion": 0.65,
}

LOWER_IS_BETTER: dict[str, tuple[float, float]] = {
    "elbow movement units": (1.8, 1.0),
    "wrist movement units": (3.0, 1.0),
    "wrist acc zero crossings": (2.8, 1.0),
    "elbow angular acc zero crossings": (2.5, 1.0),
    "trunk linear movement units": (4.0, 1.0),
    "trunk angular movement units": (4.0, 1.0),
    "trunk max displacement norm": (5.0, 0.02),
    "trunk angular rom deg": (2.5, 1.0),
    "trunk max angular displacement deg": (2.8, 0.5),
    "trunk linear mu threshold": (1.25, 0.0),
    "trunk angular mu threshold deg_s": (1.25, 0.0),
    "wrist sparc": (2.2, -math.inf),
    "trunk angular sparc": (1.6, -math.inf),
}

PEAK_ELBOW_VELOCITY_KEY = "peak elbow angular velocity deg_s"

COUNT_KEYS = {
    "elbow movement units",
    "wrist movement units",
    "wrist acc zero crossings",
    "elbow angular acc zero crossings",
    "trunk linear movement units",
    "trunk angular movement units",
}


@dataclass(frozen=True)
class Baseline:
    """Unaffected (left) hand reference values for one action."""

    ranges: dict[str, tuple[float, float]]
    values: dict[str, float]


@dataclass(frozen=True)
class MotionProfile:
    """Shape of the synthetic movement for one action.

    Joints in `rising_joints` start at their minimum angle and move towards
    the maximum; all other joints start at the maximum and move down.
    """

    rising_joints: frozenset[str]
    duration_s: float


LEFT_BASELINES: dict[str, Baseline] = {
    "drink_cup": Baseline(
        ranges={
            "shoulder flexion": (-0.3083, 45.7956),
            "shoulder abduction": (-18.4251, 19.8747),
            "elbow flexion": (39.3212, 138.2734),
        },
        values={
            "elbow movement units": 15.0,
            "wrist movement units": 8.0,
            "wrist acc zero crossings": 24.0,
            "elbow angular acc zero crossings": 22.0,
            "trunk linear movement units": 5.0,
            "trunk angular movement units": 4.0,
            "trunk max displacement norm": 0.0564,
            "trunk angular rom deg": 5.3281,
            "trunk max angular displacement deg": 3.0958,
            "trunk linear mu threshold": 0.1220,
            "trunk angular mu threshold deg_s": 6.9896,
            "wrist sparc": -1.82,
            "trunk angular sparc": -2.61,
        },
    ),
    "elbow_extension": Baseline(
        ranges={
            "shoulder flexion": (-2.4843, 38.7189),
            "shoulder abduction": (20.4404, 49.8000),
            "elbow flexion": (13.9318, 145.0),
        },
        values={
            "elbow movement units": 5.0,
            "wrist movement units": 3.0,
            "wrist acc zero crossings": 21.0,
            "elbow angular acc zero crossings": 18.0,
            "trunk linear movement units": 0.0,
            "trunk angular movement units": 0.0,
            "trunk max displacement norm": 0.0416,
            "trunk angular rom deg": 2.7611,
            "trunk max angular displacement deg": 1.4227,
            "trunk linear mu threshold": 0.1247,
            "trunk angular mu threshold deg_s": 7.1427,
            "wrist sparc": -1.64,
            "trunk angular sparc": -2.38,
        },
    ),
    "shoulder_extension": Baseline(
        ranges={
            "shoulder flexion": (-48.0, 12.0),
            "shoulder abduction": (2.0, 22.0),
            "elbow flexion": (9.0, 28.0),
        },
        values={
            "elbow movement units": 5.0,
            "wrist movement units": 4.0,
            "wrist acc zero crossings": 22.0,
            "elbow angular acc zero crossings": 19.0,
            "trunk linear movement units": 2.0,
            "trunk angular movement units": 1.0,
            "trunk max displacement norm": 0.0921,
            "trunk angular rom deg": 6.9984,
            "trunk max angular displacement deg": 4.5126,
            "trunk linear mu threshold": 0.1266,
            "trunk angular mu threshold deg_s": 7.2509,
            "wrist sparc": -1.71,
            "trunk angular sparc": -2.52,
        },
    ),
}

MOTION_PROFILES: dict[str, MotionProfile] = {
    "drink_cup": MotionProfile(frozenset(JOINTS), 4.0),
    "elbow_extension": MotionProfile(
        frozenset({"shoulder flexion", "shoulder abduction"}), 3.0
    ),
    "shoulder_extension": MotionProfile(
        frozenset({"shoulder abduction", "elbow flexion"}), 3.0
    ),
}


def gap_closed(visit_index: int, visit_count: int) -> float:
    """Fraction of the left/right gap closed by a visit, easing out over time."""
    progress = visit_index / (visit_count - 1)
    return MAX_GAP_CLOSED * (1 - (1 - progress) ** 2)


def jitter(rng: random.Random, value: float, spread: float) -> float:
    noise = max(-NOISE_CLIP, min(NOISE_CLIP, rng.gauss(0.0, 1.0)))
    return value * (1 + noise * spread)


def build_summary(
    action: str, hand: str, closed: float, rng: random.Random
) -> dict[str, float]:
    baseline = LEFT_BASELINES[action]
    spread = LEFT_NOISE if hand == "left" else RIGHT_NOISE
    summary: dict[str, float] = {}

    for joint, (low, high) in baseline.ranges.items():
        centre = (low + high) / 2
        half = (high - low) / 2
        if hand == "right":
            shrink = RANGE_SHRINK[joint]
            half *= shrink + (1 - shrink) * closed
        half = jitter(rng, half, spread)
        centre += rng.uniform(-CENTRE_JITTER_DEG, CENTRE_JITTER_DEG)
        summary[f"{joint} min deg"] = centre - half
        summary[f"{joint} max deg"] = centre + half
        summary[f"{joint} rom deg"] = 2 * half

    for key, value in baseline.values.items():
        if hand == "right":
            start_ratio, floor = LOWER_IS_BETTER[key]
            ratio = start_ratio + (1 - start_ratio) * closed
            value = max(value, floor) * ratio
        value = jitter(rng, value, spread)
        summary[key] = float(round(value)) if key in COUNT_KEYS else value

    summary["trunk angular rom deg"] = max(
        summary["trunk angular rom deg"],
        summary["trunk max angular displacement deg"],
    )
    return summary


def bell(t: float) -> float:
    return math.sin(math.pi * t) ** 2


def derivative(values: list[float], dt: float) -> list[float]:
    last = len(values) - 1
    result: list[float] = []
    for i in range(len(values)):
        lo = max(i - 1, 0)
        hi = min(i + 1, last)
        result.append((values[hi] - values[lo]) / ((hi - lo) * dt))
    return result


def speed_profile(
    movement_units: float,
    peak: float,
    phases: list[float],
    rng: random.Random,
) -> list[float]:
    """Speed curve with more, smaller peaks for jerkier (more units) movement."""
    bumps = max(1, min(10, round(movement_units / 2)))
    width = 0.45 / bumps
    centres = [
        (k + 0.5 + rng.uniform(-0.2, 0.2)) / bumps for k in range(bumps)
    ]
    weights = [rng.uniform(0.5, 1.0) for _ in range(bumps)]
    raw = [
        sum(
            w * math.exp(-(((t - c) / width) ** 2))
            for c, w in zip(centres, weights)
        )
        for t in phases
    ]
    top = max(raw)
    return [peak * v / top for v in raw]


def build_kinematics(
    action: str,
    summary: dict[str, float],
    vigour: float,
    rng: random.Random,
) -> list[dict[str, float]]:
    profile = MOTION_PROFILES[action]
    phases = [i / (KINEMATIC_SAMPLES - 1) for i in range(KINEMATIC_SAMPLES)]
    dt = profile.duration_s / vigour / (KINEMATIC_SAMPLES - 1)

    angles: dict[str, list[float]] = {}
    for joint in JOINTS:
        low = summary[f"{joint} min deg"]
        high = summary[f"{joint} max deg"]
        rom = high - low
        if joint in profile.rising_joints:
            angles[joint] = [low + rom * bell(t) for t in phases]
        else:
            angles[joint] = [high - rom * bell(t) for t in phases]

    flexion = angles["shoulder flexion"]
    abduction = angles["shoulder abduction"]
    elbow = angles["elbow flexion"]

    trunk_peak = summary["trunk max angular displacement deg"]
    trunk_dip = min(
        max(summary["trunk angular rom deg"] - trunk_peak, 0.0), trunk_peak
    )
    trunk_base = rng.uniform(25.0, 35.0)
    trunk_angle = [
        trunk_base
        + trunk_peak * bell(t)
        - (trunk_dip * bell(t / 0.3) if t < 0.3 else 0.0)
        for t in phases
    ]
    trunk_angular_displacement = [abs(a - trunk_angle[0]) for a in trunk_angle]
    trunk_displacement = [
        summary["trunk max displacement norm"] * bell(t) for t in phases
    ]

    rotation_offset = rng.uniform(-95.0, -85.0)
    rotation_swing = rng.uniform(-10.0, 10.0)

    wrist_speed = speed_profile(
        summary["wrist movement units"], 1.4 * vigour, phases, rng
    )
    elbow_speed = speed_profile(
        summary["elbow movement units"], 1.1 * vigour, phases, rng
    )
    trunk_speed = [abs(v) + 0.02 for v in derivative(trunk_displacement, dt)]
    wrist_acceleration = derivative(wrist_speed, dt)
    elbow_angular_velocity = derivative(elbow, dt)
    elbow_angular_acceleration = derivative(elbow_angular_velocity, dt)
    trunk_angular_velocity = derivative(trunk_angle, dt)

    rows: list[dict[str, float]] = []
    for i, t in enumerate(phases):
        rows.append(
            {
                "phase_pct": float(i),
                "phase_0to1": t,
                JOINT_COLUMNS["elbow flexion"]: elbow[i],
                "shoulder elevation": math.hypot(flexion[i], abduction[i]),
                "elbow velocity norm": elbow_speed[i],
                "trunk velocity norm": trunk_speed[i],
                "wrist velocity norm": wrist_speed[i],
                "elbow angular velocity": elbow_angular_velocity[i],
                "trunk angle horizontal": trunk_angle[i],
                "trunk angular velocity": trunk_angular_velocity[i],
                "trunk displacement norm": trunk_displacement[i],
                "wrist acceleration norm": wrist_acceleration[i],
                JOINT_COLUMNS["shoulder abduction"]: abduction[i],
                "elbow angular acceleration": elbow_angular_acceleration[i],
                "trunk angular displacement": trunk_angular_displacement[i],
                JOINT_COLUMNS["shoulder flexion"]: flexion[i],
                "shoulder plane of elevation": math.degrees(
                    math.atan2(flexion[i], abduction[i])
                ),
                "shoulder rot transverse proj": rotation_offset
                + rotation_swing * bell(t),
            }
        )
    return rows


def visit_actions(visit_index: int) -> list[str]:
    extras = [
        [EXTRA_ACTIONS[0]],
        [EXTRA_ACTIONS[1]],
        list(EXTRA_ACTIONS),
    ][visit_index % 3]
    return ["drink_cup", *extras]


def make_analysis(
    visit_id: uuid.UUID,
    action: str,
    hand: str,
    number: int,
    created: datetime,
    closed: float,
    rng: random.Random,
) -> Analysis:
    analysis_id = uuid.uuid4()
    summary = build_summary(action, hand, closed, rng)
    vigour = 1.0 if hand == "left" else 0.6 + 0.4 * closed
    completed = created + timedelta(seconds=rng.randint(40, 90))
    video_path = (Path(settings.upload_dir) / f"{analysis_id}.mp4").resolve()
    kinematics = build_kinematics(action, summary, vigour, rng)
    summary[PEAK_ELBOW_VELOCITY_KEY] = max(
        abs(row["elbow angular velocity"]) for row in kinematics
    )

    return Analysis(
        id=analysis_id,
        visit_id=visit_id,
        video_path=str(video_path),
        action=action,
        hand=hand,
        number=number,
        keep_video=False,
        status="complete",
        error_message=None,
        completed_at=completed,
        created_at=created,
        updated_at=completed,
        result=Result(
            analysis_id=analysis_id,
            kinematics_json=kinematics,
            summary_json=summary,
            created_at=completed,
            updated_at=completed,
        ),
    )


async def delete_patient(db: AsyncSession, patient_id: uuid.UUID) -> None:
    visit_ids = select(Visit.id).where(Visit.patient_id == patient_id)
    analysis_ids = select(Analysis.id).where(Analysis.visit_id.in_(visit_ids))
    await db.execute(delete(Result).where(Result.analysis_id.in_(analysis_ids)))
    await db.execute(delete(Analysis).where(Analysis.visit_id.in_(visit_ids)))
    await db.execute(delete(Visit).where(Visit.patient_id == patient_id))
    await db.execute(delete(Patient).where(Patient.id == patient_id))


async def seed(reset: bool, clinician_email: str, seed_value: int) -> None:
    rng = random.Random(seed_value)
    tz = datetime.now().astimezone().tzinfo
    today = date.today()

    async with AsyncSessionLocal() as db:
        clinician = await db.scalar(
            select(User).where(User.email == clinician_email.strip().lower())
        )
        if clinician is None:
            sys.exit(
                f"No user with email {clinician_email}. Create it first with "
                "packages/api/scripts/create_user.py."
            )

        existing = await db.scalar(
            select(Patient).where(Patient.participant_code == PARTICIPANT_CODE)
        )
        if existing is not None:
            if not reset:
                print(
                    f"Demo patient {PARTICIPANT_CODE} already exists - skipping. "
                    "Use --reset to recreate it."
                )
                return
            await delete_patient(db, existing.id)
            db.expunge_all()

        registered = datetime.combine(
            today - timedelta(days=VISIT_DAYS_AGO[0] + 1), time(9, 0), tzinfo=tz
        )
        patient = Patient(
            first_name=FIRST_NAME,
            last_name=LAST_NAME,
            date_of_birth=DATE_OF_BIRTH,
            ward=WARD,
            participant_code=PARTICIPANT_CODE,
            created_at=registered,
            updated_at=registered,
        )
        db.add(patient)
        await db.flush()

        analysis_count = 0
        for index, days_ago in enumerate(VISIT_DAYS_AGO):
            visit_day = today - timedelta(days=days_ago)
            start = datetime.combine(
                visit_day,
                time(rng.randint(9, 14), rng.choice((0, 15, 30, 45))),
                tzinfo=tz,
            )
            visit = Visit(
                patient_id=patient.id,
                clinician_id=clinician.id,
                date=visit_day,
                notes="",
                created_at=start,
                updated_at=start,
            )
            db.add(visit)
            await db.flush()

            closed = gap_closed(index, len(VISIT_DAYS_AGO))
            moment = start + timedelta(minutes=rng.randint(3, 8))
            for action in visit_actions(index):
                repeats = (
                    rng.randint(2, 3) if action == "drink_cup" else rng.randint(1, 2)
                )
                for hand in HANDS:
                    for number in range(1, repeats + 1):
                        db.add(
                            make_analysis(
                                visit.id, action, hand, number, moment, closed, rng
                            )
                        )
                        analysis_count += 1
                        moment += timedelta(minutes=rng.randint(2, 5))

        await db.commit()
        print(
            f"Created demo patient {FIRST_NAME} {LAST_NAME} ({PARTICIPANT_CODE}) "
            f"with {len(VISIT_DAYS_AGO)} visits and {analysis_count} analyses."
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Seed a MARS demo patient with progress data."
    )
    p.add_argument(
        "--reset",
        action="store_true",
        help="Delete and recreate the demo patient if it already exists.",
    )
    p.add_argument(
        "--clinician-email",
        default=settings.dev_user_email,
        help="Email of the existing user the visits are assigned to.",
    )
    p.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed; the same seed gives the same metric values.",
    )
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(
        seed(
            reset=args.reset,
            clinician_email=args.clinician_email,
            seed_value=args.seed,
        )
    )