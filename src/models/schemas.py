"""Pydantic schemas for the LinkedIn Outreach Agent."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class MessageStatus(str, Enum):
    """Tracking status for a cold outreach message sent to a manager."""

    NOT_SENT = "Not Sent"
    NOT_SEEN = "Not Seen / Unopened"
    SEEN_IGNORED = "Seen / Ignored"
    REPLIED = "Replied"


class ManagerProfileInput(BaseModel):
    """Raw input for a single recruiting or hiring manager."""

    id: str = Field(..., description="Unique identifier for the manager slot.")
    label: str = Field(..., description="Display label, e.g., 'Manager 1'.")
    linkedin_url: str = Field(default="", description="Optional LinkedIn profile URL.")
    raw_profile_text: str = Field(
        default="",
        description="Pasted LinkedIn profile text or extracted PDF text.",
    )


class JDAnalysis(BaseModel):
    """Structured extraction from the Job Description and candidate resume."""

    company_name: str = Field(..., description="Target company name.")
    role_title: str = Field(..., description="Target role title from the JD.")
    seniority_level: str = Field(
        default="Entry-level / Intern / New Grad",
        description="Inferred seniority level.",
    )
    core_requirements: list[str] = Field(
        default_factory=list,
        description="Top 5-7 technical and domain requirements from the JD.",
    )
    team_focus: str = Field(
        default="",
        description="What the team or product area is building based on the JD.",
    )
    resume_matches: list[str] = Field(
        default_factory=list,
        description="Top matching experiences, projects, and metrics from the candidate's resume.",
    )
    skill_gaps_or_angles: list[str] = Field(
        default_factory=list,
        description="Adjacent strengths or learning angles to address any gaps.",
    )


class CompanyHook(BaseModel):
    """A specific, verifiable company product, service, or recent initiative."""

    title: str = Field(..., description="Short name of the product, launch, or initiative.")
    detail: str = Field(
        ...,
        description="What the company is doing and why it is interesting technically or product-wise.",
    )
    source_url: str = Field(default="", description="Reference URL from web search if available.")


class CompanyResearch(BaseModel):
    """Aggregated company research used to craft genuine curiosity hooks."""

    company_name: str
    summary: str = Field(..., description="Concise overview of the company's core products/services.")
    hooks: list[CompanyHook] = Field(
        default_factory=list,
        description="3-5 concrete hooks (latest work, products, engineering posts).",
    )


class ManagerAnalysis(BaseModel):
    """Crucial outreach insights extracted for a specific recruiting/hiring manager."""

    manager_id: str
    name: str = Field(..., description="Manager's full name (or fallback label).")
    title: str = Field(default="", description="Current role/title at the company.")
    background_highlights: list[str] = Field(
        default_factory=list,
        description="Key career background, domain focus, or recent LinkedIn activity.",
    )
    crucial_points: list[str] = Field(
        default_factory=list,
        description="3-5 crucial points to emphasize when messaging this specific person.",
    )
    recommended_company_hook: str = Field(
        ...,
        description="The best company product/latest-work hook tailored to this manager.",
    )
    skillset_bridge: str = Field(
        ...,
        description="How the candidate's specific skills/projects connect to this manager's focus and company work.",
    )


class FollowUpSuite(BaseModel):
    """Autonomous follow-up messages for each possible outreach state."""

    if_not_seen: str = Field(
        ...,
        description="Follow-up when the initial message/request was not seen or opened after 5-7 days.",
    )
    if_seen_ignored: str = Field(
        ...,
        description="Follow-up when the message was seen/read but received no reply.",
    )
    if_replied_template: str = Field(
        ...,
        description="Suggested next-step reply when the manager responds positively or asks for details.",
    )


class OutreachPackage(BaseModel):
    """Complete personalized outreach bundle for one recruiting/hiring manager."""

    manager_id: str
    manager_name: str
    manager_title: str = ""
    crucial_points: list[str] = Field(default_factory=list)
    company_curiosity_hook: str = Field(
        ...,
        description="Specific company product, service, or latest work cited in the message.",
    )
    skillset_bridge: str = Field(
        ...,
        description="How the candidate's background connects to the company hook and JD.",
    )
    connection_note: str = Field(
        ...,
        description="LinkedIn connection request note, strictly <= 300 characters.",
    )
    cold_dm: str = Field(
        ...,
        description="Personalized cold LinkedIn DM / InMail (~100-150 words).",
    )
    follow_ups: FollowUpSuite


class AdaptiveFollowUpResponse(BaseModel):
    """Result from regenerating an autonomous follow-up for a specific status."""

    status: MessageStatus
    strategy_note: str = Field(
        ...,
        description="Brief explanation of why this follow-up angle fits the current status.",
    )
    message: str = Field(..., description="Ready-to-send follow-up message.")


class ManagerCampaignState(BaseModel):
    """Persisted state for a manager within a saved outreach campaign."""

    manager_id: str
    linkedin_url: str = ""
    status: MessageStatus = MessageStatus.NOT_SENT
    manager_reply_text: str = ""
    latest_adaptive_followup: str = ""
    latest_strategy_note: str = ""
    package: OutreachPackage


class CampaignRecord(BaseModel):
    """Saved outreach campaign for tracking and autonomous follow-ups."""

    campaign_id: str
    created_at: str
    company_name: str
    role_title: str
    jd_text: str
    jd_analysis: JDAnalysis
    company_research: CompanyResearch
    managers: list[ManagerCampaignState] = Field(default_factory=list)
