"""
FastAPI Server for Zamp AI Solutions Analyst - Invoice Processing Case Study.
Serves the REST API, SSE live progress events, and static dashboard assets.
"""

import os
import shutil
from typing import Optional, List
from pydantic import BaseModel
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from engine.db import ProcurementDB, RunHistoryStore
from engine.pipeline import InvoiceProcessingPipeline

BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
SAMPLES_DIR = os.path.join(DATA_DIR, "samples")
UPLOADS_DIR = os.path.join(DATA_DIR, "uploads")
STATIC_DIR = os.path.join(BASE_DIR, "static")

os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

app = FastAPI(title="Zamp AP Engine - Autonomous Invoice Intelligence")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = ProcurementDB()
history_store = RunHistoryStore()
pipeline = InvoiceProcessingPipeline(db=db, history_store=history_store)

SCENARIOS = [
    {
        "id": "scenario_1",
        "title": "Happy Path: Clean 3-Way Match",
        "filename": "01_happy_path_clean.pdf",
        "vendor": "CloudScale Solutions LLC",
        "po_number": "PO-2026-101",
        "amount": 4500.00,
        "badge": "Approved",
        "badge_color": "green",
        "description": "Standard cloud services invoice. 100% match on vendor, line items, and amount. Disburses automatically under Net 30."
    },
    {
        "id": "scenario_2",
        "title": "Split PO: Partial Fulfillment",
        "filename": "02_split_po_partial.pdf",
        "vendor": "Apex Hardware & Microelectronics",
        "po_number": "PO-2026-102",
        "amount": 5000.00,
        "badge": "Split PO",
        "badge_color": "blue",
        "description": "Invoice for 1 server ($5k) against a $12k PO. Engine validates partial fulfillment and leaves $7k remaining open balance."
    },
    {
        "id": "scenario_3",
        "title": "Tolerance: +1.0% Surcharge Warning",
        "filename": "03_tolerance_warning.pdf",
        "vendor": "OmniOffice Logistics Inc",
        "po_number": "PO-2026-103",
        "amount": 1262.50,
        "badge": "Tolerance Pass",
        "badge_color": "amber",
        "description": "Freight & fuel surcharge of $12.50 (+1.0%) exceeds line item total but falls within the 2% / $25 company tolerance threshold."
    },
    {
        "id": "scenario_4",
        "title": "Discrepancy: +18% Unit Price Hike",
        "filename": "04_tolerance_exceeded_flag.pdf",
        "vendor": "OmniOffice Logistics Inc",
        "po_number": "PO-2026-103",
        "amount": 1475.00,
        "badge": "Flagged",
        "badge_color": "orange",
        "description": "Vendor billed $295/unit instead of contracted $250/unit (+18% variance). Exceeds tolerance; held for human review."
    },
    {
        "id": "scenario_5",
        "title": "Fraud Guardrail: Duplicate Invoice",
        "filename": "05_duplicate_fraud_reject.pdf",
        "vendor": "CyberShield Security Consulting",
        "po_number": "PO-2026-104",
        "amount": 8000.00,
        "badge": "Rejected",
        "badge_color": "red",
        "description": "Duplicate invoice #INV-CS-9901 already settled on 2026-11-10. Hard rejection preventing fraudulent double payment."
    },
    {
        "id": "scenario_6",
        "title": "Entity Resolution: DBA Alias & Implied PO",
        "filename": "06_vendor_alias_implied_po.pdf",
        "vendor": "Apex Tech Solutions (Alias)",
        "po_number": "Implied PO-2026-102",
        "amount": 2000.00,
        "badge": "Alias Match",
        "badge_color": "purple",
        "description": "Vendor name appears as DBA alias with missing explicit PO reference. Engine correlates entity registry and open PO line items."
    }
]

@app.get("/api/scenarios")
def get_scenarios():
    return SCENARIOS

@app.get("/api/samples/{filename}")
def get_sample_file(filename: str):
    file_path = os.path.join(SAMPLES_DIR, filename)
    if not os.path.exists(file_path):
        file_path = os.path.join(UPLOADS_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Sample invoice file not found")
    return FileResponse(file_path, media_type="application/pdf")

@app.post("/api/process")
async def process_invoice_endpoint(
    filename: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None)
):
    target_path = None
    if file and file.filename:
        safe_name = os.path.basename(file.filename)
        target_path = os.path.join(UPLOADS_DIR, safe_name)
        with open(target_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        # Convert image (PNG/JPG) to PDF for universal preview and extraction
        if target_path.lower().endswith((".png", ".jpg", ".jpeg")):
            try:
                import pymupdf
                pdf_target = os.path.splitext(target_path)[0] + ".pdf"
                img_doc = pymupdf.open(target_path)
                pdf_bytes = img_doc.convert_to_pdf()
                with open(pdf_target, "wb") as f_out:
                    f_out.write(pdf_bytes)
                img_doc.close()
                target_path = pdf_target
            except Exception:
                pass
    elif filename:
        target_path = os.path.join(SAMPLES_DIR, filename)
        if not os.path.exists(target_path):
            target_path = os.path.join(UPLOADS_DIR, filename)

    if not target_path or not os.path.exists(target_path):
        raise HTTPException(status_code=400, detail="No valid invoice PDF provided.")

    try:
        result = pipeline.process_invoice(target_path, record_in_history=True)
        return JSONResponse(content=result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Pipeline processing failed: {str(e)}")

@app.post("/api/debug-ocr")
async def debug_ocr_endpoint(file: UploadFile = File(...)):
    """Debug endpoint: shows the raw OCR text extracted from an uploaded image/PDF."""
    import pymupdf
    safe_name = os.path.basename(file.filename)
    target_path = os.path.join(UPLOADS_DIR, safe_name)
    with open(target_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Convert image to PDF if needed
    if target_path.lower().endswith((".png", ".jpg", ".jpeg")):
        try:
            pdf_target = os.path.splitext(target_path)[0] + ".pdf"
            img_doc = pymupdf.open(target_path)
            pdf_bytes = img_doc.convert_to_pdf()
            with open(pdf_target, "wb") as f_out:
                f_out.write(pdf_bytes)
            img_doc.close()
            target_path = pdf_target
        except Exception as e:
            return {"error": f"Image conversion failed: {e}"}

    doc = pymupdf.open(target_path)
    pages_text = []
    for page in doc:
        p_text = page.get_text()
        ocr_used = False
        if not p_text.strip():
            try:
                tp = page.get_textpage_ocr(language="eng", full=True)
                p_text = page.get_text("text", textpage=tp)
                ocr_used = True
            except Exception as e:
                p_text = f"OCR FAILED: {e}"
        pages_text.append({"text": p_text, "ocr_used": ocr_used})
    doc.close()

    # Also run the extractor
    extracted = pipeline.extractor.extract_from_pdf(target_path)

    return {
        "pages": pages_text,
        "extracted_fields": {
            "vendor_name": extracted.get("vendor_name"),
            "invoice_number": extracted.get("invoice_number"),
            "invoice_date": extracted.get("invoice_date"),
            "total_due": extracted.get("total_due"),
            "vendor_tax_id": extracted.get("vendor_tax_id"),
            "po_reference": extracted.get("po_reference"),
            "line_items_count": len(extracted.get("line_items", [])),
            "line_items": extracted.get("line_items", []),
        }
    }

class LineItemModel(BaseModel):
    description: str
    quantity: int = 1
    unit_price: float = 0.0

class CreatePOModel(BaseModel):
    po_number: str
    vendor_name: str
    line_items: List[LineItemModel]
    tax_id: Optional[str] = None

@app.get("/api/pos")
def get_pos():
    return db.purchase_orders

@app.post("/api/pos")
def create_po_endpoint(payload: CreatePOModel):
    po = db.create_po(
        po_number=payload.po_number,
        vendor_name=payload.vendor_name,
        line_items=[item.model_dump() for item in payload.line_items],
        tax_id=payload.tax_id
    )
    return {"status": "created", "po": po}

@app.get("/api/history")
def get_run_history():
    runs = history_store.get_runs()
    total_runs = len(runs)
    approved = sum(1 for r in runs if r.get("decision") == "APPROVED")
    flagged = sum(1 for r in runs if r.get("decision") == "FLAGGED_FOR_REVIEW")
    rejected = sum(1 for r in runs if r.get("decision") == "REJECTED")
    stp_rate = round((approved / total_runs * 100), 1) if total_runs > 0 else 0.0
    total_spend = sum(r.get("total_due", 0.0) for r in runs if r.get("decision") == "APPROVED")

    return {
        "metrics": {
            "total_runs": total_runs,
            "approved": approved,
            "flagged": flagged,
            "rejected": rejected,
            "stp_rate_pct": stp_rate,
            "total_approved_spend_usd": total_spend
        },
        "runs": runs
    }

@app.post("/api/history/clear")
def clear_history():
    history_store.clear()
    return {"status": "cleared"}

@app.get("/api/procurement-data")
def get_procurement_data():
    return {
        "config": db.config,
        "vendors": db.vendors,
        "purchase_orders": db.purchase_orders,
        "paid_invoices": db.paid_invoices
    }

@app.post("/api/reset-demo")
def reset_demo():
    db.reset_to_initial()
    history_store.clear()
    return {"status": "reset_successful", "message": "ERP balances and vendor states returned to initial pristine demo state."}

# Mount static folder
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
