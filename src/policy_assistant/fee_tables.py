"""Recover semester fee schedules from OCR geometry, and verify their arithmetic."""
from decimal import Decimal, InvalidOperation
import json
import re
from statistics import median
import unicodedata
from hashlib import sha256
from langchain_core.documents import Document

def compact(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", text).lower())

def _amount(text):
    cleaned = re.sub(r"^(?:rs\.?|inr|₹)\s*", "", text.strip(), flags=re.I)
    if not re.fullmatch(r"\d[\d,]*(?:\.\d{1,2})?", cleaned):
        return None
    try:
        return Decimal(cleaned.replace(",", ""))
    except InvalidOperation:
        return None

def _regions(results):
    return [
        {"text": str(text).strip(), "score": float(score),
         "x": sum(float(point[0]) for point in box) / 4,
         "y": sum(float(point[1]) for point in box) / 4,
         "height": max(float(point[1]) for point in box) - min(float(point[1]) for point in box)}
        for box, text, score, *_ in results or [] if str(text).strip()
    ]

def page_programmes(text):
    value = compact(text)
    found = []
    for token, name in (("btech", "BTECH"), ("mtech", "MTECH"), ("mca", "MCA"),
                        ("mba", "MBA"), ("msc", "MSC"), ("phd", "PHD")):
        if token in value:
            found.append(name)
    if "MTECH" in found and "research" in value:
        found.append("MTECH_RESEARCH")
    return found

def extract_fee_schedules(results):
    """Accept a table only when column anchors and printed totals are consistent."""
    boxes = _regions(results)
    sem_labels = sorted([b for b in boxes if compact(b["text"]) == "sem"], key=lambda b: b["x"])
    if len(sem_labels) < 2:
        return []
    # Only the first header band is relevant; avoid unrelated uses of 'Sem.' below it.
    header_y = min(b["y"] for b in sem_labels)
    sem_labels = [b for b in sem_labels if abs(b["y"] - header_y) < max(25, b["height"])]
    centres = [b["x"] for b in sem_labels]
    if len(centres) < 2:
        return []
    spacing = median(b - a for a, b in zip(centres, centres[1:]))
    if spacing <= 0:
        return []
    left_boundary = centres[0] - spacing * 0.48
    roman_map = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6,
                 "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
    roman = []
    for centre in (centres[0], centres[-1]):
        nearby = [b for b in boxes if abs(b["x"] - centre) < spacing * 0.35
                  and header_y - 80 < b["y"] < header_y - 5
                  and unicodedata.normalize("NFKC", b["text"]).strip().upper() in roman_map]
        if not nearby:
            return []
        anchor = min(nearby, key=lambda b: abs(b["y"] - header_y))
        roman.append(roman_map[unicodedata.normalize("NFKC", anchor["text"]).strip().upper()])
    first, last = roman
    if last - first + 1 != len(centres):
        return []
    semesters = list(range(first, last + 1))
    header_boxes = [b for b in boxes if b["y"] < header_y - 5]
    header = "\n".join(b["text"] for b in sorted(header_boxes, key=lambda b: (b["y"], b["x"])))
    programmes = page_programmes(header)
    if not programmes:
        return []
    year_match = re.search(r"academic\s*year\s*(20\d{2}\s*[-/]\s*\d{2,4})", header, re.I)
    academic_year = re.sub(r"\s+", "", year_match.group(1)) if year_match else ""
    funding = "self-financed" if re.search(r"self[\s-]*(?:financ|sponsor)", header, re.I) else "regular"
    tuition_labels = [b for b in boxes if compact(b["text"]).startswith("tuitionfee")
                      and b["x"] < left_boundary and b["y"] > header_y]
    if not tuition_labels:
        return []
    start_y = min(b["y"] for b in tuition_labels) - 25
    end_markers = [b["y"] for b in boxes if b["y"] > start_y + 100
                   and ("provisional" in compact(b["text"]) or "subjecttorevision" in compact(b["text"]))]
    if not end_markers:
        return []
    end_y = min(end_markers)
    numeric = []
    for box in boxes:
        amount = _amount(box["text"])
        if amount is None or box["score"] < 0.8 or not start_y <= box["y"] < end_y:
            continue
        column = min(range(len(centres)), key=lambda index: abs(box["x"] - centres[index]))
        if abs(box["x"] - centres[column]) < spacing * 0.4:
            numeric.append({**box, "amount": amount, "column": column})
    if not numeric:
        return []
    tolerance = max(5, median(b["height"] for b in numeric) * 0.6)
    grouped = []
    for cell in sorted(numeric, key=lambda b: (b["y"], b["x"])):
        if not grouped or abs(cell["y"] - median(b["y"] for b in grouped[-1])) > tolerance:
            grouped.append([cell])
        else:
            grouped[-1].append(cell)
    rows = []
    positions = [median(cell["y"] for cell in group) for group in grouped]
    labels = [b for b in boxes if b["x"] < left_boundary and start_y - 10 < b["y"] < end_y]
    for index, cells in enumerate(grouped):
        low = start_y - 10 if index == 0 else (positions[index - 1] + positions[index]) / 2
        high = end_y if index == len(grouped) - 1 else (positions[index] + positions[index + 1]) / 2
        parts = [b["text"] for b in sorted(labels, key=lambda b: b["y"]) if low <= b["y"] < high
                 and "otherfee" not in compact(b["text"])]
        label = " ".join(parts)
        if not label:
            continue
        values = {}
        for cell in cells:
            if cell["column"] in values:
                return []  # Ambiguous merged or duplicate cells: do not guess.
            values[cell["column"]] = cell["amount"]
        rows.append({"label": label, "values": values})
    day_rows = [r for r in rows if "dayscholartotal" in compact(r["label"])]
    tuition_rows = [r for r in rows if compact(r["label"]).startswith("tuitionfee")]
    if len(day_rows) != 1 or len(tuition_rows) != 1:
        return []
    day_index = rows.index(day_rows[0])
    components = rows[:day_index]
    rent_rows, hostel_totals = [], {}
    for row in rows[day_index + 1:]:
        value = compact(row["label"])
        if "hostellertotal" in value:
            mode = "single" if "single" in value else "shared" if "shared" in value else None
            if mode:
                hostel_totals[mode] = row
        else:
            rent_rows.append(row)
    note_boxes = sorted([b for b in boxes if b["y"] >= end_y], key=lambda b: (b["y"], b["x"]))
    note_lines = []
    for box in note_boxes:
        if "internalparttime" in compact(box["text"]):
            break
        note_lines.append(box["text"])
    notes = "\n".join(note_lines)[:5000]
    note_key = compact(notes)
    waive = ("scstpwd" in note_key and "exempt" in note_key and "tuitionfee" in note_key)
    exclusions = [name for name in ("QIP", "DASA", "ICCR", "MEA", "EXTERNAL", "INTERNAL")
                  if name.lower() in note_key] if waive and "notapplicable" in note_key else []
    batch_boxes = [b for b in header_boxes if re.search(r"20\d{2}\s*[-/]\s*\d{2,4}\s*batch", b["text"], re.I)]
    schedules = []
    for column, semester in enumerate(semesters):
        if column not in day_rows[0]["values"] or column not in tuition_rows[0]["values"]:
            continue
        charges = [{"label": row["label"], "amount": str(row["values"][column])}
                   for row in components if column in row["values"] and row["values"][column] > 0]
        day_total = day_rows[0]["values"][column]
        if sum((Decimal(charge["amount"]) for charge in charges), Decimal(0)) != day_total:
            continue
        accommodation = []
        for mode, row in hostel_totals.items():
            if column not in row["values"]:
                continue
            printed = row["values"][column]
            rent = printed - day_total
            observed_rents = {r["values"][column] for r in rent_rows if column in r["values"]}
            if rent > 0 and rent in observed_rents:
                accommodation.append({"kind": mode, "rent": str(rent), "printed_total": str(printed)})
        batch = ""
        if batch_boxes:
            nearby = min(batch_boxes, key=lambda b: abs(b["x"] - centres[column]))
            match = re.search(r"20\d{2}\s*[-/]\s*\d{2,4}", nearby["text"])
            batch = re.sub(r"\s+", "", match.group(0)) if match else ""
        schedules.append({
            "programmes": programmes, "funding": funding, "academic_year": academic_year,
            "admission_batch": batch, "semester": semester, "currency": "INR",
            "components": charges, "tuition": str(tuition_rows[0]["values"][column]),
            "day_total": str(day_total), "accommodation": accommodation,
            "waiver_categories": ["SC", "ST", "PWD"] if waive else [],
            "waiver_exclusions": exclusions, "notes": notes,
            "verified": True, "column_count": len(centres),
        })
    return schedules

def schedule_context(record):
    lines = [
        f"Programme: {', '.join(record['programmes'])}; {record['funding']}.",
        f"Academic year: {record['academic_year']}; admission batch: {record['admission_batch']}; semester: {record['semester']}.",
        *[f"{item['label']}: INR {item['amount']}." for item in record["components"]],
        f"Printed day-scholar total: INR {record['day_total']}.",
        *[f"Hosteller {item['kind']} room: hostel rent INR {item['rent']}; printed total INR {item['printed_total']}."
          for item in record["accommodation"]],
        record["notes"],
    ]
    return "\n".join(lines)

def fee_documents(records, filename, digest, page, page_label):
    documents = []
    for record in records:
        key = sha256(f"{digest}:{filename}:{page}:{record['semester']}:fee-v1".encode()).hexdigest()
        summary = (
            f"Complete semester fee schedule. Programme {','.join(record['programmes'])}; {record['funding']}; "
            f"academic year {record['academic_year']}; admission batch {record['admission_batch']}; "
            f"semester {record['semester']}. Tuition INR {record['tuition']}; "
            f"day scholar total INR {record['day_total']}. "
            + " ".join(f"Hosteller {r['kind']} total INR {r['printed_total']}." for r in record["accommodation"])
            + f" Tuition exemption categories: {','.join(record['waiver_categories']) or 'not stated'}."
        )
        documents.append(Document(page_content=summary, id=key, metadata={
            "chunk_id": key, "document_id": digest, "filename": filename,
            "section": f"Complete semester {record['semester']} fee schedule",
            "page_start": page, "page_end": page, "pages": json.dumps([page]),
            "page_labels": json.dumps([str(page_label)]), "ocr_pages": json.dumps([page]),
            "extraction_method": "ocr_table", "programme": record["programmes"][0],
            "academic_year": record["academic_year"] or "ALL",
            "document_type": "fee_schedule", "fee_record": json.dumps(record),
            "parent_id": key, "parent_context": schedule_context(record),
        }))
    return documents
