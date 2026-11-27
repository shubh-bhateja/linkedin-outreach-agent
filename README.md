# LinkedIn Cold Outreach & Adaptive Follow-Up Agent

An agentic **LangGraph + Streamlit** application that takes a **Job Description**, **1–4 Recruiting/Hiring Managers' LinkedIn profiles** (pasted text or LinkedIn *Save to PDF* exports), and your **Resume** (pre-loaded with Shubh Bhateja's CV), automatically researches the company's latest work/products, and generates:

1. **Crucial Points & Company Curiosity Breakdown** per manager
2. **Skillset Bridge** connecting your quantified experience/projects to their team's work
3. **Connection Request Note** (strictly `<= 300` characters)
4. **Tailored Cold DM / InMail**
5. **Autonomous Adaptive Follow-Ups** that dynamically adjust based on message status:
   - `Not Seen / Unopened`
   - `Seen / Ignored`
   - `Replied` (incorporating the manager's actual reply text)

## Quick Start

```bash
cd /Users/shubhbhateja/.gemini/antigravity/scratch/linkedin-outreach-agent
cp .env.example .env
# Add your GOOGLE_API_KEY and/or GROQ_API_KEY in .env

.venv/bin/streamlit run app.py
```

## Running Tests

```bash
.venv/bin/pytest -v
```
