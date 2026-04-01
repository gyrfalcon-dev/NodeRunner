from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from .auth import get_current_user_id
from .db import Base, engine, get_db
from .models import BoardStatus, DependencyEdge, Milestone, Node, NodeStatus, NodeType, Project
from .schemas import (
    ArchiveResponse,
    BoardPayload,
    BreakResponse,
    CommandRequest,
    CommandResponse,
    CompletionResponse,
    EdgeCreate,
    EdgeRead,
    GraphPayload,
    JournalPayload,
    JourneyPayload,
    MilestoneCreate,
    MilestoneRead,
    MilestoneUpdate,
    NodeCreate,
    NodeRead,
    NodeUpdate,
    OutlinePayload,
    PlannerRequest,
    PlannerResponse,
    ProjectCreate,
    ProjectRead,
    RoadmapPayload,
    TaskMoveRequest,
    TaskProgressRequest,
    UserStateRead,
)
from .services.ai import generate_prompt_message, parse_terminal_input
from .services.graph import complete_node, get_project_or_404, recompute_unlocks, rollup_progress, validate_edge
from .services.planner import (
    build_board_payload,
    build_journal_payload,
    build_journey_payload,
    build_outline_payload,
    build_plan_outline,
    build_roadmap_payload,
    create_project_plan,
    get_project_milestones,
    get_project_nodes,
)
from .services.progression import apply_checkpoint_progress, apply_completion_progress, apply_coolant_break, serialize_user_state


def ensure_local_schema() -> None:
    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    if "nodes" not in table_names:
        return

    node_columns = {column["name"] for column in inspector.get_columns("nodes")}
    with engine.begin() as connection:
        if "milestones" not in table_names:
            connection.execute(
                text(
                    "CREATE TABLE milestones (id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, title VARCHAR(255) NOT NULL, sort_order INTEGER DEFAULT 0, created_at DATETIME)"
                )
            )
        if "phase_label" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN phase_label VARCHAR(120)"))
        if "sort_order" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN sort_order INTEGER DEFAULT 0"))
        if "milestone_id" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN milestone_id INTEGER"))
        if "board_status" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN board_status VARCHAR(20) DEFAULT 'todo'"))
        if "progress_percent" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN progress_percent INTEGER DEFAULT 0"))
        if "progress_note" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN progress_note TEXT"))
        if "last_progress_at" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN last_progress_at DATETIME"))
        if "parent_id" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN parent_id INTEGER"))
        if "item_type" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN item_type VARCHAR(20) DEFAULT 'objective'"))
        if "last_touched_at" not in node_columns:
            connection.execute(text("ALTER TABLE nodes ADD COLUMN last_touched_at DATETIME"))
        connection.execute(text("UPDATE nodes SET item_type = 'objective' WHERE item_type IS NULL"))
        connection.execute(
            text(
                "INSERT INTO milestones (project_id, title, sort_order, created_at) "
                "SELECT DISTINCT nodes.project_id, COALESCE(nodes.phase_label, 'General'), 0, CURRENT_TIMESTAMP "
                "FROM nodes LEFT JOIN milestones ON milestones.project_id = nodes.project_id AND milestones.title = COALESCE(nodes.phase_label, 'General') "
                "WHERE milestones.id IS NULL"
            )
        )
        connection.execute(
            text(
                "UPDATE nodes SET milestone_id = (SELECT milestones.id FROM milestones WHERE milestones.project_id = nodes.project_id AND milestones.title = COALESCE(nodes.phase_label, 'General') LIMIT 1) "
                "WHERE milestone_id IS NULL"
            )
        )
        connection.execute(text("UPDATE nodes SET board_status = 'done' WHERE board_status IS NULL AND status = 'completed'"))
        connection.execute(text("UPDATE nodes SET board_status = 'todo' WHERE board_status IS NULL AND status != 'completed'"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    database_path = engine.url.database
    if database_path and not database_path.startswith(":memory:"):
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    ensure_local_schema()
    yield


app = FastAPI(title="NodeRunner API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_owned_node(db: Session, user_id: str, node_id: int) -> Node:
    node = db.scalar(select(Node).join(Project).where(Node.id == node_id, Project.owner_id == user_id))
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work item not found")
    return node


def _validate_parent(db: Session, project_id: int, parent_id: int | None) -> Node | None:
    if parent_id is None:
        return None
    parent = db.scalar(select(Node).where(Node.id == parent_id, Node.project_id == project_id))
    if not parent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Parent work item not found in project")
    if parent.item_type == NodeType.checklist:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Checklist items cannot have children")
    return parent


def _touch_node(node: Node) -> None:
    node.last_touched_at = datetime.utcnow()


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/me/state", response_model=UserStateRead)
def read_user_state(db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> UserStateRead:
    return serialize_user_state(db, user_id)


@app.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Project:
    project = Project(owner_id=user_id, title=payload.title, summary=payload.summary)
    db.add(project)
    db.flush()
    db.commit()
    db.refresh(project)
    return project


@app.get("/projects", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> list[Project]:
    return db.scalars(select(Project).where(Project.owner_id == user_id).order_by(Project.updated_at.desc())).all()


@app.post("/milestones", response_model=MilestoneRead, status_code=status.HTTP_201_CREATED)
def create_milestone(
    payload: MilestoneCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Milestone:
    get_project_or_404(db, user_id, payload.project_id)
    milestone = Milestone(project_id=payload.project_id, title=payload.title, sort_order=payload.sort_order)
    db.add(milestone)
    db.flush()
    db.commit()
    db.refresh(milestone)
    return milestone


@app.patch("/milestones/{milestone_id}", response_model=MilestoneRead)
def update_milestone(
    milestone_id: int,
    payload: MilestoneUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Milestone:
    milestone = db.scalar(select(Milestone).join(Project).where(Milestone.id == milestone_id, Project.owner_id == user_id))
    if not milestone:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(milestone, field, value)
    db.commit()
    db.refresh(milestone)
    return milestone


@app.post("/planner/generate", response_model=PlannerResponse, status_code=status.HTTP_201_CREATED)
def generate_plan(
    payload: PlannerRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> PlannerResponse:
    summary, _, recommended_next_step = build_plan_outline(payload)
    project = create_project_plan(db, user_id, payload)
    recompute_unlocks(db, project.id)
    rollup_progress(db, project.id)
    db.commit()
    db.refresh(project)
    roadmap = build_roadmap_payload(project, get_project_nodes(db, project.id))
    return PlannerResponse(
        project=project,
        project_summary=summary,
        explanation=roadmap.explanation,
        recommended_next_step=recommended_next_step,
        phases=roadmap.phases,
    )


@app.get("/projects/{project_id}/roadmap", response_model=RoadmapPayload)
def read_roadmap(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> RoadmapPayload:
    project = get_project_or_404(db, user_id, project_id)
    recompute_unlocks(db, project_id)
    rollup_progress(db, project_id)
    db.commit()
    return build_roadmap_payload(project, get_project_nodes(db, project_id))


@app.get("/projects/{project_id}/board", response_model=BoardPayload)
def read_board(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> BoardPayload:
    project = get_project_or_404(db, user_id, project_id)
    rollup_progress(db, project_id)
    db.commit()
    return build_board_payload(project, get_project_milestones(db, project_id), get_project_nodes(db, project_id))


@app.get("/projects/{project_id}/outline", response_model=OutlinePayload)
def read_outline(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> OutlinePayload:
    project = get_project_or_404(db, user_id, project_id)
    rollup_progress(db, project_id)
    db.commit()
    return build_outline_payload(project, get_project_milestones(db, project_id), get_project_nodes(db, project_id))


@app.get("/projects/{project_id}/journey", response_model=JourneyPayload)
def read_journey(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> JourneyPayload:
    project = get_project_or_404(db, user_id, project_id)
    rollup_progress(db, project_id)
    db.commit()
    return build_journey_payload(project, get_project_milestones(db, project_id), get_project_nodes(db, project_id))


@app.get("/projects/{project_id}/journal", response_model=JournalPayload)
def read_journal(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> JournalPayload:
    project = get_project_or_404(db, user_id, project_id)
    return build_journal_payload(project, db)


@app.get("/projects/{project_id}/graph", response_model=GraphPayload)
def read_graph(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> GraphPayload:
    project = get_project_or_404(db, user_id, project_id)
    recompute_unlocks(db, project_id)
    rollup_progress(db, project_id)
    db.commit()
    nodes = get_project_nodes(db, project_id)
    edges = db.scalars(select(DependencyEdge).where(DependencyEdge.project_id == project_id)).all()
    return GraphPayload(project=project, nodes=[NodeRead.model_validate(node) for node in nodes], edges=edges)


@app.post("/nodes", response_model=NodeRead, status_code=status.HTTP_201_CREATED)
def create_node(payload: NodeCreate, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> Node:
    get_project_or_404(db, user_id, payload.project_id)
    parent = _validate_parent(db, payload.project_id, payload.parent_id)
    milestone = None
    milestone_id = payload.milestone_id
    if parent:
        milestone_id = parent.milestone_id
    if milestone_id is not None:
        milestone = db.scalar(select(Milestone).where(Milestone.id == milestone_id, Milestone.project_id == payload.project_id))
        if not milestone:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Milestone not found in project")

    item_type = payload.item_type
    if parent and item_type == NodeType.objective:
        item_type = NodeType.subobjective

    node = Node(
        project_id=payload.project_id,
        milestone_id=milestone_id,
        parent_id=payload.parent_id,
        item_type=item_type,
        title=payload.title,
        phase_label=milestone.title if milestone else (payload.phase_label or parent.phase_label if parent else payload.phase_label),
        sort_order=payload.sort_order,
        description=payload.description,
        estimate_minutes=payload.estimate_minutes,
        difficulty_score=payload.difficulty_score,
        progress_note=payload.progress_note,
        status=NodeStatus.available,
        board_status=BoardStatus.todo,
        last_touched_at=datetime.utcnow(),
    )
    db.add(node)
    db.flush()
    recompute_unlocks(db, payload.project_id)
    rollup_progress(db, payload.project_id)
    db.commit()
    db.refresh(node)
    return node


@app.patch("/nodes/{node_id}", response_model=NodeRead)
def update_node(
    node_id: int,
    payload: NodeUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Node:
    node = _get_owned_node(db, user_id, node_id)
    if payload.parent_id is not None and payload.parent_id != node.parent_id:
        parent = _validate_parent(db, node.project_id, payload.parent_id)
        node.parent_id = payload.parent_id
        if parent:
            node.milestone_id = parent.milestone_id
            node.phase_label = parent.phase_label
    for field, value in payload.model_dump(exclude_unset=True, exclude={"parent_id"}).items():
        setattr(node, field, value)
    if payload.milestone_id is not None:
        milestone = db.scalar(select(Milestone).where(Milestone.id == payload.milestone_id, Milestone.project_id == node.project_id))
        if not milestone:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Milestone not found in project")
        node.phase_label = milestone.title
    _touch_node(node)
    recompute_unlocks(db, node.project_id)
    rollup_progress(db, node.project_id)
    db.commit()
    db.refresh(node)
    return node


@app.post("/nodes/{node_id}/move", response_model=NodeRead)
def move_node(
    node_id: int,
    payload: TaskMoveRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Node:
    node = _get_owned_node(db, user_id, node_id)
    if node.parent_id is not None and node.item_type == NodeType.checklist and payload.board_status == BoardStatus.done:
        node.progress_percent = 100

    node.board_status = payload.board_status
    if payload.board_status == BoardStatus.todo:
        node.status = NodeStatus.available if node.status != NodeStatus.locked else NodeStatus.locked
        node.completed_at = None
        if not node.children:
            node.progress_percent = 0
    elif payload.board_status == BoardStatus.in_progress:
        node.status = NodeStatus.in_progress if node.status != NodeStatus.locked else NodeStatus.locked
        node.completed_at = None
        if node.progress_percent == 0 and not node.children:
            node.progress_percent = 5
    elif payload.board_status == BoardStatus.done:
        if node.status == NodeStatus.locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blocked work items cannot be marked done yet")
        if not node.children:
            complete_node(db, node)
            node.progress_percent = 100
            apply_completion_progress(db, user_id, node)
        else:
            for child in node.children:
                child.progress_percent = 100
                child.board_status = BoardStatus.done
                child.status = NodeStatus.completed
                child.completed_at = child.completed_at or datetime.utcnow()
            node.progress_percent = 100
            node.status = NodeStatus.completed
            node.completed_at = datetime.utcnow()
        node.last_progress_at = datetime.utcnow()
    _touch_node(node)
    recompute_unlocks(db, node.project_id)
    rollup_progress(db, node.project_id)
    db.commit()
    db.refresh(node)
    return node


@app.post("/nodes/{node_id}/progress", response_model=NodeRead)
def update_node_progress(
    node_id: int,
    payload: TaskProgressRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> Node:
    node = _get_owned_node(db, user_id, node_id)
    if node.status == NodeStatus.locked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blocked work items cannot accept progress updates yet")
    if node.children:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Update child items or checklists to move this objective forward")

    previous_progress = node.progress_percent
    node.progress_percent = payload.progress_percent
    if payload.progress_note is not None:
        node.progress_note = payload.progress_note
    node.last_progress_at = datetime.utcnow()
    _touch_node(node)

    if node.board_status == BoardStatus.todo and payload.progress_percent > 0:
        node.board_status = BoardStatus.in_progress
        node.status = NodeStatus.in_progress

    if payload.progress_percent >= 100:
        node.progress_percent = 100
        node.board_status = BoardStatus.done
        if node.status != NodeStatus.completed:
            complete_node(db, node)
            apply_completion_progress(db, user_id, node)
    else:
        delta = max(node.progress_percent - previous_progress, 0)
        if delta > 0:
            apply_checkpoint_progress(db, user_id, node, delta)
        if node.progress_percent > 0:
            node.board_status = BoardStatus.in_progress
            node.status = NodeStatus.in_progress
        else:
            node.board_status = BoardStatus.todo
            node.status = NodeStatus.available
        node.completed_at = None

    recompute_unlocks(db, node.project_id)
    rollup_progress(db, node.project_id)
    db.commit()
    db.refresh(node)
    return node


@app.post("/edges", response_model=EdgeRead, status_code=status.HTTP_201_CREATED)
def create_edge(payload: EdgeCreate, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> DependencyEdge:
    get_project_or_404(db, user_id, payload.project_id)
    validate_edge(db, payload.project_id, payload.source_node_id, payload.target_node_id)
    edge = DependencyEdge(project_id=payload.project_id, source_node_id=payload.source_node_id, target_node_id=payload.target_node_id)
    db.add(edge)
    recompute_unlocks(db, payload.project_id)
    db.commit()
    db.refresh(edge)
    return edge


@app.post("/nodes/{node_id}/complete", response_model=CompletionResponse)
def complete_node_endpoint(node_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> CompletionResponse:
    node = _get_owned_node(db, user_id, node_id)
    if node.status == NodeStatus.locked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Locked items cannot be completed")
    if node.children:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Complete the child objectives first")
    if node.status == NodeStatus.completed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Work item is already completed")
    complete_node(db, node)
    node.board_status = BoardStatus.done
    node.progress_percent = 100
    node.last_progress_at = datetime.utcnow()
    _touch_node(node)
    state = apply_completion_progress(db, user_id, node)
    newly_unlocked = recompute_unlocks(db, node.project_id)
    rollup_progress(db, node.project_id)
    prompt = generate_prompt_message(state.level, "stable", len(newly_unlocked))
    db.commit()
    db.refresh(node)
    return CompletionResponse(
        node=node,
        newly_unlocked_node_ids=newly_unlocked,
        user_state=serialize_user_state(db, user_id),
        prompt_message=prompt,
    )


@app.post("/me/break", response_model=BreakResponse)
def take_break(db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> BreakResponse:
    state = apply_coolant_break(db, user_id)
    db.commit()
    return BreakResponse(user_state=serialize_user_state(db, user_id), prompt_message=generate_prompt_message(state.level, "stable", 0))


@app.get("/projects/{project_id}/archive", response_model=ArchiveResponse)
def read_archive(project_id: int, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)) -> ArchiveResponse:
    get_project_or_404(db, user_id, project_id)
    completed_nodes = db.scalars(
        select(Node).where(Node.project_id == project_id, Node.status == NodeStatus.completed).order_by(Node.completed_at.desc())
    ).all()
    return ArchiveResponse(project_id=project_id, completed_nodes=[NodeRead.model_validate(node) for node in completed_nodes])


@app.post("/terminal/command", response_model=CommandResponse)
def handle_terminal_command(
    payload: CommandRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> CommandResponse:
    parsed = parse_terminal_input(payload.input)
    if parsed.action == "create_node" and payload.project_id is not None and parsed.title:
        get_project_or_404(db, user_id, payload.project_id)
        node = Node(
            project_id=payload.project_id,
            milestone_id=None,
            title=parsed.title,
            phase_label="Inbox",
            sort_order=999,
            estimate_minutes=parsed.estimate_minutes or 30,
            difficulty_score=parsed.difficulty_score or 1.0,
            item_type=NodeType.objective,
            status=NodeStatus.available,
            board_status=BoardStatus.todo,
            last_touched_at=datetime.utcnow(),
        )
        db.add(node)
        db.flush()
        recompute_unlocks(db, payload.project_id)
        rollup_progress(db, payload.project_id)
        db.commit()
        db.refresh(node)
        return CommandResponse(
            parsed_command=parsed,
            applied=True,
            message="Added to your workspace.",
            created_node=node,
            user_state=serialize_user_state(db, user_id),
        )
    return CommandResponse(parsed_command=parsed, applied=False, message="Command not recognized.")
