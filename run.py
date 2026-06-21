#!/usr/bin/env python3
"""
run.py — One-command auto-apply pipeline
─────────────────────────────────────────
Usage:
  python run.py                          # interactive wizard
  python run.py --company "Deloitte" --role "Data Analyst Intern" --portal "https://..."
  python run.py --company "Deloitte" --role "Data Analyst Intern" --jd-file jd.txt --portal "..."

Steps it runs automatically:
  1. Ask for company / role / job description (if not passed as args)
  2. Call Claude API → tailor resume + cover letter
  3. Generate resume PDF + cover letter PDF
  4. Open browser portal → fill every field + upload PDFs
  5. Pause for your 1-click review → you click Submit

Set your API key once:
  export ANTHROPIC_API_KEY='sk-ant-...'
"""

import argparse, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent


def main():
    parser = argparse.ArgumentParser(description="Auto-tailor & apply pipeline")
    parser.add_argument("--company",  help="Company name")
    parser.add_argument("--role",     help="Role/internship title")
    parser.add_argument("--portal",   help="Application portal URL")
    parser.add_argument("--jd",       help="Job description as text")
    parser.add_argument("--jd-file",  help="Path to .txt file with job description")
    parser.add_argument("--no-apply", action="store_true",
                        help="Only generate PDFs, skip the browser apply step")
    args = parser.parse_args()

    # Check API key
    if not os.environ.get("GROQ_API_KEY"):
        print("ERROR: GROQ_API_KEY not set.")
        print("  Double-click Setup_AutoApply.command on your Desktop")
        sys.exit(1)

    # Interactive wizard if args missing
    company = args.company or input("Company name (e.g. Deloitte Australia): ").strip()
    role    = args.role    or input("Role title (e.g. Data Analytics Intern): ").strip()

    if args.jd_file:
        jd = Path(args.jd_file).read_text()
    elif args.jd:
        jd = args.jd
    else:
        print("\nPaste the job description below.")
        print("Press Enter on an empty line when done:\n")
        lines = []
        while True:
            try:
                line = input()
                lines.append(line)
                if line == "" and lines[-2:] == ["", ""]:
                    break
            except EOFError:
                break
        jd = "\n".join(lines).strip()

    if not jd:
        print("ERROR: No job description provided.")
        sys.exit(1)

    portal = args.portal or (
        input("\nPortal URL (paste from Notion tracker, or press Enter to skip apply): ").strip()
        if not args.no_apply else ""
    )

    print("\n" + "─"*60)
    print(f"  Company : {company}")
    print(f"  Role    : {role}")
    print(f"  JD      : {len(jd)} characters")
    print(f"  Portal  : {portal or '(skip apply step)'}")
    print("─"*60 + "\n")

    # Step 1 & 2 & 3: Tailor + generate PDFs via tailor_cv.py
    print("STEP 1/2: Tailoring CV with Claude...\n")
    tailor_args = [sys.executable, str(ROOT / "tailor_cv.py"),
                   company, role, jd]

    result = subprocess.run(tailor_args, capture_output=False)
    if result.returncode != 0:
        print("Tailoring failed.")
        sys.exit(1)

    # Find the generated meta file
    slug     = company.replace(" ", "_").replace("/", "-")
    meta_path = ROOT / "output" / f"{slug}_tailored.json"

    if not meta_path.exists():
        print(f"ERROR: expected metadata at {meta_path}")
        sys.exit(1)

    # Inject portal URL into meta
    if portal:
        meta = json.loads(meta_path.read_text())
        meta["portal_url"] = portal
        meta_path.write_text(json.dumps(meta, indent=2))

    if args.no_apply or not portal:
        print("\nPDFs generated. Skipping apply step.")
        meta = json.loads(meta_path.read_text())
        print(f"  Resume       → {meta['resume_pdf']}")
        print(f"  Cover Letter → {meta['cover_letter_pdf']}")
        return

    # Step 4 & 5: Auto-fill form
    print("\nSTEP 2/2: Opening portal and filling form...\n")
    apply_args = [sys.executable, str(ROOT / "apply_bot.py"),
                  "--meta", str(meta_path),
                  "--portal", portal]
    subprocess.run(apply_args)


if __name__ == "__main__":
    main()
