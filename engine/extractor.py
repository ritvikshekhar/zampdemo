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
        inv_num_match = re.search(r'(?:Invoice\s*(?:#|No\.?|Number)|Inv\s*No\.?|Invoice\s*:)\s*[:.\s]*\n?\s*([A-Za-z0-9\-_/]+)', text, re.IGNORECASE)
        invoice_number = None
        if inv_num_match:
            candidate = inv_num_match.group(1).strip()
            # Avoid matching headers like "Dated" or "Valid" if on same line
            if candidate.lower() not in ("dated", "date", "supplier", "delivery", "valid", "original"):
                invoice_number = candidate
        
        # Fallback for slash-format invoice numbers (e.g. RJ/2017-18/103)
        if not invoice_number:
            slash_inv = re.search(r'\b([A-Za-z0-9\-_]{2,}\s*/\s*[0-9]{4}\s*-\s*[0-9]{2}\s*/\s*[0-9]+)\b', text)
            if slash_inv:
                invoice_number = slash_inv.group(1).replace(" ", "").strip()

        # 2. Invoice Date & Due Date
        date_match = re.search(r'\b(?:Dated?|Date)\s*[:.\s]*\n?\s*([0-9]{1,4}[-/ ][A-Za-z0-9]{2,4}[-/ ][0-9]{2,4})', text, re.IGNORECASE)
        if not date_match:
            date_match = re.search(r'\bDate\s*[:.\s]*\n?\s*([0-9]{4}-[0-9]{2}-[0-9]{2})', text, re.IGNORECASE)
        if not date_match:
            # Fallback for standard date stamps like 25-Sep-2017
            date_match = re.search(r'\b([0-9]{1,2}-[A-Za-z]{3}-[0-9]{2,4})\b', text)
        invoice_date = date_match.group(1).strip() if date_match else None

        due_date_match = re.search(r'(?:Payment\s+Due|Due\s+Date)\s*[:.\s]*\n?\s*([0-9]{1,4}[-/ ][A-Za-z0-9]{2,4}[-/ ][0-9]{2,4})', text, re.IGNORECASE)
        due_date = due_date_match.group(1).strip() if due_date_match else None

        # 3. PO Reference
        po_match = re.search(r'(?:PO\s+Reference|Buyer\'s\s+Order\s+No\.?|Order\s*No\.?)\s*[:.\s]*\n?\s*([A-Za-z0-9\-_/ ]+)', text, re.IGNORECASE)
        po_reference = None
        if po_match:
            raw_po = po_match.group(1).strip()
            explicit_po = re.search(r'(PO-[0-9]{4}-[0-9]+)', raw_po, re.IGNORECASE)
            if explicit_po:
                po_reference = explicit_po.group(1).upper()
            else:
                po_reference = raw_po

        # 4. Tax ID / EIN / GSTIN
        tax_id_match = re.search(r'(?:GSTIN(?:\s*/\s*UIN)?|Tax\s*ID(?:\s*/\s*EIN)?)\s*[:.\s]*([A-Za-z0-9\-]+)', text, re.IGNORECASE)
        tax_id = tax_id_match.group(1).strip() if tax_id_match else None

        # 5. Vendor Name
        NOISE_WORDS = [
            "TAXINVOICE", "INVOICE", "ORIGINAL", "RECIPIENT", "TRANSPORTER",
            "SUPPLIER", "BILLTO", "SHIPTO", "DESCRIPTION", "PFMS", "ENEEMCEE",
            "DELIVERYNOTE", "BUYER", "VALIDFOR", "DUPLICATE", "TRIPLICATE"
        ]
        
        vendor_name = None
        # Clean up lines and search top 20 lines for best vendor candidate
        candidate_lines = []
        for line in lines[:25]:
            cleaned = line.strip()
            cleaned_upper_no_space = cleaned.upper().replace(" ", "")
            # Check if not noise, not pure numbers/punctuation
            if (len(cleaned) >= 3 and 
                not any(w in cleaned_upper_no_space for w in NOISE_WORDS) and
                not re.match(r'^[0-9\-\./ ]+$', cleaned)):
                candidate_lines.append(cleaned)

        if candidate_lines:
            # Check if any candidate has company keywords like DOT COM, INC, LLC, LTD, CORP
            for cand in candidate_lines:
                cand_upper = cand.upper()
                if any(kw in cand_upper for kw in ["DOT COM", "INC", "LLC", "LTD", "CORP", "SOLUTIONS", "TECHNOLOGIES", "ENTERPRISES", "SYSTEMS"]):
                    vendor_name = cand
                    break
            
            # If still None, look for line preceding address cues (NEAR, BEHIND, ROAD, STREET, GSTIN)
            if not vendor_name:
                for idx, line in enumerate(lines[:15]):
                    if any(cue in line.upper() for cue in ["NEAR ", "BEHIND ", "ROAD", "STREET", "GSTIN"]):
                        # The vendor is likely the candidate right above it
                        prev_idx = idx - 1
                        while prev_idx >= 0:
                            prev_line = lines[prev_idx].strip()
                            prev_no_space = prev_line.upper().replace(" ", "")
                            if not any(w in prev_no_space for w in NOISE_WORDS) and len(prev_line) > 2:
                                vendor_name = prev_line
                                break
                            prev_idx -= 1
                        if vendor_name:
                            break
            
            # Fallback to first non-ignored candidate
            if not vendor_name and candidate_lines:
                vendor_name = candidate_lines[0]

        if not vendor_name:
            vendor_name = "Unknown Vendor"

        # 6. Financial Totals
        total_match = re.search(r'(?:Total\s+Due|Total\s+Amount|Grand\s+Total|Total)\s*[:.\s]*\$?([0-9,]+(?:\.[0-9]{2})?)', text, re.IGNORECASE)
        if total_match:
            total_due = float(total_match.group(1).replace(",", ""))
        else:
            # Match currency numbers with commas (e.g. 2,88,534.00 or 2,88,534 or 55,000)
            amounts = re.findall(r'\b([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.[0-9]{2})?)\b', text)
            if not amounts:
                amounts = re.findall(r'\b([0-9,]+\.[0-9]{2})\b', text)
            if amounts:
                clean_amts = [float(a.replace(",", "")) for a in amounts if float(a.replace(",", "")) < 100000000]
                total_due = max(clean_amts) if clean_amts else 0.0
            else:
                total_due = 0.0

        subtotal_match = re.search(r'Subtotal\s*[:.\s]*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
        subtotal = float(subtotal_match.group(1).replace(",", "")) if subtotal_match else total_due

        tax_match = re.search(r'(?:Output\s+CGST|Tax\s*(?:\([^)]+\))?)\s*[:.\s]*\$?([0-9,]+\.[0-9]{2})', text, re.IGNORECASE)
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

        # Match single-line table rows (e.g. "1 PROMETHEAN ACTIVE BOARD 18 % 1 PCS 55,000.00 PCS 55,000.00")
        if not items:
            gst_row_pat = r'^(?:[0-9]+\s+)?([A-Za-z0-9 \(\)\-_/]+?)\s+(?:[0-9]+(?:\.[0-9]+)?\s*%\s+)?([0-9]+)\s*(?:PCS|NOS|SET|JOB|UNITS|EA)?\s+\$?([0-9,]+\.[0-9]{2})\s*(?:PCS|NOS|SET|JOB)?\s*\$?([0-9,]+\.[0-9]{2})$'
            for line in lines:
                m = re.search(gst_row_pat, line.strip(), re.IGNORECASE)
                if m:
                    desc = m.group(1).strip()
                    if desc.upper() not in ("DESCRIPTION", "QTY", "UNIT PRICE", "AMOUNT", "RATE"):
                        try:
                            items.append({
                                "description": desc,
                                "quantity": int(m.group(2)),
                                "unit_price": float(m.group(3).replace(",", "")),
                                "total_price": float(m.group(4).replace(",", ""))
                            })
                        except Exception:
                            pass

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
