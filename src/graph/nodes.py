"""LangGraph nodes and autonomous follow-up generator."""

from __future__ import annotations

from typing import Any

from src.graph.state import OutreachGraphState
from src.llm.provider import invoke_structured
from src.models.schemas import (
    AdaptiveFollowUpResponse,
    CompanyResearch,
    JDAnalysis,
    ManagerAnalysis,
    MessageStatus,
    OutreachPackage,
)
from src.tools.company_research import format_search_snippets, search_company_work


def _truncate_connection_note(note: str, limit: int = 300) -> str:
    """Ensure LinkedIn connection note strictly respects the 300-character limit."""
    cleaned = " ".join(note.split()).strip()
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[: limit - 3].rsplit(" ", 1)[0].rstrip(",;:-")
    return f"{cut}..."


def parse_jd_and_resume_node(state: OutreachGraphState) -> dict[str, Any]:
    """Node 1: Extract JD requirements and map candidate resume strengths."""
    llm = state["llm"]
    jd_text = state["jd_text"]
    resume_text = state["resume_text"]
    company_override = state.get("company_name_override", "").strip()

    system_prompt = (
        "You are an expert technical career strategist. Analyze the Job Description and "
        "the candidate's resume to extract the exact company, role, core requirements, "
        "and the strongest quantified matches from the candidate's background."
    )
    user_prompt = (
        f"Company Name Override (use if provided): {company_override or 'Auto-detect from JD'}\n\n"
        f"=== JOB DESCRIPTION ===\n{jd_text[:3500]}\n\n"
        f"=== CANDIDATE RESUME ===\n{resume_text[:3500]}\n\n"
        "Identify the top matching internships, projects, metrics, and technical skills."
    )

    jd_analysis = invoke_structured(llm, JDAnalysis, system_prompt, user_prompt)
    if company_override:
        jd_analysis.company_name = company_override
    return {"jd_analysis": jd_analysis}


def research_company_node(state: OutreachGraphState) -> dict[str, Any]:
    """Node 2: Search the web for the company's latest work, products, and services."""
    llm = state["llm"]
    jd_analysis = state["jd_analysis"]

    snippets = search_company_work(
        company_name=jd_analysis.company_name,
        role_title=jd_analysis.role_title,
        max_results=5,
    )
    formatted_snippets = format_search_snippets(snippets)[:2200]

    system_prompt = (
        "You are a technical company researcher. Given web search snippets and the JD, "
        "summarize what the company builds and extract 3-5 specific, concrete 'Company Curiosity Hooks' "
        "(latest product launches, AI/ML features, engineering blog posts, or core services). "
        "Only cite facts grounded in the snippets or JD—never invent fake launches."
    )
    user_prompt = (
        f"Company: {jd_analysis.company_name}\n"
        f"Target Role: {jd_analysis.role_title}\n"
        f"Team Focus from JD: {jd_analysis.team_focus}\n\n"
        f"=== WEB SEARCH SNIPPETS ===\n{formatted_snippets}\n\n"
        f"=== JOB DESCRIPTION EXCERPT ===\n{state['jd_text'][:1000]}"
    )

    research = invoke_structured(llm, CompanyResearch, system_prompt, user_prompt)
    research.company_name = jd_analysis.company_name
    return {"company_research": research}


def analyze_managers_node(state: OutreachGraphState) -> dict[str, Any]:
    """Node 3: Extract crucial outreach points for each recruiting/hiring manager."""
    llm = state["llm"]
    jd_analysis = state["jd_analysis"]
    company_research = state["company_research"]
    managers = [m for m in state.get("managers_input", []) if m.raw_profile_text.strip() or m.linkedin_url.strip()]

    hooks_text = "\n".join(
        f"- {h.title}: {h.detail} ({h.source_url})" for h in company_research.hooks
    )

    analyses: list[ManagerAnalysis] = []
    for manager in managers:
        system_prompt = (
            "You are a LinkedIn outreach strategist. Analyze a single recruiting or hiring manager's "
            "profile alongside the JD, company hooks, and candidate resume. "
            "Identify the crucial points that will make a cold message resonate with THIS specific person: "
            "their role (recruiter vs. engineering manager vs. founder/lead), their background/interests, "
            "the single best company product/latest-work hook to bring up, and the sharpest skillset bridge "
            "from the candidate's resume."
        )
        user_prompt = (
            f"Manager Slot ID: {manager.id} ({manager.label})\n"
            f"LinkedIn URL: {manager.linkedin_url or 'Not provided'}\n"
            f"=== MANAGER LINKEDIN PROFILE ===\n{(manager.raw_profile_text or 'Only URL provided.')[:2500]}\n\n"
            f"=== COMPANY & JD SUMMARY ===\nCompany: {jd_analysis.company_name} | Role: {jd_analysis.role_title}\n"
            f"Core JD Requirements: {', '.join(jd_analysis.core_requirements[:6])}\n"
            f"Candidate Top Matches: {', '.join(jd_analysis.resume_matches[:5])}\n\n"
            f"=== COMPANY CURIOSITY HOOKS ===\n{(hooks_text or company_research.summary)[:1200]}"
        )
        analysis = invoke_structured(llm, ManagerAnalysis, system_prompt, user_prompt)
        analysis.manager_id = manager.id
        analyses.append(analysis)

    return {"manager_analyses": analyses}


def generate_outreach_node(state: OutreachGraphState) -> dict[str, Any]:
    """Node 4: Generate tailored connection notes, cold DMs, and adaptive follow-up suites."""
    llm = state["llm"]
    jd_analysis = state["jd_analysis"]
    company_research = state["company_research"]
    manager_analyses = state.get("manager_analyses", [])

    packages: list[OutreachPackage] = []
    for m in manager_analyses:
        system_prompt = (
            "You are an elite technical outreach writer. Write authentic, concise, human-sounding "
            "LinkedIn messages for a software/AI-ML candidate.\n\n"
            "STRICT RULES:\n"
            "1. NEVER use generic filler like 'I hope this message finds you well', 'I am thrilled to apply', "
            "or 'Dear Hiring Manager'.\n"
            "2. Lead with genuine curiosity about a SPECIFIC product, service, or latest work of the company.\n"
            "3. Bridge that curiosity directly to 1-2 concrete, quantified skills/projects from the candidate's resume.\n"
            "4. Tailor the angle to this manager's specific profile/role.\n"
            "5. `connection_note` MUST be strictly <= 290 characters.\n"
            "6. `cold_dm` should be 95-145 words, crisp, scannable, with a low-friction CTA.\n"
            "7. Generate 3 distinct `follow_ups`: "
            "(a) `if_not_seen` (5-7 days later if unopened/not accepted, fresh short angle), "
            "(b) `if_seen_ignored` (read with no reply—respectful bump with a new proof point or 1-line question), "
            "(c) `if_replied_template` (ready-to-adapt next step when they reply)."
        )
        user_prompt = (
            f"Manager ID: {m.manager_id}\n"
            f"Manager Name: {m.name}\n"
            f"Manager Title: {m.title}\n"
            f"Background Highlights: {'; '.join(m.background_highlights)}\n"
            f"Crucial Points: {'; '.join(m.crucial_points)}\n"
            f"Recommended Company Hook: {m.recommended_company_hook}\n"
            f"Skillset Bridge: {m.skillset_bridge}\n\n"
            f"Target Company: {jd_analysis.company_name}\n"
            f"Target Role: {jd_analysis.role_title}\n"
            f"Company Summary: {company_research.summary[:500]}\n"
            f"Candidate Resume Matches: {'; '.join(jd_analysis.resume_matches)}\n\n"
            f"Candidate Resume Highlights:\n{state['resume_text'][:1800]}"
        )

        pkg = invoke_structured(llm, OutreachPackage, system_prompt, user_prompt)
        pkg.manager_id = m.manager_id
        pkg.connection_note = _truncate_connection_note(pkg.connection_note, limit=300)
        packages.append(pkg)

    return {"outreach_packages": packages}


def generate_adaptive_followup(
    llm: Any,
    package: OutreachPackage,
    company_name: str,
    role_title: str,
    status: MessageStatus,
    manager_reply_text: str = "",
) -> AdaptiveFollowUpResponse:
    """Autonomously generate a tailored follow-up based on live message status and any reply."""
    system_prompt = (
        "You are an expert LinkedIn outreach assistant. Based on the exact status of the previous "
        "cold message ('Not Seen / Unopened', 'Seen / Ignored', or 'Replied'), craft the smartest, "
        "non-pushy next message.\n"
        "- If 'Not Seen / Unopened': keep it very short (40-65 words), assume they are busy, and surface "
        "a crisp hook or angle without repeating the first DM verbatim.\n"
        "- If 'Seen / Ignored': acknowledge their time, pivot to a different quantified proof point or ask "
        "a sharp 1-sentence question about their team's work, and offer an easy out.\n"
        "- If 'Replied': respond directly to what the manager actually wrote, keep momentum, and suggest a "
        "concrete next step (e.g., 15-min chat, sharing GitHub/demo, or thanking for referral)."
    )
    user_prompt = (
        f"Company: {company_name} | Role: {role_title}\n"
        f"Manager: {package.manager_name} ({package.manager_title})\n"
        f"Current Status: {status.value}\n"
        f"Company Curiosity Hook Used: {package.company_curiosity_hook}\n"
        f"Skillset Bridge: {package.skillset_bridge}\n"
        f"Original Cold DM:\n{package.cold_dm}\n\n"
        f"Manager's Reply (if any):\n{manager_reply_text or 'None'}"
    )

    resp = invoke_structured(llm, AdaptiveFollowUpResponse, system_prompt, user_prompt)
    resp.status = status
    return resp
