"""Live Excel (.xlsx) synchronization for all job outreach campaigns and statuses."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.models.schemas import CampaignRecord, MessageStatus

DEFAULT_EXCEL_PATH = Path(__file__).resolve().parents[2] / "data" / "outreach_tracker.xlsx"

_STATUS_COLORS = {
    MessageStatus.NOT_SENT.value: "E5E7EB",      # Gray
    MessageStatus.NOT_SEEN.value: "FEF3C7",      # Amber
    MessageStatus.SEEN_IGNORED.value: "FEE2E2",  # Soft Red
    MessageStatus.REPLIED.value: "D1FAE5",       # Green
}


def campaigns_to_tracker_rows(campaigns: list[CampaignRecord]) -> list[dict[str, Any]]:
    """Flatten campaigns into per-manager rows for display and Excel export."""
    rows: list[dict[str, Any]] = []
    for c in campaigns:
        for m in c.managers:
            pkg = m.package
            rows.append(
                {
                    "Campaign ID": c.campaign_id,
                    "Created At": c.created_at,
                    "Company": c.company_name,
                    "Role Title": c.role_title,
                    "Manager Name": pkg.manager_name,
                    "Manager Title": pkg.manager_title,
                    "LinkedIn URL": m.linkedin_url,
                    "Status": m.status.value,
                    "Company Hook": pkg.company_curiosity_hook,
                    "Connection Note": pkg.connection_note,
                    "Cold DM": pkg.cold_dm,
                    "Manager Reply": m.manager_reply_text,
                    "Latest Adaptive Follow-Up": m.latest_adaptive_followup,
                }
            )
    return rows


def campaigns_to_summary_rows(campaigns: list[CampaignRecord]) -> list[dict[str, Any]]:
    """Aggregate status counts per job session."""
    summary: list[dict[str, Any]] = []
    for c in campaigns:
        counts = {s: 0 for s in MessageStatus}
        for m in c.managers:
            counts[m.status] += 1
        summary.append(
            {
                "Campaign ID": c.campaign_id,
                "Created At": c.created_at,
                "Company": c.company_name,
                "Role Title": c.role_title,
                "Total Managers": len(c.managers),
                "Not Sent": counts[MessageStatus.NOT_SENT],
                "Not Seen / Unopened": counts[MessageStatus.NOT_SEEN],
                "Seen / Ignored": counts[MessageStatus.SEEN_IGNORED],
                "Replied": counts[MessageStatus.REPLIED],
            }
        )
    return summary


def _style_sheet(ws: Any, headers: list[str], status_col_idx: int | None = None) -> None:
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    for col_idx, _ in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.freeze_panes = "A2"

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        if status_col_idx is not None:
            status_cell = row[status_col_idx - 1]
            fill_hex = _STATUS_COLORS.get(str(status_cell.value), "FFFFFF")
            status_cell.fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
            status_cell.font = Font(bold=True)

    for col_idx, header in enumerate(headers, start=1):
        max_len = len(header)
        for row_idx in range(2, ws.max_row + 1):
            val = str(ws.cell(row=row_idx, column=col_idx).value or "")
            first_line = val.splitlines()[0] if val else ""
            max_len = max(max_len, min(len(first_line), 45))
        ws.column_dimensions[get_column_letter(col_idx)].width = max(max_len + 4, 14)


def sync_campaigns_to_excel(
    campaigns: list[CampaignRecord],
    excel_path: Path = DEFAULT_EXCEL_PATH,
) -> Path:
    """Write a live, formatted Excel workbook with Outreach Tracker and Job Summary sheets."""
    excel_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    # Sheet 1: Outreach Tracker (all managers across all jobs)
    ws_tracker = wb.active
    ws_tracker.title = "Outreach Tracker"
    tracker_rows = campaigns_to_tracker_rows(campaigns)
    tracker_headers = [
        "Campaign ID",
        "Created At",
        "Company",
        "Role Title",
        "Manager Name",
        "Manager Title",
        "LinkedIn URL",
        "Status",
        "Company Hook",
        "Connection Note",
        "Cold DM",
        "Manager Reply",
        "Latest Adaptive Follow-Up",
    ]
    ws_tracker.append(tracker_headers)
    for row in tracker_rows:
        ws_tracker.append([row[h] for h in tracker_headers])
    _style_sheet(ws_tracker, tracker_headers, status_col_idx=tracker_headers.index("Status") + 1)

    # Sheet 2: Job Summary (one row per job session)
    ws_summary = wb.create_sheet(title="Job Summary")
    summary_rows = campaigns_to_summary_rows(campaigns)
    summary_headers = [
        "Campaign ID",
        "Created At",
        "Company",
        "Role Title",
        "Total Managers",
        "Not Sent",
        "Not Seen / Unopened",
        "Seen / Ignored",
        "Replied",
    ]
    ws_summary.append(summary_headers)
    for row in summary_rows:
        ws_summary.append([row[h] for h in summary_headers])
    _style_sheet(ws_summary, summary_headers)

    wb.save(excel_path)
    return excel_path
