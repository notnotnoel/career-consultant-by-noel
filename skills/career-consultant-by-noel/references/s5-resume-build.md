# S5 · Tailored resume

Goal: a CV for one role that a busy reader can scan in 30 seconds, built only from twin facts, with the fewest edits that do the job. Then S6.

**Read only:**
- `00_JD/handoff.md` (priority, must-haves, reuse verdict, forbidden terms, page limit)
- `00_JD/research.md` (for the profile line)
- `99_Claude scripts/twin_slice.md`. If it's missing, run `workspace.py twin-slice` with the must-haves. Open the full twin only to check one fact the slice doesn't hold.
- `00_JD/jd.md` only for exact keywords.

If the hand-off is missing, you came here without S4: run S4 steps 1–6 and 8–9 first.

## Step 0: pick the base and the path

Look in `99_All Files/00_Career Sources/` for an approved master `.docx` (named in `Resume Format Standard.md` when that exists).

| Hand-off says | Master exists | Base | Edit file to start from |
|---|---|---|---|
| REUSE | yes | the past CV named in the hand-off | none: write only the deltas |
| PARTIAL | yes | the master | copy the past `edits.json` and adapt it; if there is none, `dump` the past CV and borrow its lines |
| NEW | yes | the master | write a new `edits.json` |
| any | no | none | `resume_content.json` (past one for REUSE or PARTIAL), then the no-master path below |

## Master path (format locked)

1. **See the base as text.** `python scripts/fill_master.py dump "<base.docx>"` prints one line per paragraph: `N|style|text`, with runs split by ` ¦ `. Don't open the `.docx` any other way.
2. **Write `<role folder>/99_Claude scripts/edits.json`.** Paragraph numbers refer to that dump.
   - `{"p": N, "text": "…"}` replaces a paragraph's text and keeps its format.
   - `{"p": N, "runs": ["EMPLOYER", "Title", "\tDates"]}` fills multi-format lines run by run.
   - `{"insert_after": N, "text": "…"}` adds a paragraph in N's format, for example one more bullet.
   - `{"p": N, "delete": true}` removes one.
   - **REUSE:** change only what this JD needs: the profile line, the order and depth that the priority criterion changes, missing must-have keywords, and anything about the old company. Most lines stay as they are.
3. **Build and check.** Run:

   ```bash
   python scripts/fill_master.py apply "<base.docx>" "<role folder>/99_Claude scripts/edits.json" \
     --master "<master.docx>" --out "<role folder>/01_Custom Resume" \
     --name "<YYYY-MM-DD>_<Initials>_Resume_<Company>_v1" --max-pages <limit> --forbid "<forbidden terms>"
   ```

   It prints a JSON report: `PASS`, or `FAIL` with each difference from the master (fonts, sizes, styles, margins, numbering, empty bullets, page count, a near-empty last page, leftover old-company terms). Fix each difference in `edits.json` and run it again. Cut words to fit; never shrink the format.
4. **Look only when needed.** On `FAIL`, the report names a page-1 image: look at it. On `PASS`, don't look at any image until the final version in S6.

## No-master path

1. Write `<role folder>/99_Claude scripts/resume_content.json` following `templates/resume_content.example.json`. Let the priority criterion decide order and depth; the rest is compressed or moved into `earlier_experience`. Use the twin's resume preferences.
2. Build: `python scripts/build_resume.py "<content.json>" --out "<role folder>/01_Custom Resume" --name "<YYYY-MM-DD>_<Initials>_Resume_<Company>_v1"`. It fits the page limit by stepping the body font down, and prints the page count and any font substitution. Add `--preview` only for the final version.
3. After the user approves a CV, offer to make it the master and write a `Resume Format Standard.md` from it (see `templates/Resume Format Standard.template.md`).

## Every bullet

- Outcome and metric first, then how ("by …").
- No more than two rendered lines.
- Explicit units and currency: "S$4M", not "4M".
- Strong, specific verbs. Avoid "helped" and "responsible for".
- The JD's own terms where they're true.
- The twin's Voice.

## Before S6, in one pass over the dump

- **ATS:** every must-have keyword appears where it's true. List any you couldn't place truthfully.
- **Voice:** no generic filler such as "results-driven" or "dynamic".
- **Line standard:** every bullet meets "Every bullet" above (outcome first, two lines at most, units, strong verbs).
- **Truth gates:** every number traces to a twin line and agrees with the Corrections log; tools and certifications only if the twin confirms them, with official names. For REUSE, check every carried-over line too: the twin may have changed since, and an older CV can hold wording the twin doesn't support. Replace such wording with the twin's.
- **Font:** if a substitution was reported, tell the user to export the final PDF from Word or Pages and check the page count there.

Bump the version (v2, v3, …) on every rebuild after the user has seen one.

**Then run S6 now:** read `references/s6-hm-scoring-loop.md` and follow it in this same turn. S6 is not optional and doesn't need a sub-agent. Don't set the tracker to `CV ready` and don't call the CV final until S6 has scored it.

## Standing rules
Use only facts in `00_Career Twin.md` — ask rather than invent a number. A career fact that surfaces here goes into the twin in one line, then stay in this state. Never send, submit, accept or decline anything for the user — draft only. Research people and companies from public professional sources only. Never write ID numbers, bank details or passwords into any file. Load only what this state needs: reuse files already in the role folder (hand-off, research brief, twin slice, edit file) instead of re-reading or re-fetching. Before you finish: replace the context file's Current state block (at most 10 lines: state, what happened, next action, any new rule); put application details in the role's `handoff.md`, and move superseded lines to History.
