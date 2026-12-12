"""Create small, explicitly fictional policy PDFs for automated verification."""
from io import BytesIO
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

def make_pdf(pages):
    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    }))
    for lines in pages:
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        commands = ["BT /F1 11 Tf 48 744 Td 16 TL"]
        for line in lines:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.extend([f"({escaped}) Tj", "T*"])
        commands.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(commands).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()

SAMPLE_PAGES = [
    ["FICTIONAL UNIVERSITY - TEST POLICY", "1. Attendance Requirements",
     "Students must maintain at least 75% attendance to sit examinations.",
     "Medical exemptions require written approval from the department."],
    ["2. Examination Review",
     "Students may request a review within 10 working days of publication of results.",
     "Requests must be submitted to the examination office."],
    ["3. Library Loans",
     "Students may borrow up to 4 books for 14 calendar days.",
     "This fictional policy is for software testing only."],
]
