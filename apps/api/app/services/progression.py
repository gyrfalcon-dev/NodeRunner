from datetime import datetime, timedelta
from math import floor

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Bounty, BountyStatus, HeatEvent, Node, SessionLog, UserState, XpEvent
from ..schemas import UserStateRead


def get_or_create_user_state(db: Session, user_id: str) -> UserState:
    state = db.scalar(select(UserState).where(UserState.user_id == user_id))
    if state:
        return state
    state = UserState(user_id=user_id)
    db.add(state)
    db.flush()
    return state


def xp_required(level: int) -> int:
    return int(100 * (level ** 1.5))


def heat_state_label(heat: float) -> str:
    if heat >= 75:
        return "critical"
    if heat >= 40:
        return "warm"
    return "stable"


def calculate_xp_reward(node: Node, multiplier: float = 1.0) -> int:
    base = max(25, floor((node.estimate_minutes / 15) * 20 * node.difficulty_score))
    return floor(base * multiplier)


def get_active_bounty(db: Session, user_id: str) -> Bounty | None:
    bounty = db.scalar(select(Bounty).where(Bounty.user_id == user_id, Bounty.status == BountyStatus.active))
    if bounty and bounty.expires_at and bounty.expires_at < datetime.utcnow():
        bounty.status = BountyStatus.expired
        db.flush()
        return None
    return bounty


def maybe_create_bounty(db: Session, user_id: str) -> Bounty:
    active = get_active_bounty(db, user_id)
    if active:
        return active
    bounty = Bounty(
        user_id=user_id,
        title="Momentum Sprint",
        description="Complete 3 work items to earn a 1.5x completion boost.",
        target_count=3,
        multiplier=1.5,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    )
    db.add(bounty)
    db.flush()
    return bounty


def apply_completion_progress(db: Session, user_id: str, node: Node) -> UserState:
    state = get_or_create_user_state(db, user_id)
    bounty = maybe_create_bounty(db, user_id)

    multiplier = 1.0
    if bounty.status == BountyStatus.active:
        multiplier = bounty.multiplier
        bounty.current_count += 1
        if bounty.current_count >= bounty.target_count:
            bounty.status = BountyStatus.completed

    if state.heat >= 75:
        multiplier *= 0.75
    elif state.heat >= 40:
        multiplier *= 0.9

    reward = calculate_xp_reward(node, multiplier=multiplier)
    state.xp += reward
    heat_delta = min(25.0, node.estimate_minutes / 6)
    state.heat = min(100.0, state.heat + heat_delta)
    while state.xp >= xp_required(state.level + 1):
        state.level += 1

    db.add(XpEvent(user_id=user_id, node_id=node.id, amount=reward, reason="node_completion"))
    db.add(HeatEvent(user_id=user_id, delta=heat_delta, reason="task_streak"))
    db.add(
        SessionLog(
            user_id=user_id,
            project_id=node.project_id,
            node_id=node.id,
            milestone_id=node.milestone_id,
            event_type="objective_completed",
            value=reward,
            note=f"Completed {node.title}.",
        )
    )
    db.flush()
    return state


def apply_checkpoint_progress(db: Session, user_id: str, node: Node, delta_percent: int) -> UserState:
    state = get_or_create_user_state(db, user_id)
    reward = max(5, floor(delta_percent * max(node.difficulty_score, 1)))
    state.xp += reward
    while state.xp >= xp_required(state.level + 1):
        state.level += 1

    db.add(XpEvent(user_id=user_id, node_id=node.id, amount=reward, reason="task_progress"))
    db.add(
        SessionLog(
            user_id=user_id,
            project_id=node.project_id,
            node_id=node.id,
            milestone_id=node.milestone_id,
            event_type="progress_logged",
            value=delta_percent,
            note=f"{node.title} moved forward by {delta_percent}%.",
        )
    )
    db.flush()
    return state


def apply_coolant_break(db: Session, user_id: str) -> UserState:
    state = get_or_create_user_state(db, user_id)
    delta = -20.0 if state.heat >= 20 else -state.heat
    state.heat = max(0.0, state.heat + delta)
    db.add(HeatEvent(user_id=user_id, delta=delta, reason="coolant_break"))
    db.flush()
    return state


def serialize_user_state(db: Session, user_id: str) -> UserStateRead:
    state = get_or_create_user_state(db, user_id)
    bounty = get_active_bounty(db, user_id)
    return UserStateRead(
        level=state.level,
        xp=state.xp,
        xp_to_next_level=max(xp_required(state.level + 1) - state.xp, 0),
        heat=round(state.heat, 1),
        heat_state=heat_state_label(state.heat),
        active_bounty=bounty,
    )
