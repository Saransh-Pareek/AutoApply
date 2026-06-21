#!/usr/bin/env python3
"""
docx_tailor.py — Tailor the KPMG DOCX for each job using Groq.
Makes MINOR changes: summary rewrite + skills reorder.
Keeps all formatting, clickable links, and ATS structure intact.
"""

import os, json, re, shutil
from pathlib import Path
from copy import deepcopy
from groq import Groq
from groq_client import get_pool
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy

ROOT    = Path(__file__).parent
BASE    = ROOT / "base_resume.docx"
OUTDIR  = ROOT / "output"
OUTDIR.mkdir(exist_ok=True)

SKILLS_POOL = {
    "Languages":               "Python · SQL · R",
    "Data & ML":               "Pandas · NumPy · Scikit-learn · XGBoost · NLP · Statistical Modelling · ETL Pipelines · PostgreSQL",
    "Data Engineering & Cloud":"AWS · Azure · GCP · Apache Spark · Hadoop · Docker · Git · ETL Pipelines",
    "Analytics & BI":          "Power BI (DAX) · Excel · Star Schema Data Modelling · KPI Dashboards · EDA",
    "Deep Learning":           "PyTorch · CLIP · ResNet50 · Cosine Similarity · Vector Search",
}

EXPERIENCE_BULLETS = [
    "Analysed high-volume operational and financial client datasets, including P&L statements, to deliver data-driven strategic advisory recommendations.",
    "Designed and deployed automated ETL data pipelines and KPI dashboards, reducing manual reporting turnaround time by 30%.",
    "Applied classification and clustering models for customer segmentation, translating raw quantitative outputs into stakeholder-ready presentations.",
    "Collaborated with cross-functional teams to deliver analytical insights aligned to client KPIs, meeting tight project deadlines.",
    "Built reusable SQL and Python scripts for data extraction and transformation, improving team productivity by automating repetitive reporting tasks.",
]


def get_tailored_content(job: dict, pool) -> dict:
    """Ask Groq to generate minor tailored changes for this job."""

    prompt = f"""You are a senior resume writer. Tailor this candidate's resume MINIMALLY for the job below.

JOB:
Title: {job['title']}
Company: {job['company']}
Location: {job['location']}
Description: {job.get('description','')[:1500]}

CURRENT RESUME SUMMARY:
"Master of Data Science candidate with 1+ years of experience engineering data pipelines and translating financial and operational data into clear, stakeholder-ready business decisions for client-facing environments. Skilled in Python, SQL, machine learning, and cloud-based ETL workflows, with a track record of reducing reporting turnaround and building automated analytics dashboards."

AVAILABLE SKILL ROWS (pick 4 most relevant, in order of importance for this job):
{json.dumps(list(SKILLS_POOL.keys()), indent=2)}

AVAILABLE EXPERIENCE BULLETS (pick the 3 most relevant):
{json.dumps(EXPERIENCE_BULLETS, indent=2)}

TASK: Return JSON with MINOR changes only — do not invent new skills or experiences:
{{
  "summary": "Rewritten 2-sentence summary mentioning {job['company']} and the role. Keep it honest and specific.",
  "skill_rows": ["Row name 1", "Row name 2", "Row name 3", "Row name 4"],
  "experience_bullets": ["bullet text 1", "bullet text 2", "bullet text 3"],
  "cover_letter_body": "3 short paragraphs. Para 1: why this role at {job['company']}. Para 2: what you bring (specific to JD). Para 3: availability + call to action. Honest, professional, no fluff."
}}"""

    try:
        resp = pool.chat_completions_create(
            model="llama-3.3-70b-versatile",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
        )
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        return json.loads(raw)
    except Exception as e:
        print(f"    Tailoring error: {e}")
        return None


def _set_para_text(para, new_text: str):
    """Replace text in a paragraph while keeping the run formatting of the first run."""
    if not para.runs:
        return
    fmt_run = para.runs[0]
    # Clear all runs
    for run in para.runs:
        run.text = ""
    fmt_run.text = new_text


def build_resume_docx(job: dict, tailored: dict, slug: str) -> Path:
    doc = Document(str(BASE))

    paras = doc.paragraphs
    summary_idx     = None
    skills_start    = None
    skills_end      = None
    bullets_indices = []

    # ── Map document structure ──────────────────────────────────────────────
    for i, p in enumerate(paras):
        text = p.text.strip()
        style = p.style.name if p.style else ""

        if summary_idx is None and len(text) > 80 and "Master of Data Science" in text:
            summary_idx = i

        if "Languages:" in text and skills_start is None:
            skills_start = i
        if skills_start and skills_end is None and "Analytics" in text:
            skills_end = i

        # Experience bullets (ListParagraph style, not project bullets)
        if style == "List Paragraph" and any(
            kw in text for kw in ["Analysed", "Designed", "Applied", "Built", "Collaborated"]
        ):
            bullets_indices.append(i)

    # ── Patch summary ────────────────────────────────────────────────────────
    if summary_idx is not None and tailored.get("summary"):
        _set_para_text(paras[summary_idx], tailored["summary"])

    # ── Patch skills rows ────────────────────────────────────────────────────
    if skills_start is not None and tailored.get("skill_rows"):
        chosen_rows = tailored["skill_rows"][:4]
        row_idx = skills_start
        for row_name in chosen_rows:
            if row_idx < len(paras) and ":" in paras[row_idx].text:
                skill_text = f"{row_name}: {SKILLS_POOL.get(row_name, '')}"
                _set_para_text(paras[row_idx], skill_text)
                row_idx += 1

    # ── Patch experience bullets ─────────────────────────────────────────────
    chosen_bullets = tailored.get("experience_bullets", EXPERIENCE_BULLETS[:3])
    for i, bullet_text in enumerate(chosen_bullets[:3]):
        if i < len(bullets_indices):
            _set_para_text(paras[bullets_indices[i]], bullet_text)

    out_path = OUTDIR / f"{slug}_Resume.docx"
    doc.save(str(out_path))
    return out_path


def build_cover_letter_docx(job: dict, tailored: dict, slug: str) -> Path:
    """Generate a clean ATS-friendly cover letter DOCX."""
    from docx import Document as Doc2
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from datetime import date

    doc = Doc2()

    # Margins
    section = doc.sections[0]
    section.top_margin    = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin   = Inches(1)
    section.right_margin  = Inches(1)

    def add(text, bold=False, size=11, space_after=6, align=WD_ALIGN_PARAGRAPH.LEFT, color=None):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_after  = Pt(space_after)
        p.paragraph_format.space_before = Pt(0)
        run = p.add_run(text)
        run.bold = bold
        run.font.size = Pt(size)
        run.font.name = "Arial"
        if color:
            run.font.color.rgb = RGBColor(*color)
        return p

    # Header
    add("SARANSH PAREEK", bold=True, size=16, space_after=2, align=WD_ALIGN_PARAGRAPH.CENTER)
    add("Brisbane, QLD  |  +61 406 430 513  |  pareeksaransh79@gmail.com", size=10,
        space_after=2, align=WD_ALIGN_PARAGRAPH.CENTER)
    add("linkedin.com/in/saransh-p-42095138a  |  github.com/Saransh-Pareek", size=10,
        space_after=14, align=WD_ALIGN_PARAGRAPH.CENTER)

    # Date + addressee
    add(date.today().strftime("%-d %B %Y"), size=11, space_after=4)
    add(f"The Hiring Team", size=11, space_after=2)
    add(f"{job['company']}", bold=True, size=11, space_after=2)
    add(f"{job.get('location', 'Brisbane, QLD')}", size=11, space_after=10)

    # Subject
    add(f"Re: {job['title']}", bold=True, size=11, space_after=12)

    # Body paragraphs
    body = tailored.get("cover_letter_body", "")
    if body:
        for para_text in body.split("\n\n"):
            para_text = para_text.strip()
            if para_text:
                add(para_text, size=11, space_after=10)
    else:
        add(f"I am writing to apply for the {job['title']} role at {job['company']}. "
            "As a Master of Data Science student at UQ with 1+ year of industry experience in data analytics "
            "and ETL pipeline engineering, I am confident I can contribute meaningfully from day one.", size=11, space_after=10)

    # Sign off
    add("Yours faithfully,", size=11, space_after=24)
    add("Saransh Pareek", bold=True, size=11, space_after=2)
    add("Master of Data Science · University of Queensland", size=10, space_after=2)

    out_path = OUTDIR / f"{slug}_CoverLetter.docx"
    doc.save(str(out_path))
    return out_path


def tailor_for_job(job: dict) -> dict | None:
    """Main entry: tailor resume + cover letter for one job. Returns paths."""
    pool = get_pool()
    slug = re.sub(r"[^a-zA-Z0-9_]", "_", f"{job['company']}_{job['title']}")[:60]

    print(f"  Tailoring for {job['company']} — {job['title']}...")
    tailored = get_tailored_content(job, pool)
    if not tailored:
        return None

    resume_path = build_resume_docx(job, tailored, slug)
    cl_path     = build_cover_letter_docx(job, tailored, slug)

    result = {
        "company":           job["company"],
        "title":             job["title"],
        "url":               job["url"],
        "source":            job.get("source", ""),
        "score":             job.get("score", 0),
        "resume_docx":       str(resume_path),
        "cover_letter_docx": str(cl_path),
        "slug":              slug,
    }

    meta_path = OUTDIR / f"{slug}_meta.json"
    meta_path.write_text(json.dumps(result | {"tailored": tailored}, indent=2))
    print(f"    Resume      → {resume_path.name}")
    print(f"    Cover Letter→ {cl_path.name}")
    return result


if __name__ == "__main__":
    sample = {"title": "Data Analytics Intern", "company": "Deloitte", "location": "Brisbane QLD",
              "url": "https://seek.com.au/job/12345",
              "description": "Python SQL Power BI internship for MDS students", "source": "seek"}
    result = tailor_for_job(sample)
    print(json.dumps(result, indent=2))
