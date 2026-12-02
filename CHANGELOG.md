# Changelog

## 1.4.1 · 2026-12-03

- **Fix: S6 was skipped.** The selector's "read one guide" rule stopped S5 from handing on to S6, and the sub-agent wording made S6 look optional. Hand-offs (S4 → S5 → S6) are now explicit; S6 always runs after S5, scored by one independent sub-agent when available and self-assessed otherwise. A CV isn't final or `CV ready` until S6 has scored it.
- **S6 depth restored:** four default readers again (hiring manager, sponsor, peer, recruiter), two objections each, up to 3 rounds (5 on request), plus a "Scored by" column.
- **S4 hand-off is always written**, even when S5 follows in the same chat.
- **S5 line-standard check** is back in the pre-S6 pass.
- **New eval grader:** S6 actually runs after the CV build.

## 1.4.0 · 2026-12-01

- **Reuse similar applications.** New `workspace.py similar` ranks past applications against a new JD (TF-IDF plus title match) and gives REUSE, PARTIAL or NEW. S4 records it in the hand-off; S5 then starts from the past CV and changes only what the new JD needs, with a forbidden-terms check so no old company text carries over.
- **Scripted master template.** New `scripts/fill_master.py`: `dump` shows a master or past CV as numbered lines; `apply` swaps in new text from an `edits.json`, renders the PDF, and checks fonts, sizes, styles, margins, list formats, empty bullets, page count and leftover terms against the master. Images only when the check fails, plus one at the end.
- **S4 decides before it researches.** Fit table and verdict first; a Skip stops there. Research is capped at 4 fetches and saved as a ≤300-word `research.md` that S5, S7 and S8 reuse. S4 ends with a ≤150-word `handoff.md`.
- **Lean S6.** Three readers in one table, at most 2 rounds (a third only under 75), line IDs instead of long quotes, one rebuild per round. If sub-agents are used, one independent reader, reused across rounds.
- **Smaller reads.** `workspace.py twin-slice` (only the matching projects, plus Voice, preferences and the Corrections log) and `workspace.py context` (search-only sections folded). The context file's Current state is replaced, not appended; details live in the role's hand-off.
- **Mirrors batched.** Copies of twin updates to another place run once per chat, tracked with `Sync pending`.
- **Fix:** S6 rebuilt with `build_resume.py` even on the master-template path.
- **S4 sees pay:** `twin-slice --with-comp` prints the compensation baseline for the verdict but keeps it out of the saved slice.
- **New eval:** `repurpose-similar-role`.
- **README:** the token chart now shows measured runs and a per-application estimate instead of instruction size.

## 1.3.0 · 2026-11-10

- **Pure selector.** `SKILL.md` no longer carries the announce format, the cross-state rules, or the close-out checklist — it now only finds the state and names the one file to read.
- **Self-contained guides.** Each of the 12 state guides now ends with its own "Standing rules" (twin-only facts, draft-only, no PII writes, close-out) so a turn never needs to read SKILL.md's body plus a guide's body plus shared rules — just the guide.

## 1.2.0 · 2026-11-10

- **Lighter loading.** `SKILL.md` is now a short state selector of about 600 words, down from about 1,400. Each turn reads the selector plus one state guide only.
- **Split guides.** S3 is now `s3a-calibrate.md` and `s3b-score-shortlist.md`. Folder layout, scripts and environments moved to `references/workspace.md`.
- **Self-contained states.** Every state guide can run on its own: the fit formula is in S3b and S4, and the S0 guide has a fast-track section.

## 1.1.0 · 2026-11-09

- **Resume format lock.** When the user has an approved master resume or a `Resume Format Standard.md` in Career Sources, every CV is built by copying that master and replacing the text only. Page 1 is compared with the master before delivery. The generic builder is used only when no master exists.
- **New template:** `templates/Resume Format Standard.template.md`, for recording a user's approved format.

## 1.0.0 · 2026-11-08

First public release.

- **Eleven states (S0–S10)** with automatic routing and a visible state announcement on every reply. The states cover setup, career twin, prospecting, calibration and shortlisting, research and fit, tailored resume, hiring-manager scoring loop, outreach, interview prep, tracker, and offer.
- **Shortcuts:**
  - A shared JD skips the scan.
  - A career update only updates the twin.
  - "Change my job search preferences" only recalibrates.
  - "Continue" resumes from the context file.
- **Workspace contract:**
  - three root files: career twin, application tracker, context window
  - `99_All Files/` holding career sources and one folder per role
- **`scripts/workspace.py`:** cross-platform workspace and tracker management (`init`, `add`, `new-job`, `track`, `show`, `check`).
- **`scripts/build_resume.py`:** builds a resume DOCX and PDF from a JSON content file, shrinks the text to fit the page limit, flags font substitution, and renders previews.
- **Scoring:** an explicit fit formula, honest handling of missing salary and rating data, and learned shortlisting rules with an evidence threshold.
- **Tests:** 11 test cases in `evals/`, runnable with `claude plugin eval`, plus a trigger test set in `dev/`.
- **Packaging:** a Claude Code plugin manifest and marketplace, so the skill installs from GitHub.
