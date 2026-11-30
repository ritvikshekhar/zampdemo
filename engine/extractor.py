"""
Multi-modal PDF Extractor for Invoices.
Extracts header fields, vendor metadata, line items, and financial totals from PDF documents.
"""

import re
import os
from typing import Dict, Any, List, Optional
import pymupdf

class InvoiceExtractor:
    def __init__(self):
        pass

    def extract_from_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """
        Parses an invoice PDF, extracting:
        - raw text
        - vendor details (name, tax_id, address)
        - invoice metadata (invoice_number, date, due_date, po_reference)
        - line items (description, quantity, unit_price, total_amount)
        - financial totals (subtotal, tax, extra_fees, total_due)
        """
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not found at {pdf_path}")

        doc = pymupdf.open(pdf_path)
        full_text = ""
        pages_text = []

        for page in doc:
            p_text = page.get_text()
            # If page has no digital text layer (scanned paper / photo), invoke Vision OCR
            if not p_text.strip():
                try:
                    tp = page.get_textpage_ocr(language="eng", full=True)
                    p_text = page.get_text("text", textpage=tp)
                except Exception:
                    p_text = ""
            pages_text.append(p_text)
            full_text += p_text + "\n"

        doc.close()

        # Parse extracted fields
        parsed_data = self._parse_text(full_text)
        parsed_data["page_count"] = len(pages_text)
        parsed_data["filename"] = os.path.basename(pdf_path)

        return parsed_data

    def _parse_text(self, text: str) -> Dict[str, Any]:
        if not text.strip():
            return {
                "invoice_number": None,
                "invoice_date": None,
                "due_date": None,
                "po_reference": None,
                "vendor_name": "Scanned Document (Image Only)",
                "vendor_tax_id": None,
                "subtotal": 0.0,
                "tax": 0.0,
                "extra_fee_label": None,
                "extra_fee_amount": 0.0,
                "total_due": 0.0,
                "line_items": [],
                "raw_text": "",
                "is_scanned_image": True
            }

        lines = [line.strip() for line in text.split("\n") if line.strip()]

        # 1. Invoice Number
        inv_num_match = re.search(r'Invoice\s*(?:#|No\.?|Number)?:\s*([A-Za-z0-9\-_/]+)', text, re.IGNORECASE)
        invoice_number = inv_num_match.group(1).strip() if inv_num_match else None

        # 2. Invoice Date & Due Date
        date_match = re.search(r'\b(?:Dated?|Date):\s*([0-9]{1,4}[-/ ][A-Za-z0-9]{2,4}[-/ ][0-9]{2,4})', text, re.IGNORECASE)
        if not date_match:
            date_match = re.search(r'\bDate:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})', text, re.IGNORECASE)
        invoice_date = date_match.group(1).strip() if date_match else None

        due_date_match = re.search(r'Payment\s+Due:\s*([0-9]{1,4}[-/ ][A-Za-z0-9]{2,4}[-/ ][0-9]{2,4})', text, re.IGNORECASE)
        due_date = due_date_match.group(1).strip() if due_date_match else None

        # 3. PO Reference
        po_match = re.search(r'PO\s+Reference:\s*([A-Za-z0-9\-_/ ]+)', text, re.IGNORECASE)
        po_reference = None
        if po_match:
            raw_po = po_match.group(1).strip()
            explicit_po = re.search(r'(PO-[0-9]{4}-[0-9]+)', raw_po, re.IGNORECASE)
            if explicit_po:
                po_reference = explicit_po.group(1).upper()
            else:
                po_reference = raw_po

        # 4. Tax ID / EIN / GSTIN
        tax_id_match = re.search(r'(?:Tax\s*ID(?:\s*/\s*EIN)?|GSTIN(?:\s*/\s*UIN)?):\s*([A-Za-z0-9\-]+)', text, re.IGNORECASE)
        tax_id = tax_id_match.group(1).strip() if tax_id_match else None

        # 5. Vendor Name
        vendor_name = None
        if len(lines) > 0:
            vendor_name = lines[0]
            if vendor_name.upper() in ("INVOICE", "TAX INVOICE", "BILL TO:", "DESCRIPTION"):
                vendor_name = lines[1] if len(lines) > 1 else "Unknown Vendor"

        # 6. Financial Totals
        total_match = re.search(r'(?:Total\s+Due|Total\s+Amount|Grand\s+Total|Total)\s*:\s*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
        if total_match:
            total_due = float(total_match.group(1).replace(",", ""))
        else:
            amounts = re.findall(r'\$?([0-9,]+\.[0-9]{2})', text)
            if amounts:
                clean_amts = [float(a.replace(",", "")) for a in amounts]
                total_due = max(clean_amts) if clean_amts else 0.0
            else:
                total_due = 0.0

        subtotal_match = re.search(r'Subtotal:\s*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
        subtotal = float(subtotal_match.group(1).replace(",", "")) if subtotal_match else total_due

        tax_match = re.search(r'(?:Output\s+CGST|Tax\s*(?:\([^)]+\))?):\s*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
        tax = float(tax_match.group(1).replace(",", "")) if tax_match else 0.0

        extra_fee_amount = 0.0
        extra_fee_label = None
        fee_match = re.search(r'(Fuel & Logistics Surcharge|Shipping|Handling|Freight):\s*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
        if fee_match:
            extra_fee_label = fee_match.group(1).strip()
            extra_fee_amount = float(fee_match.group(2).replace(",", ""))

        # 7. Line Items Extraction
        line_items = self._extract_line_items(lines, text)

        return {
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "due_date": due_date,
            "po_reference": po_reference,
            "vendor_name": vendor_name,
            "vendor_tax_id": tax_id,
            "subtotal": subtotal,
            "tax": tax,
            "extra_fee_label": extra_fee_label,
            "extra_fee_amount": extra_fee_amount,
            "total_due": total_due,
            "line_items": line_items,
            "raw_text": text
        }

    def _extract_line_items(self, lines: List[str], raw_text: str) -> List[Dict[str, Any]]:
        items = []

        # Find header index
        header_pattern = ["DESCRIPTION", "QTY", "UNIT PRICE", "AMOUNT"]
        header_idx = -1
        for i, line in enumerate(lines):
            if "DESCRIPTION" in line.upper():
                header_idx = i
                break

        if header_idx != -1:
            # Look ahead for table rows until Subtotal or notes
            curr = header_idx + 1
            # Skip subsequent column headers if listed line-by-line
            while curr < len(lines) and lines[curr].upper() in ("QTY", "UNIT PRICE", "AMOUNT"):
                curr += 1

            while curr < len(lines):
                line = lines[curr]
                if any(k in line.lower() for k in ["subtotal", "total due", "thank you", "remit payment"]):
                    break

                # Check if line contains a description and next tokens are qty, price, amount
                # Or check if line itself has amount
                desc = line
                qty = 1
                unit_price = 0.0
                total_amt = 0.0

                # Look forward for qty, unit price, and total amount
                forward_lines = lines[curr+1:curr+6]
                found_tokens = []
                for fl in forward_lines:
                    if re.match(r'^\$?[0-9,]+\.[0-9]{2}$', fl) or re.match(r'^[0-9]+$', fl):
                        found_tokens.append(fl)
                    elif any(k in fl.lower() for k in ["subtotal", "total due", "thank you"]):
                        break

                if len(found_tokens) >= 3:
                    try:
                        qty = int(found_tokens[0])
                        unit_price = float(found_tokens[1].replace("$", "").replace(",", ""))
                        total_amt = float(found_tokens[2].replace("$", "").replace(",", ""))
                        items.append({
                            "description": desc,
                            "quantity": qty,
                            "unit_price": unit_price,
                            "total_price": total_amt
                        })
                        curr += 1 + len(found_tokens)
                        continue
                    except Exception:
                        pass

                curr += 1

        # Fallback if table structure had alternate spacing
        if not items:
            row_matches = re.findall(r'([A-Za-z0-9 \(\)\-_]+)\n([0-9]+)\n\$?([0-9,]+\.[0-9]{2})\n\$?([0-9,]+\.[0-9]{2})', raw_text)
            for m in row_matches:
                desc = m[0].strip()
                if desc.upper() not in ("DESCRIPTION", "QTY", "UNIT PRICE"):
                    items.append({
                        "description": desc,
                        "quantity": int(m[1]),
                        "unit_price": float(m[2].replace(",", "")),
                        "total_price": float(m[3].replace(",", ""))
                    })

        return items
