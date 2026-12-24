"""Local page search for the course-of-study PDFs beside the app."""
import re
import sqlite3
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / ".course-index.sqlite"
STOP = set("a an and are as can do does for from how i in is it me of on or our tell that the to what when where which who with you".split())
COURSE_QUERY_WORDS = STOP | {
    "b", "btech", "course", "courses", "do", "have", "sem", "semester",
    "study", "take", "tech",
}
ROMAN_SEMESTERS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")


def build_index(directory=ROOT):
    documents = sorted(directory.glob("*.pdf"))
    if not documents:
        raise ValueError("Put at least one course PDF in the project directory.")
    with sqlite3.connect(directory / INDEX.name) as db:
        db.execute("BEGIN")
        db.execute("DROP TABLE IF EXISTS passages")
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(source UNINDEXED, page UNINDEXED, content, tokenize='porter')")
        count = 0
        for path in documents:
            for page_number, page in enumerate(PdfReader(path).pages, 1):
                lines = [" ".join(line.split()) for line in (page.extract_text() or "").splitlines()]
                lines = [line for line in lines if line]
                for start in range(0, len(lines), 28):
                    chunk = "\n".join(lines[max(0, start - 4):start + 32])
                    db.execute("INSERT INTO passages VALUES (?, ?, ?)", (path.name, page_number, chunk))
                    count += 1
        if count == 0:
            raise ValueError("No searchable text was found. Scanned PDFs need OCR.")
    return len(documents), count


def search(question, index=INDEX):
    question = re.sub(r"\b([a-z]{2,4})[ -]+(\d{3})\b", r"\1\2", question.lower())
    terms = list(dict.fromkeys(t for t in re.findall(r"[a-z0-9]+", question[:500]) if t not in STOP))
    if not terms:
        return []
    semester_match = re.search(
        r"\bsem(?:ester)?\.?\s*(\d+|i{1,3}|iv|v|vi{0,3}|vii|viii)\b",
        question,
        re.IGNORECASE,
    )
    btech_query = re.search(r"\bb\s*\.?\s*tech\b|\bbtech\b", question, re.IGNORECASE)
    if semester_match and btech_query:
        semester = semester_match.group(1).upper()
        if semester.isdigit():
            semester_number = int(semester)
            semester = ROMAN_SEMESTERS[semester_number - 1] if 1 <= semester_number <= 8 else ""
        if semester:
            department_terms = [
                term for term in terms
                if term not in COURSE_QUERY_WORDS and not term.isdigit()
            ]
            if department_terms:
                table_results = _search_btech_semester(index, department_terms, semester)
                if table_results:
                    return table_results

    # Quote tokenizer output so user text cannot be interpreted as FTS operators.
    codes = [term for term in terms if re.fullmatch(r"[a-z]{2,4}\d{1,3}", term)]
    match = " OR ".join(f'"{term}"' for term in terms[:20])
    if codes:
        match = f'({" OR ".join(codes)}) AND ({match})'
    with sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT source, page, content FROM passages
            WHERE passages MATCH ? ORDER BY rank LIMIT 4""", (match,)).fetchall()
    return [{"file": source, "pdf_page": page, "excerpt": content[:1200]}
            for source, page, content in rows]


def _search_btech_semester(index, department_terms, semester):
    """Return the requested semester from a matching B.Tech programme table."""
    title_conditions = " OR ".join("lower(content) LIKE ?" for _ in department_terms)
    title_params = [f"%{term}%" for term in department_terms]
    with sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True) as db:
        title_rows = db.execute(
            f"""SELECT page, content FROM passages
                WHERE lower(replace(replace(content, '.', ''), ' ', '')) LIKE '%btech%'
                  AND lower(content) LIKE '%semester%'
                  AND ({title_conditions})""",
            title_params,
        ).fetchall()

        matching_pages = {}
        programmes = {}
        for page, content in title_rows:
            score = sum(term in content.lower() for term in department_terms)
            matching_pages[page] = max(matching_pages.get(page, 0), score)
            title = re.search(r"B\.?\s*Tech\.?\s+in\s+([^\n]+)", content, re.IGNORECASE)
            if title:
                programmes[page] = title.group(0).strip()

        results = []
        for page, _ in sorted(matching_pages.items(), key=lambda item: item[1], reverse=True)[:4]:
            chunks = db.execute(
                "SELECT source, content FROM passages WHERE page = ? ORDER BY rowid",
                (page,),
            ).fetchall()
            for source, content in chunks:
                markers = list(re.finditer(
                    r"(?m)^\s*(I|II|III|IV|V|VI|VII|VIII)\s*$",
                    content,
                ))
                for i, marker in enumerate(markers):
                    if marker.group(1) != semester:
                        continue
                    end = markers[i + 1].start() if i + 1 < len(markers) else len(content)
                    section = content[marker.end():end].strip()
                    code_line = next(
                        (line for line in section.splitlines()
                         if re.search(r"\b[A-Z]{2,4}(?:\d{3}|\dX{2})\b", line)),
                        "",
                    )
                    course_codes = re.findall(
                        r"\b[A-Z]{2,4}(?:\d{3}|\dX{2})\b",
                        code_line,
                    )
                    metrics_line = next(
                        (line for line in section.splitlines()
                         if re.fullmatch(r"\s*(?:\d+(?:\.\d+)?\s+){5}\d+(?:\.\d+)?\s*", line)),
                        None,
                    )
                    metrics = re.findall(r"\d+(?:\.\d+)?", metrics_line or "")
                    if not course_codes or len(metrics) != 6:
                        continue
                    programme = programmes.get(page, "B.Tech programme")
                    total_credits = float(metrics[3])
                    results.append({
                        "file": source,
                        "pdf_page": page,
                        "result_type": "semester_course_codes",
                        "programme": programme,
                        "semester": semester,
                        "course_codes": course_codes,
                        "total_credits": int(total_credits) if total_credits.is_integer() else total_credits,
                    })
                    break
                if results and results[-1]["pdf_page"] == page:
                    break
        return results


if __name__ == "__main__":
    count, passages = build_index()
    print(f"Indexed {passages} passages from {count} PDF files.")
