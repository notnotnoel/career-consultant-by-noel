# S8 · Interview prep

Goal: the user walks in able to tell every story on their CV in 30 seconds, with every number they quote backed up.

Inputs: the final CV's text dump (`fill_master.py dump`), the twin slice, `00_JD/handoff.md` and `00_JD/research.md`. Research again only if the brief is more than 30 days old, and then update the brief, capped as in S4. If a similar past application already has a recall pack, reuse its project blocks: the stories are the same, only the company angle changes.

## Recall pack

Build a recall pack the user can read the night before, and save it in the role folder as a PDF or a document. Include one block per project on the CV:

1. **Snapshot:** 3–4 headline numbers.
2. **Storyline:** situation → what they found → what they did → result.
3. **Every number:** a small table listing each figure with its twin source tag. Flag each `[GAP]` clearly, and tell the user to close it before the interview. A number they can't explain is worse than no number.
4. **The 30-second version:** how they'd say it out loud.
5. **Likely probes:** 3–5 follow-up questions, plus why this company would care about the project.

Then add:
- **Company brief:** from `research.md`.
- **Interviewer notes:** only when the names are known, and from public professional profiles only.
- **Questions to ask:** five smart questions for the user to ask, tied to the company's recent moves.
- **The hardest objection:** the role's toughest objection from S6, and a straight answer to it.

## Mock interview

Offer a mock interview:
- Ask one question at a time.
- Wait for the user's answer.
- Give brief feedback on structure, specificity and length.
- Move on to the next question.

## Tracker

Run `workspace.py track` to set the role's step to `Interviewing`, and set the follow-up to the interview date.

## Standing rules
Use only facts in `00_Career Twin.md` — ask rather than invent a number. A career fact that surfaces here goes into the twin in one line, then stay in this state. Never send, submit, accept or decline anything for the user — draft only. Research people and companies from public professional sources only. Never write ID numbers, bank details or passwords into any file. Load only what this state needs: reuse files already in the role folder (hand-off, research brief, twin slice, edit file) instead of re-reading or re-fetching. Before you finish: replace the context file's Current state block (at most 10 lines: state, what happened, next action, any new rule); put application details in the role's `handoff.md`, and move superseded lines to History.
