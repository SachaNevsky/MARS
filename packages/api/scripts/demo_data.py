# packages/api/scripts/demo_data.py

"""Seed a demo patient with back-dated visits and completed analyses.

Usage:
    uv run --env-file .env python packages/api/scripts/demo_data.py
    uv run --env-file .env python packages/api/scripts/demo_data.py --reset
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
FIRST_NAME = "John"
LAST_NAME = "Doe"
DATE_OF_BIRTH = date(1970, 1, 1)
WARD = "Stroke Rehabilitation"
AFFECTED_SIDE = "right"
DOMINANT_HAND = "right"

VISIT_DAYS_AGO = [21, 18, 16, 13, 11, 8, 5, 2]
ROM_ACTIONS = (
    "shoulder_flexion",
    "shoulder_extension",
    "shoulder_abduction",
    "elbow_flexion",
    "elbow_extension",
)
ROTATING_FUNCTIONAL_ACTIONS = ("reach_shelf", "pick_up_cup", "comb_hair")
FUNCTIONAL_ACTIONS = frozenset({"drink_cup", *ROTATING_FUNCTIONAL_ACTIONS})
FATIGUED_VISITS = frozenset({5})
FATIGUED_TAG = "Fatigued"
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


POST_INTERVENTION_GAIN = 0.08
FATIGUED_GAIN = 0.02
POST_REPEATS = 2


@dataclass(frozen=True)
class Intervention:
    """An intervention done mid-session, and the actions re-assessed after it."""

    tag: str
    note: str
    targets: tuple[str, ...]


INTERVENTIONS = (
    Intervention(
        "KTape",
        "KTape applied over the anterior deltoid.",
        ("drink_cup", "shoulder_flexion"),
    ),
    Intervention(
        "Stretching",
        "10 minutes of shoulder and elbow stretching.",
        ("drink_cup", "elbow_extension"),
    ),
)


@dataclass(frozen=True)
class Block:
    """A run of assessments of one action, repeated for both hands."""

    action: str
    repeats: int
    phase: str
    tags: tuple[str, ...]
    notes: str
    progress: float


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


DRINK_CUP_VALUES: dict[str, float] = {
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
}

ELBOW_EXTENSION_VALUES: dict[str, float] = {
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
}


def scaled(values: dict[str, float], factors: dict[str, float]) -> dict[str, float]:
    """Copy of `values` with some metrics multiplied by a factor."""
    return {key: value * factors.get(key, 1.0) for key, value in values.items()}


LEFT_BASELINES: dict[str, Baseline] = {
    "drink_cup": Baseline(
        ranges={
            "shoulder flexion": (-0.3083, 45.7956),
            "shoulder abduction": (-18.4251, 19.8747),
            "elbow flexion": (39.3212, 138.2734),
        },
        values=DRINK_CUP_VALUES,
    ),
    "elbow_extension": Baseline(
        ranges={
            "shoulder flexion": (-2.4843, 38.7189),
            "shoulder abduction": (20.4404, 49.8000),
            "elbow flexion": (13.9318, 145.0),
        },
        values=ELBOW_EXTENSION_VALUES,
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

LEFT_BASELINES.update(
    {
        "reach_shelf": Baseline(
            ranges={
                "shoulder flexion": (0.5, 108.0),
                "shoulder abduction": (-12.0, 28.0),
                "elbow flexion": (22.0, 118.0),
            },
            values=scaled(
                DRINK_CUP_VALUES,
                {
                    "wrist movement units": 1.25,
                    "elbow movement units": 1.2,
                    "trunk max displacement norm": 1.4,
                    "trunk max angular displacement deg": 1.5,
                    "trunk angular rom deg": 1.4,
                },
            ),
        ),
        "pick_up_cup": Baseline(
            ranges={
                "shoulder flexion": (-2.0, 38.0),
                "shoulder abduction": (-14.0, 18.0),
                "elbow flexion": (42.0, 112.0),
            },
            values=scaled(
                DRINK_CUP_VALUES,
                {
                    "wrist movement units": 0.85,
                    "elbow movement units": 0.9,
                    "trunk max displacement norm": 0.9,
                },
            ),
        ),
        "comb_hair": Baseline(
            ranges={
                "shoulder flexion": (2.0, 96.0),
                "shoulder abduction": (5.0, 92.0),
                "elbow flexion": (32.0, 142.0),
            },
            values=scaled(
                DRINK_CUP_VALUES,
                {
                    "wrist movement units": 1.4,
                    "elbow movement units": 1.3,
                    "wrist acc zero crossings": 1.3,
                    "trunk max angular displacement deg": 1.3,
                    "trunk angular rom deg": 1.3,
                },
            ),
        ),
        "shoulder_flexion": Baseline(
            ranges={
                "shoulder flexion": (-4.0, 148.0),
                "shoulder abduction": (-8.0, 24.0),
                "elbow flexion": (9.0, 32.0),
            },
            values=scaled(
                ELBOW_EXTENSION_VALUES,
                {
                    "trunk max displacement norm": 1.6,
                    "trunk max angular displacement deg": 2.2,
                    "trunk angular rom deg": 2.0,
                },
            ),
        ),
        "shoulder_abduction": Baseline(
            ranges={
                "shoulder flexion": (-6.0, 28.0),
                "shoulder abduction": (2.0, 146.0),
                "elbow flexion": (10.0, 30.0),
            },
            values=scaled(
                ELBOW_EXTENSION_VALUES,
                {
                    "trunk max displacement norm": 1.7,
                    "trunk max angular displacement deg": 2.4,
                    "trunk angular rom deg": 2.2,
                },
            ),
        ),
        "elbow_flexion": Baseline(
            ranges={
                "shoulder flexion": (-3.0, 22.0),
                "shoulder abduction": (4.0, 26.0),
                "elbow flexion": (12.0, 142.0),
            },
            values=scaled(
                ELBOW_EXTENSION_VALUES,
                {"trunk max angular displacement deg": 0.9},
            ),
        ),
    }
)

MOTION_PROFILES: dict[str, MotionProfile] = {
    "drink_cup": MotionProfile(frozenset(JOINTS), 4.0),
    "elbow_extension": MotionProfile(
        frozenset({"shoulder flexion", "shoulder abduction"}), 3.0
    ),
    "shoulder_extension": MotionProfile(
        frozenset({"shoulder abduction", "elbow flexion"}), 3.0
    ),
    "shoulder_flexion": MotionProfile(frozenset({"shoulder flexion"}), 3.5),
    "shoulder_abduction": MotionProfile(frozenset({"shoulder abduction"}), 3.5),
    "elbow_flexion": MotionProfile(frozenset({"elbow flexion"}), 3.0),
    "reach_shelf": MotionProfile(
        frozenset({"shoulder flexion", "shoulder abduction"}), 4.5
    ),
    "pick_up_cup": MotionProfile(
        frozenset({"shoulder flexion", "shoulder abduction"}), 3.5
    ),
    "comb_hair": MotionProfile(frozenset(JOINTS), 5.0),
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


def session_plan(
    visit_index: int, visit_count: int, rng: random.Random
) -> list[Block]:
    """The assessments done in one visit, in order: pre blocks, then post blocks."""
    closed = gap_closed(visit_index, visit_count)
    intervention = INTERVENTIONS[visit_index % len(INTERVENTIONS)]
    functional = ROTATING_FUNCTIONAL_ACTIONS[
        visit_index % len(ROTATING_FUNCTIONAL_ACTIONS)
    ]

    blocks = [
        Block(
            action=action,
            repeats=(
                rng.randint(2, 3) if action in FUNCTIONAL_ACTIONS else rng.randint(1, 2)
            ),
            phase="pre",
            tags=(),
            notes="",
            progress=closed,
        )
        for action in ("drink_cup", functional, *ROM_ACTIONS)
    ]

    fatigued = visit_index in FATIGUED_VISITS
    tags = (intervention.tag, FATIGUED_TAG) if fatigued else (intervention.tag,)
    notes = (
        f"{intervention.note} Patient reported feeling tired."
        if fatigued
        else intervention.note
    )
    gain = FATIGUED_GAIN if fatigued else POST_INTERVENTION_GAIN
    blocks.extend(
        Block(
            action=action,
            repeats=POST_REPEATS,
            phase="post",
            tags=tags,
            notes=notes,
            progress=min(closed + gain, 1.0),
        )
        for action in intervention.targets
    )
    return blocks


def make_analysis(
    visit_id: uuid.UUID,
    action: str,
    hand: str,
    number: int,
    created: datetime,
    closed: float,
    rng: random.Random,
    phase: str | None,
    tags: list[str],
    notes: str,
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
        phase=phase,
        tags=list(tags),
        notes=notes,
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
            affected_side=AFFECTED_SIDE,
            dominant_hand=DOMINANT_HAND,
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

            numbers: dict[tuple[str, str], int] = {}
            moment = start + timedelta(minutes=rng.randint(3, 8))
            current_phase = "pre"
            for block in session_plan(index, len(VISIT_DAYS_AGO), rng):
                if block.phase != current_phase:
                    moment += timedelta(minutes=rng.randint(10, 20))
                    current_phase = block.phase
                for hand in HANDS:
                    for _ in range(block.repeats):
                        number = numbers.get((block.action, hand), 0) + 1
                        numbers[(block.action, hand)] = number
                        db.add(
                            make_analysis(
                                visit.id,
                                block.action,
                                hand,
                                number,
                                moment,
                                block.progress,
                                rng,
                                phase=block.phase,
                                tags=list(block.tags),
                                notes=block.notes,
                            )
                        )
                        analysis_count += 1
                        moment += timedelta(minutes=rng.randint(1, 3))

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