python3 << 'PYEOF'
content = '''"""
Job scraper for Gurleen (QA) and Dad (Security Guard).
Runs on GitHub Actions daily at 10 PM Toronto time.
"""

from jobspy import scrape_jobs
import pandas as pd
from datetime import datetime, timedelta
import os
import json
import gspread
from google.oauth2.service_account import Credentials

SHEET_ID = os.environ["SHEET_ID"]
GURLEEN_TAB = "Gurleen - QA Jobs"
DAD_TAB = "Dad - Security Guard Jobs"
JD_MAX_CHARS = 40000

service_account_info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])

today = datetime.now().strftime("%Y-%m-%d")
cutoff_date = datetime.now().date() - timedelta(days=1)

print("Authenticating with Google Sheets...")
scopes = ["https://www.googleapis.com/auth/spreadsheets",
          "https://www.googleapis.com/auth/drive"]
creds = Credentials.from_service_account_info(service_account_info, scopes=scopes)
gc = gspread.authorize(creds)
sheet = gc.open_by_key(SHEET_ID)
print(f"Connected to sheet: {sheet.title}")

def get_existing_urls(tab_name):
    ws = sheet.worksheet(tab_name)
    urls = ws.col_values(5)
    return set(u for u in urls[1:] if u.strip())

def next_empty_row(ws):
    all_data = ws.get_all_values()
    last_data_row = 1
    for i, row in enumerate(all_data, start=1):
        if any(cell.strip() for cell in row) and not row[0].startswith("Zapier writes"):
            last_data_row = i
    return last_data_row + 1

print("\\n" + "="*60)
print("SCRAPING GURLEEN QA JOBS (last 24 hours)")
print("="*60)

gurleen_searches = [
    "QA Automation Engineer",
    "SDET",
    "Test Automation Engineer",
    "Quality Engineer",
    "Playwright Engineer",
    "Selenium Engineer",
]

gurleen_all = []
for term in gurleen_searches:
    print(f"\\nSearching: {term} in Ontario...")
    try:
        jobs = scrape_jobs(
            site_name=["indeed", "linkedin", "google"],
            search_term=term,
            google_search_term=f"{term} jobs near Toronto, Canada since yesterday",
            location="Ontario, Canada",
            results_wanted=15,
            hours_old=24,
            country_indeed="Canada",
            linkedin_fetch_description=True,
        )
        print(f"   Found {len(jobs)} jobs")
        jobs["search_term"] = term
        gurleen_all.append(jobs)
    except Exception as e:
        print(f"   Error: {e}")

print("\\n" + "="*60)
print("SCRAPING DAD SECURITY GUARD JOBS (last 24 hours)")
print("="*60)

dad_locations = ["Brampton, Ontario", "Toronto, Ontario", "Oakville, Ontario"]
dad_searches = ["Security Guard", "Security Officer", "Concierge Security", "Loss Prevention"]

dad_all = []
for location in dad_locations:
    for term in dad_searches:
        print(f"\\nSearching: {term} in {location}...")
        try:
            jobs = scrape_jobs(
                site_name=["indeed", "linkedin", "google"],
                search_term=term,
                google_search_term=f"{term} jobs near {location} since yesterday",
                location=location,
                results_wanted=10,
                hours_old=24,
                country_indeed="Canada",
                distance=25,
                linkedin_fetch_description=True,
            )
            print(f"   Found {len(jobs)} jobs")
            jobs["search_term"] = term
            dad_all.append(jobs)
        except Exception as e:
            print(f"   Error: {e}")

def clean_jd(jd):
    if pd.isna(jd) or str(jd).strip().lower() in ("nan", "none", ""):
        return ""
    return str(jd)[:JD_MAX_CHARS]

def process_and_write(job_list, person, tab_name):
    if not job_list:
        print(f"\\nNo jobs found for {person}")
        return 0, 0

    df = pd.concat(job_list, ignore_index=True)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["job_url"], keep="first")
    after_dedup = len(df)

    if "date_posted" in df.columns:
        df["date_posted_parsed"] = pd.to_datetime(df["date_posted"], errors="coerce")
        mask = df["date_posted_parsed"].isna() | (df["date_posted_parsed"].dt.date >= cutoff_date)
        after_date_filter = mask.sum()
        df = df[mask].drop(columns=["date_posted_parsed"])
    else:
        after_date_filter = after_dedup

    existing_urls = get_existing_urls(tab_name)
    df = df[~df["job_url"].isin(existing_urls)]
    after_sheet_dedup = len(df)

    jd_present = df["description"].apply(lambda x: bool(clean_jd(x))).sum() if "description" in df.columns else 0

    print(f"\\n{person}:")
    print(f"   Raw:                {before_dedup}")
    print(f"   After dedup:        {after_dedup}")
    print(f"   After 24h filter:   {after_date_filter}")
    print(f"   New (not in sheet): {after_sheet_dedup}")
    print(f"   Have full JD:       {jd_present} / {after_sheet_dedup}")

    if after_sheet_dedup == 0:
        return 0, 0

    rows = []
    for _, r in df.iterrows():
        rows.append([
            today,
            str(r.get("title", ""))[:200],
            str(r.get("company", ""))[:100],
            str(r.get("location", ""))[:100],
            str(r.get("job_url", "")),
            f'{r.get("site", "")} - {r.get("search_term", "")}',
            clean_jd(r.get("description", "")),
            "",
            "",
            "New",
            "",
        ])

    ws = sheet.worksheet(tab_name)
    start_row = next_empty_row(ws)
    ws.update(range_name=f"A{start_row}", values=rows, value_input_option="USER_ENTERED")
    print(f"   Wrote {after_sheet_dedup} new rows to {tab_name} starting at row {start_row}")
    return after_sheet_dedup, jd_present

g_count, g_jd = process_and_write(gurleen_all, "Gurleen", GURLEEN_TAB)
d_count, d_jd = process_and_write(dad_all, "Dad", DAD_TAB)

print("\\n" + "="*60)
print("ALL DONE!")
print(f"View sheet: https://docs.google.com/spreadsheets/d/{SHEET_ID}")
print("="*60)

with open("run_summary.txt", "w") as f:
    f.write(f"Job Hunt Run - {today}\\n")
    f.write(f"===========================\\n\\n")
    f.write(f"Gurleen (QA): {g_count} new jobs, {g_jd} with full JD\\n")
    f.write(f"Dad (Security): {d_count} new jobs, {d_jd} with full JD\\n\\n")
    f.write(f"View sheet: https://docs.google.com/spreadsheets/d/{SHEET_ID}\\n")
'''

with open("scrape_all_jobs.py", "w") as f:
    f.write(content)

print(f"✅ scrape_all_jobs.py created ({len(content)} bytes)")
PYEOF