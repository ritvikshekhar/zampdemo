"""
AP Business Rules, Tolerance Engine & Explainability Synthesizer.
Evaluates invoice data against procurement policies and generates structured, human-readable decisions.
"""

from typing import Dict, Any, List, Optional
from .db import ProcurementDB

class APRuleEngine:
    def __init__(self, db: ProcurementDB):
        self.db = db

    def evaluate(
        self,
        extracted: Dict[str, Any],
        vendor_match: Dict[str, Any],
        po_match: Dict[str, Any],
        line_item_matches: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Executes business validation rules and produces a final decision:
        - APPROVED
        - FLAGGED_FOR_REVIEW
        - REJECTED
        Along with an itemized checklist of rule evaluations and an executive summary.
        """
        config = self.db.config
        rules_evaluated = []
        flags = []
        recommendations = []

        inv_num = extracted.get("invoice_number")
        inv_total = extracted.get("total_due", 0.0)
        vendor_rec = vendor_match.get("vendor_record")
        po_rec = po_match.get("po_record")

        # -------------------------------------------------------------------------
        # RULE 1: Duplicate & Fraud Guardrail
        # -------------------------------------------------------------------------
        line_summary = " ".join([it["description"] for it in extracted.get("line_items", [])])
        dup_check = self.db.check_duplicate(
            invoice_number=inv_num,
            vendor_id=vendor_rec.get("id") if vendor_rec else None,
            total_amount=inv_total,
            line_item_summary=line_summary
        )

        if dup_check:
            rule_res = {
                "rule_id": "RULE-DUP-01",
                "name": "Duplicate Invoice Detection",
                "status": "FAIL",
                "severity": "CRITICAL",
                "detail": dup_check["details"]
            }
            rules_evaluated.append(rule_res)
            return self._build_decision(
                decision="REJECTED",
                reason_code="DUPLICATE_INVOICE",
                headline="Duplicate invoice — do not pay",
                executive_summary=f"Invoice #{inv_num} was already paid on {dup_check['existing_invoice'].get('paid_date', 'previously')} for ${dup_check['existing_invoice'].get('amount', 0.0):,.2f}.",
                rules=rules_evaluated,
                flags=[dup_check["details"]],
                recommended_action="Reject this bill to prevent double payment."
            )
        else:
            rules_evaluated.append({
                "rule_id": "RULE-DUP-01",
                "name": "Duplicate Invoice Detection",
                "status": "PASS",
                "severity": "INFO",
                "detail": "No previous payments found for this invoice."
            })

        # -------------------------------------------------------------------------
        # RULE 2: Vendor Authorization & Compliance
        # -------------------------------------------------------------------------
        if not vendor_match.get("matched") or not vendor_rec:
            rules_evaluated.append({
                "rule_id": "RULE-VEND-01",
                "name": "Vendor Registry Verification",
                "status": "FAIL",
                "severity": "HIGH",
                "detail": vendor_match.get("notes", "Vendor not registered.")
            })
            flags.append("Vendor is not on the Approved Vendor List.")
            recommendations.append("Route to Procurement Onboarding to verify W-9 and banking credentials before payment.")
        elif vendor_rec.get("status") == "BLOCKED":
            rules_evaluated.append({
                "rule_id": "RULE-VEND-01",
                "name": "Vendor Registry Verification",
                "status": "FAIL",
                "severity": "CRITICAL",
                "detail": f"Vendor '{vendor_rec['name']}' is explicitly BLOCKED in ERP."
            })
            return self._build_decision(
                decision="REJECTED",
                reason_code="BLOCKED_VENDOR",
                executive_summary=f"REJECTED: Vendor '{vendor_rec['name']}' is on the company compliance blocklist.",
                rules=rules_evaluated,
                flags=["Vendor is explicitly blocked due to compliance or performance failure."],
                recommended_action="Do not disburse funds. Contact Legal / Compliance."
            )
        else:
            rules_evaluated.append({
                "rule_id": "RULE-VEND-01",
                "name": "Vendor Registry Verification",
                "status": "PASS",
                "severity": "INFO",
                "detail": vendor_match.get("notes")
            })

        # -------------------------------------------------------------------------
        # RULE 3: Purchase Order Linkage & Status
        # -------------------------------------------------------------------------
        if not po_match.get("matched") or not po_rec:
            rules_evaluated.append({
                "rule_id": "RULE-PO-01",
                "name": "Purchase Order Association",
                "status": "FAIL",
                "severity": "HIGH",
                "detail": po_match.get("notes", "No PO linked.")
            })
            flags.append("No active Purchase Order linked to this invoice.")
            recommendations.append("Confirm with department manager whether an authorized PO was issued or create a non-PO voucher.")
        else:
            po_status = po_rec.get("status")
            if po_status == "FULFILLED" and po_rec.get("remaining_balance", 0) <= 0.01:
                rules_evaluated.append({
                    "rule_id": "RULE-PO-02",
                    "name": "PO Balance Exhaustion",
                    "status": "FAIL",
                    "severity": "HIGH",
                    "detail": f"PO '{po_rec['po_number']}' has already been fully billed and marked FULFILLED."
                })
                flags.append(f"PO '{po_rec['po_number']}' has zero remaining budget balance.")
                recommendations.append("Request change order or supplementary PO from the requisitioning team.")
            else:
                rules_evaluated.append({
                    "rule_id": "RULE-PO-01",
                    "name": "Purchase Order Association",
                    "status": "PASS",
                    "severity": "INFO",
                    "detail": f"Linked to PO '{po_rec['po_number']}' (Status: {po_status}, Remaining Budget: ${po_rec.get('remaining_balance', 0):,.2f})."
                })

        # -------------------------------------------------------------------------
        # RULE 4: Line Item & Unit Price Discrepancy
        # -------------------------------------------------------------------------
        price_hikes = []
        quantity_overages = []
        for line in line_item_matches:
            if line.get("match_type") == "VARIANCE_DETECTED":
                if line.get("unit_price_diff", 0) > 0.01:
                    price_hikes.append(
                        f"Item '{line['invoice_item']['description']}': unit price billed at ${line['unit_price_billed']:,.2f} vs contracted ${line['unit_price_contracted']:,.2f} (+{line['unit_price_pct_diff']}%)"
                    )
                if line.get("qty_diff", 0) > 0:
                    quantity_overages.append(
                        f"Item '{line['invoice_item']['description']}': quantity billed ({line['qty_billed']}) exceeds PO remaining quantity ({line['qty_ordered']})"
                    )

        if price_hikes or quantity_overages:
            detail_msg = "; ".join(price_hikes + quantity_overages)
            rules_evaluated.append({
                "rule_id": "RULE-LINE-01",
                "name": "Line Item Contract Price Matching",
                "status": "FAIL",
                "severity": "MEDIUM",
                "detail": detail_msg
            })
            flags.extend(price_hikes + quantity_overages)
            recommendations.append("Hold payment pending vendor confirmation or credit memo for rate variance.")
        else:
            rules_evaluated.append({
                "rule_id": "RULE-LINE-01",
                "name": "Line Item Contract Price Matching",
                "status": "PASS",
                "severity": "INFO",
                "detail": "All line items match contracted rates and quantities."
            })

        # -------------------------------------------------------------------------
        # RULE 5: Financial Tolerance & Surcharges
        # -------------------------------------------------------------------------
        tolerance_pct_allowed = config.get("tolerance_percentage", 2.0)
        tolerance_cap_allowed = config.get("tolerance_absolute_cap_usd", 25.0)

        # Expected total from PO items
        expected_total = sum(l.get("amount_contracted", 0.0) for l in line_item_matches)
        if expected_total == 0.0 and po_rec:
            expected_total = po_rec.get("total_amount", inv_total)

        inv_tax = extracted.get("tax", 0.0)
        net_inv_total = (inv_total - inv_tax) if (inv_tax > 0 and inv_total > expected_total) else inv_total
        variance_usd = net_inv_total - expected_total
        variance_pct = (variance_usd / expected_total * 100.0) if expected_total > 0 else 0.0

        is_split_po = False
        if po_rec and inv_total < po_rec.get("total_amount", 0.0) and len(line_item_matches) > 0:
            # Check if this is legitimate partial fulfillment
            if abs(variance_usd) > 0.01 and any(l.get("match_type") == "EXACT_MATCH" for l in line_item_matches):
                is_split_po = True

        tolerance_status = "PASS"
        if variance_usd > 0.01 and not is_split_po:
            if variance_usd <= tolerance_cap_allowed and variance_pct <= tolerance_pct_allowed:
                tolerance_status = "WARNING"
                rules_evaluated.append({
                    "rule_id": "RULE-TOL-01",
                    "name": "Price & Surcharge Tolerance Policy",
                    "status": "PASS_WITH_WARNING",
                    "severity": "LOW",
                    "detail": f"Variance of +${variance_usd:,.2f} (+{variance_pct:.2f}%) is within company tolerance policy (<= {tolerance_pct_allowed}% / ${tolerance_cap_allowed:,.2f})."
                })
            else:
                tolerance_status = "FAIL"
                rules_evaluated.append({
                    "rule_id": "RULE-TOL-01",
                    "name": "Price & Surcharge Tolerance Policy",
                    "status": "FAIL",
                    "severity": "HIGH",
                    "detail": f"Variance of +${variance_usd:,.2f} (+{variance_pct:.2f}%) exceeds allowable policy (max {tolerance_pct_allowed}% / ${tolerance_cap_allowed:,.2f})."
                })
                flags.append(f"Total charges exceed contracted PO baseline by ${variance_usd:,.2f} (+{variance_pct:.2f}%).")
                recommendations.append("Require vendor to submit revised invoice or manager approval for overage.")
        else:
            rules_evaluated.append({
                "rule_id": "RULE-TOL-01",
                "name": "Price & Surcharge Tolerance Policy",
                "status": "PASS",
                "severity": "INFO",
                "detail": "Invoice totals strictly conform to PO expectations."
            })

        # -------------------------------------------------------------------------
        # RULE 6: High Value / Manager Threshold
        # -------------------------------------------------------------------------
        high_val_limit = config.get("manager_approval_threshold_usd", 15000.0)
        if inv_total >= high_val_limit:
            rules_evaluated.append({
                "rule_id": "RULE-HIGHVAL-01",
                "name": "High-Value Transaction Threshold",
                "status": "WARNING",
                "severity": "MEDIUM",
                "detail": f"Invoice amount (${inv_total:,.2f}) exceeds auto-approval ceiling (${high_val_limit:,.2f})."
            })
            flags.append(f"Total amount exceeds high-value ceiling of ${high_val_limit:,.2f}.")
            recommendations.append("Finance Director secondary signoff required prior to wire disbursement.")

        # -------------------------------------------------------------------------
        # SYNTHESIS & DECISION
        # -------------------------------------------------------------------------
        if any(r["severity"] == "CRITICAL" for r in rules_evaluated):
            decision = "REJECTED"
        elif any(r["severity"] == "HIGH" for r in rules_evaluated) or flags:
            decision = "FLAGGED_FOR_REVIEW"
        else:
            decision = "APPROVED"

        # Clean, human phrasing (no robotic AI jargon)
        headline = "Ready to pay"
        if decision == "APPROVED":
            if is_split_po:
                new_bal = po_rec["remaining_balance"] - inv_total if po_rec else 0.0
                headline = "Approved for partial delivery"
                exec_summary = (
                    f"Matches {po_rec['po_number']}. Paying ${inv_total:,.2f} for this batch. "
                    f"${new_bal:,.2f} remains open on the PO for the rest of the order."
                )
                recommended_action = "Pay this invoice and keep the PO open."
            elif tolerance_status == "WARNING":
                headline = "Approved with minor fee"
                exec_summary = (
                    f"Items match {po_rec['po_number']}. Added a small ${variance_usd:,.2f} fee (+{variance_pct:.1f}%), "
                    f"which is within our allowed limit."
                )
                recommended_action = "Safe to pay."
            else:
                headline = "Ready to pay"
                exec_summary = (
                    f"Items and prices match {po_rec['po_number'] if po_rec else 'purchase order'}. "
                    f"Vendor is approved under {vendor_rec.get('payment_terms', 'Net 30')} terms."
                )
                recommended_action = "Approved for payment."
        elif decision == "FLAGGED_FOR_REVIEW":
            headline = "Needs review before payment"
            if extracted.get("is_scanned_image"):
                headline = "Scanned photo requires verification"
                exec_summary = "Document is a physical camera photo/scan. No digital text stream was present; optical review needed before releasing funds."
                recommended_action = "Confirm vendor details and line totals against paper document."
            elif price_hikes:
                exec_summary = f"Price is higher than contracted on {po_rec['po_number'] if po_rec else 'PO'}: {price_hikes[0]}."
                recommended_action = "Hold payment and request a revised invoice or credit note."
            elif not vendor_rec or not vendor_match.get("matched"):
                headline = "Vendor not in approved list"
                exec_summary = f"'{extracted.get('vendor_name')}' is not registered in our vendor database and has no matching PO."
                recommended_action = "Verify with the team who made this purchase before paying."
            else:
                exec_summary = flags[0] if flags else "Mismatch found against purchase order."
                recommended_action = recommendations[0] if recommendations else "Check with the buyer."
        else:
            headline = "Invoice rejected"
            exec_summary = flags[0] if flags else "This invoice cannot be processed."
            recommended_action = "Do not pay."

        return self._build_decision(
            decision=decision,
            reason_code="CLEAN_MATCH" if decision == "APPROVED" else ("VARIANCE_FLAG" if decision == "FLAGGED_FOR_REVIEW" else "COMPLIANCE_REJECT"),
            headline=headline,
            executive_summary=exec_summary,
            rules=rules_evaluated,
            flags=flags,
            recommended_action=recommended_action
        )

    def _build_decision(
        self,
        decision: str,
        reason_code: str,
        headline: str,
        executive_summary: str,
        rules: List[Dict[str, Any]],
        flags: List[str],
        recommended_action: str
    ) -> Dict[str, Any]:
        return {
            "decision": decision,
            "reason_code": reason_code,
            "headline": headline,
            "executive_summary": executive_summary,
            "rules_evaluated": rules,
            "discrepancies": flags,
            "recommended_action": recommended_action
        }
