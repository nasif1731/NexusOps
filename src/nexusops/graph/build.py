from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from nexusops.graph import nodes
from nexusops.graph.state import NexusState


def build_graph():
    g: StateGraph = StateGraph(NexusState)
    g.add_node("supervisor", nodes.supervisor_node)
    g.add_node("monitor", nodes.monitor_node)
    g.add_node("investigate", nodes.investigate_node)
    g.add_node("remediate_plan", nodes.remediate_plan_node)
    g.add_node("audit", nodes.audit_node)
    g.add_node("execute", nodes.execute_remediation_node)
    g.add_node("reject", nodes.reject_node)

    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor",
        nodes.route_after_supervisor,
        {"monitor": "monitor", "end": "reject"},
    )
    g.add_edge("monitor", "investigate")
    g.add_edge("investigate", "remediate_plan")
    g.add_edge("remediate_plan", "audit")
    g.add_conditional_edges(
        "audit",
        nodes.route_after_audit,
        {"execute": "execute", "reject": "reject"},
    )
    g.add_edge("execute", END)
    g.add_edge("reject", END)

    memory = MemorySaver()
    return g.compile(checkpointer=memory)
