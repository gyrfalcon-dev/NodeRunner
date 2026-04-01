from __future__ import annotations

from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import BoardStatus, Milestone, Node, NodeStatus, NodeType, Project, SessionLog
from ..schemas import (
    BoardColumn,
    BoardPayload,
    JournalEntry,
    JournalPayload,
    JourneyPayload,
    MilestoneBoardGroup,
    MilestoneProgressRead,
    MilestoneRead,
    NodeRead,
    OutlineMilestoneGroup,
    OutlinePayload,
    PhaseGroup,
    PlannerRequest,
    ProjectRead,
    RoadmapPayload,
)


def build_plan_outline(request: PlannerRequest) -> tuple[str, list[dict[str, object]], str]:
    goal = request.goal.strip().rstrip(".")
    summary_bits = [goal]
    if request.deadline:
        summary_bits.append(f"Deadline: {request.deadline}")
    if request.weekly_hours:
        summary_bits.append(f"Weekly time: about {request.weekly_hours} hours")
    summary = ". ".join(summary_bits) + "."

    lower_goal = goal.lower()
    if "game" in lower_goal:
        tasks = [
            {
                "milestone": "Core Systems",
                "title": "Define the first playable loop",
                "description": "Write down the smallest version of the game that proves the core loop is fun.",
                "children": [
                    {"title": "State the player goal", "description": "Clarify what the player is trying to do."},
                    {"title": "List the win and fail states", "description": "Define how a run ends."},
                ],
            },
            {
                "milestone": "Shop System",
                "title": "Build the first shop flow",
                "description": "Create the first version of the shop experience from landing to purchase.",
                "children": [
                    {"title": "Main shop page", "description": "Layout, featured items, and navigation."},
                    {"title": "Item detail flow", "description": "Secondary detail view and buy CTA."},
                    {"title": "Currency display", "description": "Show balances and update after purchase."},
                ],
            },
            {
                "milestone": "Minigame",
                "title": "Ship one complete minigame slice",
                "description": "Pick one minigame and make the full gameplay loop playable.",
                "children": [
                    {"title": "Arena object behavior", "description": "Movement, reset, and arena logic."},
                    {"title": "Player tracking", "description": "Track where players stand and award progress."},
                    {"title": "Announcer calls", "description": "Trigger lines at the right moments."},
                ],
            },
        ]
    else:
        tasks = [
            {
                "milestone": "Foundation",
                "title": "Define the outcome clearly",
                "description": "Write what done looks like in plain language.",
                "children": [
                    {"title": "Success criteria", "description": "What needs to exist for this to count as done?"},
                    {"title": "Open questions", "description": "What is still unclear or risky?"},
                ],
            },
            {
                "milestone": "Execution",
                "title": "Break the work into focused objectives",
                "description": "Create the first useful structure for the project.",
                "children": [
                    {"title": "Main build path", "description": "The core work that creates the result."},
                    {"title": "Polish and review", "description": "Finishing touches and verification."},
                ],
            },
        ]

    explanation = (
        "The plan starts with milestone buckets and then gives each milestone one bigger objective with smaller child objectives. "
        "That structure is meant to be edited by you, not treated as fixed."
    )
    return summary, tasks, str(tasks[0]["title"])


def create_project_plan(db: Session, user_id: str, request: PlannerRequest) -> Project:
    summary, tasks, _ = build_plan_outline(request)
    project = Project(owner_id=user_id, title=request.goal[:80], summary=summary)
    db.add(project)
    db.flush()

    for milestone_index, task_group in enumerate(tasks):
        milestone = Milestone(project_id=project.id, title=str(task_group["milestone"]), sort_order=milestone_index)
        db.add(milestone)
        db.flush()

        parent = Node(
            project_id=project.id,
            milestone_id=milestone.id,
            item_type=NodeType.objective,
            title=str(task_group["title"]),
            phase_label=milestone.title,
            sort_order=0,
            description=str(task_group["description"]),
            estimate_minutes=120,
            difficulty_score=1.5,
            status=NodeStatus.available,
            board_status=BoardStatus.todo,
        )
        db.add(parent)
        db.flush()

        for child_index, child in enumerate(task_group.get("children", [])):
            node = Node(
                project_id=project.id,
                milestone_id=milestone.id,
                parent_id=parent.id,
                item_type=NodeType.subobjective,
                title=str(child["title"]),
                phase_label=milestone.title,
                sort_order=child_index,
                description=str(child["description"]),
                estimate_minutes=60,
                difficulty_score=1.1,
                status=NodeStatus.available,
                board_status=BoardStatus.todo,
            )
            db.add(node)
            db.flush()
    db.flush()
    return project


def get_project_nodes(db: Session, project_id: int) -> list[Node]:
    return db.scalars(select(Node).where(Node.project_id == project_id).order_by(Node.sort_order.asc(), Node.id.asc())).all()


def get_project_milestones(db: Session, project_id: int) -> list[Milestone]:
    return db.scalars(select(Milestone).where(Milestone.project_id == project_id).order_by(Milestone.sort_order.asc(), Milestone.id.asc())).all()


def _serialize_tree(node: Node, children_lookup: dict[int | None, list[Node]]) -> NodeRead:
    return NodeRead(
        id=node.id,
        project_id=node.project_id,
        milestone_id=node.milestone_id,
        parent_id=node.parent_id,
        item_type=node.item_type,
        title=node.title,
        phase_label=node.phase_label,
        sort_order=node.sort_order,
        description=node.description,
        estimate_minutes=node.estimate_minutes,
        difficulty_score=node.difficulty_score,
        progress_percent=node.progress_percent,
        progress_note=node.progress_note,
        last_progress_at=node.last_progress_at,
        last_touched_at=node.last_touched_at,
        status=node.status,
        board_status=node.board_status,
        created_at=node.created_at,
        updated_at=node.updated_at,
        completed_at=node.completed_at,
        children=[_serialize_tree(child, children_lookup) for child in children_lookup.get(node.id, [])],
    )


def serialize_node_tree(nodes: list[Node]) -> list[NodeRead]:
    children_lookup: dict[int | None, list[Node]] = defaultdict(list)
    for node in nodes:
        children_lookup[node.parent_id].append(node)
    for child_nodes in children_lookup.values():
        child_nodes.sort(key=lambda item: (item.sort_order, item.id))
    return [_serialize_tree(node, children_lookup) for node in children_lookup.get(None, [])]


def _find_current_focus(nodes: list[Node]) -> str:
    for node in nodes:
        if node.parent_id is None and node.board_status != BoardStatus.done:
            return node.title
    return "You cleared this project. Add the next milestone."


def _milestone_completion(nodes: list[Node]) -> int:
    roots = [node for node in nodes if node.parent_id is None]
    if not roots:
        return 0
    return round(sum(node.progress_percent for node in roots) / len(roots))


def _momentum_label(nodes: list[Node]) -> str:
    recent = [node for node in nodes if node.last_touched_at and node.last_touched_at >= datetime.utcnow() - timedelta(days=3)]
    if len(recent) >= 3:
        return "Strong momentum"
    if recent:
        return "Active this week"
    return "Waiting for a push"


def build_board_payload(project: Project, milestones: list[Milestone], nodes: list[Node]) -> BoardPayload:
    grouped_nodes: dict[int | None, list[Node]] = defaultdict(list)
    children_lookup: dict[int | None, list[Node]] = defaultdict(list)
    for node in nodes:
        grouped_nodes[node.milestone_id].append(node)
        children_lookup[node.parent_id].append(node)

    milestone_groups: list[MilestoneBoardGroup] = []
    for milestone in milestones:
        milestone_nodes = grouped_nodes.get(milestone.id, [])
        root_nodes = [node for node in milestone_nodes if node.parent_id is None]
        columns = [
            BoardColumn(
                title="To Do",
                key=BoardStatus.todo,
                tasks=[_serialize_tree(node, children_lookup) for node in root_nodes if node.board_status == BoardStatus.todo],
            ),
            BoardColumn(
                title="In Progress",
                key=BoardStatus.in_progress,
                tasks=[_serialize_tree(node, children_lookup) for node in root_nodes if node.board_status == BoardStatus.in_progress],
            ),
            BoardColumn(
                title="Done",
                key=BoardStatus.done,
                tasks=[_serialize_tree(node, children_lookup) for node in root_nodes if node.board_status == BoardStatus.done],
            ),
        ]
        milestone_groups.append(
            MilestoneBoardGroup(
                milestone=MilestoneRead.model_validate(milestone),
                columns=columns,
                completion_percent=_milestone_completion(milestone_nodes),
                momentum_label=_momentum_label(milestone_nodes),
            )
        )

    highlighted = next((node.id for node in nodes if node.parent_id is None and node.board_status != BoardStatus.done), None)
    return BoardPayload(project=ProjectRead.model_validate(project), milestones=milestone_groups, highlighted_task_id=highlighted)


def build_outline_payload(project: Project, milestones: list[Milestone], nodes: list[Node]) -> OutlinePayload:
    grouped_nodes: dict[int | None, list[Node]] = defaultdict(list)
    for node in nodes:
        grouped_nodes[node.milestone_id].append(node)

    milestones_payload = []
    for milestone in milestones:
        milestone_nodes = grouped_nodes.get(milestone.id, [])
        milestones_payload.append(
            OutlineMilestoneGroup(
                milestone=MilestoneRead.model_validate(milestone),
                root_items=serialize_node_tree(milestone_nodes),
                completion_percent=_milestone_completion(milestone_nodes),
            )
        )
    return OutlinePayload(project=ProjectRead.model_validate(project), milestones=milestones_payload)


def build_roadmap_payload(project: Project, nodes: list[Node]) -> RoadmapPayload:
    grouped: dict[str, list[Node]] = OrderedDict()
    for node in sorted(nodes, key=lambda item: (item.phase_label or "", item.sort_order, item.id)):
        if node.parent_id is not None:
            continue
        phase = node.phase_label or "General"
        grouped.setdefault(phase, []).append(node)

    phases = [
        PhaseGroup(title=phase, summary="A milestone in your project journey.", tasks=serialize_node_tree(items))
        for phase, items in grouped.items()
    ]
    available = [node for node in nodes if node.parent_id is None and node.board_status != BoardStatus.done]
    next_task = available[0].title if available else "Review the finished project and choose what to build next."
    return RoadmapPayload(
        project=ProjectRead.model_validate(project),
        project_summary=project.summary or "A structured project plan.",
        recommended_next_step=next_task,
        explanation="Each milestone holds larger objectives, and each objective can expand into smaller steps and checklists.",
        phases=phases,
        available_tasks=serialize_node_tree(available),
    )


def build_journey_payload(project: Project, milestones: list[Milestone], nodes: list[Node]) -> JourneyPayload:
    root_nodes = [node for node in nodes if node.parent_id is None]
    total = len(root_nodes)
    percent = round(sum(node.progress_percent for node in root_nodes) / total) if total else 0
    active_progress_count = len([node for node in nodes if node.board_status == BoardStatus.in_progress and node.progress_percent > 0])

    progress_by_milestone: list[MilestoneProgressRead] = []
    for milestone in milestones:
        items = [node for node in nodes if node.milestone_id == milestone.id and node.parent_id is None]
        completed = len([node for node in items if node.board_status == BoardStatus.done])
        progress_by_milestone.append(
            MilestoneProgressRead(
                id=milestone.id,
                title=milestone.title,
                total_tasks=len(items),
                completed_tasks=completed,
                completion_percent=_milestone_completion(items),
                momentum_label=_momentum_label([node for node in nodes if node.milestone_id == milestone.id]),
            )
        )

    boss_objectives = [node.title for node in root_nodes if node.children and node.board_status != BoardStatus.done][:3]
    ranked = sorted(progress_by_milestone, key=lambda item: item.completion_percent)
    project_health = [
        f"{item.title} is strongest at {item.completion_percent}%." for item in sorted(progress_by_milestone, key=lambda entry: entry.completion_percent, reverse=True)[:1]
    ]
    if ranked:
        project_health.append(f"{ranked[0].title} needs attention next.")

    if percent == 0:
        streak = "Start with one clear objective and let the progress build from there."
    elif percent < 100:
        streak = "Every child objective moves its parent. Small wins count."
    else:
        streak = "Project summit reached. Take a beat, then choose the next climb."

    return JourneyPayload(
        project=ProjectRead.model_validate(project),
        summary=project.summary or "A guided plan built from your goal.",
        completion_percent=percent,
        current_focus=_find_current_focus(root_nodes),
        streak_message=streak,
        milestones=progress_by_milestone,
        active_progress_count=active_progress_count,
        boss_objectives=boss_objectives,
        project_health=project_health,
    )


def build_journal_payload(project: Project, db: Session) -> JournalPayload:
    entries = db.scalars(
        select(SessionLog).where(SessionLog.project_id == project.id).order_by(SessionLog.created_at.desc()).limit(8)
    ).all()
    if not entries:
        recap = "No session recap yet. Progress updates and completions will show up here."
    else:
        recap = f"{len(entries)} recent wins logged for this project."
    return JournalPayload(
        project=ProjectRead.model_validate(project),
        recap=recap,
        entries=[JournalEntry(title=entry.event_type.replace("_", " ").title(), detail=entry.note or "", created_at=entry.created_at) for entry in entries],
    )
