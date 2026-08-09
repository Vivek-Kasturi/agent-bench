"""The single Investigation Agent (doc sections 14-16): a small LangGraph
loop — planner ⇄ execute_tools, then verifier — rather than six specialized
agents or twenty nodes. "Reasoning" and "decision" in the doc's diagram are
just further planner turns: the planner either asks for more tools or
produces the final structured answer, so one conditional loop covers both
without extra nodes.

Everything the agent does is logged into state["tool_calls"], which becomes
the structured execution trace (doc section 16) — the single most valuable
artifact this project produces.
"""
from __future__ import annotations

import json
import time

from langgraph.graph import END, START, StateGraph

from app.agents.parsing import parse_final_answer
from app.agents.prompts import SYSTEM_PROMPT, build_task_prompt
from app.agents.state import AgentState
from app.agents.tool_schemas import FRAUD_TOOL_SCHEMAS
from app.mcp.client import FraudMCPClient
from app.providers.base import ModelProvider

MAX_PLANNER_STEPS = 8


def _tool_call_to_openai(tc) -> dict:
    return {
        "id": tc.id,
        "type": "function",
        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
    }


def build_graph(provider: ModelProvider, mcp: FraudMCPClient):
    async def planner(state: AgentState) -> dict:
        step_count = state["step_count"] + 1

        if step_count > MAX_PLANNER_STEPS:
            # Safety valve: force a conservative final answer rather than
            # looping forever (or racking up API cost) if the model can't
            # converge on a decision.
            forced = (
                "DECISION: MANUAL_REVIEW\nEVIDENCE: none\n"
                "REASONING: Exceeded maximum reasoning steps without reaching "
                "a confident decision; defaulting to manual review."
            )
            return {"final_answer": forced, "step_count": step_count, "pending_tool_calls": []}

        try:
            resp = await provider.generate(state["messages"], tools=FRAUD_TOOL_SCHEMAS)
        except Exception as e:  # noqa: BLE001 - provider already retried internally; this is terminal
            new_trace = list(state["tool_calls"])
            new_trace.append({
                "step": len(new_trace) + 1,
                "type": "provider_error",
                "error": str(e),
            })
            forced = (
                "DECISION: MANUAL_REVIEW\nEVIDENCE: none\n"
                f"REASONING: Model provider failed after retries ({e.__class__.__name__}); "
                "defaulting to manual review rather than guessing."
            )
            return {
                "final_answer": forced,
                "tool_calls": new_trace,
                "step_count": step_count,
                "pending_tool_calls": [],
            }

        if resp.tool_calls:
            assistant_msg = {
                "role": "assistant",
                "content": resp.content,
                "tool_calls": [_tool_call_to_openai(tc) for tc in resp.tool_calls],
            }
            return {
                "messages": state["messages"] + [assistant_msg],
                "pending_tool_calls": resp.tool_calls,
                "step_count": step_count,
            }

        return {
            "messages": state["messages"] + [{"role": "assistant", "content": resp.content}],
            "final_answer": resp.content,
            "pending_tool_calls": [],
            "step_count": step_count,
        }

    async def execute_tools(state: AgentState) -> dict:
        new_messages = list(state["messages"])
        new_trace = list(state["tool_calls"])

        for tc in state["pending_tool_calls"]:
            result = await mcp.call(tc.name, **tc.arguments)
            new_trace.append({
                "step": len(new_trace) + 1,
                "type": "tool_call",
                "tool": tc.name,
                "arguments": tc.arguments,
                "result": result,
            })
            new_messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            })

        return {"messages": new_messages, "tool_calls": new_trace, "pending_tool_calls": []}

    def route_after_planner(state: AgentState) -> str:
        return "execute_tools" if state["pending_tool_calls"] else "verifier"

    def verifier(state: AgentState) -> dict:
        decision, evidence, parsed_cleanly = parse_final_answer(state["final_answer"])
        return {"decision": decision, "evidence": evidence}

    graph = StateGraph(AgentState)
    graph.add_node("planner", planner)
    graph.add_node("execute_tools", execute_tools)
    graph.add_node("verifier", verifier)
    graph.add_edge(START, "planner")
    graph.add_conditional_edges("planner", route_after_planner, {
        "execute_tools": "execute_tools",
        "verifier": "verifier",
    })
    graph.add_edge("execute_tools", "planner")
    graph.add_edge("verifier", END)

    return graph.compile()


async def run_investigation(transaction_id: str, provider: ModelProvider, mcp: FraudMCPClient) -> dict:
    """Runs one full investigation and returns a structured execution trace
    matching doc section 16's shape."""
    initial_state: AgentState = {
        "task": build_task_prompt(transaction_id),
        "transaction_id": transaction_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_task_prompt(transaction_id)},
        ],
        "tool_calls": [],
        "pending_tool_calls": [],
        "decision": None,
        "evidence": [],
        "final_answer": None,
        "step_count": 0,
    }

    graph = build_graph(provider, mcp)

    start = time.monotonic()
    final_state = await graph.ainvoke(initial_state, {"recursion_limit": 60})
    latency_ms = int((time.monotonic() - start) * 1000)

    num_tool_calls = sum(1 for s in final_state["tool_calls"] if s["type"] == "tool_call")
    had_provider_error = any(s["type"] == "provider_error" for s in final_state["tool_calls"])

    return {
        "transaction_id": transaction_id,
        "model": getattr(provider, "model", provider.name),
        "steps": final_state["tool_calls"],
        "final_decision": final_state["decision"],
        "evidence": final_state["evidence"],
        "final_answer": final_state["final_answer"],
        "latency_ms": latency_ms,
        "num_tool_calls": num_tool_calls,
        "had_provider_error": had_provider_error,
    }
