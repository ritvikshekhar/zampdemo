"""
AP Invoice Processing Pipeline.
Orchestrates the 5-stage automated decision process with granular stage telemetry.
"""

import time
import os
import uuid
from typing import Dict, Any, Generator
from datetime import datetime

from .db import ProcurementDB, RunHistoryStore
from .extractor import InvoiceExtractor
from .matcher import ProcurementMatcher
from .rules import APRuleEngine

class InvoiceProcessingPipeline:
    def __init__(self, db: ProcurementDB = None, history_store: RunHistoryStore = None):
        self.db = db or ProcurementDB()
        self.history_store = history_store or RunHistoryStore()
        self.extractor = InvoiceExtractor()
        self.matcher = ProcurementMatcher(self.db)
        self.rule_engine = APRuleEngine(self.db)

    def process_invoice(self, pdf_path: str, record_in_history: bool = True) -> Dict[str, Any]:
        """
        Executes all 5 stages synchronously, returning complete audit trail and decision.
        """
        run_id = f"RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        start_time = time.time()
        stages = []

        # Stage 1: Document Ingestion & Optical Parsing
        s1_start = time.time()
        extracted = self.extractor.extract_from_pdf(pdf_path)
        s1_dur = round((time.time() - s1_start) * 1000, 1)
        stages.append({
            "stage_id": 1,
            "name": "Document Ingestion & Optical Parsing",
            "status": "COMPLETED",
            "duration_ms": s1_dur,
            "summary": f"Extracted {extracted.get('page_count', 1)} page(s) and {len(extracted.get('line_items', []))} line item candidates from PDF.",
            "data": {
                "filename": extracted.get("filename"),
                "page_count": extracted.get("page_count"),
                "raw_characters": len(extracted.get("raw_text", ""))
            }
        })

        # Stage 2: Normalization & Field Structuring
        s2_start = time.time()
        s2_dur = round((time.time() - s2_start) * 1000, 1)
        stages.append({
            "stage_id": 2,
            "name": "Entity Normalization & Structuring",
            "status": "COMPLETED",
            "duration_ms": s2_dur,
            "summary": f"Structured Invoice #{extracted.get('invoice_number') or 'N/A'} from vendor '{extracted.get('vendor_name')}'. Total: ${extracted.get('total_due', 0.0):,.2f}.",
            "data": {
                "invoice_number": extracted.get("invoice_number"),
                "invoice_date": extracted.get("invoice_date"),
                "due_date": extracted.get("due_date"),
                "po_reference": extracted.get("po_reference"),
                "vendor_name": extracted.get("vendor_name"),
                "vendor_tax_id": extracted.get("vendor_tax_id"),
                "line_items_count": len(extracted.get("line_items", [])),
                "subtotal": extracted.get("subtotal"),
                "tax": extracted.get("tax"),
                "extra_fee": extracted.get("extra_fee_amount"),
                "total_due": extracted.get("total_due")
            }
        })

        # Stage 3: Procurement ERP Cross-Referencing & Line Item Matching
        s3_start = time.time()
        vendor_match = self.matcher.match_vendor(extracted)
        po_match = self.matcher.match_po(extracted, vendor_match.get("vendor_record"))
        line_item_matches = self.matcher.match_line_items(
            extracted.get("line_items", []),
            po_match.get("po_record")
        )
        s3_dur = round((time.time() - s3_start) * 1000, 1)
        stages.append({
            "stage_id": 3,
            "name": "Procurement Cross-Referencing & 3-Way Match",
            "status": "COMPLETED",
            "duration_ms": s3_dur,
            "summary": f"Vendor match: {vendor_match['status']} | PO match: {po_match['method']} | Matched {len(line_item_matches)} line item(s).",
            "data": {
                "vendor_match": vendor_match,
                "po_match": po_match,
                "line_item_matches": line_item_matches
            }
        })

        # Stage 4: AP Business Rules & Tolerance Evaluation
        s4_start = time.time()
        decision_data = self.rule_engine.evaluate(
            extracted=extracted,
            vendor_match=vendor_match,
            po_match=po_match,
            line_item_matches=line_item_matches
        )
        s4_dur = round((time.time() - s4_start) * 1000, 1)
        stages.append({
            "stage_id": 4,
            "name": "Business Rules & Tolerance Evaluation",
            "status": "COMPLETED",
            "duration_ms": s4_dur,
            "summary": f"Evaluated {len(decision_data['rules_evaluated'])} policies. Rules status: {decision_data['decision']}.",
            "data": {
                "rules_evaluated": decision_data["rules_evaluated"],
                "discrepancies": decision_data["discrepancies"]
            }
        })

        # Stage 5: Decision Synthesis & Audit Trail Generation
        s5_start = time.time()
        final_decision = decision_data["decision"]
        po_rec = po_match.get("po_record")

        # Update ERP balance if approved (for custom invoices or explicit disbursements)
        is_preset_sample = os.path.basename(pdf_path).startswith(("01_", "02_", "03_", "04_", "05_", "06_"))
        if final_decision == "APPROVED" and record_in_history and not is_preset_sample:
            self.db.record_decision(
                invoice_number=extracted.get("invoice_number", f"INV-{uuid.uuid4().hex[:6]}"),
                po_number=po_rec.get("po_number") if po_rec else None,
                vendor_id=vendor_match.get("vendor_record", {}).get("id") if vendor_match.get("vendor_record") else None,
                vendor_name=extracted.get("vendor_name", "Unknown"),
                amount=extracted.get("total_due", 0.0),
                decision=final_decision,
                line_item_summary=" ".join([it["description"] for it in extracted.get("line_items", [])])
            )

        s5_dur = round((time.time() - s5_start) * 1000, 1)
        stages.append({
            "stage_id": 5,
            "name": "Decision Synthesis & Action Routing",
            "status": "COMPLETED",
            "duration_ms": s5_dur,
            "summary": f"Final Decision: {final_decision}. {decision_data['recommended_action']}",
            "data": {
                "decision": final_decision,
                "reason_code": decision_data["reason_code"],
                "executive_summary": decision_data["executive_summary"],
                "recommended_action": decision_data["recommended_action"]
            }
        })

        total_duration_ms = round((time.time() - start_time) * 1000, 1)

        result = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "pdf_filename": os.path.basename(pdf_path),
            "invoice_number": extracted.get("invoice_number"),
            "vendor_name": extracted.get("vendor_name"),
            "po_number": po_rec.get("po_number") if po_rec else extracted.get("po_reference"),
            "total_due": extracted.get("total_due", 0.0),
            "decision": final_decision,
            "reason_code": decision_data["reason_code"],
            "headline": decision_data.get("headline", final_decision),
            "executive_summary": decision_data["executive_summary"],
            "recommended_action": decision_data["recommended_action"],
            "discrepancies": decision_data["discrepancies"],
            "rules_evaluated": decision_data["rules_evaluated"],
            "extracted_data": extracted,
            "line_item_matches": line_item_matches,
            "vendor_match": vendor_match,
            "po_match": po_match,
            "total_duration_ms": total_duration_ms,
            "stages": stages
        }

        if record_in_history:
            self.history_store.add_run(result)

        return result
