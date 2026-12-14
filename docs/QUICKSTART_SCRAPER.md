# Quickstart: daily job emails (scraper only)

JobBot's scraper runs free on GitHub Actions. Several times a day it searches company career sites (Greenhouse, Lever,
Ashby, Workday, SmartRecruiters, Workable), Indeed, LinkedIn's public listings, curated new-grad lists and Y Combinator
startups. It keeps only the roles that match your search settings, puts them in a Google Sheet and **emails you a
digest every morning** (11:00 UTC, about 6-7 AM US Eastern).

This tier needs no Claude subscription, no Python on your computer and no coding. It takes about 30-45 minutes, mostly
clicking through Google and GitHub pages. Later you can add the full JobBot (AI fit scores, tailored resumes,
supervised applications) on top of the same Sheet: see [USER_GUIDE.md](USER_GUIDE.md).

Matching is rule-based: job titles, title words to include or exclude, years of experience, locations and employer
lists. Nothing is scored against your resume in this tier. Your resume is used once, by your AI assistant, to write
those rules for you.

---

## For AI assistants: how to help someone with this quickstart

If a user pasted this repository's link and asked how to set it up or quickstart it, this file is your script. It
works in any assistant (ChatGPT, Codex, Claude, Gemini, Copilot, Cursor and others). Do this:

1. **Explain** in two or three sentences what they get (the paragraph at the top) and that setup is about 30-45
   minutes of clicking with no coding.
2. **Interview them** (section A below). Ask for their resume (pasted text or a file) if they are willing to share it;
   it lets you propose titles and keywords instead of asking for every one. Ask a few questions at a time, not all
   at once.
3. **Write their `config/search.yaml`** (section B). Read the shipped [`config/search.yaml`](../config/search.yaml)
   in this repository first: its header explains every setting and its values are a working example. Give them one
   complete file in a single code block, ready to paste over the whole file. Then explain in a short list what you
   chose and why, and ask if anything should change.
4. **Walk them through the steps** in "Setup" below, one at a time. Wait for them to finish each step before the next.
   Use the exact menu names given here.
5. **Help with the first run** (step 7) and the troubleshooting table if something fails.

Rules for the assistant:
- **Never ask the user to paste a password, app password, JSON key file, or any secret into the chat**, and refuse
  politely if they offer. Secrets go only into GitHub's Secrets page, typed or pasted by the user there.
- Do not invent features. If something is not described in this file or the shipped `search.yaml`, say you are not
  sure rather than guess.
- Their fork is public (step 1), so `config/search.yaml` is public. Keep personal details out of it: no name, email,
  phone or address. Job titles, skills words, companies and regions are fine.
- The resume stays in the chat. Nothing from it goes into the repository except search words.

### A. Interview questions

Cover these (skip what the resume already answers, and confirm what you infer):
1. What kinds of roles? Ask for 5-30 job titles they would actually apply to, in the wording employers use.
2. Their field's vocabulary: words that must appear in a matching title (for example "data scientist",
   "registered nurse", "accountant"), and short abbreviations that count as whole words ("ml", "rn", "cpa").
3. Seniority: entry-level or new grad, or how many years of experience at most? Which levels to exclude (senior,
   lead, manager, director, intern)?
4. Full-time only? (The scraper already drops internships, part-time, contract and temporary roles.)
5. Where: US, Europe, both, and/or specific other countries or cities? Is remote fine?
6. Their time zone.
7. Dream employers, to rank first. Consulting or outsourcing firms they would rank lower.
8. Do they want employers such as hospitals, universities, schools or government agencies? (Nursing, teaching,
   research and public-service searches need these.)
9. Roles or words they never want to see (for example "sales", "security", "mobile").

### B. Writing search.yaml

Produce the whole file with every key below (YAML, lists in square brackets, plain text values):

| Key | What to put |
|---|---|
| `local_tz` | Their IANA time zone, for example `America/Chicago`, `Europe/Berlin` |
| `target_regions` | `[us]`, `[europe]` or `[us, europe]`; `[]` only if `countries` is set |
| `countries` | Extra countries or cities to keep, for example `["canada", "toronto"]`; else `[]` |
| `max_years_experience` | Highest years-of-experience requirement to keep (0-30). 2 for new grads |
| `drop_institutions` | `false` if they want hospitals, universities, schools or government; else `true` |
| `keywords` | Job titles searched on Indeed and LinkedIn (10-35; split into three daily runs) |
| `workday_search_terms` | 4-8 short search words typed into every Workday career site's search box |
| `big_tech` | Their dream employers (ranked first; any industry) |
| `services` | Consulting or outsourcing firms to rank lower |
| `strict_tier_names` | Names in `big_tech`/`services` that are also common words (`Block`, `Notion`); else `[]` |
| `corporate_suffixes` | Keep the shipped list |
| `domain_prefix` | Phrases a title must contain, matched from the start of a word ("data engineer" also matches "Data Engineering") |
| `domain_words` | Short tokens matched as whole words ("ai" does not match "aircraft") |
| `role_nouns_prefix` / `role_nouns_words` | The title must ALSO name a kind of job ("engineer", "analyst", "nurse"). Use `[]` for both to switch this off |
| `exclude_title_terms` | Any title containing one of these is dropped. Start from the shipped list, then REMOVE words that are normal in their field (a nurse search must remove "nurse", "resident", "residency"; a designer search must remove "designer") and add unwanted roles. Keep seniority words unless they want senior roles |

Checks before you hand it over: `keywords`, `workday_search_terms`, `domain_prefix` and `exclude_title_terms` are not
empty; no word they want appears in `exclude_title_terms`; a typical title they want passes all three tests (contains
a `domain_prefix` phrase or `domain_words` token, contains a role noun unless both lists are empty, contains nothing
from `exclude_title_terms`). Show two or three of their target titles and say why each passes.

---

## Setup

**What you need:** a GitHub account, a Google account (Gmail), and about 30-45 minutes. Optional: a free Supabase
account (step 6).

### 1. Fork the repository
1. Sign in to GitHub, open this repository's page and click **Fork**, then **Create fork**.
   Forks of a public repository are public, and that is what you want: GitHub Actions minutes are free and unlimited
   for public repositories. (The scraper uses several hundred minutes a day, far more than a private repository's
   free allowance.) Your secrets stay private either way, and `config/search.yaml` holds no personal details.
2. In your fork, open the **Actions** tab and click **I understand my workflows, go ahead and enable them**.
   Leave every workflow on, including **Weekly**: it refreshes the list of company job boards and its small weekly
   commit keeps GitHub from pausing the schedule (GitHub pauses scheduled runs in repositories with no commits for
   60 days).

### 2. Put in your search settings
1. In your fork open `config/search.yaml` and click the pencil icon (**Edit this file**).
2. Select everything, paste the file your assistant wrote, and click **Commit changes...**, then **Commit changes**.

### 3. Create the Google Sheet and a service account
A service account is a robot login that lets the scraper edit your Sheet.
1. Open https://console.cloud.google.com and accept the terms if asked. Click the project picker at the top, then
   **New project**, give it any name, **Create**, and select it.
2. Search the top bar for **Google Sheets API**, open it and click **Enable**.
3. Open **IAM & Admin > Service Accounts**, click **Create service account**, give it any name, then **Create and
   continue** and **Done** (no roles needed).
4. Click the new service account, open the **Keys** tab, **Add key > Create new key > JSON > Create**. A `.json`
   file downloads. Keep it private: never upload it to the repository or paste it into a chat.
   (If Google says key creation is disabled by an organization policy, you are signed in with a work or school
   account; use a personal Gmail account instead.)
5. Copy the service account's email (it looks like `name@project-id.iam.gserviceaccount.com`).
6. Create a new, empty Google Sheet at https://sheets.new. Click **Share**, paste the service account's email, set it
   to **Editor**, untick "Notify people" and click **Share**.
7. Copy the Sheet id: the long text between `/d/` and `/edit` in the Sheet's address.

### 4. Create a Gmail app password (for sending the digest)
1. The Google account that sends the email needs 2-Step Verification on: https://myaccount.google.com/security.
2. Open https://myaccount.google.com/apppasswords, type a name such as `JobBot` and click **Create**. Copy the
   16-character password it shows (spaces do not matter). You only see it once.

### 5. Add the GitHub secrets
In your fork: **Settings > Secrets and variables > Actions > New repository secret**. Add each of these (name exactly
as written, value pasted by you):

| Name | Value |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT` | The whole content of the `.json` key file (open it in Notepad or TextEdit, select all, copy) |
| `JOBS_SHEET_ID` | The Sheet id from step 3.7 |
| `EMAIL_USER` | The Gmail address that sends the digest |
| `EMAIL_PASS` | The app password from step 4 |
| `EMAIL_RECEIVER` | Optional: where to send the digest (defaults to `EMAIL_USER`) |

After this you can delete the downloaded `.json` file, or keep it somewhere private if you plan to run the full
JobBot on your computer later.

### 6. Optional: Supabase (longer memory)
Without it, the scraper skips jobs that are already in your Sheet, which is enough for most people. Supabase also
remembers jobs you deleted from the Sheet. To add it: create a free project at https://supabase.com, open **SQL
Editor**, paste the contents of [`migrations/001_job_key.sql`](../migrations/001_job_key.sql), click **Run**, then add
the secrets `SUPABASE_URL` (the Project URL, under Project Settings) and `SUPABASE_SERVICE_KEY` (the `service_role`
or secret key from the project's API keys page; never the public "anon" key).

### 7. First run
1. In your fork open **Actions > Job boards > Run workflow** (leave slot as `all`) and click **Run workflow**.
   It takes 10-40 minutes.
2. When it finishes with a green check, open your Sheet: it now has a **Jobs** tab (plus Archive, Runs and a few
   others the full JobBot uses) with the roles found.
3. Optionally also run **ATS poll** the same way; it checks about 1,800 company career sites directly.
4. The first email arrives the next morning at 11:00 UTC. To get one right away, run **Job boards** again with slot
   `1` (the morning digest runs after slot 1).

From now on everything runs by itself: career sites every 2 hours (Workday every 6), job boards three times a day,
one digest email each morning with the last 24 hours of new roles (the best 150; the rest are in the Sheet).

---

## Changing your search later
Edit `config/search.yaml` in your fork the same way as step 2 (your assistant can revise it: paste it the current
file and say what to change). The next run uses it. If a run fails right after an edit, open the failed run's log:
a line starting `config error:` says exactly what to fix.

## Keeping up to date
Your fork keeps working without updates: its own Weekly run refreshes the job-board list. To pick up scraper fixes
from the original repository, open your fork's main page and click **Sync fork**:
- **Update branch** if it offers that.
- If it reports conflicts (usually in the `data/` files both weekly runs update), first copy your
  `config/search.yaml` somewhere safe, then choose **Discard commits**, and paste your settings back as in step 2.
  Discarding only throws away your fork's own commits; the original repository's data is just as current.

## Troubleshooting

| Symptom | Fix |
|---|---|
| No runs at all | Actions tab: enable workflows (step 1.2). If GitHub paused them after 60 days without commits, re-enable each workflow there, and keep **Weekly** on |
| Run fails with `config error:` | Fix the named setting in `config/search.yaml` |
| Run fails with a Google `403` or "permission" error | The Sheet is not shared with the service account email as Editor, or the Sheets API is not enabled |
| Run fails with `invalid_grant` or JSON errors | `GOOGLE_SERVICE_ACCOUNT` must be the complete JSON file content, including the `{` and `}` |
| `EMAIL_USER or EMAIL_PASS not set; skipping email` | Add both secrets (step 5) |
| Email login error (`535` / `Username and Password not accepted`) | Use an app password (step 4), not the normal Gmail password |
| Very few jobs | Titles are too narrow: add `keywords` and `domain_prefix` phrases, check `exclude_title_terms` for words your titles contain, consider `drop_institutions: false` or a higher `max_years_experience` |
| Too many off-topic jobs | Add the unwanted words to `exclude_title_terms`, or make `domain_prefix` more specific |
| Digest went to spam | Mark it "Not spam" once |

## What's next
The full JobBot adds an AI fit score and reason for every job, tailored one-page resumes, a local dashboard and
supervised applications that stop for your approval before each submit. It needs Claude Code (a paid Claude plan) and
a Windows computer, and reuses the Sheet and service account from this quickstart. Continue with
[USER_GUIDE.md](USER_GUIDE.md): its section 4 starts with a note on which steps you can skip.
