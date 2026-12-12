"""Answer complete-fee questions from verified table facts, using Decimal arithmetic."""
from decimal import Decimal
import json
import re
import unicodedata
from .fee_tables import compact, schedule_context
from .schemas import Answer, Citation

def _money(value):
    value = Decimal(value)
    return f"₹{value:,.0f}" if value == value.to_integral_value() else f"₹{value:,.2f}"

def fee_slots(question):
    text = unicodedata.normalize("NFKC", question).lower()
    dense = compact(text)
    slots = {}
    if "mtechresearch" in dense:
        slots["programme"] = "MTECH_RESEARCH"
    else:
        for token, programme in (("btech", "BTECH"), ("mtech", "MTECH"), ("mca", "MCA"),
                                 ("mba", "MBA"), ("msc", "MSC"), ("phd", "PHD")):
            if token in dense:
                slots["programme"] = programme
                break
    for pattern in (r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s*(?:semester|sem)\b",
                    r"\b(?:semester|sem)\s*(\d{1,2})(?:st|nd|rd|th)?\b"):
        found = re.findall(pattern, text)
        if found:
            slots["semester"] = int(found[-1])
    words = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
             "seventh": 7, "eighth": 8}
    for word, semester in words.items():
        if re.search(rf"\b{word}\s*(?:semester|sem)\b", text):
            slots["semester"] = semester
    roman = re.search(r"\b(?:semester|sem)\s*(viii|vii|vi|iv|iii|ii|v|i)\b", text)
    if roman:
        slots["semester"] = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
                             "vi": 6, "vii": 7, "viii": 8}[roman.group(1)]
    for pattern, category in ((r"\b(?:st|scheduled\s+tribe)\b", "ST"),
                              (r"\b(?:sc|scheduled\s+caste)\b", "SC"),
                              (r"\b(?:pwd|disabled|disability)\b", "PWD"),
                              (r"\bobc\b", "OBC"), (r"\bews\b", "EWS"),
                              (r"\b(?:general|open|unreserved)\b", "GENERAL")):
        if re.search(pattern, text):
            slots["category"] = category
            break
    if re.search(r"day\s*scholar|non[\s-]*hostel", text):
        slots["residence"] = "day"
    elif re.search(r"\bhostel(?:ler|lers|ling)?\b", text):
        slots["residence"] = "hostel"
    if re.search(r"\bshared?\b", text):
        slots["room"] = "shared"
    elif re.search(r"\bsingle\b", text):
        slots["room"] = "single"
    if slots.get("room") and "residence" not in slots:
        slots["residence"] = "hostel"
    if re.search(r"self[\s-]*(?:financ|sponsor)", text):
        slots["funding"] = "self-financed"
    elif re.search(r"\bregular\b", text):
        slots["funding"] = "regular"
        slots["scheme"] = "REGULAR"
    for scheme in ("QIP", "DASA", "ICCR", "MEA", "EXTERNAL", "INTERNAL"):
        if re.search(rf"\b{scheme.lower()}\b", text):
            slots["scheme"] = scheme
    academic_year = re.search(r"(?:academic\s*year|year)\s*(20\d{2}\s*[-/]\s*\d{2,4})", text)
    if academic_year:
        slots["academic_year"] = re.sub(r"\s+", "", academic_year.group(1))
    batch = re.search(r"(20\d{2}\s*[-/]\s*\d{2,4})\s*(?:admission\s*)?batch", text)
    if batch:
        slots["admission_batch"] = re.sub(r"\s+", "", batch.group(1))
    return slots

def _is_fee_request(question, slots, context):
    text = question.lower()
    fee_word = re.search(r"\b(?:fees?|charges?|payable|breakdown|pay|payment|cost)\b", text)
    total_word = re.search(r"\b(?:complete|total|full|overall|all|payable|breakdown)\b", text)
    if not total_word and re.search(r"\b(?:tuition|mess|hostel\s+rent)\b", text):
        return False
    if fee_word and (total_word or slots.get("semester") or context.get("semester")):
        return True
    # A short reply can fill missing fields after the assistant asks for clarification.
    other_topic = re.search(r"\b(?:attendance|exam|review|deadline|library|phone|telephone|syllabus)\b", text)
    return bool(context and slots and not other_topic and len(text.split()) <= 20)

def _reply(status, message, slots, document=None, record=None):
    sources, contexts, ids = [], [], []
    if document is not None:
        metadata = document["metadata"]
        excerpt = schedule_context(record)
        sources = [Citation(source_id="S1", filename=metadata["filename"], section=metadata["section"],
                            pages=json.loads(metadata["pages"]), page_labels=json.loads(metadata["page_labels"]),
                            excerpt=excerpt)]
        contexts, ids = [excerpt], [metadata["chunk_id"]]
    return Answer(status=status, answer=message, sources=sources, retrieved_contexts=contexts,
                  retrieved_ids=ids, query_context=slots)

def answer_complete_fees(store, question, query_context=None, programme=None, academic_year=None):
    updates = fee_slots(question)
    context = query_context or {}
    slots = {**context, **updates}
    if not _is_fee_request(question, slots, context):
        return None
    scope_programme = fee_slots(str(programme)).get("programme", programme) if programme else None
    if scope_programme:
        slots.setdefault("programme", scope_programme)
    if academic_year:
        slots.setdefault("academic_year", academic_year)
    try:
        data = store.get(where={"document_type": "fee_schedule"}, include=["metadatas"])
        documents = [{"metadata": metadata} for metadata in data["metadatas"]]
    except (AttributeError, KeyError, TypeError):
        documents = []
    candidates = []
    for document in documents:
        try:
            record = json.loads(document["metadata"]["fee_record"])
        except (ValueError, KeyError):
            continue
        if record.get("verified"):
            candidates.append((record, document))
    if not candidates:
        return _reply("insufficient_evidence",
                      "I could not verify a complete semester fee table. Re-upload the PDF to rebuild its index. "
                      "A tuition amount alone is not the complete fee.", slots)
    missing = [label for key, label in (
        ("programme", "programme"), ("semester", "semester"), ("category", "fee category (general/SC/ST/PwD)"),
        ("residence", "hosteller or day scholar"),
    ) if not slots.get(key)]
    if missing:
        return _reply("needs_clarification", "To calculate the complete fee, please specify: " +
                      ", ".join(missing) + ". I will use the semester and details you have already given.", slots)
    candidates = [(record, document) for record, document in candidates
                  if slots["programme"] in record["programmes"] and slots["semester"] == record["semester"]
                  and (not scope_programme or scope_programme in record["programmes"])
                  and (not academic_year or academic_year == record["academic_year"])]
    for key in ("academic_year", "admission_batch", "funding"):
        if slots.get(key):
            candidates = [(r, d) for r, d in candidates if r.get(key) == slots[key]]
    if not candidates:
        return _reply("insufficient_evidence",
                      "I could not verify a complete fee schedule matching that programme, semester, and scope. "
                      "Please check the uploaded policy and academic year.", slots)
    for key, label in (("academic_year", "academic year"), ("admission_batch", "admission batch"),
                       ("funding", "regular or self-financed programme")):
        choices = sorted({record.get(key, "") for record, _ in candidates})
        if len(choices) > 1:
            return _reply("needs_clarification", f"The PDF has different schedules. Please specify the {label}: "
                          + " / ".join(choices) + ".", slots)
        if choices[0]:
            slots[key] = choices[0]
    unique = {}
    for record, document in candidates:
        unique.setdefault(json.dumps(record, sort_keys=True), (record, document))
    if len(unique) != 1:
        return _reply("needs_clarification",
                      "More than one applicable fee schedule remains. Please identify the relevant document or admission scheme.",
                      slots)
    record, document = next(iter(unique.values()))
    if slots.get("scheme") in record["waiver_exclusions"]:
        return _reply("insufficient_evidence",
                      "The policy excludes that admission scheme from the SC/ST/PwD tuition exemption. "
                      "I cannot apply the exemption or verify a complete adjusted total for that scheme [S1].",
                      slots, document, record)
    category = slots["category"]
    tuition = Decimal(record["tuition"])
    waiver = tuition if category in record["waiver_categories"] else Decimal(0)
    if category in ("SC", "ST", "PWD") and category not in record["waiver_categories"] and tuition > 0:
        return _reply("insufficient_evidence",
                      "This table does not establish the tuition exemption for your category. "
                      "I cannot assume a waiver when calculating the complete fee [S1].", slots, document, record)
    if category in ("GENERAL", "OBC", "EWS") and "familyincome" in compact(record["notes"]):
        return _reply("insufficient_evidence",
                      "This schedule has income-dependent tuition remission. The applicable remission and complete total have not been verified for your income band.",
                      slots, document, record)
    items = []
    for component in record["components"]:
        amount = Decimal(component["amount"])
        label = component["label"]
        if compact(label).startswith("tuitionfee"):
            amount -= waiver
            if waiver:
                label = f"Tuition fee ({category} exemption)"
        items.append((label, amount))
    institute_total = sum((amount for _, amount in items), Decimal(0))
    if institute_total != Decimal(record["day_total"]) - waiver or institute_total < 0:
        return _reply("insufficient_evidence", "The extracted fee components do not reconcile with the published total [S1].",
                      slots, document, record)
    if re.search(r"\b(?:including|include|with)\s+(?:the\s+)?mess\b", question.lower()) and not any(
        "mess" in compact(label) for label, _ in items
    ):
        return _reply("insufficient_evidence",
                      "Mess charges are not established by the verified fee components. "
                      "I cannot give a complete total including mess [S1]. Ask for the listed institute and hostel charges instead.",
                      slots, document, record)
    programme = slots["programme"].replace("_", " ")
    lines = [
        f"**{programme}, semester {record['semester']} — {category} category**",
        f"Academic year {record['academic_year']}; " + (f"admission batch {record['admission_batch']}; " if record['admission_batch'] else "") + f"{record['funding']} programme [S1].",
        "", "| Charge | Amount |", "|---|---:|",
        *[f"| {label} | {_money(amount)} |" for label, amount in items],
        f"| **Institute fees subtotal** | **{_money(institute_total)}** |",
    ]
    if slots["residence"] == "hostel":
        rooms = [room for room in record["accommodation"]
                 if not slots.get("room") or room["kind"] == slots["room"]]
        if not rooms:
            return _reply("insufficient_evidence",
                          "The selected accommodation fee could not be verified for this semester [S1].",
                          slots, document, record)
        for room in rooms:
            rent = Decimal(room["rent"])
            total = institute_total + rent
            if total != Decimal(room["printed_total"]) - waiver:
                return _reply("insufficient_evidence", "The hostel fee does not reconcile with the published total [S1].",
                              slots, document, record)
            lines.extend([f"| Hostel rent — {room['kind']} room | {_money(rent)} |",
                          f"| **Total of listed charges — {room['kind']} room** | **{_money(total)}** |"])
    else:
        lines.append(f"| **Day-scholar total of listed charges** | **{_money(institute_total)}** |")
    if waiver:
        lines.extend(["", f"The {_money(waiver)} tuition charge is waived; other charges remain payable [S1]."])
    if record["waiver_exclusions"] and waiver:
        lines.append("This calculation assumes an eligible regular admission, not " +
                     ", ".join(record["waiver_exclusions"]) + " or another excluded scheme [S1].")
    lines.append("Only verified charges listed in the table are included [S1].")
    if not any("mess" in compact(label) for label, _ in items) and "mess" not in compact(record["notes"]):
        lines.append("Mess charges are not specified in this table.")
    if "provisional" in compact(record["notes"]):
        lines.append("The policy marks the fees as provisional and subject to revision [S1].")
    return _reply("answered", "\n".join(lines), slots, document, record)
