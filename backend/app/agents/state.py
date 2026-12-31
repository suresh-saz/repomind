from typing import TypedDict


class State(TypedDict, total=False):
    question: str
    index: object        # RepoIndex
    evidence: dict       # symbol id -> why it was collected, in order
    steps: list          # [{"n", "tool", "arg", "found"}]
    queue: list          # planned actions when no language model is available
    action: dict         # next action chosen by decide
    answer: str
    mode: str
    warnings: list
    planner_failed: bool
