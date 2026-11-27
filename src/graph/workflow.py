"""LangGraph workflow assembly for the LinkedIn Outreach Agent."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from src.graph.nodes import (
    analyze_managers_node,
    generate_outreach_node,
    parse_jd_and_resume_node,
    research_company_node,
)
from src.graph.state import OutreachGraphState


def build_outreach_graph():
    """Compile and return the 4-node LangGraph outreach workflow."""
    builder = StateGraph(OutreachGraphState)

    builder.add_node("parse_jd_and_resume", parse_jd_and_resume_node)
    builder.add_node("research_company", research_company_node)
    builder.add_node("analyze_managers", analyze_managers_node)
    builder.add_node("generate_outreach", generate_outreach_node)

    builder.add_edge(START, "parse_jd_and_resume")
    builder.add_edge("parse_jd_and_resume", "research_company")
    builder.add_edge("research_company", "analyze_managers")
    builder.add_edge("analyze_managers", "generate_outreach")
    builder.add_edge("generate_outreach", END)

    return builder.compile()
