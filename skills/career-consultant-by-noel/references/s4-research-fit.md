# S4 · Research and fit

Goal: decide whether to apply, cheaply, and leave S5 a short hand-off so the CV can be built in a fresh chat. You arrive here from a shared JD (skipping S2–S3) or from a role picked in the tracker.

Token rule for this state: decide first, research second. Never keep raw web pages in the conversation; keep only the brief you write from them.

## Steps

1. **Folder and JD.** Run:

   ```bash
   python scripts/workspace.py new-job "<folder>" --company "<Company>" --role "<Role>" --link "<url>" --step Researching
   ```

   Save the JD text as `00_JD/jd.md` (text, not only a PDF: later states and the reuse check read it). If you only have a link, fetch the posting once and save its text.

2. **Reuse check.** Run:

   ```bash
   python scripts/workspace.py similar "<folder>" --jd "<role folder>/00_JD/jd.md" --title "<Role>"
   ```

   The verdict is a hint, so confirm it: open the best match's `00_JD/handoff.md` and compare its priority criterion and must-haves with this JD.
   - **REUSE** (close match with a CV): S5 will start from that CV and change only what differs.
   - **PARTIAL:** S5 starts from the master and uses that match's edit file as a first draft.
   - **NEW:** the normal S5 path.

   If the best match is the same company and its `research.md` is under 30 days old, reuse that research too.

3. **Classify the JD.**
   - Function and seniority.
   - The real mandate: what the person will actually be judged on, which is often not the first bullet.
   - Must-haves vs nice-to-haves.

4. **Slice the twin.** Run:

   ```bash
   python scripts/workspace.py twin-slice "<folder>" --keywords "<must-have terms, comma-separated>" --with-comp \
     --out "<role folder>/99_Claude scripts/twin_slice.md"
   ```

   Read the slice, not the full twin. The compensation baseline prints to the screen for the verdict (pay and level vs the posting) but stays out of the saved slice. The slice lists the titles of the projects it left out; if one of them looks relevant, add a keyword and run it again.

5. **Build the fit table.**

   | Requirement | Evidence from the twin | Verdict |
   |---|---|---|
   | 5+ yrs pricing or revenue management | Fabrikam pricing lead 2021–24, Contoso analyst 2019–21 | ✅ |
   | Tableau | Power BI dashboards for 3 regions | 🟡 |
   | Mandarin | — | 🔴 |

   - Fill gaps only from the twin.
   - Ask about any 🔴 that might exist but isn't recorded ("The JD wants Tableau. Have you used it?").
   - Write any new answers into the twin, following S1.

6. **Give a verdict before any research.** Choose one of:
   - Apply
   - Apply with caveats
   - Skip

   Give the reason in at most three lines, plus the fit score: Fit = 100 × (2 × must-have credit + nice-to-have credit) ÷ (2 × number of must-haves + number of nice-to-haves), with ✅ = 1, 🟡 = 0.5, 🔴 = 0, capped at 45 if a hard-gate must-have is 🔴.

   **Skip** → record it with `workspace.py track … --step Closed` and stop. Don't research a role the user won't apply for.

7. **Research, capped** (only after Apply or Apply with caveats, and only if no fresh `research.md` was reused):
   - At most 4 fetches. Prefer search-result snippets to full pages.
   - If you can delegate to a subagent, have it read the pages and return only the brief.
   - Company, last 3–6 months: results, strategy shifts, M&A, leadership changes, hiring or layoff signals.
   - People: the likely hiring manager and reporting line, from public professional sources only. Mark guesses as guesses.
   - Write `00_JD/research.md`: at most 300 words, each claim with its date and URL. Stop as soon as the brief can give S5 a specific profile line and S7 an opening sentence.

8. **Set the priority criterion.** One explicit order, for example *pricing analytics > stakeholder influence > SQL depth*, with a one-line reason. It decides what gets full bullets in S5 and what gets compressed.

9. **Write the hand-off** to `00_JD/handoff.md`, at most 150 words. Always write it, even when you go straight on to S5 in this chat: S5, S6, S8 and every later reuse check read it.

   ```
   Role family: <for example pricing leadership, B2B>
   Priority: <A > B > C> (reason)
   Must-haves: <list> · Fit: <score>
   Reuse: <REUSE|PARTIAL|NEW> <past folder and CV file, if any>
   Forbidden terms: <past company names and titles that must not carry over>
   Page limit: <from the twin's resume preferences>
   Open questions: <for the user>
   ```

10. **Suggest a new chat.** Recommend a new chat in the Project named `<Company> · <Role> · S5`. Say that S5 there reads only the hand-off, the brief and the twin slice, which keeps the cost of each application flat. If the user wants the CV now in this chat, read `references/s5-resume-build.md` and continue; S5 then hands on to S6.

## Standing rules
Use only facts in `00_Career Twin.md` — ask rather than invent a number. A career fact that surfaces here goes into the twin in one line, then stay in this state. Never send, submit, accept or decline anything for the user — draft only. Research people and companies from public professional sources only. Never write ID numbers, bank details or passwords into any file. Load only what this state needs: reuse files already in the role folder (hand-off, research brief, twin slice, edit file) instead of re-reading or re-fetching. Before you finish: replace the context file's Current state block (at most 10 lines: state, what happened, next action, any new rule); put application details in the role's `handoff.md`, and move superseded lines to History.
