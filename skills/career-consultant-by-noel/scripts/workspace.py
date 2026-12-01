#!/usr/bin/env python3
"""Create and maintain a career-consultant-by-noel workspace.

Commands (run any of them with --help for details):
  init     ROOT                          create the root files and 99_All Files/00_Career Sources
  add      ROOT --company C --role R     add a tracker row only (for example a shortlisted role)
  new-job  ROOT --company C --role R     create 99_All Files/NN_<Company>_<Role>/ and add or update its row
  track    ROOT --company C --role R     update a row: --step, --applied, --followup, --due, --status, --link
  show     ROOT [--all]                  print the tracker: pinned first, then open by due date
  check    ROOT                          report anything missing from the workspace
  context  ROOT [--full]                 print the context file without the search-only sections
  twin-slice ROOT --keywords "a,b"       print only the twin parts one application needs
  similar  ROOT --jd FILE                rank past applications by how close they are to a new JD

Standard library only, Python 3.8+. Existing files are never overwritten.
"""
import argparse
import datetime as dt
import math
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "templates"

TWIN = "00_Career Twin.md"
TRACKER = "01_Application Tracker.md"
CONTEXT = "02_Claude Context Window.md"
ROOT_FILES = [TWIN, TRACKER, CONTEXT]
ALL_FILES = "99_All Files"
SOURCES = "00_Career Sources"
JOB_SUBDIRS = ["00_JD", "01_Custom Resume", "99_Claude scripts"]

COLUMNS = ["Job title", "Company", "Step", "Date applied", "Follow-up action",
           "Follow-up due", "Status", "Link", "Folder"]
STEPS = ["Shortlisted", "Researching", "CV ready", "Applied", "Screening",
         "Interviewing", "Offer", "Closed"]
STATUSES = ["Open", "Pinned", "Closed"]
FOLLOW_UP_BUSINESS_DAYS = 5   # default nudge after applying


class WorkspaceError(Exception):
    pass


# ---------- helpers ----------

def today():
    return dt.date.today()


def parse_date(value):
    if value in (None, ""):
        return None
    if value.lower() == "today":
        return today()
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise WorkspaceError(f"Dates must look like 2026-11-08 or 'today', got {value!r}")


def add_business_days(start, days):
    current = start
    while days > 0:
        current += dt.timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


def canonical(value, allowed, label):
    for option in allowed:
        if option.lower() == value.strip().lower():
            return option
    raise WorkspaceError(f"{label} must be one of: {', '.join(allowed)} (got {value!r})")


def clean_name(text, limit=40):
    text = re.sub(r'[\\/:*?"<>|]+', " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rstrip() or "Untitled"


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().lower()


def require_root(root):
    if not root.is_dir():
        raise WorkspaceError(f"Folder not found: {root}. Run 'init' first or check the path.")


# ---------- tracker file ----------

def split_row(line):
    cells = re.split(r"(?<!\\)\|", line.strip())
    if cells and cells[0] == "":
        cells = cells[1:]
    if cells and cells[-1] == "":
        cells = cells[:-1]
    return [c.strip().replace("\\|", "|") for c in cells]


def join_row(cells):
    return "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"


def read_tracker(root):
    path = root / TRACKER
    if not path.exists():
        raise WorkspaceError(f"{TRACKER} not found in {root}. Run 'init' first.")
    lines = path.read_text(encoding="utf-8").splitlines()
    header_at = next((i for i, l in enumerate(lines) if l.strip().startswith("|")
                      and split_row(l)[:1] == ["Job title"]), None)
    if header_at is None:
        raise WorkspaceError(f"{TRACKER} has no table starting with '| Job title |'.")
    header = split_row(lines[header_at])
    if header != COLUMNS:
        raise WorkspaceError(f"{TRACKER} columns changed. Expected: {' | '.join(COLUMNS)}")
    rows, end = [], header_at + 2
    while end < len(lines) and lines[end].strip().startswith("|"):
        cells = split_row(lines[end])
        cells = (cells + [""] * len(COLUMNS))[:len(COLUMNS)]
        rows.append(dict(zip(COLUMNS, cells)))
        end += 1
    return path, lines[:header_at], rows, lines[end:]


def write_tracker(path, before, rows, after):
    out = list(before)
    out.append(join_row(COLUMNS))
    out.append("|" + "---|" * len(COLUMNS))
    out.extend(join_row([r[c] for c in COLUMNS]) for r in rows)
    out.extend(after)
    path.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8")


def find_row(rows, company, role, required=True):
    c, r = norm(company), norm(role)
    exact = [row for row in rows if norm(row["Company"]) == c and norm(row["Job title"]) == r]
    if exact:
        return exact[0]
    loose = [row for row in rows if norm(row["Company"]) == c
             and (r in norm(row["Job title"]) or norm(row["Job title"]) in r)]
    if len(loose) == 1:
        return loose[0]
    if not required:
        return None
    options = [f"{row['Job title']} · {row['Company']}" for row in rows if norm(row["Company"]) == c]
    hint = f" Rows at {company}: {'; '.join(options)}" if options else ""
    raise WorkspaceError(f"No tracker row for {role!r} at {company!r}.{hint}")


def new_row(company, role, step, link, folder=""):
    return {"Job title": role.strip(), "Company": company.strip(), "Step": step,
            "Date applied": "", "Follow-up action": "", "Follow-up due": "",
            "Status": "Open", "Link": link or "", "Folder": folder}


def apply_updates(row, args):
    if getattr(args, "step", None):
        row["Step"] = canonical(args.step, STEPS, "Step")
    if getattr(args, "applied", None):
        row["Date applied"] = parse_date(args.applied).isoformat()
    if getattr(args, "followup", None) is not None:
        row["Follow-up action"] = args.followup.strip()
    if getattr(args, "due", None):
        row["Follow-up due"] = parse_date(args.due).isoformat()
    if getattr(args, "status", None):
        row["Status"] = canonical(args.status, STATUSES, "Status")
    if getattr(args, "link", None):
        row["Link"] = args.link.strip()

    # Sensible defaults so callers don't have to remember them.
    if row["Step"] == "Applied":
        if not row["Date applied"]:
            row["Date applied"] = today().isoformat()
        if not row["Follow-up due"]:
            row["Follow-up due"] = add_business_days(
                parse_date(row["Date applied"]), FOLLOW_UP_BUSINESS_DAYS).isoformat()
        if not row["Follow-up action"]:
            row["Follow-up action"] = "Follow up with the recruiter"
    if row["Step"] == "Closed":
        row["Status"] = "Closed"
        if getattr(args, "due", None) is None:
            row["Follow-up due"] = ""
    return row


def describe(row):
    bits = [f"{row['Job title']} · {row['Company']}", f"step {row['Step']}", f"status {row['Status']}"]
    if row["Follow-up due"]:
        bits.append(f"follow-up {row['Follow-up due']}: {row['Follow-up action'] or '-'}")
    return " | ".join(bits)


# ---------- commands ----------

def cmd_init(args):
    root = Path(args.root).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    created, kept = [], []
    for name in ROOT_FILES:
        target = root / name
        if target.exists():
            kept.append(name)
        else:
            shutil.copyfile(TEMPLATES / name, target)
            created.append(name)
    sources = root / ALL_FILES / SOURCES
    existed = sources.exists()
    sources.mkdir(parents=True, exist_ok=True)
    (created if not existed else kept).append(f"{ALL_FILES}/{SOURCES}/")
    print(f"Workspace: {root.resolve()}")
    if created:
        print("Created: " + ", ".join(created))
    if kept:
        print("Already there (left unchanged): " + ", ".join(kept))


def cmd_add(args):
    root = Path(args.root).expanduser()
    require_root(root)
    path, before, rows, after = read_tracker(root)
    row = find_row(rows, args.company, args.role, required=False)
    if row:
        apply_updates(row, args)
        action = "Updated"
    else:
        row = new_row(args.company, args.role, canonical(args.step or "Shortlisted", STEPS, "Step"), args.link)
        apply_updates(row, args)
        rows.append(row)
        action = "Added"
    write_tracker(path, before, rows, after)
    print(f"{action}: {describe(row)}")


def next_job_number(all_files):
    numbers = [int(m.group(1)) for p in all_files.iterdir() if p.is_dir()
               for m in [re.match(r"^(\d{2})_", p.name)] if m]
    return max([n for n in numbers if n > 0], default=0) + 1


def cmd_new_job(args):
    root = Path(args.root).expanduser()
    require_root(root)
    all_files = root / ALL_FILES
    all_files.mkdir(exist_ok=True)
    suffix = f"_{clean_name(args.company)}_{clean_name(args.role)}"
    existing = [p for p in all_files.iterdir() if p.is_dir() and p.name.lower().endswith(suffix.lower())
                and re.match(r"^\d{2}_", p.name)]
    if existing:
        folder, made = existing[0], False
    else:
        folder, made = all_files / f"{next_job_number(all_files):02d}{suffix}", True
    for sub in JOB_SUBDIRS:
        (folder / sub).mkdir(parents=True, exist_ok=True)
    rel = f"{ALL_FILES}/{folder.name}"

    path, before, rows, after = read_tracker(root)
    row = find_row(rows, args.company, args.role, required=False)
    if row is None:
        row = new_row(args.company, args.role, "Researching", args.link, rel)
        rows.append(row)
    row["Folder"] = rel
    apply_updates(row, args)
    write_tracker(path, before, rows, after)
    print(f"{'Created' if made else 'Reused'} folder: {folder.resolve()}")
    print(f"Tracker: {describe(row)}")


def cmd_track(args):
    root = Path(args.root).expanduser()
    require_root(root)
    path, before, rows, after = read_tracker(root)
    row = find_row(rows, args.company, args.role)
    apply_updates(row, args)
    write_tracker(path, before, rows, after)
    print(f"Updated: {describe(row)}")


def cmd_show(args):
    root = Path(args.root).expanduser()
    require_root(root)
    _, _, rows, _ = read_tracker(root)
    if not rows:
        print("The tracker is empty.")
        return
    now = today()

    def due(row):
        d = parse_date(row["Follow-up due"]) if row["Follow-up due"] else None
        return d or dt.date.max

    active = [r for r in rows if r["Status"] != "Closed"]
    closed = [r for r in rows if r["Status"] == "Closed"]
    active.sort(key=lambda r: (r["Status"] != "Pinned", due(r)))
    overdue = [r for r in active if due(r) < now]
    if overdue:
        print(f"Overdue follow-ups ({len(overdue)}): " +
              "; ".join(f"{r['Company']} ({r['Follow-up due']}: {r['Follow-up action'] or 'follow up'})" for r in overdue))
        print()
    shown = active + (closed if args.all else [])
    cols = ["Job title", "Company", "Step", "Date applied", "Follow-up action", "Follow-up due", "Status"]
    print(join_row(cols))
    print("|" + "---|" * len(cols))
    for r in shown:
        status = r["Status"] + (" (overdue)" if r in overdue else "")
        print(join_row([r["Job title"], r["Company"], r["Step"], r["Date applied"],
                        r["Follow-up action"], r["Follow-up due"], status]))
    if closed and not args.all:
        print(f"\n{len(closed)} closed application(s) hidden. Use --all to include them.")


def cmd_check(args):
    root = Path(args.root).expanduser()
    issues = []
    if not root.is_dir():
        print(f"Folder not found: {root}")
        sys.exit(1)
    for name in ROOT_FILES:
        if not (root / name).exists():
            issues.append(f"missing {name}")
    try:
        read_tracker(root)
    except WorkspaceError as exc:
        if (root / TRACKER).exists():
            issues.append(str(exc))
    all_files = root / ALL_FILES
    if not (all_files / SOURCES).is_dir():
        issues.append(f"missing {ALL_FILES}/{SOURCES}/")
    if all_files.is_dir():
        for job in sorted(p for p in all_files.iterdir() if p.is_dir() and re.match(r"^\d{2}_", p.name)):
            if job.name.startswith("00_"):
                continue
            for sub in JOB_SUBDIRS:
                if not (job / sub).is_dir():
                    issues.append(f"{ALL_FILES}/{job.name} is missing {sub}/")
    context = root / CONTEXT
    if context.exists() and "## Search preferences" not in context.read_text(encoding="utf-8"):
        issues.append(f"{CONTEXT} has no '## Search preferences' section")
    if issues:
        print("Workspace issues:\n- " + "\n- ".join(issues))
        sys.exit(1)
    print("Workspace looks complete.")


# ---------- context, twin slice, similar roles ----------

SEARCH_ONLY = ("search preferences", "learned shortlisting rules", "history")
ALWAYS_TWIN = ("identity", "education", "certification", "skills", "voice", "resume preferences",
               "corrections log", "open gaps")
SKIP_TWIN = ("compensation",)
STOP = set("""a an and are as at be by for from has have in into is it its of on or our that the their this to
was were will with you your we they role team work working ability experience years year strong across
including within using who what which other such than more most also well able must should can""".split())


def sections(text, level):
    """Split markdown into (heading, block) pairs at the given heading level; preamble has heading ''."""
    marker = "#" * level + " "
    out, head, buf = [], "", []
    for line in text.splitlines():
        if line.startswith(marker):
            out.append((head, buf))
            head, buf = line[len(marker):].strip(), [line]
        else:
            buf.append(line)
    out.append((head, buf))
    return out


def cmd_context(args):
    root = Path(args.root).expanduser()
    path = root / CONTEXT
    if not path.exists():
        raise WorkspaceError(f"{CONTEXT} not found in {root}.")
    text = path.read_text(encoding="utf-8")
    if args.full:
        print(text)
        return
    kept, skipped = [], []
    for head, block in sections(text, 2):
        if head and head.lower().startswith(SEARCH_ONLY):
            skipped.append(head)
        else:
            kept.extend(block)
    print("\n".join(kept).strip())
    if skipped:
        print(f"\n(Not shown: {', '.join(skipped)}. S2, S3a and S3b use --full.)")


def words(text):
    return [w for w in re.findall(r"[a-z][a-z0-9+#&./-]{2,}", text.lower()) if w not in STOP]


def matches(block_text, keys):
    low = block_text.lower()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", low) for k in keys)


def cmd_twin_slice(args):
    root = Path(args.root).expanduser()
    path = root / TWIN
    if not path.exists():
        raise WorkspaceError(f"{TWIN} not found in {root}.")
    keys = [k.strip().lower() for k in args.keywords.split(",") if k.strip()]
    if not keys:
        raise WorkspaceError("Give at least one keyword, for example --keywords \"pricing,stakeholder,SQL\".")
    out, omitted, hits, comp_block = [], [], 0, []
    for head, block in sections(path.read_text(encoding="utf-8"), 2):
        low = head.lower()
        if not head or low.startswith(ALWAYS_TWIN):
            out.extend(block)
            continue
        if low.startswith(SKIP_TWIN):
            if args.with_comp:
                comp_block.extend(block)
            else:
                omitted.append(f"{head} (use --with-comp)")
            continue
        # Experience-like section: keep every role header and its plain lines, and only the
        # bold project bullets (with their sub-bullets) that match a keyword.
        for sub_head, sub in sections("\n".join(block), 3):
            items, current = [], None
            for line in sub:
                if line.startswith("- **"):
                    current = [line]
                    items.append(current)
                elif current is not None and (line.startswith("  ") or not line.strip()):
                    current.append(line)
                else:
                    current = None
                    items.append(line)
            dropped = []
            for item in items:
                if isinstance(item, list):
                    if matches("\n".join(item), keys):
                        out.extend(item)
                        hits += 1
                    else:
                        dropped.append(re.sub(r"^- \*\*(.+?)\*\*.*", r"\1", item[0]))
                else:
                    out.append(item)
            if dropped:
                out.append(f"  - _(not shown: {'; '.join(dropped)})_")
    if hits == 0:
        print(path.read_text(encoding="utf-8"))
        print("\n(No project matched the keywords, so the full twin is shown.)")
        return
    text = "\n".join(out).strip()
    if omitted:
        text += "\n\n(Not shown: " + ", ".join(omitted) + ")"
    comp = "\n".join(comp_block).strip()
    if args.out:
        Path(args.out).expanduser().write_text(text + "\n", encoding="utf-8")
        print(f"Slice written to {Path(args.out).expanduser().resolve()} ({len(text.split())} words, {hits} projects)")
        if comp:
            print("\nFor the S4 verdict only (not saved to the slice):\n" + comp)
    else:
        print(text + ("\n\n" + comp if comp else ""))


def tf(tokens):
    counts = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    return counts


def cosine(a, b):
    common = set(a) & set(b)
    num = sum(a[t] * b[t] for t in common)
    den = (sum(v * v for v in a.values()) ** 0.5) * (sum(v * v for v in b.values()) ** 0.5)
    return num / den if den else 0.0


def jd_text(folder):
    jd = folder / "00_JD"
    parts = [p.read_text(encoding="utf-8", errors="ignore") for p in sorted(jd.glob("*"))
             if p.suffix.lower() in (".md", ".txt") and p.name not in ("research.md", "handoff.md")]
    return "\n".join(parts)


def latest_cv(folder):
    cvs = sorted((folder / "01_Custom Resume").glob("*.docx"),
                 key=lambda p: (int(m.group(1)) if (m := re.search(r"_v(\d+)", p.stem)) else 0, p.stat().st_mtime))
    return cvs[-1] if cvs else None


def cmd_similar(args):
    root = Path(args.root).expanduser()
    require_root(root)
    new_path = Path(args.jd).expanduser().resolve()
    new_text = new_path.read_text(encoding="utf-8", errors="ignore")
    new_title = args.title or ""
    corpus = []
    try:
        _, _, rows, _ = read_tracker(root)
    except WorkspaceError:
        rows = []
    by_folder = {r["Folder"]: r for r in rows if r["Folder"]}
    results = []
    for folder in sorted((root / ALL_FILES).glob("[0-9][0-9]_*")):
        if not folder.is_dir() or folder.name.startswith("00_") or folder.resolve() in new_path.parents:
            continue
        text = jd_text(folder)
        if not text.strip():
            continue
        corpus.append((folder, tf(words(text))))

    docs = [tf(words(new_text))] + [v for _, v in corpus]
    df = {}
    for d in docs:
        for t in d:
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log((1 + len(docs)) / (1 + n)) + 1 for t, n in df.items()}
    weigh = lambda d: {t: c * idf[t] for t, c in d.items()}
    new_vec = weigh(docs[0])
    for folder, vec in corpus:
        score = cosine(new_vec, weigh(vec))
        old_title = folder.name.split("_", 2)[-1]
        if new_title:
            a, b = set(words(new_title)), set(words(old_title.replace("_", " ")))
            score = 0.6 * score + 0.4 * (len(a & b) / len(a | b) if a | b else 0)
        row = by_folder.get(f"{ALL_FILES}/{folder.name}", {})
        cv = latest_cv(folder)
        scripts = folder / "99_Claude scripts"
        jsons = sorted(scripts.glob("*.json"), key=lambda q: q.stat().st_mtime) if scripts.is_dir() else []
        named = [q for q in jsons if q.name in ("edits.json", "resume_content.json")]
        source = (named or jsons or [None])[-1]
        source = source.name if source else None
        research = folder / "00_JD" / "research.md"
        age = (today() - dt.date.fromtimestamp(research.stat().st_mtime)).days if research.exists() else None
        results.append((score, folder, row, cv, source, age))
    if not results:
        print("No past applications with a saved JD text. Use the normal S5 path.")
        return
    results.sort(key=lambda x: -x[0])
    print("| Match | Folder | Step | Latest CV | Edit source | Research age |")
    print("|---|---|---|---|---|---|")
    for score, folder, row, cv, source, age in results[:args.top]:
        print(join_row([f"{score:.2f}", folder.name, row.get("Step", "-") or "-", cv.name if cv else "-",
                        source or "-", f"{age} d" if age is not None else "-"]))
    usable = [r for r in results if r[3] or r[4]]
    if not usable:
        print("\nVerdict: NEW: no past application has a CV or edit file to reuse yet")
        return
    best, folder = usable[0][0], usable[0][1]
    band = (f"REUSE {folder.name}: start from its latest CV" if best >= args.reuse else
            f"PARTIAL {folder.name}: start from the master; borrow its edit file or CV lines as a first draft"
            if best >= args.partial else
            "PARTIAL: reuse its edit file as a first draft" if best >= args.partial else
            "NEW: no close match, use the normal path")
    print(f"\nVerdict: {band} (thresholds {args.reuse} / {args.partial})")


# ---------- CLI ----------

def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def with_root(p):
        p.add_argument("root", help="the career folder")
        return p

    def with_row_fields(p, need_ids=True):
        p.add_argument("--company", required=need_ids)
        p.add_argument("--role", required=need_ids, help="job title")
        p.add_argument("--step", help=" / ".join(STEPS))
        p.add_argument("--applied", help="date applied: YYYY-MM-DD or 'today'")
        p.add_argument("--followup", help="next action, for example 'Nudge the recruiter'")
        p.add_argument("--due", help="follow-up due date: YYYY-MM-DD or 'today'")
        p.add_argument("--status", help=" / ".join(STATUSES))
        p.add_argument("--link", help="posting URL")
        return p

    with_root(sub.add_parser("init", help="create the workspace")).set_defaults(func=cmd_init)
    with_row_fields(with_root(sub.add_parser("add", help="add a tracker row"))).set_defaults(func=cmd_add)
    with_row_fields(with_root(sub.add_parser("new-job", help="create a role folder"))).set_defaults(func=cmd_new_job)
    with_row_fields(with_root(sub.add_parser("track", help="update a tracker row"))).set_defaults(func=cmd_track)
    show = with_root(sub.add_parser("show", help="print the tracker"))
    show.add_argument("--all", action="store_true", help="include closed applications")
    show.set_defaults(func=cmd_show)
    with_root(sub.add_parser("check", help="check the workspace")).set_defaults(func=cmd_check)
    ctx = with_root(sub.add_parser("context", help="print the context file, search-only sections folded"))
    ctx.add_argument("--full", action="store_true")
    ctx.set_defaults(func=cmd_context)
    ts = with_root(sub.add_parser("twin-slice", help="print the twin parts that match keywords"))
    ts.add_argument("--keywords", required=True, help="comma-separated: priority criterion terms and JD must-haves")
    ts.add_argument("--out", help="also write the slice to this file")
    ts.add_argument("--with-comp", action="store_true", help="include the compensation baseline")
    ts.set_defaults(func=cmd_twin_slice)
    si = with_root(sub.add_parser("similar", help="rank past applications against a new JD"))
    si.add_argument("--jd", required=True, help="the new JD as a .md or .txt file")
    si.add_argument("--title", help="the new job title (improves the match)")
    si.add_argument("--top", type=int, default=3)
    si.add_argument("--reuse", type=float, default=0.45, help="match score for full reuse")
    si.add_argument("--partial", type=float, default=0.25, help="match score for a partial reuse")
    si.set_defaults(func=cmd_similar)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except WorkspaceError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
