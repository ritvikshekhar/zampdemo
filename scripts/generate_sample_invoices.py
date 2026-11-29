"""
Generates realistic sample PDF invoices representing Happy Path and Edge Cases for the Zamp Case Study.
Uses ReportLab to build authentic corporate invoices with varying formatting, layouts, and data conditions.
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "samples")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def create_invoice_pdf(
    filename: str,
    vendor_name: str,
    vendor_address: str,
    vendor_tax_id: str,
    invoice_num: str,
    invoice_date: str,
    due_date: str,
    po_number: str,
    bill_to: str,
    line_items: list,
    subtotal: float,
    tax: float,
    extra_fee_label: str = None,
    extra_fee_amount: float = 0.0,
    total: float = 0.0,
    notes: str = ""
):
    filepath = os.path.join(OUTPUT_DIR, filename)
    doc = SimpleDocTemplate(filepath, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'InvoiceTitle',
        parent=styles['Heading1'],
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#1E293B'),
        spaceAfter=6
    )
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#475569')
    )
    bold_style = ParagraphStyle(
        'BoldHeader',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#0F172A'),
        fontName='Helvetica-Bold'
    )

    # Top Header: Vendor info on Left, Invoice Details on Right
    vendor_info = [
        Paragraph(f"<b>{vendor_name}</b>", bold_style),
        Paragraph(vendor_address.replace("\n", "<br/>"), header_style),
        Paragraph(f"Tax ID / EIN: {vendor_tax_id}", header_style)
    ]

    inv_details = [
        Paragraph("<b>INVOICE</b>", title_style),
        Paragraph(f"<b>Invoice #:</b> {invoice_num}", bold_style),
        Paragraph(f"<b>Date:</b> {invoice_date}", header_style),
        Paragraph(f"<b>Payment Due:</b> {due_date}", header_style),
        Paragraph(f"<b>PO Reference:</b> {po_number}", bold_style)
    ]

    header_table = Table([[vendor_info, inv_details]], colWidths=[4.0 * inch, 3.2 * inch])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 15))

    # Divider line
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#E2E8F0'), spaceAfter=15))

    # Bill To Section
    bill_to_data = [
        [
            Paragraph("<b>BILL TO:</b>", bold_style),
            Paragraph(f"<b>REMIT PAYMENT TO:</b>", bold_style)
        ],
        [
            Paragraph(bill_to.replace("\n", "<br/>"), header_style),
            Paragraph(f"{vendor_name}<br/>ACH / Wire Transfer Preferred<br/>terms: Net 30", header_style)
        ]
    ]
    bill_table = Table(bill_to_data, colWidths=[4.0 * inch, 3.2 * inch])
    bill_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(bill_table)
    story.append(Spacer(1, 20))

    # Line Items Table
    table_data = [
        [
            Paragraph("<b>DESCRIPTION</b>", bold_style),
            Paragraph("<b>QTY</b>", bold_style),
            Paragraph("<b>UNIT PRICE</b>", bold_style),
            Paragraph("<b>AMOUNT</b>", bold_style)
        ]
    ]

    for item in line_items:
        desc, qty, unit_price, amt = item
        table_data.append([
            Paragraph(desc, header_style),
            Paragraph(str(qty), header_style),
            Paragraph(f"${unit_price:,.2f}", header_style),
            Paragraph(f"${amt:,.2f}", header_style)
        ])

    items_table = Table(table_data, colWidths=[4.2 * inch, 0.8 * inch, 1.1 * inch, 1.1 * inch])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.HexColor('#0F172A')),
        ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('LINEBELOW', (0,0), (-1,0), 1.5, colors.HexColor('#CBD5E1')),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 15))

    # Summary Totals Section (Right-aligned table)
    summary_rows = [
        [Paragraph("Subtotal:", header_style), Paragraph(f"${subtotal:,.2f}", header_style)]
    ]
    if extra_fee_label and extra_fee_amount > 0:
        summary_rows.append([Paragraph(f"{extra_fee_label}:", header_style), Paragraph(f"${extra_fee_amount:,.2f}", header_style)])
    summary_rows.append([Paragraph("Tax (Estimated / Exempt):", header_style), Paragraph(f"${tax:,.2f}", header_style)])
    summary_rows.append([
        Paragraph("<b>Total Due:</b>", bold_style),
        Paragraph(f"<b>${total:,.2f}</b>", ParagraphStyle('GrandTotal', parent=bold_style, fontSize=12, textColor=colors.HexColor('#0284C7')))
    ])

    summary_table = Table(summary_rows, colWidths=[2.2 * inch, 1.3 * inch])
    summary_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LINEABOVE', (0,-1), (-1,-1), 1, colors.HexColor('#0F172A')),
    ]))

    # Wrap summary in two-column table to push it to the right
    outer_summary = Table([[Paragraph(f"<i>{notes}</i>", header_style), summary_table]], colWidths=[3.7 * inch, 3.5 * inch])
    outer_summary.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ALIGN', (1,0), (1,0), 'RIGHT'),
    ]))
    story.append(outer_summary)

    doc.build(story)
    print(f"Generated invoice: {filepath}")


def generate_all_samples():
    bill_to_address = "Acme Technologies Global Inc.\nAttn: Accounts Payable\n100 Innovation Way, Suite 400\nSan Francisco, CA 94107"

    # Case 1: Happy Path (Clean 100% 3-Way Match)
    create_invoice_pdf(
        filename="01_happy_path_clean.pdf",
        vendor_name="CloudScale Solutions LLC",
        vendor_address="500 Cloud Valley Pkwy, Suite 200\nAustin, TX 78701",
        vendor_tax_id="US-948210394",
        invoice_num="INV-CS-10492",
        invoice_date="2026-11-20",
        due_date="2026-12-20",
        po_number="PO-2026-101",
        bill_to=bill_to_address,
        line_items=[
            ("Enterprise Kubernetes Managed Node (Monthly)", 3, 1500.00, 4500.00)
        ],
        subtotal=4500.00,
        tax=0.00,
        total=4500.00,
        notes="Thank you for your business! Net 30 payment terms apply."
    )

    # Case 2: Split PO / Partial Delivery (Only 1 server shipped of 2 on PO-2026-102)
    create_invoice_pdf(
        filename="02_split_po_partial.pdf",
        vendor_name="Apex Hardware & Microelectronics",
        vendor_address="1200 Silicon Ave\nSan Jose, CA 95134",
        vendor_tax_id="US-129384756",
        invoice_num="INV-AH-4401",
        invoice_date="2026-11-22",
        due_date="2026-12-22",
        po_number="PO-2026-102",
        bill_to=bill_to_address,
        line_items=[
            ("Dell PowerEdge R760 Server Rack (Partial Shipment - Batch 1 of 2)", 1, 5000.00, 5000.00)
        ],
        subtotal=5000.00,
        tax=0.00,
        total=5000.00,
        notes="Partial delivery against PO-2026-102. Remaining 1 server and 1 switch to follow in Batch 2."
    )

    # Case 3: Tolerance Warning (Minor freight / tax adjustment within 2% / $25 threshold)
    # PO-2026-103 is $1,250.00. Invoice total is $1,262.50 ($12.50 fuel charge = +1.0% variance)
    create_invoice_pdf(
        filename="03_tolerance_warning.pdf",
        vendor_name="OmniOffice Logistics Inc",
        vendor_address="742 Logistics Blvd\nChicago, IL 60607",
        vendor_tax_id="US-882104921",
        invoice_num="INV-OOL-891",
        invoice_date="2026-11-24",
        due_date="2026-12-09",
        po_number="PO-2026-103",
        bill_to=bill_to_address,
        line_items=[
            ("Ergonomic Mesh Task Chairs (Charcoal)", 5, 250.00, 1250.00)
        ],
        subtotal=1250.00,
        tax=0.00,
        extra_fee_label="Fuel & Logistics Surcharge",
        extra_fee_amount=12.50,
        total=1262.50,
        notes="Freight surcharge adjusted for regional fuel index. Authorized per Master Services Agreement."
    )

    # Case 4: Tolerance Exceeded / Price Hike (Flagged for Review)
    # PO-2026-103 expects $250/chair ($1,250). Vendor billed $295/chair ($1,475) -> +$225 (+18%) hike
    create_invoice_pdf(
        filename="04_tolerance_exceeded_flag.pdf",
        vendor_name="OmniOffice Logistics Inc",
        vendor_address="742 Logistics Blvd\nChicago, IL 60607",
        vendor_tax_id="US-882104921",
        invoice_num="INV-OOL-892",
        invoice_date="2026-11-25",
        due_date="2026-12-10",
        po_number="PO-2026-103",
        bill_to=bill_to_address,
        line_items=[
            ("Ergonomic Mesh Task Chairs (Charcoal) - Price Adjusted", 5, 295.00, 1475.00)
        ],
        subtotal=1475.00,
        tax=0.00,
        total=1475.00,
        notes="Note: Supplier price increase effective Q4. Unit cost raised from $250 to $295."
    )

    # Case 5: Duplicate Invoice Fraud Attempt (Exact match to already paid INV-CS-9901)
    create_invoice_pdf(
        filename="05_duplicate_fraud_reject.pdf",
        vendor_name="CyberShield Security Consulting",
        vendor_address="900 Cyber Way, Suite 100\nReston, VA 20190",
        vendor_tax_id="US-554433221",
        invoice_num="INV-CS-9901",
        invoice_date="2026-11-27",
        due_date="2027-01-11",
        po_number="PO-2026-104",
        bill_to=bill_to_address,
        line_items=[
            ("Q3 Penetration Testing & Threat Assessment", 1, 8000.00, 8000.00)
        ],
        subtotal=8000.00,
        tax=0.00,
        total=8000.00,
        notes="Final billing for Q3 Assessment. Resubmitted for urgent processing."
    )

    # Case 6: Vendor DBA Alias & Implied PO (No PO written on invoice)
    # Vendor name says "Apex Tech Solutions" (alias of Apex Hardware & Microelectronics)
    # PO is missing ("PO Reference: Pending / Verbal Agreement")
    create_invoice_pdf(
        filename="06_vendor_alias_implied_po.pdf",
        vendor_name="Apex Tech Solutions",
        vendor_address="1200 Silicon Ave, Suite B\nSan Jose, CA 95134",
        vendor_tax_id="US-129384756",
        invoice_num="INV-ATS-771",
        invoice_date="2026-11-26",
        due_date="2026-12-26",
        po_number="Pending / Verbal PO",
        bill_to=bill_to_address,
        line_items=[
            ("Cisco Catalyst 9300 48-Port Switch", 1, 2000.00, 2000.00)
        ],
        subtotal=2000.00,
        tax=0.00,
        total=2000.00,
        notes="Hardware fulfillment dispatched as verbal agreement under Master Hardware Agreement."
    )

if __name__ == "__main__":
    generate_all_samples()
