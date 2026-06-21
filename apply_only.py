#!/usr/bin/env python3
"""
apply_only.py — Apply to yesterday's already-tailored jobs.
Reads all meta.json files from output/ and runs the apply bot directly.
No re-search, no re-tailor, no token usage.

Usage:
    python3 apply_only.py              # apply all pending
    python3 apply_only.py --list       # just list jobs without applying
    python3 apply_only.py --skip 3     # skip first 3 (resume from #4)
"""

import json, sys, argparse, time
from pathlib import Path
from datetime import date

ROOT    = Path(__file__).parent
OUTDIR  = ROOT / "output"


def load_jobs() -> list[dict]:
    metas = sorted(OUTDIR.glob("*_meta.json"))
    jobs  = []
    for f in metas:
        try:
            data = json.loads(f.read_text())
            # Only include if both files still exist
            r = data.get("resume_docx", "")
            c = data.get("cover_letter_docx", "")
            if Path(r).exists() and Path(c).exists():
                jobs.append(data)
            else:
                print(f"  SKIP (files missing): {data.get('company')} — {data.get('title')}")
        except Exception as e:
            print(f"  Bad meta {f.name}: {e}")
    return jobs


def print_list(jobs: list[dict]):
    print(f"\n  {'#':<4} {'Score':<7} {'Company':<35} {'Role'}")
    print("  " + "─" * 80)
    for i, j in enumerate(jobs, 1):
        print(f"  {i:<4} [{j.get('score', '?')}%]  {j['company']:<35} {j['title']}")
    print(f"\n  Total: {len(jobs)} applications ready\n")


def run_apply(jobs: list[dict], skip: int = 0):
    from apply_bot import BrowserSession

    creds_path = ROOT / "credentials.json"
    creds      = json.loads(creds_path.read_text()) if creds_path.exists() else {}
    seek_email = creds.get("seek_email", "")

    jobs_to_apply = jobs[skip:]
    print(f"\n  Applying to {len(jobs_to_apply)} jobs (skipping first {skip})...")
    print(f"  One browser will open — Seek OTP asked once, then stays logged in.\n")

    # Start ONE browser for the whole session
    session    = BrowserSession()
    session.start(seek_email=seek_email)

    applied    = []
    queue_path = OUTDIR / "notion_queue.jsonl"

    try:
        for i, job in enumerate(jobs_to_apply, 1):
            print(f"\n{'═'*58}")
            print(f"  [{i}/{len(jobs_to_apply)}] {job['title']} @ {job['company']}")
            print(f"  Score : {job.get('score','?')}%")
            print(f"  URL   : {job.get('url','')[:70]}")
            print(f"  Resume: {Path(job['resume_docx']).name}")
            print(f"{'═'*58}")

            meta = {
                "company":           job["company"],
                "role":              job["title"],
                "resume_docx":       job["resume_docx"],
                "cover_letter_docx": job["cover_letter_docx"],
            }

            try:
                session.apply(portal_url=job.get("url", ""), meta=meta)
                applied.append(job)

                # Write to Notion queue
                with open(queue_path, "a") as f:
                    f.write(json.dumps({
                        "Company":                  job["company"],
                        "Role":                     job["title"],
                        "Status":                   "Applied",
                        "Location":                 job.get("location", ""),
                        "Visa Friendly":            "__YES__",
                        "Notes":                    f"[AutoApply] Score: {job.get('score',0)}%",
                        "Portal":                   job.get("url", ""),
                        "date:Applied Date:start":  date.today().isoformat(),
                    }) + "\n")

            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"  ERROR applying to {job['company']}: {e}")
                continue

    except KeyboardInterrupt:
        i_done = skip + len(applied)
        print(f"\n  Stopped after {len(applied)} applications.")
        print(f"  Resume next time with: python3 apply_only.py --skip {i_done}")

    finally:
        session.close()

    print(f"\n{'═'*58}")
    print(f"  Done! Applied to {len(applied)}/{len(jobs_to_apply)} jobs.")
    print(f"  Notion queue saved → run: python3 notion_push.py")
    print(f"{'═'*58}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--list",       action="store_true", help="List all jobs without applying")
    parser.add_argument("--skip",       type=int, default=0, help="Skip first N jobs (to resume mid-list)")
    args = parser.parse_args()

    jobs = load_jobs()
    if not jobs:
        print("No jobs found in output/. Run orchestrator.py --dry-run first.")
        sys.exit(1)

    print_list(jobs)

    if args.list:
        sys.exit(0)

    if not args.skip:
        ans = input(f"  Start applying to all {len(jobs)} jobs? (y/n): ").strip().lower()
        if ans != "y":
            print("  Cancelled.")
            sys.exit(0)

    run_apply(jobs, skip=args.skip)
