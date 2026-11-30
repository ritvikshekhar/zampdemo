# Business Buddy — Autonomous Invoice Processing & AP Decision Engine
### Zamp AI Solutions Analyst Case Study (Problem Statement 1)

**Business Buddy** is an enterprise-grade, explainable Accounts Payable (AP) automation platform that bridges the gap between raw, messy invoices (digital PDFs and physical camera photos) and corporate procurement ERP systems.

* **Live Deployment:** [https://business-buddy-46gj.onrender.com/](https://business-buddy-46gj.onrender.com/)
* **GitHub Repository:** [https://github.com/ritvikshekhar/zampdemo.git](https://github.com/ritvikshekhar/zampdemo.git)

---

## 🚀 Live Demo & Quickstart

### Option 1: Live Cloud App (No Setup Required)
Open [https://business-buddy-46gj.onrender.com/](https://business-buddy-46gj.onrender.com/) directly in your browser.

### Option 2: Run Locally
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the local server
python server.py

# 3. Open in browser
# http://127.0.0.1:8000
```

---

## 💡 System Architecture

```mermaid
flowchart TD
    subgraph INGESTION ["1. Ingestion & Optical Parsing"]
        A["Incoming Invoice<br/>(Digital PDF, Scanned Paper, Mobile JPG/PNG Photo)"] --> B{"File Type?"}
        B -->|"Image (JPG/PNG)"| C["Image-to-PDF Normalization"]
        B -->|"Digital PDF"| D["PyMuPDF Layout Stream Extraction"]
        C --> E{"Digital Text Layer?"}
        D --> E
        E -->|"Yes (Digital)"| F["Fast Text Stream Parser"]
        E -->|"No (Scanned/Photo)"| G["Tesseract Vision OCR Engine"]
    end

    subgraph EXTRACTION ["2. Entity Normalization & Structuring"]
        F --> H["Header & Field Parser<br/>• Invoice Number & Date Extraction<br/>• Multi-column GST / Tax ID Detection<br/>• Table Line Items & Currency Normalization"]
        G --> H
    end

    subgraph RECONCILIATION ["3. Procurement ERP 3-Way Reconciliation"]
        H --> I["Vendor Entity Resolution<br/>• Exact Tax ID / GSTIN Match<br/>• Fuzzy Alias Resolution (Score >= 0.72)<br/>• Brand & Address Cues (Boruah, Central Bank)"]
        I --> J["Purchase Order Correlation<br/>• Explicit PO Reference Lookup<br/>• Open PO Line-Item Cross-Correlation"]
        J --> K["3-Way Line Item Reconciler<br/>• Match Item Descriptions, Quantities, Unit Rates"]
    end

    subgraph RULES ["4. Business Rules & Financial Policy Engine"]
        K --> L["Enterprise Compliance Guardrails<br/>• Duplicate Billing & Fraud Detection<br/>• Contracted Rate Matching<br/>• Statutory GST / Sales Tax Accounting<br/>• +/- 2% / $25 Price & Surcharge Tolerance<br/>• Split PO Partial Fulfillment Tracking<br/>• High-Value Transaction Ceiling ($15,000)"]
    end

    subgraph DECISION ["5. Explainable Decision & AP Operations"]
        L --> M["Decision Synthesis (Plain English)<br/>• Ready to Pay (Approved)<br/>• Needs Review (Manager Signoff / Discrepancy)<br/>• Rejected (Compliance / Fraud Guard)"]
        M --> N["Business Buddy AP Operations Interface<br/>• Live 5-Stage Stepper View<br/>• Split PDF/Photo Viewer & Verdict Card<br/>• Dynamic Multi-Line PO Creator<br/>• Real-time Audit Ledger & Spend KPI Dashboard"]
    end
```

---

## 🎯 Test Scenarios & Real-World Coverage

Business Buddy includes 7 pre-configured scenarios demonstrating handling of diverse edge cases:

| Scenario | Input File | Business Case & Logic | Decision |
| :--- | :--- | :--- | :--- |
| **#1: Standard Match** | `01_happy_path_clean.pdf` | Clean corporate PDF. Exact 3-way match on vendor (`CloudScale Solutions LLC`), line items (3 nodes @ $1,500), and amount ($4,500). Net 30 terms. | **Ready to Pay**<br/>*(Approved)* |
| **#2: Split PO Fulfillment** | `02_split_po_partial.pdf` | Vendor ships 1 server rack ($5,000) against an open $12,000 PO (`PO-2026-102`). Engine recognizes partial delivery, approves disbursement, and updates remaining PO balance to $7,000 without closing the PO. | **Ready to Pay**<br/>*(Partial Fulfillment)* |
| **#3: Tolerance Surcharge** | `03_tolerance_warning.pdf` | Invoice for $1,262.50 against a $1,250.00 PO (`PO-2026-103`). Vendor added a $12.50 fuel surcharge (+1.0%). Because this is within the company policy threshold (≤ 2.0% and ≤ $25.00), it auto-approves with an audit note. | **Tolerance Pass**<br/>*(Approved with Note)* |
| **#4: Price Discrepancy** | `04_tolerance_exceeded_flag.pdf` | Vendor unilaterally raised chair unit price from contracted $250 to $295 (+18.0% hike = +$225 overage). Exceeds tolerance; automatically flagged with itemized discrepancy and credit memo recommendation. | **Needs Review**<br/>*(Held for Review)* |
| **#5: Duplicate Fraud** | `05_duplicate_fraud_reject.pdf` | Re-submission of invoice `#INV-CS-9901` for $8,000 against already-fulfilled `PO-2026-104`. Hard duplicate rejection stops fraudulent double disbursement. | **Rejected**<br/>*(Duplicate Bill Blocked)* |
| **#6: Entity Resolution** | `06_vendor_alias_implied_po.pdf` | Invoice lists vendor alias *"Apex Tech Solutions"* with no explicit PO reference (*"Verbal Agreement"*). Engine uses fuzzy alias registry and line item correlation to match legal entity and open PO. | **Alias Match**<br/>*(Entity Resolution Pass)* |
| **#7: Real Scanned Paper Invoice** | `07_scanned_paper_photo.pdf` / `.jpg` | Real Indian GST Tax Invoice from `R J DOT COM` captured via phone camera. Evaluates multi-column table, statutory GST, Indian currency comma format (`2,88,534.00`), and flags for Finance Director review due to >$15k threshold. | **Needs Review**<br/>*(High-Value Manager Signoff)* |

---

## 🌟 Key Capabilities

1. **Dual Ingestion (Digital PDF + Scanned Photos):**
   * Processes vector PDFs and raw mobile camera captures (`.jpg`, `.png`).
   * Built-in Tesseract Vision OCR runs inside Docker on Render for scanned documents without digital text layers.
2. **Robust Multi-Column & Indian GST Parsing:**
   * Handles Indian numbering conventions (`2,88,534.00`), multi-line invoice numbers (`RJ/2017-18/103`), and separates statutory taxes (CGST/SGST) from base contract lines.
3. **Enterprise 3-Way Reconciliation:**
   * Matches lines by description, quantity, and unit price against active ERP Purchase Orders.
   * Uses PO line-item fingerprinting to recover and identify vendors even if OCR output contains noise or watermarks.
4. **Dynamic Purchase Order Builder:**
   * Allows creating custom Purchase Orders with **unlimited line items** via the `+ Add Another Item` modal to test custom invoices dynamically.
5. **Human-Friendly Explanations:**
   * Uses clear business English rather than robotic jargon (e.g. *"Needs review before payment — Total amount exceeds high-value ceiling of $15,000.00"*).
6. **Chronological Audit Ledger & KPIs:**
   * Real-time metrics tracking Approved Spend, Exception Review Rate, and full audit logs for compliance review.

---

## 📋 5-Minute Demo Walkthrough Script (For Video Presentation)

### 0:00 - 1:00 · The Problem & Architecture
* *"Welcome. Today I'm demoing Business Buddy, an autonomous invoice processing platform for Problem Statement 1."*
* *"AP teams spend hours manually cross-checking invoices against ERP purchase orders. Fatigue leads to costly mistakes: overpaying unapproved price hikes, misallocating partial delivery balances, or paying duplicate bills."*
* *"Business Buddy automates this end-to-end through a 5-stage pipeline: Optical Ingestion → Structuring → 3-Way ERP Match → Policy & Tolerance Checks → Action Routing."*

### 1:00 - 2:00 · Happy Path & Real-time Visualizer
* Select **Scenario #1 (Standard Match)**.
* Point out the live 5-stage progress animation:
  * Stage 1: Document Ingestion & Optical Parsing
  * Stage 2: Entity Normalization & Structuring
  * Stage 3: Procurement ERP Cross-Referencing
  * Stage 4: AP Business Rules & Tolerance Evaluation
  * Stage 5: Decision Synthesis & Action Routing
* Show the result: **Ready to Pay ($4,500.00)** with 100% line item alignment.
* Click **Approve & Schedule Payment** — notice how the invoice preview unmounts immediately to prevent duplicate human actions.

### 2:00 - 3:30 · Edge Cases Demonstration
* **Split PO (Scenario #2)**: Show partial delivery ($5,000 billed against $12,000 PO). Switch to **Purchase Orders** tab to show the remaining budget on `PO-2026-102` dynamically reduced to $7,000.
* **Tolerance Surcharge (Scenario #3)**: Show how a minor $12.50 fuel surcharge (+1.0%) auto-approves within company policy ($\le 2\%$ / $\$25$).
* **Price Hike Discrepancy (Scenario #4)**: Show an unauthorized +18% unit price hike ($295 vs $250 contracted) instantly held with recommended credit memo action.
* **Duplicate Fraud Block (Scenario #5)**: Show the hard **Rejected** verdict citing the exact settlement date of the previous invoice (`2026-11-10`).
* **Entity Resolution (Scenario #6)**: Show how DBA alias *"Apex Tech Solutions"* with no explicit PO is matched to legal entity `Apex Hardware & Microelectronics` via item correlation.

### 3:30 - 4:30 · Real Scanned Paper Photo & Custom POs
* Upload **Scenario #7** (the real phone photo capture of the paper invoice).
* Show how the engine reads the paper scan, resolves vendor `R J DOT COM`, matches `PO-2026-105`, itemizes all 9 line items, handles GST, and flags for Finance Director approval due to the $15,000 ceiling.
* Open the **Purchase Orders** tab $\to$ click **+ Create Purchase Order** $\to$ show the multi-item builder allowing unlimited items with live auto-calculated totals.

### 4:30 - 5:00 · Operations Dashboard & Conclusion
* Switch to the **History** tab.
* Review the live KPI metric cards (**Total Processed, Approved Spend, Review Rate**) and the tamper-evident chronological ledger.
* *"In summary, Business Buddy eliminates manual data entry, prevents fraudulent double payments, and ensures human reviewers only spend time on genuine exceptions."*

---

## 🛠️ Project Structure
```
zamp.ai/
├── data/
│   ├── procurement_db.json          # Mock ERP Database (Vendors, POs, Paid Invoices)
│   ├── run_history.json             # Persistent audit ledger of all execution runs
│   └── samples/                     # Test invoice PDFs & paper scan samples
├── engine/
│   ├── db.py                        # Procurement DB interface & balance tracker
│   ├── extractor.py                 # Multi-modal PDF & Vision OCR stream parser
│   ├── matcher.py                   # Vendor entity resolution & 3-way PO line matcher
│   ├── rules.py                     # Business policies, tolerance engine & decision synthesizer
│   └── pipeline.py                  # 5-stage orchestrator with live stage telemetry
├── static/
│   ├── index.html                   # Modern dashboard with live stepper & split viewer
│   ├── app.js                       # Frontend state, animations, multi-item PO modal
│   └── styles.css                   # Inter typography & card styling
├── server.py                        # FastAPI backend & REST API
├── Dockerfile                       # Production container with Tesseract OCR engine
├── render.yaml                      # Render deployment specification
└── requirements.txt
```
