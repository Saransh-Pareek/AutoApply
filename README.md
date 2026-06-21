# AutoApply 🤖

AI-powered job application pipeline for Australian internship seekers — especially international students on **Student Visa 500**.

## What it does

1. **Search** — Scrapes SEEK + Indeed for data science / analytics internships
2. **Score** — Groq LLM (Llama 3.3 70B) scores each job as a senior HR recruiter (≥65% fit threshold)
3. **Filter** — Automatically skips PR/Citizenship-only roles
4. **Tailor** — Rewrites your DOCX resume + cover letter for each specific JD using LLM
5. **Apply** — Opens browser, fills form, uploads files — pauses for your final review before submit
6. **Track** — Logs every application to Notion automatically

## Stack

- **Python 3.11+**
- [Groq](https://groq.com) — LLM inference (Llama 3.3 70B)
- **Selenium** — browser automation for form filling
- **python-docx** — resume and cover letter tailoring
- **Notion API** — application tracker
- **SEEK + Indeed** — job sources

## Results

- Applied to 50+ roles across SEEK and Indeed
- Helped 5+ students apply to internships in the AU market
- Average time per application: < 2 minutes (vs 30+ minutes manually)
- Visa-aware scoring filters out PR/citizen-only roles before you even see them

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/Saransh-Pareek/AutoApply
cd AutoApply

# 2. Run setup
bash setup.sh

# 3. Add your credentials
cp credentials.json.example credentials.json
# Edit credentials.json with your SEEK email, Notion token, etc.

# 4. Set your Groq API key
export GROQ_API_KEY=your_key_here

# 5. Run
python3 run.py
```

## Pipeline overview

```
run.py
  └── orchestrator.py
        ├── job_search     → SEEK + Indeed scraper
        ├── fit_scorer.py  → Groq LLM scoring (senior HR persona)
        ├── docx_tailor.py → Resume + cover letter tailoring
        ├── apply_only.py  → Browser automation (Selenium)
        └── notion_sync.py → Notion tracker update
```

## ⚠️ Important

- **Never commit `credentials.json`** — it contains your SEEK password and Notion token
- The tool pauses before each submission so you can review the tailored documents
- Built for educational and personal use

## About

Built by [Saransh Pareek](https://linkedin.com/in/saransh-p-42095138a) — Master of Data Science student at UQ Brisbane.

Solving a problem every international student in Australia faces: spending more time applying than studying.
