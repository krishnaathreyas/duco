"""
Generate realistic synthetic test fixtures for DuCO-Agent when original
assessment documents are absent from the repository.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


FIXTURES_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic"


def _load_font(size: int, italic: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
            "/System/Library/Fonts/Supplemental/Chalkboard.ttc",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        if italic
        else [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_aarav_mri_pdf(out_path: Path) -> None:
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, rightMargin=48, leftMargin=48, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("<b>SYNTHETIC TEST FIXTURE — DIAGNOSTIC RADIOLOGY REPORT</b>", styles["Normal"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>Bandra Precision MRI & Diagnostic Centre (Illustrative Facility)</b>", styles["Title"]))
    story.append(Paragraph("Mumbai, Maharashtra | Report Ref: MRI-SYN-2026-0419", styles["Normal"]))
    story.append(Spacer(1, 14))

    meta_table = Table(
        [
            ["Patient Name:", "Aarav Sen", "Study Date:", "2026-11-18"],
            ["Age / Sex:", "36 Yrs / Male", "Modality:", "3.0T MRI Right Knee (Non-Contrast)"],
            ["Policy Reference:", "Plan B (Primary) / Plan A (Secondary)", "ICD-10 Code:", "Not Stated on Report"],
        ],
        colWidths=[110, 160, 100, 140],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 16))

    story.append(Paragraph("<b>CLINICAL INDICATION</b>", styles["Heading3"]))
    story.append(Paragraph("Acute twisting sports injury to the right knee with instability and medial joint line tenderness.", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>MRI FINDINGS</b>", styles["Heading3"]))
    findings = [
        "1. Anterior Cruciate Ligament (ACL): Complete tear of the anterior cruciate ligament at the mid-substance with fiber discontinuity and laxity.",
        "2. Medial Meniscus: Complex longitudinal-horizontal medial meniscus tear involving the posterior horn extending to the body.",
        "3. Lateral Meniscus & Collateral Ligaments: Intact lateral meniscus, MCL, LCL, and PCL.",
        "4. Joint Space & Bone: Moderate knee joint effusion with minor pivot-shift subchondral bone contusion.",
    ]
    for item in findings:
        story.append(Paragraph(item, styles["Normal"]))
        story.append(Spacer(1, 5))

    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>IMPRESSION</b>", styles["Heading3"]))
    story.append(Paragraph("- Complete tear of the anterior cruciate ligament (ACL).", styles["Normal"]))
    story.append(Paragraph("- Medial meniscus tear.", styles["Normal"]))
    story.append(Paragraph("- Moderate knee joint effusion.", styles["Normal"]))
    story.append(Spacer(1, 14))
    story.append(Paragraph("<i>Note: Synthetic test document. No physician signature or license number fabricated.</i>", styles["Normal"]))

    doc.build(story)


def generate_surgeon_estimate_jpg(out_path: Path) -> None:
    img = Image.new("RGB", (1200, 820), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    title_font = _load_font(30)
    header_font = _load_font(22)
    body_font = _load_font(20)
    small_font = _load_font(16)

    draw.rectangle([40, 35, 1160, 125], fill="#0F2942")
    draw.text((65, 50), "MUMBAI ORTHOPEDIC SURGICAL INSTITUTE (SYNTHETIC FIXTURE)", fill="#FFFFFF", font=title_font)
    draw.text((65, 90), "Pre-Operative Surgical Cost Estimate  |  Date: 2026-11-24", fill="#BAE6FD", font=small_font)

    draw.text((60, 155), "Patient: Aarav Sen", fill="#0F172A", font=header_font)
    draw.text((60, 190), "Proposed Surgical Event: ACL Reconstruction & Meniscectomy (Right Knee)", fill="#334155", font=body_font)
    draw.text((60, 222), "Insurance Plans: Plan B (Insurer 2 Primary) / Plan A (Insurer 1 Secondary)", fill="#334155", font=body_font)

    # Table header
    draw.rectangle([60, 280, 1140, 330], fill="#E2E8F0", outline="#64748B", width=2)
    draw.text((80, 293), "CPT", fill="#0F172A", font=header_font)
    draw.text((230, 293), "Procedure Description", fill="#0F172A", font=header_font)
    draw.text((870, 293), "Estimated Cost", fill="#0F172A", font=header_font)

    # Row 1
    draw.rectangle([60, 330, 1140, 410], outline="#94A3B8", width=1)
    draw.text((80, 355), "29888", fill="#0F172A", font=body_font)
    draw.text((230, 355), "Arthroscopically aided ACL reconstruction", fill="#0F172A", font=body_font)
    draw.text((870, 355), "INR 3,50,000", fill="#0F172A", font=body_font)

    # Row 2
    draw.rectangle([60, 410, 1140, 490], outline="#94A3B8", width=1)
    draw.text((80, 435), "29881", fill="#0F172A", font=body_font)
    draw.text((230, 435), "Knee arthroscopy with meniscectomy", fill="#0F172A", font=body_font)
    draw.text((870, 435), "INR 1,00,000", fill="#0F172A", font=body_font)

    # Total row
    draw.rectangle([60, 490, 1140, 560], fill="#F8FAFC", outline="#0F2942", width=2)
    draw.text((230, 513), "Total Estimated Surgical Charges", fill="#0F172A", font=header_font)
    draw.text((870, 513), "INR 4,50,000", fill="#0F2942", font=header_font)

    draw.text((60, 620), "Pre-authorization required prior to admission. Estimate valid for 30 days.", fill="#475569", font=small_font)
    draw.text((60, 660), "[SYNTHETIC TEST FIXTURE — No fabricated surgeon signature or license credentials]", fill="#64748B", font=small_font)

    img.save(str(out_path), format="JPEG", quality=95)


def generate_priya_pt_invoice_png(out_path: Path) -> None:
    img = Image.new("RGB", (1200, 900), "#FFFDF7")
    draw = ImageDraw.Draw(img)

    title_font = _load_font(28)
    header_font = _load_font(22)
    body_font = _load_font(20)
    hand_font = _load_font(22, italic=True)
    small_font = _load_font(16)

    draw.rectangle([40, 35, 1160, 125], fill="#1E3A5F")
    draw.text((65, 50), "POWAI REHAB & PHYSICAL THERAPY CLINIC (SYNTHETIC FIXTURE)", fill="#FFFFFF", font=title_font)
    draw.text((65, 90), "Outpatient Physiotherapy Invoice  |  Invoice #: PT-2026-1094  |  Date: 2026-11-20", fill="#E0F2FE", font=small_font)

    draw.text((60, 155), "Patient Name: Priya Sen", fill="#0F172A", font=header_font)
    draw.text((60, 192), "Condition: Chronic Back Pain (Completed Physical Therapy Sessions)", fill="#334155", font=body_font)
    draw.text((60, 226), "Payment Status: UNPAID — Balance Due", fill="#B91C1C", font=header_font)

    draw.rectangle([60, 280, 1140, 410], fill="#FFFFFF", outline="#64748B", width=2)
    draw.text((80, 298), "Service Description (Completed Sessions)", fill="#0F172A", font=header_font)
    draw.text((860, 298), "Amount", fill="#0F172A", font=header_font)
    draw.line([60, 338, 1140, 338], fill="#94A3B8", width=1)
    draw.text((80, 358), "Physical Therapy Sessions for Chronic Back Pain (10 visits)", fill="#1E293B", font=body_font)
    draw.text((860, 358), "INR 30,000", fill="#0F172A", font=header_font)

    # Simulated handwritten clinical notes box
    draw.rectangle([60, 450, 1140, 670], fill="#FEF9C3", outline="#CA8A04", width=2)
    draw.text((80, 470), "Handwritten Clinic Notes:", fill="#713F12", font=header_font)
    draw.text((80, 515), "- Initial PT eval + lumbar mobility assessment completed.", fill="#1E3A8A", font=hand_font)
    draw.text((80, 555), "- Therapeutic exercises & core stabilization x 10 sessions.", fill="#1E3A8A", font=hand_font)
    draw.text((80, 595), "- ICD-10 / CPT codes not listed on invoice. Unpaid INR 30,000.", fill="#1E3A8A", font=hand_font)

    draw.rectangle([60, 700, 1140, 770], fill="#F1F5F9", outline="#334155", width=2)
    draw.text((80, 722), "Total Unpaid Invoice Amount:", fill="#0F172A", font=header_font)
    draw.text((860, 722), "INR 30,000", fill="#B91C1C", font=header_font)

    draw.text((60, 815), "[SYNTHETIC TEST FIXTURE — Intentionally omits CPT/ICD-10 codes for agent verification]", fill="#64748B", font=small_font)
    img.save(str(out_path), format="PNG")


def generate_user_query_txt(out_path: Path) -> None:
    content = (
        "[SYNTHETIC TEST FIXTURE — HOUSEHOLD COORDINATION REQUEST]\n\n"
        "Hello DuCO-Agent,\n\n"
        "My husband Aarav Sen and I (Priya Sen) live in Mumbai and both have corporate health insurance "
        "policies through our employers (Insurance Plan A with Insurer 1 where Priya is primary policyholder "
        "and Aarav is dependent; Insurance Plan B with Insurer 2 where Aarav is primary policyholder and Priya is dependent).\n\n"
        "We need help coordinating dual coverage for two medical events:\n"
        "1. Aarav has an upcoming ACL reconstruction and medial meniscectomy surgery (estimated Rs. 4,50,000) "
        "following his knee MRI. Please determine primary and secondary insurers, check pre-authorization "
        "requirements, generate separate pre-authorization letters for both insurers, and minimize our valid out-of-pocket costs.\n"
        "2. Priya recently completed physical therapy sessions for chronic back pain and has an unpaid invoice of Rs. 30,000 "
        "without CPT or ICD-10 codes listed. Please review the clinic invoice, flag any missing coding/clinical details, "
        "prepare claim-supporting documentation, and explain our complete financial outcome.\n"
    )
    out_path.write_text(content, encoding="utf-8")


def generate_all_fixtures() -> dict[str, Path]:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    mri_path = FIXTURES_DIR / "aarav_mri_report.pdf"
    est_path = FIXTURES_DIR / "surgeon_estimate.jpg"
    pt_path = FIXTURES_DIR / "priya_pt_invoice.png"
    query_path = FIXTURES_DIR / "user_query.txt"

    generate_aarav_mri_pdf(mri_path)
    generate_surgeon_estimate_jpg(est_path)
    generate_priya_pt_invoice_png(pt_path)
    generate_user_query_txt(query_path)
    return {
        "aarav_mri_report.pdf": mri_path,
        "surgeon_estimate.jpg": est_path,
        "priya_pt_invoice.png": pt_path,
        "user_query.txt": query_path,
    }


if __name__ == "__main__":
    paths = generate_all_fixtures()
    for name, p in paths.items():
        print(f"Generated {name}: {p} ({p.stat().st_size} bytes)")
