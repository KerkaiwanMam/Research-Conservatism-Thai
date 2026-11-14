#!/usr/bin/env python3
"""
doc_tools.py — ชุดเครื่องมือตรวจเอกสาร "ความเป็นอนุรักษนิยม คู่มือศึกษาเชิงลึก"

คำสั่งย่อย (subcommands):
  structure  ตรวจลำดับเลขบท/หัวข้อย่อย, สารบัญ, การอ้างข้ามบท, จำนวน "N ประการ/ข้อ" ที่ไม่ตรงกัน
  spelling   ตรวจคำสะกดตามกฎใน "3. asset folder/style_rules.json" (ใส่ --apply เพื่อแก้จริง)
  links      ดึงลิงก์อ้างอิงทั้งหมด จัดกลุ่มตามโดเมน และให้ระดับความน่าเชื่อถือเบื้องต้น
  years      ดึงคู่ "ชื่อผลงาน (ปี)" ทั้งเล่ม และหาผลงานเดียวกันที่ระบุปีไม่ตรงกัน
  diff       เทียบ snapshot ต้นฉบับกับไฟล์ปัจจุบัน แสดงบรรทัดที่เปลี่ยน
  coverage   เทียบหัวข้อใน Roadmap (3. asset folder/roadmap_coverage.json) กับเนื้อหา ว่ามีแล้ว/บางส่วน/ยังไม่มี

ตัวอย่าง:
  python "4. script folder/doc_tools.py" structure
  python "4. script folder/doc_tools.py" spelling --apply
  python "4. script folder/doc_tools.py" diff --old "1. memory folder/snapshots/v0_original_2026-11-09.md"

ทุกคำสั่งพิมพ์รายงานออกหน้าจอ และใส่ --out <ไฟล์> เพื่อบันทึกเป็น Markdown ได้
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOC = next(ROOT.glob("*คู่มือศึกษาเชิงลึก.md"), None)
RULES_FILE = ROOT / "3. asset folder" / "style_rules.json"

THAI_NUM = {"หนึ่ง": 1, "สอง": 2, "สาม": 3, "สี่": 4, "ห้า": 5, "หก": 6,
            "เจ็ด": 7, "แปด": 8, "เก้า": 9, "สิบ": 10}
NUM_RE = "|".join(sorted(THAI_NUM, key=len, reverse=True))
# คำลักษณนามที่ถือว่านับ "หลักการ" ชุดเดียวกัน
COUNT_RE = re.compile(rf"({NUM_RE})\s*(ประการ|ข้อ)")

H_CHAPTER = re.compile(r"^###\s+บทที่\s+(\d+)\b")
H_SECTION = re.compile(r"^####\s+(\d+)\.(\d+)\b")
H_PART = re.compile(r"^##\s+ภาค\s+(\d+)\b")
XREF = re.compile(r"บทที่\s+(\d+)(?:\.(\d+))?")
LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def read(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def emit(lines: list[str], out: str | None) -> None:
    text = "\n".join(lines) + "\n"
    sys.stdout.write(text)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------- structure
def cmd_structure(doc: Path, out: str | None) -> int:
    lines = read(doc)
    issues: list[str] = []
    chapters: dict[int, int] = {}
    sections: set[tuple[int, int]] = set()
    parts: dict[int, list[int]] = defaultdict(list)
    cur_part = cur_ch = None
    last_sec = 0
    prev_ch = 0

    for i, ln in enumerate(lines, 1):
        if m := H_PART.match(ln):
            cur_part = int(m.group(1))
        elif m := H_CHAPTER.match(ln):
            n = int(m.group(1))
            if n != prev_ch + 1:
                issues.append(f"- L{i}: บทที่ {n} ไม่ต่อจากบทที่ {prev_ch}")
            prev_ch = cur_ch = n
            chapters[n] = i
            last_sec = 0
            if cur_part:
                parts[cur_part].append(n)
        elif m := H_SECTION.match(ln):
            c, s = int(m.group(1)), int(m.group(2))
            if c != cur_ch:
                issues.append(f"- L{i}: หัวข้อ {c}.{s} อยู่ใต้บทที่ {cur_ch}")
            if s != last_sec + 1:
                issues.append(f"- L{i}: หัวข้อ {c}.{s} ข้ามลำดับ (ก่อนหน้า {c}.{last_sec})")
            last_sec = s
            sections.add((c, s))

    # สารบัญ: "**ภาค N ...** — บทที่ a–b"
    for i, ln in enumerate(lines[:40], 1):
        m = re.search(r"ภาค\s+(\d+).*?บทที่\s+(\d+)(?:[–-](\d+))?", ln)
        if m and ln.lstrip().startswith("-"):
            p, a = int(m.group(1)), int(m.group(2))
            b = int(m.group(3) or a)
            actual = parts.get(p, [])
            if actual and (actual[0], actual[-1]) != (a, b):
                issues.append(f"- L{i}: สารบัญภาค {p} ระบุบทที่ {a}–{b} แต่เนื้อหาจริงคือ {actual[0]}–{actual[-1]}")

    # การอ้างข้ามบท
    for i, ln in enumerate(lines, 1):
        if ln.startswith("#"):
            continue
        for m in XREF.finditer(ln):
            c = int(m.group(1))
            s = m.group(2)
            if c not in chapters:
                issues.append(f"- L{i}: อ้าง \"บทที่ {c}\" แต่ไม่มีบทนี้")
            elif s and (c, int(s)) not in sections:
                issues.append(f"- L{i}: อ้าง \"บทที่ {c}.{s}\" แต่ไม่มีหัวข้อนี้")

    # จำนวนในหัวบท vs ย่อหน้าเปิดบท
    ch_lines = sorted(chapters.items(), key=lambda kv: kv[1])
    for idx, (c, start) in enumerate(ch_lines):
        head = lines[start - 1]
        hm = COUNT_RE.search(head)
        if not hm:
            continue
        want = THAI_NUM[hm.group(1)]
        end = ch_lines[idx + 1][1] - 1 if idx + 1 < len(ch_lines) else len(lines)
        intro = []
        for j in range(start, end):
            if lines[j].startswith("####"):
                break
            intro.append((j + 1, lines[j]))
        for j, txt in intro:
            for m in COUNT_RE.finditer(txt):
                if txt[m.end():m.end() + 3] == "แรก":
                    continue  # "ห้าข้อแรก" คือส่วนย่อย ไม่ใช่จำนวนรวม
                if THAI_NUM[m.group(1)] != want:
                    issues.append(f"- L{j}: หัวบทที่ {c} ระบุ \"{hm.group(0)}\" แต่ย่อหน้าเปิดบทเขียน \"{m.group(0)}\"")

    # Markdown ตัวหนาเสีย: "****" กลางคำ หรือจำนวน ** ในบรรทัดเป็นเลขคี่
    # (ตัวหนาที่เสียทำให้คำถูกแยก เช่น "อนุรักษ์นิย****ม" ซึ่งกฎสะกดคำจับไม่ได้)
    for i, ln in enumerate(lines, 1):
        bare = LINK.sub("", ln)
        if "****" in bare:
            issues.append(f"- L{i}: พบ \"****\" (ตัวหนาเสีย)")
        elif bare.count("**") % 2:
            issues.append(f"- L{i}: จำนวน ** เป็นเลขคี่ (ตัวหนาไม่ปิด)")

    report = [f"# Structure report — {doc.name}", "",
              f"- ภาค: {len(parts)} | บท: {len(chapters)} | หัวข้อย่อย: {len(sections)}",
              f"- ปัญหาที่พบ: {len(issues)}", ""]
    report += issues or ["ไม่พบปัญหาเชิงโครงสร้าง"]
    emit(report, out)
    return 0


# --------------------------------------------------------------------------- spelling
def protect_spans(line: str, exceptions: list[str] | None = None) -> list[tuple[int, int]]:
    """ช่วงที่ห้ามแก้: URL ในลิงก์, inline code และข้อความที่กฎระบุใน "exceptions"
    (เช่น ประโยคที่ตั้งใจยกรูปสะกดผิดมาเป็นตัวอย่าง)"""
    spans = [(m.start(2), m.end(2)) for m in LINK.finditer(line)]
    spans += [(m.start(), m.end()) for m in re.finditer(r"`[^`]+`", line)]
    for ex in exceptions or []:
        spans += [(m.start(), m.end()) for m in re.finditer(re.escape(ex), line)]
    return spans


def cmd_spelling(doc: Path, out: str | None, apply: bool) -> int:
    rules = json.loads(RULES_FILE.read_text(encoding="utf-8"))["spelling"]
    lines = read(doc)
    hits = Counter()
    samples: dict[str, list[int]] = defaultdict(list)
    new_lines = []
    for i, ln in enumerate(lines, 1):
        for r in rules:
            spans = protect_spans(ln, r.get("exceptions"))
            pat = re.compile(r["pattern"])
            def repl(m, r=r):
                if any(a <= m.start() < b for a, b in spans):
                    return m.group(0)
                hits[r["id"]] += 1
                if len(samples[r["id"]]) < 8:
                    samples[r["id"]].append(i)
                return m.expand(r["replace"]) if "replace" in r else m.group(0)
            ln = pat.sub(repl, ln)
        new_lines.append(ln)

    report = [f"# Spelling report — {doc.name}", "", "| กฎ | คำอธิบาย | จำนวนที่พบ | ตัวอย่างบรรทัด |", "| --- | --- | --- | --- |"]
    for r in rules:
        n = hits[r["id"]]
        report.append(f"| {r['id']} | {r['note']} | {n} | {', '.join(map(str, samples[r['id']]))} |")
    if apply:
        auto = {r["id"] for r in rules if "replace" in r and r.get("auto", False)}
        if not auto:
            report.append("\n(ไม่มีกฎที่ตั้ง auto=true จึงไม่แก้ไฟล์)")
        else:
            # รันใหม่เฉพาะกฎ auto เพื่อไม่แตะกฎที่เป็นแค่การแจ้งเตือน
            final = []
            for ln in lines:
                for r in rules:
                    if r["id"] in auto:
                        spans = protect_spans(ln, r.get("exceptions"))
                        ln = re.sub(r["pattern"], lambda m, r=r, spans=spans: m.group(0) if any(a <= m.start() < b for a, b in spans) else m.expand(r["replace"]), ln)
                final.append(ln)
            doc.write_text("\n".join(final) + "\n", encoding="utf-8")
            report.append(f"\nแก้ไฟล์แล้วด้วยกฎ: {', '.join(sorted(auto))}")
    emit(report, out)
    return 0


# --------------------------------------------------------------------------- links
LOW_TIER = {"wikipedia.org", "wiki.riteme.site", "goodreads.com", "typeset.io", "yahoo.com", "infonews.ca",
            # เพิ่มในรอบที่ 7: เว็บสะท้อน วิกิทางเลือก แหล่งรวมไฟล์ ร้านหนังสือ และโซเชียลมีเดีย
            "wikiwand.com", "doc.surf", "scribd.com", "4everland.io", "lawinsider.com", "bookscloud.io",
            "booksrun.com", "margarets.info", "bida.im", "c.im", "substack.com"}
HIGH_TIER_HINTS = ("ac.th", "ac.uk", "edu", "ac.jp", "thaijo.org", "repec.org", "core.ac.uk", "gov.sg",
                   "pewresearch.org", "brookings.edu", "pacificaffairs.ubc.ca", "akademicka.pl", "ludovika.hu", "ucv.ro")


def tier(host: str) -> str:
    h = host.lower().removeprefix("www.")
    if any(h == d or h.endswith("." + d) for d in LOW_TIER):
        return "C (ใช้เป็นจุดตั้งต้น ควรหาแหล่งปฐมภูมิแทน)"
    if any(k in h for k in HIGH_TIER_HINTS):
        return "A (วิชาการ/สถาบัน)"
    return "B (สื่อ/นิตยสาร ตรวจจุดยืนของแหล่ง)"


def cmd_links(doc: Path, out: str | None) -> int:
    lines = read(doc)
    seen: dict[str, dict] = {}
    section = ""
    for i, ln in enumerate(lines, 1):
        if ln.startswith("#"):
            section = ln.lstrip("#").strip()[:60]
        for m in LINK.finditer(ln):
            url = m.group(2)
            e = seen.setdefault(url, {"title": m.group(1), "lines": [], "section": section})
            e["lines"].append(i)
    by_tier = Counter()
    rows = []
    for url, e in seen.items():
        host = urlparse(url).netloc
        t = tier(host)
        by_tier[t[0]] += 1
        rows.append(f"| {e['title'].replace('|', '/')} | {host} | {t} | {e['section']} | {', '.join(map(str, e['lines'][:5]))} | <{url}> |")
    report = [f"# Link inventory — {doc.name}", "",
              f"ลิงก์ไม่ซ้ำ {len(seen)} รายการ | A={by_tier['A']} B={by_tier['B']} C={by_tier['C']}", "",
              "| ชื่อ | โดเมน | ระดับ | หัวข้อที่ปรากฏครั้งแรก | บรรทัด | URL |", "| --- | --- | --- | --- | --- | --- |"]
    report += sorted(rows, key=lambda r: r.split("|")[3])
    emit(report, out)
    return 0


# --------------------------------------------------------------------------- years
WORK_YEAR = re.compile(r"\*([^*]{3,120})\*[^()\n]{0,12}\(([^()\n]{0,40}?)(1[5-9]\d\d|20\d\d)(?:[–-](\d{2,4}))?\)")


def cmd_years(doc: Path, out: str | None) -> int:
    lines = read(doc)
    found: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for i, ln in enumerate(lines, 1):
        for m in WORK_YEAR.finditer(ln):
            if re.search(r"ฉบับ|edition|ed\.|ภาค|Part|vol", m.group(2)):
                continue  # ปีของฉบับพิมพ์ใหม่ ไม่ใช่ปีพิมพ์ครั้งแรก
            title = re.sub(r"\s+", " ", m.group(1)).strip()
            yr = m.group(3) + (("–" + m.group(4)) if m.group(4) else "")
            found[title].append((yr, i))
    conflicts = {t: v for t, v in found.items() if len({y for y, _ in v}) > 1}
    report = [f"# Work–year index — {doc.name}", "",
              f"ผลงานที่ระบุปี: {len(found)} | ระบุปีไม่ตรงกันในเล่ม: {len(conflicts)}", "",
              "## ปีไม่ตรงกัน (ต้องตรวจ)", ""]
    for t, v in sorted(conflicts.items()):
        report.append(f"- *{t}*: " + "; ".join(f"{y} (L{i})" for y, i in v))
    report += ["", "## ดัชนีทั้งหมด", "", "| ผลงาน | ปี | บรรทัด |", "| --- | --- | --- |"]
    for t, v in sorted(found.items()):
        report.append(f"| *{t}* | {', '.join(sorted({y for y, _ in v}))} | {', '.join(str(i) for _, i in v[:6])} |")
    emit(report, out)
    return 0


# --------------------------------------------------------------------------- diff
def cmd_diff(doc: Path, old: Path, out: str | None) -> int:
    a, b = read(old), read(doc)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    report = [f"# Diff — {old.name} → {doc.name}", ""]
    n = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        n += 1
        report.append(f"## การเปลี่ยนแปลง {n}: {op} (เดิม L{i1+1}–{i2} → ใหม่ L{j1+1}–{j2})")
        for x in a[i1:i2]:
            report.append(f"- เดิม: {x}")
        for y in b[j1:j2]:
            report.append(f"+ ใหม่: {y}")
        report.append("")
    if n == 0:
        report.append("ไม่มีความต่าง")
    emit(report, out)
    return 0


# --------------------------------------------------------------------------- coverage
def cmd_coverage(doc: Path, mapfile: Path, out: str | None) -> int:
    lines = read(doc)
    stop = next((i for i, ln in enumerate(lines) if ln.startswith("## แหล่งอ้างอิง")), len(lines))
    chapter_of, ch = [], 0
    for ln in lines[:stop]:
        m = H_CHAPTER.match(ln)
        if m:
            ch = int(m.group(1))
        chapter_of.append(ch)
    items = json.loads(mapfile.read_text(encoding="utf-8"))["items"]
    rows, tally = [], Counter()
    for it in items:
        kws, hits, chs = it["keywords"], 0, Counter()
        found = set()
        for i, ln in enumerate(lines[:stop]):
            for k in kws:
                c = ln.count(k)
                if c:
                    hits += c
                    found.add(k)
                    chs[chapter_of[i]] += c
        # มีแล้ว: พบซ้ำพอสมควรและพบคำสำคัญอย่างน้อยหนึ่งในสาม
        if hits == 0:
            status = "ยังไม่มี"
        elif hits >= 5 and len(found) * 3 >= len(kws):
            status = "มีแล้ว"
        else:
            status = "บางส่วน"
        tally[status] += 1
        where = ", ".join(f"{c if c else 'นำ'}({n})" for c, n in chs.most_common(4))
        rows.append(f"| {it['id']} | {it['title']} | {status} | {hits} | {len(found)}/{len(kws)} | {where} |")
    report = [f"# Roadmap coverage — {doc.name}", "",
              f"หัวข้อ {len(items)} | มีแล้ว {tally['มีแล้ว']} | บางส่วน {tally['บางส่วน']} | ยังไม่มี {tally['ยังไม่มี']}", "",
              "สถานะเป็นตัวกรองเบื้องต้นจากคำสำคัญ ต้องอ่านบทที่ระบุซ้ำก่อนสรุป · คอลัมน์ \"บท\" แสดง บทที่(จำนวนครั้ง) สูงสุด 4 บท", "",
              "| รหัส | หัวข้อใน Roadmap | สถานะ | พบ | คำที่พบ | บท |", "| --- | --- | --- | --- | --- | --- |"] + rows
    emit(report, out)
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["structure", "spelling", "links", "years", "diff", "coverage"])
    ap.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    ap.add_argument("--map", type=Path, default=ROOT / "3. asset folder" / "roadmap_coverage.json",
                    help="สำหรับ coverage: ไฟล์แผนที่หัวข้อ–คำสำคัญ")
    ap.add_argument("--old", type=Path, help="สำหรับ diff: ไฟล์ snapshot เดิม")
    ap.add_argument("--out", help="บันทึกรายงานเป็นไฟล์ Markdown")
    ap.add_argument("--apply", action="store_true", help="สำหรับ spelling: แก้ไฟล์จริงด้วยกฎที่ตั้ง auto=true")
    args = ap.parse_args()
    if not args.doc or not args.doc.exists():
        ap.error("ไม่พบไฟล์เอกสาร ระบุด้วย --doc")
    if args.command == "structure":
        return cmd_structure(args.doc, args.out)
    if args.command == "spelling":
        return cmd_spelling(args.doc, args.out, args.apply)
    if args.command == "links":
        return cmd_links(args.doc, args.out)
    if args.command == "years":
        return cmd_years(args.doc, args.out)
    if args.command == "coverage":
        return cmd_coverage(args.doc, args.map, args.out)
    if not args.old:
        ap.error("diff ต้องระบุ --old")
    return cmd_diff(args.doc, args.old, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
