"""Generate a paginated evidence trail from one immutable analysis."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer


def pdf(run):
    case = run["case"]
    result = run["result"]
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=44,
        rightMargin=44,
        topMargin=74,
        bottomMargin=62,
        title="Redline revision evidence",
    )
    story = []

    def line(text, style="Helvetica", size=10, tone="#253036"):
        return Paragraph(
            escape(str(text)).replace("\n", "<br/>"),
            ParagraphStyle(
                "row",
                fontName=style,
                fontSize=size,
                leading=size * 1.45,
                textColor=colors.HexColor(tone),
                spaceAfter=5,
            ),
        )

    def label(text):
        story.extend([Spacer(1, 10), line(text.upper(), "Courier-Bold", 10, "#526169")])

    def frame(c, d):
        c.setFillColor(colors.HexColor("#dc431e"))
        c.rect(50, 796, 13, 13, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#182329"))
        c.setFont("Helvetica-Bold", 15)
        c.drawString(70, 797, "Redline")
        c.setFont("Courier", 9)
        c.drawRightString(545, 797, "REVISION EVIDENCE   /   MM")
        c.drawString(50, 36, "RUN   " + run["id"])
        c.drawRightString(545, 36, str(d.page).zfill(2))

    def point(h):
        return f"Ø{h['diameter_mm']:.6g} at ({h['x_mm']:.6g}, {h['y_mm']:.6g})" if h else "Absent"

    story.extend(
        [
            line(f"{case['project']}   /   Revision {case['revision']}", "Helvetica-Bold", 20),
            line(
                result["decision"] + " recommendation",
                "Helvetica-Bold",
                13,
                "#007865" if result["decision"] == "PASS" else "#b33217",
            ),
            line(result["reason"]),
        ]
    )
    label("Change request")
    story.append(line(case["note"]))
    if run["config"]["manual"]:
        story.append(line("Manual interpretation · " + run["config"]["manual"]))
        story.append(line("Quoted source · " + run["config"]["evidence"]))
    if solid := result.get("solid_difference"):
        label("Solid comparison · Open CASCADE")
        for key, title in (
            ("original_mm3", "Original volume"),
            ("revised_mm3", "Revised volume"),
            ("removed_mm3", "Material removed"),
            ("added_mm3", "Material added"),
        ):
            story.append(line(f"{title}   /   {solid[key]:.6g} mm³", "Courier", 9))
        story.append(line("Feature correspondence requires engineering review."))
    if result["findings"]:
        label("Measured findings")
    for f in result["findings"]:
        story.append(
            KeepTogether(
                [
                    line(f"{f['id']}   /   {f['kind'].upper()}", "Helvetica-Bold", 12),
                    line(
                        f"Original {point(f['before'])}   /   Revised {point(f['after'])}",
                        "Courier",
                        9,
                    ),
                    line(
                        f"Expected {point(f['expected'])}"
                        if f["kind"] != "unclear"
                        else "Expectation unknown",
                        "Courier",
                        9,
                    ),
                    line(f["explanation"]),
                    line(f["quote"], "Helvetica-Oblique", 10),
                    Spacer(1, 4),
                ]
            )
        )
    label("Traceability")
    for key in ("original", "revised"):
        story.append(line(f"{key.upper():8s} SHA-256  {case[key]}", "Courier", 9))
    story.append(
        line(
            f"{run['created_utc']}   /   {run['config']['kernel']}   /   {run['config']['mode']}",
            "Courier",
            9,
        )
    )
    label("Human review")
    if not run["reviews"]:
        story.append(line("Pending. A recommendation does not authorize manufacturing."))
    for r in run["reviews"]:
        story.extend(
            [
                line(f"{r['actor']} · {r['action']} · {r['created_utc']}", "Helvetica-Bold"),
                line(r["reason"]),
                line(r["draft"]),
            ]
        )
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return buf.getvalue()
