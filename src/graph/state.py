"""LangGraph state definition for the LinkedIn Outreach workflow."""

from __future__ import annotations

from typing import Any, TypedDict

from src.models.schemas import (
    CompanyResearch,
    JDAnalysis,
    ManagerAnalysis,
    ManagerProfileInput,
    OutreachPackage,
)


class OutreachGraphState(TypedDict, total=False):
    """Typed state passed across the 4-node LangGraph outreach pipeline."""

    # Inputs
    jd_text: str
    company_name_override: str
    resume_text: str
    managers_input: list[ManagerProfileInput]
    llm: Any

    # Intermediate outputs
    jd_analysis: JDAnalysis
    company_research: CompanyResearch
    manager_analyses: list[ManagerAnalysis]

    # Final output
    outreach_packages: list[OutreachPackage]
