"""Streamlit UI for the LinkedIn Cold Outreach & Adaptive Follow-Up Agent."""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.data.default_resume import DEFAULT_RESUME_TEXT
from src.graph.nodes import generate_adaptive_followup
from src.graph.workflow import build_outreach_graph
from src.llm.provider import ProviderName, get_llm
from src.models.schemas import CampaignRecord, ManagerProfileInput, MessageStatus
from src.storage.excel_sync import (
    DEFAULT_EXCEL_PATH,
    campaigns_to_summary_rows,
    campaigns_to_tracker_rows,
    sync_campaigns_to_excel,
)
from src.storage.tracker import (
    create_campaign_record,
    delete_campaign,
    get_campaign,
    load_campaigns,
    update_manager_state,
)
from src.utils.pdf_parser import extract_text_from_pdf

load_dotenv()

st.set_page_config(
    page_title="LinkedIn Outreach Agent",
    page_icon="💼",
    layout="wide",
)


def _init_session_state() -> None:
    if "resume_text" not in st.session_state:
        st.session_state.resume_text = DEFAULT_RESUME_TEXT
    if "view_mode" not in st.session_state:
        st.session_state.view_mode = "new"
    if "active_campaign_id" not in st.session_state:
        st.session_state.active_campaign_id = None


def _render_sidebar() -> tuple[ProviderName, str, str]:
    st.sidebar.title("💼 Outreach Spaces")

    col_new, col_xl = st.sidebar.columns(2)
    with col_new:
        if st.button("➕ New Job", type="primary", use_container_width=True):
            st.session_state.view_mode = "new"
            st.session_state.active_campaign_id = None
            st.rerun()
    with col_xl:
        if st.button("📊 Live Excel", use_container_width=True):
            st.session_state.view_mode = "excel"
            st.rerun()

    campaigns = load_campaigns()
    st.sidebar.divider()
    st.sidebar.caption(f"SAVED JOB SESSIONS ({len(campaigns)})")

    if not campaigns:
        st.sidebar.info("No job sessions yet. Create your first one!")
    else:
        for c in campaigns:
            is_active = (
                st.session_state.view_mode == "session"
                and st.session_state.active_campaign_id == c.campaign_id
            )
            replied_count = sum(1 for m in c.managers if m.status == MessageStatus.REPLIED)
            badge = f" ({replied_count}/{len(c.managers)} replied)" if replied_count else f" ({len(c.managers)})"
            label = f"{'🟢 ' if is_active else '📁 '}{c.company_name} — {c.role_title}{badge}"

            c_btn, c_del = st.sidebar.columns([5, 1])
            with c_btn:
                if st.button(
                    label,
                    key=f"nav_{c.campaign_id}",
                    use_container_width=True,
                    type="secondary",
                ):
                    st.session_state.view_mode = "session"
                    st.session_state.active_campaign_id = c.campaign_id
                    st.rerun()
            with c_del:
                if st.button("🗑️", key=f"del_{c.campaign_id}", help="Delete job session"):
                    delete_campaign(c.campaign_id)
                    if st.session_state.active_campaign_id == c.campaign_id:
                        st.session_state.active_campaign_id = None
                        st.session_state.view_mode = "new"
                    st.rerun()

        if not DEFAULT_EXCEL_PATH.exists():
            sync_campaigns_to_excel(campaigns)
        st.sidebar.download_button(
            label="⬇️ Download Live Excel (.xlsx)",
            data=DEFAULT_EXCEL_PATH.read_bytes(),
            file_name="outreach_tracker.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    st.sidebar.divider()
    with st.sidebar.expander("⚙️ Model & Resume Settings", expanded=False):
        default_provider = os.getenv("DEFAULT_LLM_PROVIDER", "groq").strip().lower()
        provider_idx = 1 if default_provider == "groq" else 0
        provider: ProviderName = st.selectbox(
            "LLM Provider",
            options=["gemini", "groq"],
            index=provider_idx,
            help="Configured via .env or overridden here.",
        )

        env_key_name = "GOOGLE_API_KEY" if provider == "gemini" else "GROQ_API_KEY"
        env_key_val = os.getenv(env_key_name, "").strip()
        api_key = st.text_input(
            f"{env_key_name} (optional if in .env)",
            value="",
            type="password",
            placeholder="Loaded from .env" if env_key_val else f"Enter {env_key_name}",
        )

        default_model = (
            os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            if provider == "gemini"
            else os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        )
        model_name = st.text_input("Model Name", value=default_model)

        st.markdown("**Candidate Resume** (Shubh Bhateja pre-loaded)")
        uploaded_resume = st.file_uploader(
            "Upload New Resume PDF",
            type=["pdf"],
            key="resume_pdf_uploader",
        )
        if uploaded_resume is not None:
            extracted = extract_text_from_pdf(uploaded_resume.getvalue())
            if extracted:
                st.session_state.resume_text = extracted
                st.success("Resume PDF loaded.")

        st.session_state.resume_text = st.text_area(
            "Resume Text",
            value=st.session_state.resume_text,
            height=200,
        )

    return provider, api_key.strip() or env_key_val, model_name.strip()


def _render_campaign_messages(campaign: CampaignRecord) -> None:
    col1, col2 = st.columns(2)
    with col1:
        with st.expander("📋 JD & Resume Match Analysis", expanded=True):
            st.markdown(f"**Seniority:** {campaign.jd_analysis.seniority_level}")
            st.markdown(f"**Team Focus:** {campaign.jd_analysis.team_focus}")
            st.markdown("**Core Requirements:**")
            for req in campaign.jd_analysis.core_requirements:
                st.markdown(f"- {req}")
            st.markdown("**Your Top Resume Matches:**")
            for match in campaign.jd_analysis.resume_matches:
                st.markdown(f"- {match}")

    with col2:
        with st.expander("🔍 Company Curiosity Hooks (Web Research)", expanded=True):
            st.markdown(campaign.company_research.summary)
            for hook in campaign.company_research.hooks:
                link_part = f" ([source]({hook.source_url}))" if hook.source_url else ""
                st.markdown(f"- **{hook.title}**: {hook.detail}{link_part}")

    st.divider()
    st.subheader("👥 Personalized Outreach per Recruiting Manager")

    for mgr_state in campaign.managers:
        pkg = mgr_state.package
        header = f"{pkg.manager_name}" + (f" — {pkg.manager_title}" if pkg.manager_title else "")
        header += f"  |  Status: `{mgr_state.status.value}`"
        with st.expander(header, expanded=True):
            c_left, c_right = st.columns([1, 1.3])

            with c_left:
                st.markdown("#### 🔑 Crucial Points")
                for pt in pkg.crucial_points:
                    st.markdown(f"- {pt}")

                st.markdown("#### 💡 Company Curiosity Hook")
                st.info(pkg.company_curiosity_hook)

                st.markdown("#### 🌉 Skillset Bridge")
                st.success(pkg.skillset_bridge)

            with c_right:
                char_count = len(pkg.connection_note)
                st.markdown(f"#### 🤝 Connection Request Note (`{char_count}/300 chars`)")
                st.code(pkg.connection_note, language=None)

                word_count = len(pkg.cold_dm.split())
                st.markdown(f"#### ✉️ Cold DM / InMail (`{word_count} words`)")
                st.code(pkg.cold_dm, language=None)

            st.markdown("#### 🔄 Pre-Generated Follow-Up Suite")
            f1, f2, f3 = st.tabs(["If Not Seen / Unopened", "If Seen / Ignored", "If Replied"])
            with f1:
                st.code(pkg.follow_ups.if_not_seen, language=None)
            with f2:
                st.code(pkg.follow_ups.if_seen_ignored, language=None)
            with f3:
                st.code(pkg.follow_ups.if_replied_template, language=None)


def _render_campaign_tracker(
    campaign: CampaignRecord,
    provider: ProviderName,
    api_key: str,
    model_name: str,
) -> None:
    st.caption(
        "Any status update or follow-up generated here automatically syncs to the live Excel tracker (`data/outreach_tracker.xlsx`)."
    )
    status_choices = [s.value for s in MessageStatus]

    for mgr in campaign.managers:
        pkg = mgr.package
        with st.container(border=True):
            st.markdown(f"### {pkg.manager_name} ({pkg.manager_title or 'Recruiting / Hiring'})")
            if mgr.linkedin_url:
                st.markdown(f"[LinkedIn Profile]({mgr.linkedin_url})")

            col_a, col_b = st.columns([1, 2])
            with col_a:
                current_idx = status_choices.index(mgr.status.value)
                selected_status_val = st.selectbox(
                    "Message Status",
                    options=status_choices,
                    index=current_idx,
                    key=f"status_{campaign.campaign_id}_{mgr.manager_id}",
                )
                new_status = MessageStatus(selected_status_val)

            with col_b:
                reply_text = ""
                if new_status == MessageStatus.REPLIED:
                    reply_text = st.text_area(
                        "Paste Manager's Reply",
                        value=mgr.manager_reply_text,
                        height=90,
                        key=f"reply_{campaign.campaign_id}_{mgr.manager_id}",
                        placeholder="Paste what they replied so the agent can tailor your response...",
                    )
                else:
                    st.caption(
                        "Autonomous follow-up will adapt to: "
                        + (
                            "Unopened / not accepted yet."
                            if new_status == MessageStatus.NOT_SEEN
                            else "Seen/read with no reply."
                            if new_status == MessageStatus.SEEN_IGNORED
                            else "Initial message not sent yet."
                        )
                    )

            btn_col1, btn_col2 = st.columns([1, 1])
            with btn_col1:
                if st.button(
                    "💾 Save Status (Syncs Excel)",
                    key=f"save_{campaign.campaign_id}_{mgr.manager_id}",
                ):
                    update_manager_state(
                        campaign_id=campaign.campaign_id,
                        manager_id=mgr.manager_id,
                        status=new_status,
                        manager_reply_text=reply_text,
                    )
                    st.success("Status saved & Excel updated!")
                    st.rerun()

            with btn_col2:
                if st.button(
                    "🤖 Generate Autonomous Follow-Up",
                    type="primary",
                    key=f"gen_fu_{campaign.campaign_id}_{mgr.manager_id}",
                ):
                    if not api_key:
                        st.error(f"Provide `{provider}` API key in `.env` or sidebar.")
                    else:
                        with st.spinner("Crafting status-adaptive follow-up..."):
                            llm = get_llm(provider=provider, api_key=api_key, model_name=model_name)
                            resp = generate_adaptive_followup(
                                llm=llm,
                                package=pkg,
                                company_name=campaign.company_name,
                                role_title=campaign.role_title,
                                status=new_status,
                                manager_reply_text=reply_text,
                            )
                            update_manager_state(
                                campaign_id=campaign.campaign_id,
                                manager_id=mgr.manager_id,
                                status=new_status,
                                manager_reply_text=reply_text,
                                latest_adaptive_followup=resp.message,
                                latest_strategy_note=resp.strategy_note,
                            )
                            st.success("Autonomous follow-up generated & Excel updated!")
                            st.rerun()

            if mgr.latest_adaptive_followup:
                st.markdown(f"**Strategy:** {mgr.latest_strategy_note}")
                st.code(mgr.latest_adaptive_followup, language=None)


def _render_new_job_view(provider: ProviderName, api_key: str, model_name: str) -> None:
    st.title("➕ New Job Outreach Space")
    st.markdown(
        "Each job you analyze creates its own dedicated session space in the sidebar and updates "
        "your **Live Excel Tracker** (`data/outreach_tracker.xlsx`)."
    )

    company_override = st.text_input(
        "Company Name (optional — auto-detected from JD if left blank)",
        placeholder="e.g., Perplexity, Anthropic, Razorpay, Atlassian...",
    )
    jd_text = st.text_area(
        "Full Job Description *",
        height=220,
        placeholder="Paste the complete Job Description here...",
    )

    st.markdown("### 👥 Recruiting / Hiring Managers (1 to 4)")
    manager_tabs = st.tabs([f"Manager {i}" for i in range(1, 5)])
    managers_input: list[ManagerProfileInput] = []

    for idx, tab in enumerate(manager_tabs, start=1):
        with tab:
            url = st.text_input(
                "LinkedIn URL (optional)",
                key=f"mgr_url_{idx}",
                placeholder="https://www.linkedin.com/in/...",
            )
            pdf_file = st.file_uploader(
                "Upload LinkedIn 'Save to PDF' export (optional)",
                type=["pdf"],
                key=f"mgr_pdf_{idx}",
            )
            default_text = ""
            if pdf_file is not None:
                default_text = extract_text_from_pdf(pdf_file.getvalue())

            profile_text = st.text_area(
                "LinkedIn Profile Text (Name, Headline, About, Experience, Recent Posts)",
                value=default_text,
                height=160,
                key=f"mgr_text_{idx}",
                placeholder="Paste the manager's LinkedIn profile text here...",
            )
            managers_input.append(
                ManagerProfileInput(
                    id=f"manager_{idx}",
                    label=f"Manager {idx}",
                    linkedin_url=url.strip(),
                    raw_profile_text=profile_text.strip(),
                )
            )

    if st.button("🚀 Analyze & Create Job Session", type="primary", use_container_width=True):
        active_managers = [m for m in managers_input if m.raw_profile_text or m.linkedin_url]
        if not jd_text.strip():
            st.error("Please paste the Job Description.")
            return
        if not active_managers:
            st.error("Please provide at least 1 recruiting/hiring manager's LinkedIn profile.")
            return
        if not api_key:
            st.error(f"Please provide an API key for `{provider}` in `.env` or the sidebar.")
            return

        with st.status("Running 4-node LangGraph Outreach Pipeline...", expanded=True) as status:
            try:
                llm = get_llm(provider=provider, api_key=api_key, model_name=model_name)
                graph = build_outreach_graph()

                st.write("1️⃣ Parsing JD & matching your resume...")
                st.write("2️⃣ Researching company's latest work, products & services...")
                st.write("3️⃣ Analyzing each manager's LinkedIn profile for crucial points...")
                st.write("4️⃣ Writing tailored connection notes, cold DMs & adaptive follow-ups...")

                result = graph.invoke(
                    {
                        "jd_text": jd_text.strip(),
                        "company_name_override": company_override.strip(),
                        "resume_text": st.session_state.resume_text.strip(),
                        "managers_input": active_managers,
                        "llm": llm,
                    }
                )

                record = create_campaign_record(
                    jd_text=jd_text.strip(),
                    jd_analysis=result["jd_analysis"],
                    company_research=result["company_research"],
                    managers_input=active_managers,
                    packages=result["outreach_packages"],
                )
                st.session_state.active_campaign_id = record.campaign_id
                st.session_state.view_mode = "session"
                status.update(label="Job session created & Excel updated!", state="complete")
                st.rerun()
            except Exception as exc:
                status.update(label="Generation failed", state="error")
                st.error(f"Error: {exc}")


def _render_session_view(
    campaign: CampaignRecord,
    provider: ProviderName,
    api_key: str,
    model_name: str,
) -> None:
    st.title(f"🏢 {campaign.company_name} — {campaign.role_title}")
    st.caption(f"Session ID: `{campaign.campaign_id}`  •  Created: {campaign.created_at}")

    tab_msgs, tab_track = st.tabs(["💬 Messages & Crucial Points", "🔄 Status & Autonomous Follow-Ups"])
    with tab_msgs:
        _render_campaign_messages(campaign)
    with tab_track:
        _render_campaign_tracker(campaign, provider, api_key, model_name)


def _render_live_excel_view() -> None:
    st.title("📊 Live Excel Outreach Tracker")
    campaigns = load_campaigns()
    if not campaigns:
        st.info("No job sessions yet. Create one via **➕ New Job** in the sidebar.")
        return

    sync_campaigns_to_excel(campaigns)
    st.caption(f"Live workbook synced at `{DEFAULT_EXCEL_PATH}`")

    st.download_button(
        label="⬇️ Download Live Excel Workbook (outreach_tracker.xlsx)",
        data=DEFAULT_EXCEL_PATH.read_bytes(),
        file_name="outreach_tracker.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )

    st.subheader("Job Summary")
    summary_df = pd.DataFrame(campaigns_to_summary_rows(campaigns))
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    st.subheader("All Managers & Live Statuses")
    tracker_df = pd.DataFrame(campaigns_to_tracker_rows(campaigns))
    st.dataframe(tracker_df, use_container_width=True, hide_index=True)


def main() -> None:
    _init_session_state()
    provider, api_key, model_name = _render_sidebar()

    if st.session_state.view_mode == "excel":
        _render_live_excel_view()
    elif st.session_state.view_mode == "session" and st.session_state.active_campaign_id:
        campaign = get_campaign(st.session_state.active_campaign_id)
        if campaign is not None:
            _render_session_view(campaign, provider, api_key, model_name)
        else:
            st.session_state.view_mode = "new"
            st.session_state.active_campaign_id = None
            _render_new_job_view(provider, api_key, model_name)
    else:
        _render_new_job_view(provider, api_key, model_name)


if __name__ == "__main__":
    main()
