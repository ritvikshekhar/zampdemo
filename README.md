# Zamp AI Solutions Analyst — Problem Statement 1 (PS-1)
## Autonomous Invoice Processing Engine: From PDF to Decision

An enterprise-grade, explainable Accounts Payable (AP) automation system designed for the **Zamp AI Solutions Analyst Case Study (2026)**.

---

## 🚀 Live Demo & Quickstart

The application runs locally as a full-stack automated decision engine with a real-time execution visualizer and operations dashboard.

### 1. Start the Application
```bash
python server.py
```

### 2. Open the Interface
Navigate to:
```
http://127.0.0.1:8000
```

---

## 💡 System Architecture

```mermaid
flowchart TD
    PDF["Vendor Invoice PDF Input<br/>(Clean, Scanned, Messy, Missing Info)"] --> S1["Stage 1: Document Ingestion & Optical Parsing<br/>(PyMuPDF Layout Stream Extraction)"]
    S1 --> S2["Stage 2: Entity Normalization & Structuring<br/>(Vendor, Tax ID, PO#, Dates, Line Items, Totals)"]
    S2 --> S3["Stage 3: Procurement ERP Cross-Referencing<br/>(Approved Vendors, PO Ledger, 3-Way Line Matching)"]
    S3 --> S4["Stage 4: AP Business Rules & Tolerance Engine<br/>• 3-Way Line Item Verification<br/>• ±2% / $25 Tolerance Policy<br/>• Split PO / Partial Delivery Balance<br/>• Duplicate & Fraud Guardrails"]
    S4 --> S5["Stage 5: Decision Synthesis & Audit Trail<br/>• APPROVED (Straight-Through Processing)<br/>• FLAGGED FOR REVIEW (Discrepancy Breakdown)<br/>• REJECTED (Compliance/Fraud Guard)"]
    S5 --> UI["Live Process Inspector & AP Operations Dashboard"]
```

---

## 🎯 Test Scenarios & Edge Cases

The system includes pre-generated realistic sample invoice PDFs located in `data/samples/` designed to showcase deep AP domain knowledge:

| Scenario | Input PDF | Business Case & Logic | Decision |
| :--- | :--- | :--- | :--- |
| **#1: Happy Path** | `01_happy_path_clean.pdf` | Clean corporate PDF. Exact 3-way match on vendor (`CloudScale Solutions LLC`), line items (3 nodes @ $1,500), and amount ($4,500). Net 30 terms. | **APPROVED**<br/>*(Straight-Through Processing)* |
| **#2: Split PO** | `02_split_po_partial.pdf` | Vendor ships 1 server rack ($5,000) against an open $12,000 PO (`PO-2026-102`). Engine recognizes partial fulfillment, approves payment, and updates remaining PO balance to $7,000 without closing the PO. | **APPROVED**<br/>*(Partial Fulfillment)* |
| **#3: Tolerance Pass** | `03_tolerance_warning.pdf` | Invoice for $1,262.50 against a $1,250.00 PO (`PO-2026-103`). Vendor added a $12.50 fuel surcharge (+1.0%). Because this is within the company policy threshold (≤ 2.0% and ≤ $25.00), it auto-approves with an audit warning note. | **APPROVED**<br/>*(Tolerance Exception)* |
| **#4: Tolerance Exceeded** | `04_tolerance_exceeded_flag.pdf` | Vendor unilaterally raised chair unit price from contracted $250 to $295 (+18.0% hike = +$225 overage). Exceeds tolerance; automatically flagged with itemized discrepancy and credit memo recommendation. | **FLAGGED FOR REVIEW**<br/>*(Discrepancy Detected)* |
| **#5: Duplicate Fraud** | `05_duplicate_fraud_reject.pdf` | Re-submission of invoice `#INV-CS-9901` for $8,000 against already-fulfilled `PO-2026-104`. Hard duplicate rejection stops fraudulent double disbursement. | **REJECTED**<br/>*(Duplicate Invoice)* |
| **#6: Entity Resolution** | `06_vendor_alias_implied_po.pdf` | Invoice lists vendor alias *"Apex Tech Solutions"* with no explicit PO reference (*"Verbal Agreement"*). Engine uses fuzzy alias registry and line item correlation to match legal entity and open PO. | **APPROVED**<br/>*(Entity Resolution Match)* |

---

## 📋 5-Minute Demo Walkthrough Script (For Video & Live Interview)

### 0:00 - 1:00 · The Problem & Architecture
- *"Welcome. Today I'm demoing the Autonomous Invoice Processing Engine for Problem Statement 1."*
- *"Mid-size AP teams receive hundreds of vendor invoices monthly. Tired humans reviewing messy PDFs against ERP spreadsheets make expensive mistakes: overpaying price hikes, missing partial order balances, or paying duplicate bills."*
- *"Our engine automates this end-to-end through a 5-stage pipeline: Ingestion → Normalization → ERP 3-Way Match → Rules & Tolerance → Decision Synthesis."*

### 1:00 - 2:00 · Happy Path (Straight-Through Processing)
- Click **Scenario #1 (Happy Path)**.
- Watch each stage execute in real-time on the **Live Process Inspector**.
- Point out the **Hero Decision Box**: `APPROVED (Straight-Through Processing)`.
- Show the **Line-Item 3-Way Reconciler**: 100% rate and quantity alignment.
- Show the **Policy Checklist**: 6 rules tested and passed with zero human intervention.

### 2:00 - 3:30 · Edge Cases Demonstration
- **Split PO (Scenario #2)**: Show how the engine handles partial deliveries, disburses $5,000, and switches over to the **Procurement Master ERP** tab to prove the remaining balance on `PO-2026-102` dynamically dropped from $12,000 to $7,000!
- **Tolerance Thresholds (Scenarios #3 & #4)**: 
  - Run Scenario #3: Show how a minor $12.50 fuel surcharge (1.0% variance) is auto-approved under tolerance policy without wasting clerk time.
  - Run Scenario #4: Show how an unapproved 18% unit price increase is instantly caught, flagged, and highlighted line-by-line with a recommended action.
- **Duplicate Detection (Scenario #5)**: Run Scenario #5 and point out the immediate **Hard Rejection** audit citing the exact payment date (`2026-11-10`) of the previous invoice.

### 3:30 - 4:30 · AP Operations Dashboard
- Click the **AP Operations Dashboard** tab.
- Walk through the real-time KPIs: **Straight-Through Processing (STP) Rate**, **Exception Review Rate**, and **Approved Spend Disbursed**.
- Click the **Audit** button on any historical row in the ledger to show the full JSON payload and intermediate reasoning available for financial audits.

### 4:30 - 5:00 · Conclusion & Business Value
- *"In summary, this system delivers instant straight-through processing for valid spend, eliminates duplicate billing risk, and isolates exceptions with exact line-item context so AP clerks only spend time where human judgment is truly required."*

---

## 🛠️ Project Structure
```
zamp.ai/
├── data/
│   ├── procurement_db.json          # Mock ERP Database (Vendors, POs, Paid Invoices)
│   ├── run_history.json             # Persistent audit ledger of all execution runs
│   └── samples/                     # Generated test invoice PDFs
├── engine/
│   ├── db.py                        # Procurement DB interface & balance tracker
│   ├── extractor.py                 # Multi-modal PDF text & table parser
│   ├── matcher.py                   # Fuzzy vendor alias & 3-way line item matcher
│   ├── rules.py                     # Business policies, tolerance engine & decision synthesizer
│   └── pipeline.py                  # 5-stage orchestrator with live stage telemetry
├── scripts/
│   └── generate_sample_invoices.py  # ReportLab script that creates sample PDFs
├── static/
│   ├── index.html                   # Modern dashboard with live stepper & split viewer
│   ├── app.js                       # Frontend state, animations, and API bindings
│   └── styles.css                   # Custom styles & decision glow states
├── server.py                        # FastAPI backend & REST API
└── requirements.txt
```
