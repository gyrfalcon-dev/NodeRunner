from collections import defaultdict, deque
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import BoardStatus, DependencyEdge, Node, NodeStatus, NodeType, Project


def get_project_or_404(db: Session, owner_id: str, project_id: int) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == owner_id))
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def get_node_or_404(db: Session, project_id: int, node_id: int) -> Node:
    node = db.scalar(select(Node).where(Node.id == node_id, Node.project_id == project_id))
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    return node


def validate_edge(db: Session, project_id: int, source_node_id: int, target_node_id: int) -> None:
    if source_node_id == target_node_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Self-referential edges are not allowed")

    nodes = db.scalars(select(Node).where(Node.project_id == project_id)).all()
    node_ids = {node.id for node in nodes}
    if source_node_id not in node_ids or target_node_id not in node_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Both nodes must exist in the project")

    existing = db.scalar(
        select(DependencyEdge).where(
            DependencyEdge.project_id == project_id,
            DependencyEdge.source_node_id == source_node_id,
            DependencyEdge.target_node_id == target_node_id,
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Edge already exists")

    adjacency: dict[int, list[int]] = defaultdict(list)
    for edge in db.scalars(select(DependencyEdge).where(DependencyEdge.project_id == project_id)).all():
        adjacency[edge.source_node_id].append(edge.target_node_id)
    adjacency[source_node_id].append(target_node_id)

    queue = deque([target_node_id])
    seen: set[int] = set()
    while queue:
        current = queue.popleft()
        if current == source_node_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Edge would create a cycle")
        if current in seen:
            continue
        seen.add(current)
        queue.extend(adjacency[current])


def recompute_unlocks(db: Session, project_id: int) -> list[int]:
    nodes = db.scalars(select(Node).where(Node.project_id == project_id)).all()
    edges = db.scalars(select(DependencyEdge).where(DependencyEdge.project_id == project_id)).all()

    node_lookup = {node.id: node for node in nodes}
    prerequisites: dict[int, list[int]] = defaultdict(list)
    for edge in edges:
        prerequisites[edge.target_node_id].append(edge.source_node_id)

    newly_unlocked: list[int] = []
    for node in nodes:
        if node.status == NodeStatus.completed:
            continue
        deps = prerequisites.get(node.id, [])
        should_unlock = not deps or all(node_lookup[dep].status == NodeStatus.completed for dep in deps)
        if should_unlock:
            next_status = NodeStatus.in_progress if node.status == NodeStatus.in_progress else NodeStatus.available
        else:
            next_status = NodeStatus.locked
        if node.status != next_status:
            if node.status == NodeStatus.locked and next_status == NodeStatus.available:
                newly_unlocked.append(node.id)
            node.status = next_status
    db.flush()
    return newly_unlocked


def rollup_progress(db: Session, project_id: int) -> None:
    nodes = db.scalars(select(Node).where(Node.project_id == project_id).order_by(Node.sort_order.desc(), Node.id.desc())).all()
    children_lookup: dict[int | None, list[Node]] = defaultdict(list)
    for node in nodes:
        children_lookup[node.parent_id].append(node)

    for node in nodes:
        children = children_lookup.get(node.id, [])
        if not children:
            continue
        progress = round(sum(child.progress_percent for child in children) / len(children))
        node.progress_percent = progress
        if progress >= 100:
            node.board_status = BoardStatus.done
            node.status = NodeStatus.completed
            node.completed_at = node.completed_at or datetime.utcnow()
        elif progress > 0:
            node.board_status = BoardStatus.in_progress
            node.status = NodeStatus.in_progress
            node.completed_at = None
        else:
            node.board_status = BoardStatus.todo
            node.status = NodeStatus.available
            node.completed_at = None
        if node.item_type == NodeType.checklist:
            node.estimate_minutes = 0
    db.flush()


def complete_node(db: Session, node: Node) -> Node:
    node.status = NodeStatus.completed
    node.completed_at = datetime.utcnow()
    db.flush()
    return node
