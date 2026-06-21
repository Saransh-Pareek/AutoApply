#!/usr/bin/env python3
"""
tailor_cv.py — Claude-powered CV tailoring engine
Usage:  python tailor_cv.py "Company Name" "Job description text"
        python tailor_cv.py "Deloitte" --file jd.txt
Outputs: AutoApply/output/<Company>_Resume.pdf + <Company>_CoverLetter.pdf
"""

import argparse, json, os, sys, re
from pathlib import Path
from datetime import date
from groq import Groq

ROOT   = Path(__file__).parent
POOL   = ROOT / "content_pool.json"
OUTDIR = ROOT / "output"
OUTDIR.mkdir(exist_ok=True)

NAVY  = (0,  51, 141); BLUE  = (0,  84, 164); CYAN  = (0, 160, 223)
DARK  = (20,  20,  20); MID   = (55,  55,  55); GREY  = (110,110,110)
STRIP = (237,243,252);  WHITE = (255,255,255)
W,H   = 210, 297
LM,RM = 12, 12
TW    = W - LM - RM
ARIALB= "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
ARIALI= "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf"
ARIALU= "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


# ── Claude API call ────────────────────────────────────────────────────────────

def tailor_with_claude(company: str, role: str, jd: str, pool: dict) -> dict:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("ERROR: Set GROQ_API_KEY environment variable first.")
        print("  Double-click Setup_AutoApply.command on your Desktop")
        sys.exit(1)

    client = Groq(api_key=api_key)

    # Flatten the pool for the prompt
    exp_bullets = pool["experience"][0]["bullets"]
    projects    = pool["projects"]
    summaries   = pool["summary_variants"]

    prompt = f"""You are a professional resume tailoring assistant.

COMPANY: {company}
ROLE: {role}

JOB DESCRIPTION:
{jd}

CANDIDATE PROFILE:
- Name: Saransh Pareek
- Degree: Master of Data Science (UQ Brisbane), starting Jul 2025
- Prior degree: Bachelor of Computer Application
- Work experience: 1+ year Data Analyst Intern at Zeetron Networks (India)
- Visa: Student Visa 500 (Australia) — 48 hrs/fortnight during semester
- Email: pareeksaransh79@gmail.com | Phone: +61 406 430 513

AVAILABLE EXPERIENCE BULLETS (pick 3-4 most relevant):
{json.dumps([{"id": b["id"], "text": b["text"], "tags": b["tags"]} for b in exp_bullets], indent=2)}

AVAILABLE PROJECTS (pick 2-3 most relevant, with 1-2 bullets each):
{json.dumps([{"id": p["id"], "title": p["title"], "bullets": [{"id": b["id"], "text": b["text"], "tags": b["tags"]} for b in p["bullets"]]} for p in projects], indent=2)}

SUMMARY VARIANTS (pick one base or combine):
{json.dumps(summaries, indent=2)}

AVAILABLE SKILL CATEGORIES:
{json.dumps(pool["skills"], indent=2)}

TASK:
1. Analyse the job description and identify the top 5-8 keywords/requirements
2. Select the best experience bullets (3-4 max) and projects (2-3 max, 1-2 bullets each) that match
3. Write a tailored professional summary (3-4 sentences, mention {company} by name)
4. Select/reorder the skill rows to put the most relevant first
5. Write a tailored cover letter opening paragraph (2-3 sentences, specific to {company} and {role})

Respond ONLY with valid JSON in exactly this structure:
{{
  "keywords_matched": ["kw1", "kw2", ...],
  "summary": "3-4 sentence tailored summary mentioning {company}...",
  "experience_bullets": ["exact bullet text 1", "exact bullet text 2", ...],
  "projects": [
    {{
      "id": "fifa|fashion|gold",
      "title": "project title",
      "tech": "tech stack string",
      "bullets": ["bullet 1 text", "bullet 2 text"]
    }}
  ],
  "skills": {{
    "Row Label 1": "skill · skill · skill",
    "Row Label 2": "skill · skill · skill",
    "Row Label 3": "skill · skill · skill",
    "Row Label 4": "skill · skill · skill"
  }},
  "cover_letter_opening": "Opening paragraph for cover letter..."
}}"""

    print(f"Calling Groq API to tailor CV for {company} — {role}...")
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown code fences if present
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)

    try:
        result = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"JSON parse error: {e}\nRaw response:\n{raw}")
        sys.exit(1)

    print(f"  Keywords matched: {', '.join(result.get('keywords_matched', []))}")
    return result


# ── PDF builder ────────────────────────────────────────────────────────────────

def _make_pdf():
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    class Doc(FPDF):
        def __init__(self):
            super().__init__(orientation="P", unit="mm", format="A4")
            self.add_font("AR", "",  ARIALU)
            self.add_font("AR", "B", ARIALB)
            self.add_font("AR", "I", ARIALI)
            self.set_margins(LM, 10, RM)
            self.set_auto_page_break(False, margin=0)

        def ft(self, size, bold=False, italic=False):
            s = ("B" if bold else "") + ("I" if italic else "")
            self.set_font("AR", s, size)

        def tc(self, rgb): self.set_text_color(*rgb)
        def fc(self, rgb): self.set_fill_color(*rgb)
        def dc(self, rgb): self.set_draw_color(*rgb)

        def row2(self, left, right, sl=8.5, sr=7.6, bl=True, cl=DARK, cr=GREY, h=4.5):
            self.set_x(LM)
            self.ft(sl, bold=bl); self.tc(cl)
            self.cell(TW*0.63, h, left, new_x=XPos.RIGHT, new_y=YPos.TOP)
            self.ft(sr); self.tc(cr)
            self.cell(TW*0.37, h, right, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        def section(self, title):
            self.ln(2)
            y = self.get_y()
            self.fc(STRIP); self.rect(LM, y, TW, 5.5, "F")
            self.dc(NAVY); self.set_line_width(0.4)
            self.line(LM, y+5.5, W-RM, y+5.5)
            self.set_xy(LM+2, y+0.7)
            self.ft(8.5, bold=True); self.tc(NAVY)
            self.cell(TW-2, 4.4, title.upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(1.5)

        def body(self, txt, size=8.2, lh=4.2):
            self.ft(size); self.tc(MID); self.set_x(LM)
            self.multi_cell(TW, lh, txt, align="J")

        def bullet(self, txt, size=8.0, lh=4.0):
            bx, tx = LM+2, LM+6
            y = self.get_y()
            self.set_xy(bx, y); self.ft(size, bold=True); self.tc(BLUE)
            self.cell(4, lh, "•")
            self.ft(size); self.tc(MID); self.set_xy(tx, y)
            self.multi_cell(TW-4, lh, txt, align="J")

        def skill(self, label, value):
            lw = 25
            self.set_x(LM); self.ft(8.0, bold=True); self.tc(NAVY)
            self.cell(lw, 4.3, label+":", new_x=XPos.RIGHT, new_y=YPos.TOP)
            self.ft(8.0); self.tc(MID)
            self.multi_cell(TW-lw, 4.3, value)

        def role(self, title, org, loc, dates):
            self.row2(title, loc,  sl=8.5, bl=True,  cl=DARK, cr=GREY, h=4.5)
            self.row2(org,  dates, sl=8.0, bl=False, cl=BLUE, cr=GREY, h=4.0)
            self.ln(0.5)

        def proj(self, title, tech):
            self.set_x(LM); self.ft(8.5, bold=True); self.tc(DARK)
            self.cell(TW, 4.5, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_x(LM); self.ft(7.3); self.tc(CYAN)
            self.cell(TW, 3.4, tech, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(0.2)

        def footer_strip(self, text):
            self.set_xy(0, H-8)
            self.fc(NAVY); self.rect(0, H-8, W, 8, "F")
            self.set_xy(0, H-5.5); self.ft(6.8)
            self.set_text_color(170, 205, 240)
            self.cell(W, 4, text, align="C")

    return Doc, XPos, YPos


def build_resume(company: str, role: str, tailored: dict, pool: dict) -> Path:
    Doc, XPos, YPos = _make_pdf()
    p = pool["personal"]
    edu = pool["education"]
    exp = pool["experience"][0]

    pdf = Doc(); pdf.add_page()

    # Header
    pdf.fc(NAVY); pdf.rect(0, 0, W, 22, "F")
    pdf.set_xy(0, 3); pdf.ft(19, bold=True); pdf.tc(WHITE)
    pdf.cell(W, 8, p["name"], align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ft(7.5); pdf.set_text_color(180, 210, 240); pdf.set_x(0)
    pdf.cell(W, 4,
             f"{p['location']}  •  {p['phone']}  •  {p['email']}  •  {p['linkedin']}  •  {p['github']}",
             align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(0); pdf.ft(7.5, italic=True); pdf.tc(BLUE)
    pdf.cell(W, 4.5,
             f"{role}  ·  Master of Data Science, University of Queensland",
             align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)

    # Summary
    pdf.section("Professional Summary")
    pdf.body(tailored["summary"])

    # Skills
    pdf.section("Technical Skills")
    for label, value in tailored["skills"].items():
        pdf.skill(label, value)

    # Experience
    pdf.section("Work Experience")
    pdf.role(exp["title"], exp["company"], exp["location"], exp["dates"])
    for b in tailored["experience_bullets"]:
        pdf.bullet(b)

    # Projects
    pdf.section("Projects")
    for i, proj in enumerate(tailored["projects"]):
        if i > 0: pdf.ln(1.5)
        pdf.proj(proj["title"], proj["tech"])
        for b in proj["bullets"]:
            pdf.bullet(b)

    # Education
    pdf.section("Education")
    pdf.role(edu[0]["degree"], edu[0]["institution"], edu[0]["location"], edu[0]["dates"])
    pdf.set_x(LM); pdf.ft(7.5, italic=True); pdf.tc(GREY)
    pdf.cell(TW, 3.8, f"Coursework: {edu[0]['coursework']}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1.5)
    pdf.role(edu[1]["degree"], edu[1]["institution"], edu[1]["location"], edu[1]["dates"])

    pdf.footer_strip(f"Available immediately  ·  {p['visa']}")

    slug = company.replace(" ", "_").replace("/", "-")
    out  = OUTDIR / f"{slug}_Resume.pdf"
    pdf.output(str(out))
    return out


def build_cover_letter(company: str, role: str, tailored: dict, pool: dict) -> Path:
    Doc, XPos, YPos = _make_pdf()
    p    = pool["personal"]
    today = date.today().strftime("%-d %B %Y")

    pdf = Doc(); pdf.add_page()

    # Header
    pdf.fc(NAVY); pdf.rect(0, 0, W, 19, "F")
    pdf.set_xy(0, 3); pdf.ft(16, bold=True); pdf.tc(WHITE)
    pdf.cell(W, 8, p["name"], align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ft(7.5); pdf.set_text_color(180, 210, 240); pdf.set_x(0)
    pdf.cell(W, 4.5,
             f"{p['phone']}   •   {p['email']}   •   {p['linkedin']}",
             align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_xy(LM, 22)

    def line(txt, bold=False, color=MID, size=8.8):
        pdf.set_x(LM); pdf.ft(size, bold=bold); pdf.tc(color)
        pdf.cell(TW, 4.8, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    line(today); pdf.ln(1)
    line("The Hiring Team")
    line(f"{company}", bold=True, color=NAVY)
    line("Brisbane, QLD"); pdf.ln(2)

    # Subject bar
    y = pdf.get_y()
    pdf.fc(STRIP); pdf.rect(LM, y, TW, 6.5, "F")
    pdf.dc(NAVY); pdf.set_line_width(0.5); pdf.line(LM, y, LM, y+6.5)
    pdf.set_xy(LM+4, y+1.2); pdf.ft(8.8, bold=True); pdf.tc(NAVY)
    pdf.cell(TW-4, 4.6, f"Re: {role}",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3.5)

    def para(txt, gap=2.5):
        pdf.set_x(LM); pdf.ft(8.8); pdf.tc(MID)
        pdf.multi_cell(TW, 4.9, txt, align="J"); pdf.ln(gap)

    def sub(txt):
        pdf.set_x(LM); pdf.ft(8.8, bold=True); pdf.tc(NAVY)
        pdf.cell(TW, 5, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Opening (tailored by Claude)
    para(tailored["cover_letter_opening"])

    sub("Why This Role")
    para(
        f"I am particularly drawn to {company} because of the opportunity to work on "
        "challenging, real-world data problems alongside experienced practitioners. My background "
        "spans the full analytics lifecycle — from raw data ingestion through ETL pipelines to "
        "business-ready KPI dashboards — and I am eager to apply that breadth in a professional "
        "consulting and advisory environment."
    )

    sub("What I Bring")
    para(
        "At Zeetron Networks I analysed P&L statements and operational datasets to surface client-facing "
        "insights, automated KPI reporting pipelines cutting manual effort by ~30%, and presented findings "
        "to cross-functional teams. My technical project work — a FIFA WC 2026 ETL star-schema pipeline, "
        "a distributed XGBoost gold price forecasting model on Apache Spark, and a CLIP-based fashion "
        "recommendation engine — demonstrates I can handle end-to-end data challenges independently."
    )

    sub("Next Step")
    para(
        f"I would welcome the opportunity to discuss how I can contribute to {company}. "
        f"I am available immediately and can be reached at {p['email']} or {p['phone']}. "
        "My resume and project portfolio are attached.",
        gap=4
    )

    pdf.set_x(LM); pdf.ft(8.8); pdf.tc(MID)
    pdf.cell(TW, 5, "Yours faithfully,", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(8)
    pdf.set_x(LM); pdf.ft(10, bold=True); pdf.tc(NAVY)
    pdf.cell(TW, 5, "Saransh Pareek", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(LM); pdf.ft(7.8, italic=True); pdf.tc(GREY)
    pdf.cell(TW, 4, "Master of Data Science  ·  University of Queensland",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.footer_strip(
        f"Attachments: Resume  ·  {p['github']}  ·  {p['linkedin']}"
    )

    slug = company.replace(" ", "_").replace("/", "-")
    out  = OUTDIR / f"{slug}_CoverLetter.pdf"
    pdf.output(str(out))
    return out


# ── CLI ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Auto-tailor CV + Cover Letter using Claude")
    parser.add_argument("company", help="Company name, e.g. 'Deloitte Australia'")
    parser.add_argument("role",    help="Role title, e.g. 'Data Analytics Intern'")
    parser.add_argument("jd",      nargs="?", help="Job description text (or use --file)")
    parser.add_argument("--file",  help="Path to a .txt file with the job description")
    args = parser.parse_args()

    if args.file:
        jd = Path(args.file).read_text(encoding="utf-8")
    elif args.jd:
        jd = args.jd
    else:
        print("Paste the job description below. Press Enter, then Ctrl+D when done:")
        jd = sys.stdin.read()

    pool = json.loads(POOL.read_text())

    tailored    = tailor_with_claude(args.company, args.role, jd, pool)
    resume_path = build_resume(args.company, args.role, tailored, pool)
    cl_path     = build_cover_letter(args.company, args.role, tailored, pool)

    print(f"\n  Resume       → {resume_path}")
    print(f"  Cover Letter → {cl_path}")
    print(f"\nKeywords matched: {', '.join(tailored.get('keywords_matched', []))}")

    # Save tailored JSON for the apply bot to read
    slug     = args.company.replace(" ", "_").replace("/", "-")
    meta_out = OUTDIR / f"{slug}_tailored.json"
    meta_out.write_text(json.dumps({
        "company": args.company,
        "role": args.role,
        "resume_pdf": str(resume_path),
        "cover_letter_pdf": str(cl_path),
        "tailored": tailored
    }, indent=2))
    print(f"  Metadata     → {meta_out}")
    print("\nRun apply_bot.py to open the portal and auto-fill the form:")
    print(f"  python apply_bot.py --meta {meta_out} --portal <URL>")


if __name__ == "__main__":
    main()
