from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .models import BoardStatus, BountyStatus, NodeStatus, NodeType


class ProjectCreate(BaseModel):
    title: str
    summary: str | None = None


class ProjectRead(BaseModel):
    id: int
    title: str
    summary: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MilestoneCreate(BaseModel):
    project_id: int
    title: str
    sort_order: int = Field(default=0, ge=0)


class MilestoneUpdate(BaseModel):
    title: str | None = None
    sort_order: int | None = Field(default=None, ge=0)


class MilestoneRead(BaseModel):
    id: int
    project_id: int
    title: str
    sort_order: int

    model_config = {"from_attributes": True}


class NodeCreate(BaseModel):
    project_id: int
    milestone_id: int | None = None
    parent_id: int | None = None
    item_type: NodeType = NodeType.objective
    title: str
    phase_label: str | None = None
    sort_order: int = Field(default=0, ge=0)
    description: str | None = None
    estimate_minutes: int = Field(default=30, ge=0, le=4800)
    difficulty_score: float = Field(default=1.0, ge=0.5, le=5.0)
    progress_note: str | None = None


class NodeUpdate(BaseModel):
    title: str | None = None
    milestone_id: int | None = None
    parent_id: int | None = None
    item_type: NodeType | None = None
    phase_label: str | None = None
    sort_order: int | None = Field(default=None, ge=0)
    description: str | None = None
    estimate_minutes: int | None = Field(default=None, ge=0, le=4800)
    difficulty_score: float | None = Field(default=None, ge=0.5, le=5.0)
    progress_percent: int | None = Field(default=None, ge=0, le=100)
    progress_note: str | None = None
    status: NodeStatus | None = None
    board_status: BoardStatus | None = None


class NodeRead(BaseModel):
    id: int
    project_id: int
    milestone_id: int | None
    parent_id: int | None
    item_type: NodeType
    title: str
    phase_label: str | None
    sort_order: int
    description: str | None
    estimate_minutes: int
    difficulty_score: float
    progress_percent: int
    progress_note: str | None
    last_progress_at: datetime | None
    last_touched_at: datetime | None
    status: NodeStatus
    board_status: BoardStatus
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    children: list["NodeRead"] = Field(default_factory=list)

    model_config = {"from_attributes": True}


NodeRead.model_rebuild()


class EdgeCreate(BaseModel):
    project_id: int
    source_node_id: int
    target_node_id: int


class EdgeRead(BaseModel):
    id: int
    project_id: int
    source_node_id: int
    target_node_id: int

    model_config = {"from_attributes": True}


class GraphPayload(BaseModel):
    project: ProjectRead
    nodes: list[NodeRead]
    edges: list[EdgeRead]


class PhaseGroup(BaseModel):
    title: str
    summary: str
    tasks: list[NodeRead]


class RoadmapPayload(BaseModel):
    project: ProjectRead
    project_summary: str
    recommended_next_step: str
    explanation: str
    phases: list[PhaseGroup]
    available_tasks: list[NodeRead]


class BoardColumn(BaseModel):
    title: Literal["To Do", "In Progress", "Done"]
    key: BoardStatus
    tasks: list[NodeRead]


class MilestoneBoardGroup(BaseModel):
    milestone: MilestoneRead
    columns: list[BoardColumn]
    completion_percent: int
    momentum_label: str


class BoardPayload(BaseModel):
    project: ProjectRead
    milestones: list[MilestoneBoardGroup]
    highlighted_task_id: int | None


class OutlineMilestoneGroup(BaseModel):
    milestone: MilestoneRead
    root_items: list[NodeRead]
    completion_percent: int


class OutlinePayload(BaseModel):
    project: ProjectRead
    milestones: list[OutlineMilestoneGroup]


class MilestoneProgressRead(BaseModel):
    id: int | None = None
    title: str
    total_tasks: int
    completed_tasks: int
    completion_percent: int
    momentum_label: str


class JourneyPayload(BaseModel):
    project: ProjectRead
    summary: str
    completion_percent: int
    current_focus: str
    streak_message: str
    milestones: list[MilestoneProgressRead]
    active_progress_count: int
    boss_objectives: list[str]
    project_health: list[str]


class JournalEntry(BaseModel):
    title: str
    detail: str
    created_at: datetime


class JournalPayload(BaseModel):
    project: ProjectRead
    recap: str
    entries: list[JournalEntry]


class BountyRead(BaseModel):
    id: int
    title: str
    description: str
    target_count: int
    current_count: int
    multiplier: float
    status: BountyStatus
    expires_at: datetime | None

    model_config = {"from_attributes": True}


class UserStateRead(BaseModel):
    level: int
    xp: int
    xp_to_next_level: int
    heat: float
    heat_state: Literal["stable", "warm", "critical"]
    active_bounty: BountyRead | None


class CompletionResponse(BaseModel):
    node: NodeRead
    newly_unlocked_node_ids: list[int]
    user_state: UserStateRead
    prompt_message: str


class BreakResponse(BaseModel):
    user_state: UserStateRead
    prompt_message: str


class ArchiveResponse(BaseModel):
    project_id: int
    completed_nodes: list[NodeRead]


class CommandRequest(BaseModel):
    project_id: int | None = None
    input: str


class ParsedCommand(BaseModel):
    action: Literal["create_node", "complete_node", "noop"]
    title: str | None = None
    estimate_minutes: int | None = None
    difficulty_score: float | None = None
    node_id: int | None = None


class CommandResponse(BaseModel):
    parsed_command: ParsedCommand
    applied: bool
    message: str
    created_node: NodeRead | None = None
    user_state: UserStateRead | None = None


class PlannerRequest(BaseModel):
    goal: str = Field(min_length=10, max_length=400)
    deadline: str | None = None
    weekly_hours: int | None = Field(default=None, ge=1, le=80)
    priority: Literal["low", "medium", "high"] = "medium"


class PlannerTask(BaseModel):
    title: str
    phase_label: str
    description: str
    estimate_minutes: int
    difficulty_score: float


class PlannerResponse(BaseModel):
    project: ProjectRead
    project_summary: str
    explanation: str
    recommended_next_step: str
    phases: list[PhaseGroup]


class TaskMoveRequest(BaseModel):
    board_status: BoardStatus


class TaskProgressRequest(BaseModel):
    progress_percent: int = Field(ge=0, le=100)
    progress_note: str | None = None
