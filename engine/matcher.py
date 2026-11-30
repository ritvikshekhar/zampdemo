"""
Procurement Matcher & Cross-Referencer.
Reconciles invoice entities against the Procurement ERP database.
"""

from typing import Dict, Any, List, Optional, Tuple
from difflib import SequenceMatcher
from .db import ProcurementDB

class ProcurementMatcher:
    def __init__(self, db: ProcurementDB):
        self.db = db

    def match_vendor(self, extracted: Dict[str, Any]) -> Dict[str, Any]:
        """
        Matches vendor from extracted invoice data.
        Returns match status, vendor record, and audit reasoning.
        """
        raw_name = extracted.get("vendor_name")
        tax_id = extracted.get("vendor_tax_id")
        raw_text = extracted.get("raw_text", "")

        matched = self.db.find_vendor(raw_name, tax_id)

        # Fallback: if raw_name was noisy or unapproved, scan full text for any registered vendor or Tax ID
        if not matched and raw_text:
            cleaned_full = raw_text.upper().replace(" ", "")
            for v in self.db.vendors:
                v_tax = (v.get("tax_id") or "").upper().replace(" ", "")
                if v_tax and len(v_tax) >= 5 and v_tax in cleaned_full:
                    matched = v
                    extracted["vendor_name"] = v["name"]
                    extracted["vendor_tax_id"] = v.get("tax_id")
                    break
                
                v_name_clean = v["name"].upper().replace(" ", "")
                if v_name_clean and len(v_name_clean) >= 4 and v_name_clean in cleaned_full:
                    matched = v
                    extracted["vendor_name"] = v["name"]
                    if v.get("tax_id"):
                        extracted["vendor_tax_id"] = v.get("tax_id")
                    break
                
                for alias in v.get("aliases", []):
                    alias_clean = alias.upper().replace(" ", "")
                    if alias_clean and len(alias_clean) >= 4 and alias_clean in cleaned_full:
                        matched = v
                        extracted["vendor_name"] = v["name"]
                        if v.get("tax_id"):
                            extracted["vendor_tax_id"] = v.get("tax_id")
                        break
                if matched:
                    break

        if not matched:
            return {
                "matched": False,
                "status": "UNAPPROVED_VENDOR",
                "vendor_record": None,
                "confidence": 0.0,
                "notes": f"Vendor '{raw_name}' (Tax ID: {tax_id or 'N/A'}) could not be found in the Approved Vendor List."
            }

        # Check if matched by alias or exact
        is_exact = matched["name"].lower() == (raw_name or "").lower().strip()
        confidence = 1.0 if is_exact or (tax_id and matched.get("tax_id") == tax_id) else 0.88

        alias_note = ""
        if not is_exact:
            alias_note = f"Resolved vendor alias '{raw_name}' to registered legal entity '{matched['name']}'."

        return {
            "matched": True,
            "status": matched.get("status", "APPROVED"),
            "vendor_record": matched,
            "confidence": confidence,
            "notes": alias_note or f"Vendor verified: '{matched['name']}' (Tax ID: {matched.get('tax_id')})."
        }

    def match_po(self, extracted: Dict[str, Any], vendor_record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Locates the matching Purchase Order:
        1. By explicit PO number extracted from invoice.
        2. By implied open PO for the matched vendor (matching line items/amounts).
        """
        explicit_po = extracted.get("po_reference")
        vendor_id = vendor_record["id"] if vendor_record else None

        # 1. Try explicit PO number lookup
        po = self.db.find_po(explicit_po)

        if po:
            return {
                "matched": True,
                "method": "EXPLICIT_PO_NUMBER",
                "po_record": po,
                "confidence": 1.0,
                "notes": f"Matched explicit Purchase Order '{po['po_number']}'."
            }

        # 2. Try implied PO lookup based on vendor & line item correlation
        if vendor_id:
            candidate_pos = [p for p in self.db.purchase_orders if p["vendor_id"] == vendor_id and p["status"] in ("OPEN", "PARTIALLY_BILLED")]

            # If only 1 open PO exists for this vendor
            if len(candidate_pos) == 1:
                inferred_po = candidate_pos[0]
                return {
                    "matched": True,
                    "method": "INFERRED_VENDOR_OPEN_PO",
                    "po_record": inferred_po,
                    "confidence": 0.85,
                    "notes": f"Invoice omitted explicit PO. Successfully matched to active PO '{inferred_po['po_number']}' for vendor '{vendor_record['name']}'."
                }

            # If multiple open POs, check line items
            inv_items = extracted.get("line_items", [])
            for c_po in candidate_pos:
                for c_line in c_po.get("line_items", []):
                    for inv_line in inv_items:
                        sim = SequenceMatcher(None, c_line["description"].lower(), inv_line["description"].lower()).ratio()
                        if sim > 0.6:
                            return {
                                "matched": True,
                                "method": "INFERRED_LINE_ITEM_CORRELATION",
                                "po_record": c_po,
                                "confidence": 0.90,
                                "notes": f"Implied PO match: Correlated item '{inv_line['description']}' to PO '{c_po['po_number']}' line item."
                            }

        return {
            "matched": False,
            "method": "NONE",
            "po_record": None,
            "confidence": 0.0,
            "notes": f"No matching Purchase Order found for reference '{explicit_po or 'None'}'. Requires manual procurement reconciliation."
        }

    def match_line_items(self, inv_items: List[Dict[str, Any]], po_record: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Performs 3-way line item reconciliation between Invoice line items and PO line items.
        """
        if not po_record or not po_record.get("line_items"):
            return [{
                "invoice_item": item,
                "matched_po_item": None,
                "match_type": "NO_PO_LINE",
                "qty_diff": 0,
                "unit_price_diff": 0.0,
                "unit_price_pct_diff": 0.0,
                "amount_diff": 0.0,
                "notes": "No corresponding PO line available for verification."
            } for item in inv_items]

        po_items = po_record["line_items"]
        reconciled = []

        for item in inv_items:
            best_po_line = None
            highest_sim = 0.0

            for po_line in po_items:
                sim = SequenceMatcher(None, item["description"].lower(), po_line["description"].lower()).ratio()
                if sim > highest_sim:
                    highest_sim = sim
                    best_po_line = po_line

            if best_po_line and highest_sim >= 0.50:
                qty_diff = item["quantity"] - (best_po_line["quantity"] - best_po_line.get("billed_quantity", 0))
                expected_unit_price = best_po_line["unit_price"]
                actual_unit_price = item["unit_price"]
                price_diff = actual_unit_price - expected_unit_price
                price_pct_diff = (price_diff / expected_unit_price * 100.0) if expected_unit_price > 0 else 0.0
                amt_diff = item["total_price"] - (best_po_line["unit_price"] * item["quantity"])

                status = "EXACT_MATCH" if abs(price_diff) < 0.01 and qty_diff <= 0 else "VARIANCE_DETECTED"

                reconciled.append({
                    "invoice_item": item,
                    "matched_po_item": best_po_line,
                    "match_type": status,
                    "similarity": round(highest_sim, 2),
                    "qty_billed": item["quantity"],
                    "qty_ordered": best_po_line["quantity"],
                    "unit_price_billed": actual_unit_price,
                    "unit_price_contracted": expected_unit_price,
                    "unit_price_diff": round(price_diff, 2),
                    "unit_price_pct_diff": round(price_pct_diff, 2),
                    "amount_billed": item["total_price"],
                    "amount_contracted": round(best_po_line["unit_price"] * item["quantity"], 2),
                    "amount_diff": round(amt_diff, 2)
                })
            else:
                reconciled.append({
                    "invoice_item": item,
                    "matched_po_item": None,
                    "match_type": "UNMATCHED_LINE_ITEM",
                    "similarity": 0.0,
                    "qty_billed": item["quantity"],
                    "qty_ordered": 0,
                    "unit_price_billed": item["unit_price"],
                    "unit_price_contracted": 0.0,
                    "unit_price_diff": item["unit_price"],
                    "unit_price_pct_diff": 100.0,
                    "amount_billed": item["total_price"],
                    "amount_contracted": 0.0,
                    "amount_diff": item["total_price"]
                })

        return reconciled
