from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CycleEntry, SymptomLog, User, WearableSignal
from app.schemas import AnalyticsCyclesOut, AnalyticsSymptomsOut, AnalyticsWearableOut

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _resolve_user(db: Session, user_id: str) -> User:
    target_uuid = None
    try:
        target_uuid = UUID(str(user_id))
    except Exception:
        target_uuid = None

    user = db.get(User, target_uuid) if target_uuid else None
    if not user:
        user = (
            db.execute(
                select(User).filter(User.email.in_(["keerthanad@7947gmail.com", "demo@university.edu"]))
            )
            .scalars()
            .first()
        )
    if not user:
        user = db.execute(select(User)).scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id}/cycles", response_model=AnalyticsCyclesOut)
def analytics_cycles(user_id: str, db: Session = Depends(get_db)) -> AnalyticsCyclesOut:
    user = _resolve_user(db, user_id)
    real_user_id = user.id

    rows = (
        db.execute(
            select(CycleEntry.period_start)
            .where(CycleEntry.user_id == real_user_id)
            .order_by(CycleEntry.period_start.asc())
        )
        .scalars()
        .all()
    )

    starts = list(rows)
    lengths: list[int] = []
    for i in range(len(starts) - 1):
        delta = (starts[i + 1] - starts[i]).days
        if delta > 0:
            lengths.append(delta)

    if lengths:
        mean_len = sum(lengths) / len(lengths)
        variance = sum((x - mean_len) ** 2 for x in lengths) / len(lengths)
        std_len = variance**0.5
    else:
        mean_len = None
        std_len = None

    return AnalyticsCyclesOut(
        cycle_lengths=lengths,
        mean_length_days=mean_len,
        std_length_days=std_len,
    )


@router.get("/{user_id}/symptoms", response_model=AnalyticsSymptomsOut)
def analytics_symptoms(
    user_id: str, limit: int = 40, db: Session = Depends(get_db)
) -> AnalyticsSymptomsOut:
    user = _resolve_user(db, user_id)
    real_user_id = user.id

    lim = min(max(limit, 1), 120)
    rows = (
        db.execute(
            select(SymptomLog)
            .where(SymptomLog.user_id == real_user_id)
            .order_by(SymptomLog.log_date.desc())
            .limit(lim)
        )
        .scalars()
        .all()
    )

    freq: dict[str, int] = defaultdict(int)
    for r in rows:
        for s in r.symptoms or []:
            freq[s] += 1

    return AnalyticsSymptomsOut(
        symptom_frequencies=dict(freq),
        total_logs=len(rows),
    )


@router.get("/{user_id}/wearables", response_model=AnalyticsWearableOut)
def analytics_wearables(
    user_id: str, days: int = 14, db: Session = Depends(get_db)
) -> AnalyticsWearableOut:
    user = _resolve_user(db, user_id)
    real_user_id = user.id

    d = min(max(days, 1), 60)
    since = datetime.now(timezone.utc) - timedelta(days=d)

    rows = (
        db.execute(
            select(WearableSignal)
            .where(WearableSignal.user_id == real_user_id, WearableSignal.recorded_at >= since)
            .order_by(WearableSignal.recorded_at.asc())
        )
        .scalars()
        .all()
    )

    by_date: dict[date, list[WearableSignal]] = defaultdict(list)
    for r in rows:
        by_date[r.recorded_at.date()].append(r)

    daily = []
    for day in sorted(by_date.keys()):
        bucket = by_date[day]
        hrvs = [x.hrv_ms for x in bucket if x.hrv_ms is not None]
        hrs = [x.resting_hr for x in bucket if x.resting_hr is not None]
        temps = [x.skin_temp_c for x in bucket if x.skin_temp_c is not None]
        steps_list = [x.steps for x in bucket if x.steps is not None]

        mean_hrv = sum(hrvs) / len(hrvs) if hrvs else None
        mean_hr = sum(hrs) / len(hrs) if hrs else None
        mean_temp = sum(temps) / len(temps) if temps else None
        total_steps = sum(steps_list) if steps_list else None

        daily.append(
            {
                "date": day.isoformat(),
                "mean_hrv_ms": mean_hrv,
                "mean_resting_hr": mean_hr,
                "mean_skin_temp_c": mean_temp,
                "total_steps": total_steps,
            }
        )

    return AnalyticsWearableOut(daily=daily)


@router.get("/{user_id}/export")
def export_user_data(user_id: str, db: Session = Depends(get_db)) -> dict:
    user = _resolve_user(db, user_id)
    real_user_id = user.id

    cycles = db.execute(
        select(CycleEntry)
        .where(CycleEntry.user_id == real_user_id)
        .order_by(CycleEntry.period_start.desc())
    ).scalars().all()

    symptoms = db.execute(
        select(SymptomLog)
        .where(SymptomLog.user_id == real_user_id)
        .order_by(SymptomLog.log_date.desc())
    ).scalars().all()

    wearables = db.execute(
        select(WearableSignal)
        .where(WearableSignal.user_id == real_user_id)
        .order_by(WearableSignal.recorded_at.desc())
    ).scalars().all()

    return {
        "user": {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "role": user.role,
            "training_level": user.training_level,
            "cycle_goal": user.cycle_goal,
            "age": user.age,
            "height_cm": user.height_cm,
            "weight_kg": user.weight_kg,
            "streak_days": user.streak_days,
        },
        "cycles": [
            {
                "id": str(c.id),
                "period_start": c.period_start.isoformat(),
                "period_end": c.period_end.isoformat() if c.period_end else None,
                "flow_intensity": c.flow_intensity,
                "notes": c.notes,
            }
            for c in cycles
        ],
        "symptoms": [
            {
                "id": str(s.id),
                "log_date": s.log_date.isoformat(),
                "mood": s.mood,
                "fatigue": s.fatigue,
                "symptoms": s.symptoms,
            }
            for s in symptoms
        ],
        "wearables": [
            {
                "id": str(w.id),
                "recorded_at": w.recorded_at.isoformat(),
                "hrv_ms": w.hrv_ms,
                "resting_hr": w.resting_hr,
                "skin_temp_c": w.skin_temp_c,
                "spo2_pct": w.spo2_pct,
                "steps": w.steps,
                "workout_type": w.workout_type,
            }
            for w in wearables
        ],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/{user_id}/forecast")
def forecast_future_cycles(user_id: str, db: Session = Depends(get_db)) -> dict:
    user = _resolve_user(db, user_id)
    real_user_id = user.id

    from app.services.phase_service import median_cycle_length, _ordered_period_starts, _irregularity_score
    starts = _ordered_period_starts(db, real_user_id)
    cycle_len = median_cycle_length(db, real_user_id)
    irr = _irregularity_score(db, real_user_id)

    last_start = starts[-1] if starts else date.today()

    if irr < 0.15:
        regularity_status = "High Consistency (Regular Rhythms)"
    elif irr < 0.30:
        regularity_status = "Typical Physiological Variation"
    else:
        regularity_status = "Elevated Variation (Monitor closely)"

    future_cycles = []
    for i in range(1, 4):
        p_start = last_start + timedelta(days=cycle_len * i)
        ovulation_day = max(1, cycle_len - 14)
        ovulation_date = p_start + timedelta(days=ovulation_day)
        fertile_start = ovulation_date - timedelta(days=5)
        fertile_end = ovulation_date + timedelta(days=1)
        m_end = p_start + timedelta(days=min(5, max(3, round(5 * cycle_len / 28))))

        future_cycles.append({
            "cycle_number": i,
            "period_start": p_start.isoformat(),
            "period_end": m_end.isoformat(),
            "ovulation_date": ovulation_date.isoformat(),
            "fertile_window_start": fertile_start.isoformat(),
            "fertile_window_end": fertile_end.isoformat(),
            "luteal_start": (ovulation_date + timedelta(days=1)).isoformat(),
        })

    return {
        "median_cycle_length": cycle_len,
        "irregularity_score": irr,
        "regularity_status": regularity_status,
        "total_cycles_logged": len(starts),
        "forecasts": future_cycles,
    }
