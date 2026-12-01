#!/usr/bin/env python3
"""Fill an approved master resume (or a past tailored CV) with new text, without touching its format.

The model writes only the words. This script does the mechanical work: it swaps the text into the
existing paragraphs and runs, renders the PDF, and checks the layout against the master by numbers,
so no screenshots are needed unless the check fails.

Commands:
  dump  BASE.docx                       print every paragraph as  N|style|text  (runs split by ' ¦ ')
  apply BASE.docx EDITS.json --out DIR --name NAME [--master M.docx] [--max-pages N]
                                        [--forbid "OldCo,Old Role"] [--preview]
  check DOC.docx --master M.docx [--max-pages N] [--forbid "..."] [--preview]

EDITS.json (paragraph numbers always refer to the BASE dump, so edits never shift each other):
  {"edits": [
    {"p": 3,  "text": "New profile line"},                      replace the text, keep the first run's format
    {"p": 7,  "runs": ["CONTOSO", "Pricing Lead", "2021 – 2024"]},  fill runs in order (bold name, italic title ...)
    {"insert_after": 9, "text": "New bullet"},                  clone paragraph 9's format, insert after it
    {"p": 12, "delete": true}                                   remove the paragraph
  ]}
  Use "\\t" for a tab and "\\n" for a line break inside a text.

Needs python-docx. LibreOffice (soffice) for the PDF and page count; pdftotext and pdftoppm are optional.
"""
import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from docx import Document
    from docx.oxml.ns import qn
except ImportError:  # pragma: no cover
    sys.exit("python-docx is missing. Install it with: pip install python-docx")

W_P, W_R, W_T, W_TAB, W_BR, W_CR = (qn("w:p"), qn("w:r"), qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr"))
SEP = " ¦ "


class FillError(Exception):
    pass


# ---------- reading ----------

def paragraphs(doc):
    """Every paragraph in the body, in document order, including those inside tables."""
    return list(doc.element.body.iter(W_P))


def runs_of(p):
    return [r for r in p.iter(W_R) if r.getparent() is p or r.getparent().tag == qn("w:hyperlink")]


def run_text(r):
    out = []
    for child in r:
        if child.tag == W_T:
            out.append(child.text or "")
        elif child.tag == W_TAB:
            out.append("\t")
        elif child.tag in (W_BR, W_CR):
            out.append("\n")
    return "".join(out)


def para_text(p):
    return "".join(run_text(r) for r in runs_of(p))


def style_of(p):
    ppr = p.find(qn("w:pPr"))
    style = ppr.find(qn("w:pStyle")) if ppr is not None else None
    name = style.get(qn("w:val")) if style is not None else "Normal"
    num = ppr.find(qn("w:numPr")) if ppr is not None else None
    if num is not None:
        lvl = num.find(qn("w:ilvl"))
        name += f"#L{lvl.get(qn('w:val')) if lvl is not None else '0'}"
    if p.getparent() is not None and p.getparent().tag == qn("w:tc"):
        name = "T:" + name
    return name


def is_list(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        return False
    st = ppr.find(qn("w:pStyle"))
    return ppr.find(qn("w:numPr")) is not None or (st is not None and "list" in st.get(qn("w:val")).lower())


def style_fonts(doc):
    names = set()
    for st in doc.styles:
        try:
            if st.font is not None and st.font.name:
                names.add(st.font.name)
        except (AttributeError, ValueError):
            pass
    return names


def text_runs(p):
    """Runs that carry text, so the dump and the run-fill skip empty formatting runs."""
    return [r for r in runs_of(p) if run_text(r) != ""]


def show(text):
    return text.replace("\t", "⇥").replace("\n", "↵")


def dump_lines(doc):
    lines = []
    for i, p in enumerate(paragraphs(doc)):
        tr = text_runs(p)
        if len(tr) > 1 and len({_fmt_key(r) for r in tr}) > 1:
            body = SEP.join(show(run_text(r)) for r in tr)
        else:
            body = show(para_text(p))
        lines.append(f"{i}|{style_of(p)}|{body}")
    return lines


def _fmt_key(r):
    rpr = r.find(qn("w:rPr"))
    return "" if rpr is None else "".join(sorted(c.tag.split("}")[1] for c in rpr))


# ---------- writing ----------

def set_run_text(r, text):
    for child in list(r):
        if child.tag in (W_T, W_TAB, W_BR, W_CR):
            r.remove(child)
    parts = re.split(r"(\t|\n)", text)
    for part in parts:
        if part == "":
            continue
        if part == "\t":
            r.append(r.makeelement(W_TAB, {}))
        elif part == "\n":
            r.append(r.makeelement(W_BR, {}))
        else:
            t = r.makeelement(W_T, {})
            t.text = part
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            r.append(t)


def set_para_text(p, text):
    rs = text_runs(p) or runs_of(p)
    if not rs:
        r = p.makeelement(W_R, {})
        p.append(r)
        rs = [r]
    set_run_text(rs[0], text)
    for r in rs[1:]:
        set_run_text(r, "")


def set_para_runs(p, values):
    rs = text_runs(p)
    if len(values) > len(rs):
        raise FillError(f"paragraph has {len(rs)} text runs but {len(values)} values were given")
    for r, v in zip(rs, values):
        set_run_text(r, v)
    for r in rs[len(values):]:
        set_run_text(r, "")


def apply_edits(doc, edits):
    paras = paragraphs(doc)
    n = len(paras)

    def target(i, what):
        if not isinstance(i, int) or not 0 <= i < n:
            raise FillError(f"{what} {i!r} is not a paragraph number in the base (0–{n - 1})")
        return paras[i]

    replaced, inserted, deleted = 0, 0, []
    for e in edits:  # 1. replace text in place
        if "p" in e and not e.get("delete"):
            p = target(e["p"], "p")
            if "runs" in e:
                set_para_runs(p, e["runs"])
            else:
                set_para_text(p, e.get("text", ""))
            replaced += 1
    last_after = {}
    for e in edits:  # 2. inserts, cloned from the anchor's original format
        if "insert_after" in e:
            anchor = target(e["insert_after"], "insert_after")
            clone = copy.deepcopy(anchor)
            if "runs" in e:
                set_para_runs(clone, e["runs"])
            else:
                set_para_text(clone, e.get("text", ""))
            prev = last_after.get(e["insert_after"], anchor)
            prev.addnext(clone)
            last_after[e["insert_after"]] = clone
            inserted += 1
    for e in edits:  # 3. deletes
        if e.get("delete"):
            p = target(e["p"], "p")
            parent = p.getparent()
            if parent.tag == qn("w:tc") and len(parent.findall(W_P)) == 1:
                set_para_text(p, "")
            else:
                parent.remove(p)
            deleted.append(e["p"])
    return replaced, inserted, len(deleted)


# ---------- PDF and checks ----------

def to_pdf(docx_path, outdir):
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        return None, "LibreOffice isn't installed, so no PDF and no page check."
    with tempfile.TemporaryDirectory() as profile:
        cmd = [office, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless",
               "--convert-to", "pdf", "--outdir", str(outdir), str(docx_path)]
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            return None, "PDF conversion timed out."
    pdf = Path(outdir) / (Path(docx_path).stem + ".pdf")
    return (pdf, None) if pdf.exists() else (None, "PDF conversion failed.")


def page_count(pdf):
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except ImportError:
        return len(re.findall(rb"/Type\s*/Page(?!s)", Path(pdf).read_bytes()))


def last_page_lines(pdf, pages):
    tool = shutil.which("pdftotext")
    if not tool or pages < 2:
        return None
    out = subprocess.run([tool, "-f", str(pages), "-l", str(pages), "-layout", str(pdf), "-"],
                         capture_output=True, text=True).stdout
    return len([l for l in out.splitlines() if l.strip()])


def list_signatures(doc):
    """numId -> a signature of its list format, so restarted copies of the same list compare equal."""
    try:
        numbering = doc.part.numbering_part.element
    except (AttributeError, KeyError, NotImplementedError):
        return {}
    abstract = {}
    for a in numbering.findall(qn("w:abstractNum")):
        levels = []
        for lvl in a.findall(qn("w:lvl"))[:3]:
            fmt, txt = lvl.find(qn("w:numFmt")), lvl.find(qn("w:lvlText"))
            levels.append((fmt.get(qn("w:val")) if fmt is not None else "",
                           txt.get(qn("w:val")) if txt is not None else ""))
        abstract[a.get(qn("w:abstractNumId"))] = tuple(levels)
    out = {}
    for n in numbering.findall(qn("w:num")):
        ref = n.find(qn("w:abstractNumId"))
        if ref is not None:
            out[n.get(qn("w:numId"))] = abstract.get(ref.get(qn("w:val")), ())
    return out


def profile(doc):
    fonts, sizes, styles, nums = set(), set(), set(), set()
    sigs = list_signatures(doc)
    for r in doc.element.body.iter(W_R):
        rpr = r.find(qn("w:rPr"))
        if rpr is None:
            continue
        f = rpr.find(qn("w:rFonts"))
        if f is not None and f.get(qn("w:ascii")):
            fonts.add(f.get(qn("w:ascii")))
        s = rpr.find(qn("w:sz"))
        if s is not None:
            sizes.add(int(s.get(qn("w:val"))) / 2)
    for p in paragraphs(doc):
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            continue
        st = ppr.find(qn("w:pStyle"))
        if st is not None:
            styles.add(st.get(qn("w:val")))
        num = ppr.find(qn("w:numPr"))
        if num is not None and num.find(qn("w:numId")) is not None:
            nid = num.find(qn("w:numId")).get(qn("w:val"))
            nums.add(str(sigs.get(nid, nid)))
    pages = []
    for s in doc.sections:
        pages.append(tuple(round((v or 0) / 360) / 100 for v in (
            s.page_width, s.page_height, s.top_margin, s.bottom_margin, s.left_margin, s.right_margin)))
    return {"fonts": fonts, "sizes": sizes, "styles": styles, "nums": nums, "pages": pages}


def check(doc_path, master_path, max_pages=None, forbid=(), preview=False):
    doc, master = Document(str(doc_path)), Document(str(master_path))
    a, m = profile(doc), profile(master)
    diffs = []
    if a["pages"] != m["pages"]:
        diffs.append(f"page size or margins differ from the master (cm): {a['pages']} vs {m['pages']}")
    for key, label in (("fonts", "fonts"), ("sizes", "font sizes (pt)"), ("styles", "paragraph styles"),
                       ("nums", "numbering lists")):
        extra = a[key] - m[key]
        if extra:
            diffs.append(f"{label} not in the master: {sorted(extra)}")
    for i, p in enumerate(paragraphs(doc)):
        if is_list(p) and not para_text(p).strip():
            diffs.append(f"empty bullet at paragraph {i}: delete it")
    text = "\n".join(para_text(p) for p in paragraphs(doc))
    for term in [t.strip() for t in forbid if t.strip()]:
        if term.lower() in text.lower():
            diffs.append(f"leftover from a past application: '{term}'")

    report = {"docx": str(Path(doc_path).resolve())}
    with tempfile.TemporaryDirectory() as tmp:
        if max_pages is None:
            mpdf, _ = to_pdf(master_path, tmp)
            max_pages = page_count(mpdf) if mpdf else None
    pdf, err = to_pdf(doc_path, Path(doc_path).parent)
    if err:
        report["note"] = err
    else:
        pages = page_count(pdf)
        report.update(pdf=str(pdf.resolve()), pages=pages, max_pages=max_pages)
        if max_pages and pages > max_pages:
            diffs.append(f"{pages} pages, limit {max_pages}: cut words (never shrink the format)")
        lines = last_page_lines(pdf, pages)
        if lines is not None and lines < 4:
            diffs.append(f"last page holds only {lines} line(s): cut or tighten to pull them back")
        missing = [f for f in sorted(a["fonts"] | m["fonts"] | style_fonts(master)) if _substituted(f)]
        if missing:
            report["note"] = (f"fonts not installed here: {missing}. The PDF used a substitute; export the final "
                              "PDF from Word or Pages and re-check the page count.")
        if preview or diffs:
            tool = shutil.which("pdftoppm")
            if tool:
                stem = Path(pdf).with_suffix("")
                subprocess.run([tool, "-png", "-r", "70", "-f", "1", "-l", "1", str(pdf), f"{stem}_p"], check=False)
                report["preview"] = [str(x) for x in sorted(Path(pdf).parent.glob(f"{stem.name}_p*.png"))]
    report["result"] = "PASS" if not diffs else "FAIL"
    report["diffs"] = diffs
    return report


def _substituted(font):
    tool = shutil.which("fc-match")
    if not tool:
        return False
    fam = subprocess.run([tool, font, "--format=%{family}"], capture_output=True, text=True).stdout
    return bool(fam) and fam.split(",")[0].strip().lower() != font.lower()


# ---------- CLI ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("base")
    a = sub.add_parser("apply")
    a.add_argument("base")
    a.add_argument("edits")
    a.add_argument("--out", required=True)
    a.add_argument("--name", required=True)
    c = sub.add_parser("check")
    c.add_argument("doc")
    for p in (a, c):
        p.add_argument("--master", help="the approved master .docx (default for apply: the base)")
        p.add_argument("--max-pages", type=int)
        p.add_argument("--forbid", default="", help="comma-separated terms that must not appear")
        p.add_argument("--preview", action="store_true", help="render page 1 even when the check passes")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "dump":
            print("\n".join(dump_lines(Document(args.base))))
            return
        if args.cmd == "apply":
            doc = Document(args.base)
            edits = json.loads(Path(args.edits).read_text(encoding="utf-8"))
            edits = edits.get("edits", edits) if isinstance(edits, dict) else edits
            r, i, dl = apply_edits(doc, edits)
            out = Path(args.out).expanduser()
            out.mkdir(parents=True, exist_ok=True)
            target = out / f"{args.name}.docx"
            if target.resolve() == Path(args.base).resolve():
                raise FillError("output would overwrite the base; use a new version name")
            doc.save(str(target))
            print(f"Edits: {r} replaced, {i} inserted, {dl} deleted")
            report = check(target, args.master or args.base, args.max_pages, args.forbid.split(","), args.preview)
        else:
            if not args.master:
                raise FillError("check needs --master")
            report = check(args.doc, args.master, args.max_pages, args.forbid.split(","), args.preview)
        print(json.dumps(report, indent=1, ensure_ascii=False))
        if report["result"] == "FAIL":
            sys.exit(1)
    except FillError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
