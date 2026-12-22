"""The person's own work (roadmap FC6 step 4, moved here by MR4): the flows and where a run is. Their tasks are
`my_work.list_my_tasks` (MR5)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ...services import assistant
from ..tool_spec import ToolSpec, not_found

INSTRUCTIONS = ("list_workflows, get_run_status and explain_execution read the flows and the person's runs; nothing "
                "can be decided or approved here, the person does that in the Andar 42 panel.")


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: int = Field(ge=1, le=2_147_483_647)


def _run(answer):
    def handler(db, principal, args, now):
        found = answer(db, principal, args.run_id)
        if found is None:
            raise not_found("Run")
        return found
    return handler


TOOLS = (
    ToolSpec("list_workflows", "1", "The flows published in the projects you can open, at their latest version.",
             "assistant.work", NoArguments, lambda db, principal, args, now: assistant.list_workflows(db, principal)),
    ToolSpec("get_run_status", "1", "Where a run is now: its state, its current step and the tasks it waits for.",
             "assistant.work", RunArguments, _run(assistant.get_run_status)),
    ToolSpec("explain_execution", "1",
             "Each step a run went through, with the decision taken at each task and the outcome of each action.",
             "assistant.work", RunArguments, _run(assistant.explain_execution)),
)
