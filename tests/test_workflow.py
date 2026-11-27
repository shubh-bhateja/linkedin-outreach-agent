"""Unit and integration tests for the LinkedIn Outreach Agent."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage

from openpyxl import load_workbook

from src.data.default_resume import DEFAULT_RESUME_TEXT
from src.graph.nodes import generate_adaptive_followup
from src.graph.workflow import build_outreach_graph
from src.models.schemas import (
    AdaptiveFollowUpResponse,
    CompanyHook,
    CompanyResearch,
    FollowUpSuite,
    JDAnalysis,
    ManagerAnalysis,
    ManagerProfileInput,
    MessageStatus,
    OutreachPackage,
)
from src.storage.tracker import (
    create_campaign_record,
    delete_campaign,
    load_campaigns,
    update_manager_state,
)
from src.tools.company_research import SearchSnippet


class _FakeStructuredLLM:
    """Mimics LangChain's with_structured_output runnable."""

    def __init__(self, schema: type[Any], counter: dict[str, int]) -> None:
        self.schema = schema
        self.counter = counter

    def invoke(self, _messages: list[Any]) -> Any:
        name = self.schema.__name__
        self.counter[name] = self.counter.get(name, 0) + 1

        if self.schema is JDAnalysis:
            return JDAnalysis(
                company_name="Acme AI",
                role_title="AI/ML Engineer Intern",
                seniority_level="Intern",
                core_requirements=["Python", "FastAPI", "LangGraph", "RAG"],
                team_focus="Agentic workflows and production ML pipelines",
                resume_matches=[
                    "4-node LangGraph HR Resume Shortlisting Agent",
                    "Xebia FastAPI + Pydantic low-latency service",
                    "NetSecure MLOps pipeline (94.2% F1)",
                ],
                skill_gaps_or_angles=["Highlight Ragas evaluation experience"],
            )

        if self.schema is CompanyResearch:
            return CompanyResearch(
                company_name="Acme AI",
                summary="Acme AI builds enterprise agentic search and workflow automation.",
                hooks=[
                    CompanyHook(
                        title="Acme Agent Studio v2",
                        detail="Recently launched multi-agent orchestration with deterministic tool contracts.",
                        source_url="https://example.com/acme-agent-studio",
                    )
                ],
            )

        if self.schema is ManagerAnalysis:
            idx = self.counter[name]
            return ManagerAnalysis(
                manager_id=f"manager_{idx}",
                name=f"Manager {idx}",
                title="Engineering Manager" if idx == 1 else "Technical Recruiter",
                background_highlights=["Leads agentic AI platform team"],
                crucial_points=[
                    "Values production-grade Pydantic contracts",
                    "Interested in RAG evaluation metrics",
                ],
                recommended_company_hook="Acme Agent Studio v2",
                skillset_bridge="Shubh built a 4-node LangGraph agent + FastAPI Pydantic services at Xebia.",
            )

        if self.schema is OutreachPackage:
            idx = self.counter[name]
            # Intentionally > 300 chars to test strict truncation
            long_note = (
                "Hi! I've been following Acme AI's Agent Studio v2 launch—especially the deterministic "
                "tool contracts. As a CSE (AI/ML) student who built a 4-node LangGraph agent and FastAPI "
                "services at Xebia, I'd love to connect and learn more about your team's roadmap and "
                "engineering culture!"
            ) * 2
            return OutreachPackage(
                manager_id=f"manager_{idx}",
                manager_name=f"Manager {idx}",
                manager_title="Engineering Manager",
                crucial_points=["Deterministic Pydantic contracts", "LangGraph experience"],
                company_curiosity_hook="Acme Agent Studio v2 deterministic tool contracts",
                skillset_bridge="Connects Xebia FastAPI/Pydantic + LangGraph HR Agent to Acme's stack",
                connection_note=long_note,
                cold_dm="Hi, curious about Acme Agent Studio v2... (cold DM body)",
                follow_ups=FollowUpSuite(
                    if_not_seen="Quick bump in case this got buried...",
                    if_seen_ignored="Wanted to share one quick metric from my LangGraph work...",
                    if_replied_template="Thanks for getting back! Happy to share my GitHub repo...",
                ),
            )

        if self.schema is AdaptiveFollowUpResponse:
            return AdaptiveFollowUpResponse(
                status=MessageStatus.SEEN_IGNORED,
                strategy_note="Pivot to a concrete metric and low-friction question.",
                message="Hi Manager 1 — totally understand things are busy. Quick question: is your team using Ragas or custom evals for Agent Studio v2?",
            )

        raise AssertionError(f"Unexpected schema: {name}")


class FakeLLM:
    """Fake chat model supporting with_structured_output."""

    def __init__(self) -> None:
        self.counter: dict[str, int] = {}

    def with_structured_output(self, schema: type[Any]) -> _FakeStructuredLLM:
        return _FakeStructuredLLM(schema, self.counter)

    def invoke(self, _messages: list[Any]) -> AIMessage:
        return AIMessage(content="{}")


def test_full_outreach_graph_and_persistence(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "src.graph.nodes.search_company_work",
        lambda company_name, role_title="", max_results=8: [
            SearchSnippet(
                title="Acme Agent Studio v2",
                body="Deterministic multi-agent orchestration.",
                url="https://example.com/acme-agent-studio",
            )
        ],
    )

    managers = [
        ManagerProfileInput(
            id=f"manager_{i}",
            label=f"Manager {i}",
            linkedin_url=f"https://www.linkedin.com/in/manager-{i}",
            raw_profile_text=f"Manager {i}, Engineering Lead at Acme AI working on LLM agents.",
        )
        for i in range(1, 4)
    ]

    graph = build_outreach_graph()
    result = graph.invoke(
        {
            "jd_text": "Acme AI is hiring an AI/ML Engineer Intern with Python, FastAPI, LangGraph, RAG.",
            "company_name_override": "",
            "resume_text": DEFAULT_RESUME_TEXT,
            "managers_input": managers,
            "llm": FakeLLM(),
        }
    )

    packages: list[OutreachPackage] = result["outreach_packages"]
    assert len(packages) == 3
    for pkg in packages:
        assert len(pkg.connection_note) <= 300
        assert pkg.company_curiosity_hook
        assert pkg.skillset_bridge
        assert pkg.follow_ups.if_not_seen
        assert pkg.follow_ups.if_seen_ignored
        assert pkg.follow_ups.if_replied_template

    store_path = tmp_path / "campaigns.json"
    excel_path = tmp_path / "outreach_tracker.xlsx"
    record = create_campaign_record(
        jd_text="Sample JD",
        jd_analysis=result["jd_analysis"],
        company_research=result["company_research"],
        managers_input=managers,
        packages=packages,
        store_path=store_path,
        excel_path=excel_path,
    )

    loaded = load_campaigns(store_path)
    assert len(loaded) == 1
    assert loaded[0].campaign_id == record.campaign_id
    assert len(loaded[0].managers) == 3
    assert excel_path.exists()

    fu_resp = generate_adaptive_followup(
        llm=FakeLLM(),
        package=packages[0],
        company_name="Acme AI",
        role_title="AI/ML Engineer Intern",
        status=MessageStatus.SEEN_IGNORED,
    )
    assert fu_resp.status == MessageStatus.SEEN_IGNORED
    assert "Agent Studio" in fu_resp.message

    updated = update_manager_state(
        campaign_id=record.campaign_id,
        manager_id=packages[0].manager_id,
        status=MessageStatus.SEEN_IGNORED,
        latest_adaptive_followup=fu_resp.message,
        latest_strategy_note=fu_resp.strategy_note,
        store_path=store_path,
        excel_path=excel_path,
    )
    assert updated is not None
    assert updated.managers[0].status == MessageStatus.SEEN_IGNORED
    assert updated.managers[0].latest_adaptive_followup == fu_resp.message

    wb = load_workbook(excel_path)
    assert "Outreach Tracker" in wb.sheetnames
    assert "Job Summary" in wb.sheetnames
    assert wb["Outreach Tracker"].cell(row=2, column=8).value == MessageStatus.SEEN_IGNORED.value
    assert wb["Job Summary"].cell(row=2, column=8).value == 1

    remaining = delete_campaign(record.campaign_id, store_path=store_path, excel_path=excel_path)
    assert remaining == []
