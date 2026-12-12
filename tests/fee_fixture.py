"""Generate fictional OCR-like fee geometry; no uploaded document is embedded."""
import json
from pathlib import Path


def fictional_fee_regions():
    regions = []

    def add(text, x, y, width=110):
        box = [[x - width / 2, y - 8], [x + width / 2, y - 8],
               [x + width / 2, y + 8], [x - width / 2, y + 8]]
        regions.append([box, str(text), 0.99])

    add("FICTIONAL UNIVERSITY - SOFTWARE TEST DATA", 500, 30, 700)
    add("M.Tech and M.Tech Research - Regular Fee Structure", 500, 70, 700)
    add("Academic Year 2026-27", 500, 110, 500)
    add("2026-27 batch", 625, 170, 200)
    add("2025-26 batch", 925, 170, 200)
    centres = [550, 700, 850, 1000]
    for centre, roman in zip(centres, ["I", "II", "III", "IV"]):
        add(roman, centre, 220, 30)
        add("Sem.", centre, 250, 60)

    rows = [
        ("Tuition fee", 35000),
        ("Library Resource fee", 4230),
        ("Career Development Fee", 2900),
        ("Health Care Facility", 1740),
        ("Student Activities Fee", 6950),
        ("Campus Amenities", 1740),
        ("Group Insurance", 1000),
        ("Computing Resource Fee", 4630),
        ("Day Scholar Total", 58190),
        ("Hostel Rent Shared Room", 9260),
        ("Hosteller Total Shared Room", 67450),
        ("Hostel Rent Single Room", 11030),
        ("Hosteller Total Single Room", 69220),
    ]
    for index, (label, amount) in enumerate(rows):
        y = 310 + index * 50
        add(label, 220, y, 390)
        for centre in centres:
            add(amount, centre, y, 90)

    add("Provisional. Subject to revision. Fictional test values only.", 500, 1000, 850)
    add("SC/ST/PwD students are exempt from tuition fee.", 500, 1040, 850)
    add("Exemption not applicable to QIP, DASA, ICCR, MEA, external and internal registrants.",
        550, 1080, 1000)
    return regions


if __name__ == "__main__":
    target = Path(__file__).parent / "fixtures/fee_table_ocr.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(fictional_fee_regions(), indent=2), encoding="utf-8")
    print("Generated fictional fee-table fixture.")
