import re

from ..schemas import ParsedCommand


COMMAND_PATTERN = re.compile(
    r'add node "(?P<title>[^"]+)"(?: --time (?P<time>\d+)m)?(?: --difficulty (?P<difficulty>\d(?:\.\d)?))?',
    re.IGNORECASE,
)


def parse_terminal_input(raw_input: str) -> ParsedCommand:
    text = raw_input.strip()
    match = COMMAND_PATTERN.search(text)
    if match:
        return ParsedCommand(
            action="create_node",
            title=match.group("title"),
            estimate_minutes=int(match.group("time") or 30),
            difficulty_score=float(match.group("difficulty") or 1.0),
        )

    if text.lower().startswith("complete node "):
        suffix = text[len("complete node ") :].strip()
        if suffix.isdigit():
            return ParsedCommand(action="complete_node", node_id=int(suffix))

    natural_add = re.search(r"(add|create|plan)\s+(?:a\s+)?task\s+(?P<title>.+)", text, re.IGNORECASE)
    if natural_add:
        return ParsedCommand(
            action="create_node",
            title=natural_add.group("title").strip(),
            estimate_minutes=30,
            difficulty_score=1.0,
        )

    return ParsedCommand(action="noop")


def generate_prompt_message(level: int, heat_state: str, unlocked_count: int) -> str:
    if heat_state == "critical":
        return "System Administrator: Thermal load is critical. Route through a coolant break before pursuing another high-value node."
    if unlocked_count > 0:
        return f"System Administrator: {unlocked_count} fresh node pathways are now visible. Push the branch while momentum is high."
    if level >= 5:
        return "System Administrator: Core systems are stable. Maintain cadence and convert available nodes into archive mass."
    return "System Administrator: Network integrity improved. Select the next available node and keep the chain advancing."

