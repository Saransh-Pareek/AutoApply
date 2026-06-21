#!/usr/bin/env python3
"""
fit_scorer.py — Senior HR perspective scoring using Groq
Scores each job 0-100 against Saransh's resume.
Only passes jobs with score >= FIT_THRESHOLD.
"""

import os, json, re
from groq import Groq
from groq_client import get_pool

FIT_THRESHOLD = 65   # minimum score to proceed with application

RESUME_SUMMARY = """
Candidate: Saransh Pareek
Degree: Master of Data Science — University of Queensland (Jul 2025 – Aug 2027)
Prior: Bachelor of Computer Application — Jagannath University NCR (Jul 2022 – Jul 2025)
Experience: Data Analyst Intern — Zeetron Networks Pvt. Ltd. (Jan 2024 – Mar 2025, 1+ year)
  - Analysed P&L statements and financial/operational datasets for client-facing advisory
  - Built automated ETL pipelines and KPI dashboards (reduced reporting by 30%)
  - Applied classification and clustering models for customer segmentation

Skills:
  Languages: Python, SQL, R
  Data & ML: Pandas, NumPy, Scikit-learn, XGBoost, NLP, ETL Pipelines, PostgreSQL
  Cloud: AWS, Azure, GCP, Docker, Git
  BI: Power BI (DAX), Excel, Star Schema, EDA, Statistical Modelling
  Deep Learning: PyTorch, CLIP, ResNet50

Projects:
  - Image-Based Fashion Recommendation System (CLIP, ResNet50, 44k+ images)
  - Gold Price Prediction — Distributed ML Forecasting (Apache Spark, Hadoop, XGBoost)

Work rights: Student Visa Subclass 500 — 48 hrs/fortnight during semester, unlimited during breaks
Location: Brisbane QLD, Australia. Open to Sydney, Melbourne, Remote (worldwide)
"""


def score_job(job: dict, pool) -> dict:
    """Score a job against the resume. Returns job dict with score + reasoning added."""

    jd_text = job.get("description", "")[:2000] or f"{job['title']} at {job['company']}"

    prompt = f"""You are a senior HR recruiter reviewing a job for a specific candidate.

CANDIDATE PROFILE:
{RESUME_SUMMARY}

JOB POSTING:
Title: {job['title']}
Company: {job['company']}
Location: {job['location']}
Description: {jd_text}

TASK: Score this job for this specific candidate as a senior HR would. Be honest and strict.

Consider:
1. Does the role match the candidate's skills (Python, SQL, ML, ETL, BI)?
2. Is it an internship or entry-level role (not senior/manager)?
3. Is the location compatible (Brisbane, Sydney, Melbourne, or Remote)?
4. Is the candidate likely to get selected based on their profile?
5. Does the company likely accept Student Visa 500 holders?

Reply ONLY with valid JSON:
{{
  "score": <integer 0-100>,
  "fit_level": "<Poor|Low|Medium|Good|Excellent>",
  "key_matches": ["skill1", "skill2"],
  "concerns": ["concern1"],
  "visa_friendly": <true|false|"unknown">,
  "apply": <true if score >= 65, else false>,
  "one_line_reason": "..."
}}"""

    try:
        resp = pool.chat_completions_create(
            model="llama-3.3-70b-versatile",
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        result = json.loads(raw)
        job["score"]          = result.get("score", 0)
        job["fit_level"]      = result.get("fit_level", "")
        job["key_matches"]    = result.get("key_matches", [])
        job["concerns"]       = result.get("concerns", [])
        job["visa_friendly"]  = result.get("visa_friendly", "unknown")
        job["apply"]          = result.get("apply", False) and result.get("score", 0) >= FIT_THRESHOLD
        job["one_line_reason"]= result.get("one_line_reason", "")
    except Exception as e:
        job["score"] = 0; job["apply"] = False; job["one_line_reason"] = f"Scoring error: {e}"

    return job


def score_all(jobs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Score all jobs. Returns (apply_list, skip_list)."""
    pool = get_pool()

    apply_list, skip_list = [], []

    for i, job in enumerate(jobs):
        print(f"  [{i+1}/{len(jobs)}] Scoring: {job['title']} @ {job['company']} ...", end=" ")
        job = score_job(job, pool)
        tag = f"[{job['score']}% {job['fit_level']}]"
        print(f"{tag} {'✓ APPLY' if job['apply'] else '✗ skip'} — {job['one_line_reason']}")
        (apply_list if job["apply"] else skip_list).append(job)

    print(f"\n  Result: {len(apply_list)} to apply, {len(skip_list)} skipped")
    return apply_list, skip_list


if __name__ == "__main__":
    sample = [{"title": "Data Analytics Intern", "company": "Deloitte", "location": "Brisbane QLD",
               "description": "Python SQL Power BI internship for students", "url": "https://deloitte.com"}]
    import os; os.environ.setdefault("GROQ_API_KEY", "")
    apply_list, _ = score_all(sample)
    print(json.dumps(apply_list, indent=2))
