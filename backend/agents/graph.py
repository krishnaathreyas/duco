from __future__ import annotations

from langgraph.graph import END, StateGraph

from backend.agents.nodes import (
    cob_reasoning_node,
    coding_lookup_node,
    financial_opt_node,
    human_review_checkpoint_node,
    intake_node,
    medical_doc_node,
    pending_eob_halt_node,
    preauth_node,
    reporting_node,
    supervisor_final_node,
    supervisor_pre_cob_node,
)
from backend.agents.state import WorkflowState


def _route_after_medical_doc(state: WorkflowState) -> str:
    if state.get("coding_lookup_needed") and not state.get("coding_lookup_completed"):
        return "coding_lookup"
    return "supervisor_pre_cob"


def _route_after_pre_cob(state: WorkflowState) -> str:
    return state.get("next_route", "cob_reasoning")


def _route_after_cob(state: WorkflowState) -> str:
    route = state.get("next_route", "financial_opt")
    if route == "retry":
        return "cob_reasoning"
    if route == "pending_halt":
        return "pending_eob_halt"
    return "financial_opt"


def _route_after_financial(state: WorkflowState) -> str:
    route = state.get("next_route", "preauth")
    if route == "retry":
        return "financial_opt"
    if route == "pending_halt":
        return "pending_eob_halt"
    if route == "audit_halt":
        return "supervisor_final"
    return "preauth"


def build_duco_workflow():
    """Compile the stateful LangGraph multi-agent orchestration graph for DuCO-Agent."""
    graph = StateGraph(WorkflowState)

    graph.add_node("intake", intake_node)
    graph.add_node("medical_doc", medical_doc_node)
    graph.add_node("coding_lookup", coding_lookup_node)
    graph.add_node("supervisor_pre_cob", supervisor_pre_cob_node)
    graph.add_node("human_review_checkpoint", human_review_checkpoint_node)
    graph.add_node("cob_reasoning", cob_reasoning_node)
    graph.add_node("financial_opt", financial_opt_node)
    graph.add_node("pending_eob_halt", pending_eob_halt_node)
    graph.add_node("preauth", preauth_node)
    graph.add_node("reporting", reporting_node)
    graph.add_node("supervisor_final", supervisor_final_node)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "medical_doc")

    graph.add_conditional_edges(
        "medical_doc",
        _route_after_medical_doc,
        {
            "coding_lookup": "coding_lookup",
            "supervisor_pre_cob": "supervisor_pre_cob",
        },
    )
    graph.add_edge("coding_lookup", "supervisor_pre_cob")

    graph.add_conditional_edges(
        "supervisor_pre_cob",
        _route_after_pre_cob,
        {
            "human_review": "human_review_checkpoint",
            "cob_reasoning": "cob_reasoning",
        },
    )
    graph.add_edge("human_review_checkpoint", END)

    graph.add_conditional_edges(
        "cob_reasoning",
        _route_after_cob,
        {
            "cob_reasoning": "cob_reasoning",
            "pending_eob_halt": "pending_eob_halt",
            "financial_opt": "financial_opt",
        },
    )

    graph.add_conditional_edges(
        "financial_opt",
        _route_after_financial,
        {
            "financial_opt": "financial_opt",
            "pending_eob_halt": "pending_eob_halt",
            "supervisor_final": "supervisor_final",
            "preauth": "preauth",
        },
    )

    graph.add_edge("pending_eob_halt", "reporting")
    graph.add_edge("preauth", "reporting")
    graph.add_edge("reporting", "supervisor_final")
    graph.add_edge("supervisor_final", END)

    return graph.compile()
