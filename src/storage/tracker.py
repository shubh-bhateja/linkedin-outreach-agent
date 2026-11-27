"""Local JSON + live Excel persistence for outreach campaigns and follow-up tracking."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.models.schemas import (
    CampaignRecord,
    CompanyResearch,
    JDAnalysis,
    ManagerCampaignState,
    ManagerProfileInput,
    MessageStatus,
    OutreachPackage,
)
from src.storage.excel_sync import DEFAULT_EXCEL_PATH, sync_campaigns_to_excel

DEFAULT_STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "campaigns.json"


def load_campaigns(store_path: Path = DEFAULT_STORE_PATH) -> list[CampaignRecord]:
    """Load all saved outreach campaigns from disk."""
    if not store_path.exists():
        return []
    raw = json.loads(store_path.read_text(encoding="utf-8"))
    return [CampaignRecord.model_validate(item) for item in raw]


def save_campaigns(
    campaigns: list[CampaignRecord],
    store_path: Path = DEFAULT_STORE_PATH,
    excel_path: Path | None = DEFAULT_EXCEL_PATH,
) -> None:
    """Persist all outreach campaigns to JSON and keep the live Excel tracker synced."""
    store_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [c.model_dump(mode="json") for c in campaigns]
    store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if excel_path is not None:
        sync_campaigns_to_excel(campaigns, excel_path=excel_path)


def get_campaign(
    campaign_id: str,
    store_path: Path = DEFAULT_STORE_PATH,
) -> CampaignRecord | None:
    """Fetch a single job session by its campaign_id."""
    for c in load_campaigns(store_path):
        if c.campaign_id == campaign_id:
            return c
    return None


def delete_campaign(
    campaign_id: str,
    store_path: Path = DEFAULT_STORE_PATH,
    excel_path: Path | None = DEFAULT_EXCEL_PATH,
) -> list[CampaignRecord]:
    """Delete a job session and sync JSON + Excel."""
    campaigns = [c for c in load_campaigns(store_path) if c.campaign_id != campaign_id]
    save_campaigns(campaigns, store_path=store_path, excel_path=excel_path)
    return campaigns


def create_campaign_record(
    jd_text: str,
    jd_analysis: JDAnalysis,
    company_research: CompanyResearch,
    managers_input: list[ManagerProfileInput],
    packages: list[OutreachPackage],
    store_path: Path = DEFAULT_STORE_PATH,
    excel_path: Path | None = DEFAULT_EXCEL_PATH,
) -> CampaignRecord:
    """Create and persist a new job session record from a LangGraph run."""
    url_map = {m.id: m.linkedin_url for m in managers_input}
    manager_states = [
        ManagerCampaignState(
            manager_id=pkg.manager_id,
            linkedin_url=url_map.get(pkg.manager_id, ""),
            status=MessageStatus.NOT_SENT,
            package=pkg,
        )
        for pkg in packages
    ]

    record = CampaignRecord(
        campaign_id=uuid.uuid4().hex[:8],
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        company_name=jd_analysis.company_name,
        role_title=jd_analysis.role_title,
        jd_text=jd_text,
        jd_analysis=jd_analysis,
        company_research=company_research,
        managers=manager_states,
    )

    campaigns = load_campaigns(store_path)
    campaigns.insert(0, record)
    save_campaigns(campaigns, store_path=store_path, excel_path=excel_path)
    return record


def update_manager_state(
    campaign_id: str,
    manager_id: str,
    status: MessageStatus,
    manager_reply_text: str = "",
    latest_adaptive_followup: str = "",
    latest_strategy_note: str = "",
    store_path: Path = DEFAULT_STORE_PATH,
    excel_path: Path | None = DEFAULT_EXCEL_PATH,
) -> CampaignRecord | None:
    """Update a manager's outreach status and adaptive follow-up in JSON + Excel."""
    campaigns = load_campaigns(store_path)
    updated_campaign: CampaignRecord | None = None

    for campaign in campaigns:
        if campaign.campaign_id != campaign_id:
            continue
        for manager in campaign.managers:
            if manager.manager_id == manager_id:
                manager.status = status
                manager.manager_reply_text = manager_reply_text
                if latest_adaptive_followup:
                    manager.latest_adaptive_followup = latest_adaptive_followup
                    manager.latest_strategy_note = latest_strategy_note
                updated_campaign = campaign
                break

    if updated_campaign is not None:
        save_campaigns(campaigns, store_path=store_path, excel_path=excel_path)
    return updated_campaign
