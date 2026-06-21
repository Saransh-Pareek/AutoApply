#!/usr/bin/env python3
"""
orchestrator.py — Full pipeline: Search → Score → Tailor → Apply → Notion
Run: python3 orchestrator.py

What it does automatically:
  1. Searches Seek + Indeed for data analytics/science internships
  2. Scores each job against your resume (Groq AI, senior HR perspective)
  3. Skips jobs < 65% fit or requiring PR/Citizenship
  4. Tailors your KPMG DOCX resume + cover letter for each good job
  5. Opens browser → fills form → uploads DOCX → waits for your 1 click Submit
  6. Updates your Notion tracker automatically

Only asks you: if a job looks unusual or needs your judgement.
"""

import os, sys, json, time
from pathlib import Path
from datetime import date

ROOT = Path(__file__).parent

def check_env():
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        print("ERROR: GROQ_API_KEY not set. Double-click Setup_AutoApply.command on your Desktop.")
        sys.exit(1)
    creds_path = ROOT / "credentials.json"
    creds = json.loads(creds_path.read_text())
    if creds.get("seek_email", "").startswith("YOUR_"):
        print("\n⚠  Seek credentials not set yet.")
        print(f"   Open this file and fill in your email + password:")
        print(f"   {creds_path}")
        print("\n   The system will still search and tailor — but won't auto-submit on Seek.")
        print("   Continuing without Seek auto-submit...")
    return creds


def log(msg, level="INFO"):
    icons = {"INFO": "•", "GOOD": "✓", "WARN": "⚠", "ERROR": "✗", "STEP": "▶"}
    print(f"  {icons.get(level,'•')} {msg}")


def run_pipeline(dry_run: bool = False):
    print("\n" + "═"*60)
    print("  AutoApply — Full Pipeline")
    print(f"  Date: {date.today().strftime('%d %B %Y')}")
    print("═"*60 + "\n")

    creds = check_env()

    # ── STEP 1: Search ────────────────────────────────────────────────────────
    print("▶ STEP 1/5 — Searching for internships...\n")
    from job_search import find_jobs, get_seek_full_description
    jobs = find_jobs(max_per_source=50)

    if not jobs:
        log("No jobs found. Try again later or check your internet connection.", "WARN")
        return

    print(f"\n  Found {len(jobs)} relevant job listings\n")

    # ── STEP 2: Score ─────────────────────────────────────────────────────────
    print("▶ STEP 2/5 — Scoring fit (Groq AI acting as senior HR)...\n")

    # Fetch full descriptions for top candidates before scoring
    log("Fetching full job descriptions from Seek...")
    for job in jobs:
        if job.get("source") == "seek" and job.get("url") and not job.get("full_description"):
            job["description"] = get_seek_full_description(job["url"]) or job.get("description", "")
            time.sleep(0.5)

    from fit_scorer import score_all
    apply_list, skip_list = score_all(jobs)

    if not apply_list:
        log("No jobs passed the fit threshold (65%). Try again tomorrow — new jobs post daily.", "WARN")
        return

    print(f"\n  {len(apply_list)} jobs to apply to:\n")
    for j in apply_list:
        print(f"    [{j['score']}%] {j['title']} @ {j['company']} ({j['location']})")
    print()

    # ── STEP 3: Tailor ────────────────────────────────────────────────────────
    print("▶ STEP 3/5 — Tailoring resume + cover letter...\n")
    from docx_tailor import tailor_for_job

    tailored_jobs = []
    for job in apply_list:
        result = tailor_for_job(job)
        if result:
            result["job"] = job
            tailored_jobs.append(result)
        time.sleep(1)  # Groq rate limit buffer

    print(f"\n  {len(tailored_jobs)} applications prepared\n")

    if dry_run:
        log("Dry run — stopping before apply + Notion steps.", "WARN")
        print(f"\n  Output files in: {ROOT / 'output'}")
        return

    # ── STEP 4: Apply ─────────────────────────────────────────────────────────
    print("▶ STEP 4/5 — Applying...\n")

    from apply_bot import BrowserSession

    applied = []
    session = BrowserSession()
    session.start(seek_email=creds.get("seek_email", ""))

    try:
        for item in tailored_jobs:
            job = item["job"]
            portal_url = job.get("url", "")
            if not portal_url:
                log(f"No URL for {job['company']} — skipping apply", "WARN")
                continue

            print(f"\n  Applying: [{job['score']}%] {job['title']} @ {job['company']}")
            print(f"  Reason  : {job.get('one_line_reason','')}")

            meta = {
                "company":           job["company"],
                "role":              job["title"],
                "resume_docx":       item["resume_docx"],
                "cover_letter_docx": item["cover_letter_docx"],
            }

            try:
                session.apply(portal_url=portal_url, meta=meta)
                applied.append(item)
            except KeyboardInterrupt:
                log(f"Skipped {job['company']} (Ctrl+C)", "WARN")
                continue
            except Exception as e:
                log(f"Apply failed for {job['company']}: {e}", "ERROR")
    finally:
        session.close()

    # ── STEP 5: Update Notion ─────────────────────────────────────────────────
    print("\n▶ STEP 5/5 — Updating Notion tracker...\n")
    update_notion(apply_list, applied)

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "═"*60)
    print(f"  Pipeline complete!")
    print(f"  Jobs found:    {len(jobs)}")
    print(f"  Fit threshold: {len(apply_list)} passed (≥65%)")
    print(f"  Applied:       {len(applied)}")
    print(f"  Notion:        Updated")
    print("═"*60 + "\n")


def update_notion(apply_list: list, applied: list):
    """Add new jobs to Notion tracker and mark applied ones."""
    # Import Notion MCP tools inline — called from orchestrator context
    # This function is called with mcp tools available in the process
    applied_urls = {a["job"]["url"] for a in applied}

    for job in apply_list:
        status  = "Applied" if job["url"] in applied_urls else "To Apply"
        is_visa = job.get("visa_friendly", "unknown")
        visa_val = "__YES__" if is_visa is True else ("__NO__" if is_visa is False else "__NO__")

        notes = f"[AutoApply] Score: {job.get('score',0)}% | {job.get('one_line_reason','')} | Matches: {', '.join(job.get('key_matches',[]))}"
        if job.get("concerns"):
            notes += f" | Concerns: {', '.join(job['concerns'])}"

        print(f"  Notion → {status}: {job['title']} @ {job['company']}")

        # Write to a queue file — notion_push.py reads this and calls MCP
        queue_path = ROOT / "output" / "notion_queue.jsonl"
        with open(queue_path, "a") as f:
            f.write(json.dumps({
                "Company":          job["company"],
                "Role":             job["title"],
                "Status":           status,
                "Location":         job.get("location", ""),
                "Visa Friendly":    visa_val,
                "Notes":            notes[:300],
                "Portal":           job.get("url", ""),
                "date:Applied Date:start": date.today().isoformat() if status == "Applied" else None,
            }) + "\n")

    print(f"\n  Notion queue saved → run: python3 notion_push.py")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Search + score + tailor only. Don't apply or update Notion.")
    args = parser.parse_args()
    run_pipeline(dry_run=args.dry_run)
