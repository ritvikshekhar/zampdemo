"""
Procurement Database Interface for AP Automation Engine.
Handles vendor registry, purchase orders, duplicate detection, and PO balance tracking.
"""

import json
import os
import copy
from typing import Dict, Any, List, Optional
from difflib import SequenceMatcher

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "procurement_db.json")
RUN_HISTORY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "run_history.json")

class ProcurementDB:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._initial_state: Optional[Dict[str, Any]] = None
        self._data: Dict[str, Any] = {}
        self.load()

    def load(self):
        with open(self.db_path, "r", encoding="utf-8") as f:
            self._data = json.load(f)
        if self._initial_state is None:
            self._initial_state = copy.deepcopy(self._data)

    def save(self):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)

    def reset_to_initial(self):
        """Resets the mock ERP to the fresh pristine state for predictable live demos."""
        if self._initial_state:
            self._data = copy.deepcopy(self._initial_state)
            self.save()
        return True

    @property
    def config(self) -> Dict[str, Any]:
        return self._data.get("config", {})

    @property
    def vendors(self) -> List[Dict[str, Any]]:
        return self._data.get("vendors", [])

    @property
    def purchase_orders(self) -> List[Dict[str, Any]]:
        return self._data.get("purchase_orders", [])

    @property
    def paid_invoices(self) -> List[Dict[str, Any]]:
        return self._data.get("paid_invoices", [])

    def find_vendor(self, vendor_str: Optional[str], tax_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Matches a vendor by Tax ID, exact name, alias, or fuzzy string similarity."""
        if not vendor_str and not tax_id:
            return None

        # 1. Exact Tax ID Match
        if tax_id:
            cleaned_tax = tax_id.strip().upper().replace(" ", "")
            for v in self.vendors:
                if v.get("tax_id", "").strip().upper().replace(" ", "") == cleaned_tax:
                    return v

        if not vendor_str:
            return None

        v_clean = vendor_str.strip().lower()

        # 2. Exact or Alias Match
        for v in self.vendors:
            if v["name"].lower() == v_clean:
                return v
            for alias in v.get("aliases", []):
                if alias.lower() == v_clean or alias.lower() in v_clean or v_clean in alias.lower():
                    return v

        # 3. Fuzzy Match with threshold > 0.72
        best_match = None
        highest_ratio = 0.0
        for v in self.vendors:
            ratio = SequenceMatcher(None, v_clean, v["name"].lower()).ratio()
            for alias in v.get("aliases", []):
                alias_ratio = SequenceMatcher(None, v_clean, alias.lower()).ratio()
                if alias_ratio > ratio:
                    ratio = alias_ratio
            if ratio > highest_ratio:
                highest_ratio = ratio
                best_match = v

        if highest_ratio >= 0.72:
            return best_match

        return None

    def find_po(self, po_number: Optional[str], vendor_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Finds a PO by explicit number, or searches active open POs for a given vendor."""
        if po_number:
            po_clean = po_number.strip().upper().replace(" ", "")
            for po in self.purchase_orders:
                if po["po_number"].upper().replace(" ", "") == po_clean:
                    return po

        # Fallback: if PO was implied or omitted, check if vendor has an open PO
        if vendor_id:
            vendor_pos = [po for po in self.purchase_orders if po["vendor_id"] == vendor_id and po["status"] in ("OPEN", "PARTIALLY_BILLED")]
            if len(vendor_pos) == 1:
                return vendor_pos[0]

        return None

    def check_duplicate(self, invoice_number: Optional[str], vendor_id: Optional[str], total_amount: float, line_item_summary: str) -> Optional[Dict[str, Any]]:
        """
        Detects duplicate billing:
        1. Exact duplicate invoice number from same vendor.
        2. Content fingerprint match (same vendor + exact amount + matching line items).
        """
        for paid in self.paid_invoices:
            # Same invoice number and same vendor
            if invoice_number and paid.get("invoice_number", "").upper() == invoice_number.strip().upper():
                if paid.get("vendor_id") == vendor_id:
                    return {
                        "type": "EXACT_INVOICE_NUMBER_DUPLICATE",
                        "existing_invoice": paid,
                        "details": f"Invoice '{invoice_number}' was already paid on {paid.get('paid_date')} for ${paid.get('amount'):,.2f}."
                    }

            # Content fingerprint match (possible duplicate with disguised invoice number)
            if vendor_id and paid.get("vendor_id") == vendor_id:
                if abs(paid.get("amount", 0.0) - total_amount) < 0.01:
                    fingerprint = paid.get("fingerprint", "")
                    if line_item_summary and line_item_summary.lower() in fingerprint.lower():
                        return {
                            "type": "SUSPECTED_DUPLICATE_FINGERPRINT",
                            "existing_invoice": paid,
                            "details": f"Potential duplicate submission: identical billing amount (${total_amount:,.2f}) and line items to paid invoice '{paid.get('invoice_number')}'."
                        }

        return None

    def record_decision(self, invoice_number: str, po_number: Optional[str], vendor_id: Optional[str],
                        vendor_name: str, amount: float, decision: str, line_item_summary: str = ""):
        """If approved, deducts from PO remaining balance and records in history."""
        if decision == "APPROVED" and po_number:
            for po in self.purchase_orders:
                if po["po_number"] == po_number:
                    po["remaining_balance"] = max(0.0, po["remaining_balance"] - amount)
                    if po["remaining_balance"] <= 0.05:
                        po["status"] = "FULFILLED"
                    else:
                        po["status"] = "PARTIALLY_BILLED"
                    break

            # Add to paid invoices
            self._data["paid_invoices"].append({
                "invoice_number": invoice_number,
                "vendor_id": vendor_id,
                "vendor_name": vendor_name,
                "po_number": po_number,
                "amount": amount,
                "paid_date": "2026-11-29",
                "status": "PAID",
                "fingerprint": f"{vendor_name}|{amount:.2f}|{line_item_summary}"
            })
            self.save()

    def create_po(self, po_number: str, vendor_name: str, line_items: list, tax_id: Optional[str] = None) -> Dict[str, Any]:
        """Creates and registers a new Purchase Order in the ERP."""
        vendor = self.find_vendor(vendor_name, tax_id)
        if not vendor:
            vendor_id = f"VEND-{len(self.vendors) + 1:03d}"
            vendor = {
                "id": vendor_id,
                "name": vendor_name.strip(),
                "aliases": [vendor_name.strip()],
                "tax_id": tax_id.strip() if tax_id else f"US-9{len(self.vendors)}821039",
                "status": "APPROVED",
                "payment_terms": "Net 30",
                "email": f"billing@{vendor_name.strip().lower().replace(' ', '')}.com"
            }
            self._data["vendors"].append(vendor)

        total_amount = sum(
            float(it.get("total_price", float(it.get("quantity", 1)) * float(it.get("unit_price", 0.0))))
            for it in line_items
        )

        clean_po_num = po_number.strip().upper()
        # Remove any existing with same number
        self._data["purchase_orders"] = [p for p in self._data["purchase_orders"] if p["po_number"] != clean_po_num]

        po = {
            "po_number": clean_po_num,
            "vendor_id": vendor["id"],
            "vendor_name": vendor["name"],
            "issue_date": "2026-11-29",
            "status": "OPEN",
            "currency": "USD",
            "total_amount": round(total_amount, 2),
            "remaining_balance": round(total_amount, 2),
            "line_items": [
                {
                    "item_id": f"ITEM-{clean_po_num}-{i+1}",
                    "description": it.get("description", "Item").strip(),
                    "quantity": int(it.get("quantity", 1)),
                    "unit_price": round(float(it.get("unit_price", 0.0)), 2),
                    "total_price": round(int(it.get("quantity", 1)) * float(it.get("unit_price", 0.0)), 2),
                    "billed_quantity": 0
                }
                for i, it in enumerate(line_items)
            ]
        }
        self._data["purchase_orders"].insert(0, po)
        self.save()
        return po



class RunHistoryStore:
    def __init__(self, history_path: str = RUN_HISTORY_PATH):
        self.history_path = history_path
        self._runs: List[Dict[str, Any]] = []
        self.load()

    def load(self):
        if os.path.exists(self.history_path):
            try:
                with open(self.history_path, "r", encoding="utf-8") as f:
                    self._runs = json.load(f)
            except Exception:
                self._runs = []
        else:
            self._runs = []

    def save(self):
        with open(self.history_path, "w", encoding="utf-8") as f:
            json.dump(self._runs, f, indent=2)

    def add_run(self, run_result: Dict[str, Any]):
        self._runs.insert(0, run_result)
        # Keep latest 50 runs
        self._runs = self._runs[:50]
        self.save()

    def get_runs(self) -> List[Dict[str, Any]]:
        return self._runs

    def clear(self):
        self._runs = []
        self.save()
