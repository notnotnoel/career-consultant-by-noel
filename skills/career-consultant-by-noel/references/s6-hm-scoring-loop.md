# S6 · Hiring-manager scoring loop

Goal: read the CV the way the real readers will, and fix what they would object to, in as few rounds as it takes. Tell the user once that this is a structured simulation, not a prediction of the outcome.

Score from the text dump, never from images: `python scripts/fill_master.py dump "<cv.docx>"` (master path) or the content JSON (no-master path). Paragraph numbers from the dump are the line IDs.

## Personas

Default three, built from the hand-off and the research brief:

| Persona | Weight | Reads for |
|---|---|---|
| Hiring manager | 45 | Can this person do the job from week one? |
| Business sponsor (skip-level) | 25 | Strategic value, and credibility with senior leaders |
| Recruiter screen | 30 | Keyword match, clarity, red flags (gaps, tenure, job-hopping) |

Add a fourth only when the role clearly needs it (a technical interviewer for engineering, an investment committee member for private equity) and rebalance to 100. Use up to five personas only if the user asks.

**Score anchors:** 90+ would push for an interview now · 75–89 strong yes · 60–74 maybe pile · under 60 no.

## Who scores

- **If you can start a subagent:** use **one** independent reader. Give it only the JD and the CV text dump, and ask for the persona table below. For round 2, send the same subagent the new dump. Never start one subagent per persona or per round: every subagent pays for a full context, so a five-reader panel over four rounds costs as much as several whole applications.
- **If you can't:** score yourself and label the scores self-assessed.

## Loop

At most 2 rounds. Run a third only if the compound is still under 75 after round 2. The user can ask for more.

1. **Score all personas in one table**, in one reply. Each persona gives a score and its top objection as one line: the line ID plus at most 8 quoted words, or what's missing.
2. **Compound** = Σ(weight × score) ÷ 100.
3. **Stop** if the compound is 85 or more, or rose by less than 2 points.
4. **Revise in one batch.** Fix the highest-weighted objections with twin facts only. A fix that needs a fact the twin doesn't hold becomes a question for the user. Then rebuild once, as the next version:
   - master path: edit `edits.json` and run `fill_master.py apply` again (the same base, `--master`, `--forbid` and `--max-pages` as in S5);
   - no-master path: edit the content JSON and run `build_resume.py` again.
   Re-run the S5 truth gates on the changed lines only.

**Guard against inflation.** Personas judge the page, not your intent. Keywords added without evidence don't raise the recruiter score, and a vaguer bullet doesn't raise any score.

**REUSE start:** if the CV came from a past application, round 1 scores only against this JD. If round 1 is already 80 or more with no objection above "minor", stop there.

## Report

```
| Version | HM | Sponsor | Recruiter | Compound | What changed |
|---|---|---|---|---|---|
| v1 | 68 | 62 | 70 | 67 | First build |
| v2 | 78 | 70 | 79 | 77 | Led with margin result; added deal-desk scope |
```

Then:
- Look at the final version's page-1 image once (`--preview` on the last `apply`, or `build_resume.py --preview`) to catch anything that looks broken.
- Give the final file paths and any open objections that need the user's input.
- Add one line to `00_JD/handoff.md`: `Final: <file> · compound <score>`, so a later similar application can start from this CV.
- Run `workspace.py track` to set the role's step to `CV ready`.

## Standing rules
Use only facts in `00_Career Twin.md` — ask rather than invent a number. A career fact that surfaces here goes into the twin in one line, then stay in this state. Never send, submit, accept or decline anything for the user — draft only. Research people and companies from public professional sources only. Never write ID numbers, bank details or passwords into any file. Load only what this state needs: reuse files already in the role folder (hand-off, research brief, twin slice, edit file) instead of re-reading or re-fetching. Before you finish: replace the context file's Current state block (at most 10 lines: state, what happened, next action, any new rule); put application details in the role's `handoff.md`, and move superseded lines to History.
