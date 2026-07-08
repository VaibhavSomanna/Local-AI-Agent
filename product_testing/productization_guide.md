# Productizing Your Payment Reconciliation System
## From Hummingbird-Specific → Generic Plug-and-Play Product

---

## 🔍 Current State: What's Company-Specific?

After analyzing every file in your codebase, here's a map of **every hard coupling** to Hummingbird (your current client):

### Coupling Severity Map

```mermaid
graph TD
    A["🔴 HARD-COUPLED<br/>Must Abstract First"] --> A1["Warsoft ERP Client<br/>warsoft_client.py"]
    A --> A2["Invoice Number Format<br/>EXT/HB/HBT/HBC patterns"]
    A --> A3["OpenAI Prompt<br/>Cipla/Royal Enfield rules"]
    A --> A4["PDF Passwords<br/>253538, 502000"]
    
    B["🟡 MEDIUM COUPLING<br/>Needs Configuration"] --> B1["Email Source<br/>Gmail IMAP only"]
    B --> B2["Payment Keywords<br/>Indian bank terms"]
    B --> B3["Database Schema<br/>Warsoft-named tables"]
    B --> B4["Amount Logic<br/>₹ / TDS / Indian tax"]
    
    C["🟢 ALREADY GENERIC<br/>Reusable As-Is"] --> C1["Blob Storage Client"]
    C --> C2["FastAPI Server Structure"]
    C --> C3["Reconciliation Engine Core"]
    C --> C4["MySQL Persistence"]
```

---

## 📋 Detailed Coupling Analysis

### 1. 🔴 ERP Integration — `warsoft_client.py` (HARDEST TO GENERALIZE)

Your entire system is built around **Warsoft's API**:
- Warsoft-specific auth flow (`username/password → JWT token`)
- Warsoft-specific API response shape (`unpaidInvoices`, `invoiceNumber`, `cusotmerName` — even with Warsoft's typo!)
- Warsoft-specific write payload (10 required fields)
- Token refresh logic writes back to `.env` file

**What a product needs:** An **ERP Adapter Layer** — a plugin interface where each ERP (Warsoft, Tally, Zoho Books, SAP, Oracle) implements a standard contract:

```python
# What you need to build:
class ERPAdapter(ABC):
    @abstractmethod
    def authenticate(self) -> bool: ...
    
    @abstractmethod
    def fetch_unpaid_invoices(self) -> List[StandardInvoice]: ...
    
    @abstractmethod
    def push_payment(self, payment: StandardPayment) -> bool: ...
    
    @abstractmethod
    def parse_invoice(self, raw: dict) -> StandardInvoice: ...
```

---

### 2. 🔴 Invoice Number Validation — `payment_advice_extractor.py` (Lines 268-274)

Your validation is **hardcoded to Hummingbird's invoice format**:

```python
# CURRENT: Only accepts Hummingbird's format
valid_pattern = r'^\d{1,2}(EXT|HB|HBT|HBC)\d+/\d+'
```

This regex will **reject every other company's invoices** (e.g., `INV-2025-001`, `SO/1234`, `GST/MH/2025/456`).

**What a product needs:** Per-tenant configurable invoice validation:

```python
# Each tenant defines their own pattern(s)
tenant_config = {
    "invoice_patterns": [r'^\d{1,2}(EXT|HB|HBT|HBC)\d+/\d+$'],  # Hummingbird
    # vs
    "invoice_patterns": [r'^INV-\d{4}-\d+$', r'^SO/\d+$'],        # Another client
}
```

---

### 3. 🔴 AI Extraction Prompt — `openai_extractor.py` (Lines 151-566)

Your ~400-line prompt is **deeply customized** for specific companies:
- Cipla Limited split invoice number handling
- Royal Enfield 2-column format 
- Invoice formats: `#EXT####/####`, `#HB####/####`
- Indian financial terms (TDS, CGST, SGST, IGST)
- Specific bank reference parsing rules (SCB, HSBC, etc.)

**What a product needs:** A **prompt templating system**:

```python
GENERIC_PROMPT = """
Extract payment details from this PDF.
Invoice format hints: {invoice_format_hints}
Amount columns to look for: {amount_column_hints}
Tax handling: {tax_rules}
Bank reference format: {bank_ref_rules}
"""
```

---

### 4. 🟡 Email Filtering — `payment_advice_extractor.py` (Lines 19-34)

```python
# CURRENT: Hardcoded to specific Indian banks & senders
PAYMENT_SENDERS = [
    'advicesin@sc.com',           # Standard Chartered
    'advising.service@advising.hsbc.co.in',  # HSBC India
    'hsbc.co.in'
]
```

**What a product needs:** Configurable email filters per tenant.

---

### 5. 🟡 Database Schema — `database.py`

Table `warsoft_invoices` is named after Warsoft. Fields like `warsoft_raw_json`, `warsoft_customer_name` are ERP-specific.

**What a product needs:** Rename to generic terms (`erp_invoices`, `erp_raw_json`, `erp_customer_name`).

---

### 6. 🟡 Reconciliation Engine — `reconciliation_engine.py`

Mostly generic! But has embedded assumptions:
- Amount tolerance: `₹10` (Line 101) — should be configurable
- Status values from Warsoft: `overdue`, `pending`, `unpaid`, `paid` (Line 111)
- Confidence thresholds: 80% for MATCHED, 50% for PARTIAL (Lines 121-126)
- Warsoft-specific write payload construction (Lines 248-259)

---

## 🏗️ Productization Architecture

Here's the target architecture you should aim for:

```mermaid
graph TB
    subgraph "Tenant Layer"
        T1["Tenant A<br/>(Hummingbird)"]
        T2["Tenant B<br/>(New Client)"]
        T3["Tenant C<br/>(Future)"]
    end
    
    subgraph "Configuration Layer"
        TC["Tenant Config Store<br/>(JSON/DB)"]
    end
    
    subgraph "Core Engine (Generic)"
        EM["Email Ingestion<br/>Module"]
        PE["PDF Extraction<br/>Module"]
        RE["Reconciliation<br/>Engine"]
        RP["Reporting<br/>Module"]
    end
    
    subgraph "Adapter Layer (Plugins)"
        EA["Email Adapters<br/>Gmail / Outlook / API"]
        PA["Prompt Templates<br/>Per-client PDF rules"]
        ERPA["ERP Adapters<br/>Warsoft / Tally / Zoho / SAP"]
        SA["Storage Adapters<br/>Azure / S3 / GCS"]
    end
    
    subgraph "Data Layer"
        DB["Multi-Tenant DB<br/>(tenant_id column)"]
    end
    
    T1 & T2 & T3 --> TC
    TC --> EM & PE & RE & RP
    EM --> EA
    PE --> PA
    RE --> ERPA
    RP --> SA
    EM & PE & RE & RP --> DB
```

---

## 🗺️ Phased Implementation Roadmap

### Phase 1: Decouple & Abstract (Week 1-2) — Foundation

**Goal:** Separate company-specific logic from core engine without breaking existing functionality.

| Step | File | What to Do |
|------|------|------------|
| 1.1 | Create `config/` | Create a `TenantConfig` class that loads all company-specific settings from a JSON/YAML file |
| 1.2 | `warsoft_client.py` | Extract into `adapters/erp/warsoft_adapter.py`, implement `ERPAdapter` ABC |
| 1.3 | `openai_extractor.py` | Split the 400-line prompt into a **base prompt** + **tenant-specific hints** loaded from config |
| 1.4 | `payment_advice_extractor.py` | Make `PAYMENT_KEYWORDS`, `PAYMENT_SENDERS`, and invoice validation regex configurable |
| 1.5 | `database.py` | Rename `warsoft_invoices` → `erp_invoices`, add `tenant_id` column to all tables |
| 1.6 | `reconciliation_engine.py` | Extract Warsoft write logic into the adapter; make tolerance/thresholds configurable |

**Config file example (`tenants/hummingbird.json`):**

```json
{
  "tenant_id": "hummingbird",
  "company_name": "Hummingbird India",
  
  "email": {
    "provider": "gmail_imap",
    "trusted_senders": ["advicesin@sc.com", "advising.service@advising.hsbc.co.in"],
    "payment_keywords": ["payment advice", "neft", "rtgs", "remittance"],
    "mark_as_read": false
  },
  
  "erp": {
    "type": "warsoft",
    "auth_url": "https://hbinvoiceapiprod.staysimplyfied.com/api/auth/authentication",
    "read_url": "https://hbinvoiceapiprod.staysimplyfied.com/api/ClientInvoice/UnPaidinvoicedata",
    "write_url": "https://hbinvoiceapiprod.staysimplyfied.com/api/ClientInvoice/Push",
    "credentials_env_prefix": "WARSOFT"
  },
  
  "invoice_validation": {
    "patterns": ["\\d{1,2}(EXT|HB|HBT|HBC)\\d+/\\d+"],
    "min_length": 5
  },
  
  "extraction": {
    "pdf_passwords": ["253538", "502000"],
    "invoice_format_hints": "Formats: #EXT####/####, #HB####/####. Watch for Cipla split numbers.",
    "amount_columns": "Three amounts: Bill Amt (gross), TDS, Net Paid. Two amounts: Amount = net, TDS.",
    "tax_type": "indian_tds",
    "bank_ref_priority": ["settlement_reference", "utr", "bank_reference"]
  },
  
  "reconciliation": {
    "amount_tolerance": 10.0,
    "currency": "INR",
    "match_threshold": 80,
    "partial_threshold": 50,
    "auto_push_matched": true
  },
  
  "storage": {
    "type": "azure_blob",
    "sas_url_env": "AZURE_BLOB_SAS_URL"
  }
}
```

---

### Phase 2: Multi-Tenancy (Week 3-4) — Scale

| Step | What to Do |
|------|------------|
| 2.1 | Add **tenant_id** to every database table and API request |
| 2.2 | Create a **Tenant Registry** — a service that loads the right config for each tenant |
| 2.3 | Update the API server to accept `tenant_id` in requests (header or path param) |
| 2.4 | Isolate each tenant's data — they should never see each other's invoices |
| 2.5 | Move from SQLite → PostgreSQL (SQLite doesn't support concurrent multi-tenant writes well) |

---

### Phase 3: ERP Plugin System (Week 5-6) — Plug-and-Play

| Step | What to Do |
|------|------------|
| 3.1 | Define the `ERPAdapter` abstract base class (ABC) |
| 3.2 | Implement `WarsoftAdapter` (wrap your existing code) |
| 3.3 | Implement `TallyAdapter` (huge Indian market) |
| 3.4 | Implement `ZohoBooksAdapter` (popular with SMBs) |
| 3.5 | Create adapter auto-discovery (load from `adapters/erp/` directory) |

```python
# adapters/erp/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class StandardInvoice:
    """Universal invoice format — all ERPs normalize to this"""
    invoice_number: str
    customer_name: str
    invoice_date: str          # YYYY-MM-DD
    total_amount: float
    balance_amount: float
    status: str                # 'unpaid', 'partial', 'paid', 'overdue'
    tax_breakdown: dict        # {"cgst": 0, "sgst": 0, "igst": 0, "vat": 0, ...}
    raw_data: dict             # Original ERP response

@dataclass  
class StandardPayment:
    """Universal payment format — reconciliation engine outputs this"""
    invoice_number: str
    customer_name: str
    invoice_date: str
    net_amount: float
    tax_deducted: float
    gross_amount: float
    bank_reference: str
    transaction_date: str
    pdf_url: str
    pdf_filename: str

class ERPAdapter(ABC):
    @abstractmethod
    def authenticate(self) -> bool: ...
    
    @abstractmethod
    def fetch_unpaid_invoices(self) -> List[StandardInvoice]: ...
    
    @abstractmethod  
    def push_payment(self, payment: StandardPayment) -> bool: ...
    
    @abstractmethod
    def get_invoice_statuses(self) -> dict: ...
    
    @property
    @abstractmethod
    def name(self) -> str: ...
```

---

### Phase 4: Smart Extraction (Week 7-8) — AI Adaptability

Instead of one massive hardcoded prompt, build a **self-learning extraction system**:

| Step | What to Do |
|------|------------|
| 4.1 | Create a **base prompt** (~50 lines) that handles generic payment PDFs |
| 4.2 | Create a **hint injection system** that adds tenant-specific rules from config |
| 4.3 | Store extraction results and let the system **learn** common formats per tenant |
| 4.4 | Add a **feedback loop** — when a human corrects an extraction, save the correction as a new hint |

```python
class SmartExtractor:
    def build_prompt(self, tenant_config):
        base = self.load_base_prompt()           # Generic extraction rules
        hints = tenant_config["extraction"]       # Per-tenant hints
        
        # Example learned rules from past corrections
        learned = self.load_learned_rules(tenant_config["tenant_id"])
        
        return f"""{base}
        
## Client-Specific Invoice Formats
{hints.get('invoice_format_hints', 'No specific format hints.')}

## Amount Column Mapping  
{hints.get('amount_columns', 'Standard: Gross, TDS, Net columns.')}

## Learned Rules from Past Extractions
{learned}
"""
```

---

### Phase 5: Onboarding Experience (Week 9-10) — Product Polish

| Step | What to Do |
|------|------------|
| 5.1 | Build an **onboarding wizard** in the frontend |
| 5.2 | Let users configure: email source, ERP type, invoice format, PDF passwords |
| 5.3 | Run a **test reconciliation** with sample data during onboarding |
| 5.4 | Auto-generate the tenant config JSON from the wizard |
| 5.5 | Add **role-based access control** (admin, viewer, reconciler) |

---

## ⚠️ Critical Things to Remember

### 1. Don't Break Hummingbird While Productizing
> [!CAUTION]
> Your first customer (Hummingbird) is running in production. Every refactor must be **backwards compatible**. 
> Use feature flags and the adapter pattern so the existing Warsoft integration continues working unchanged.

### 2. Invoice Format Is the #1 Productization Blocker
> [!IMPORTANT]
> Every company has different invoice number formats. Your current regex `\d{1,2}(EXT|HB|HBT|HBC)\d+/\d+` is the **single biggest barrier** to serving new clients. Make this configurable FIRST.

### 3. The AI Prompt Is Your Competitive Moat (But Also Your Biggest Risk)
> [!WARNING]
> Your 400-line extraction prompt is **extremely detailed and effective** for Hummingbird's payment formats. But it contains rules that will **actively harm** extraction for other clients (e.g., the Cipla split-number logic will cause false positives for other companies). You MUST template it.

### 4. India-Specific Tax Logic Isn't Universal
> [!NOTE]
> Your system assumes TDS (Tax Deducted at Source) — an Indian-specific concept. If you ever want international clients, you'll need to abstract the tax model:
> - India: TDS, CGST, SGST, IGST
> - US: Sales tax, withholding
> - EU: VAT
> - UK: VAT reverse charge

### 5. Email as Source Won't Scale
> [!IMPORTANT]
> IMAP email scanning works for one client. For a product, you'll also need:
> - **API upload** (client pushes PDFs directly)
> - **SFTP/folder watch** (enterprise standard)
> - **Webhook** (bank sends notification)
> - **Outlook/Exchange** (not just Gmail)

### 6. SQLite → PostgreSQL Is Non-Negotiable
> [!WARNING]
> SQLite cannot handle concurrent multi-tenant writes. For a product, migrate to PostgreSQL with proper tenant isolation (either schema-per-tenant or `tenant_id` column with RLS).

---

## 📊 Priority Matrix

| Change | Impact | Effort | Do First? |
|--------|--------|--------|-----------|
| Configurable invoice patterns | 🔴 Critical | 🟢 Low | ✅ YES |
| ERP adapter interface | 🔴 Critical | 🟡 Medium | ✅ YES |
| Prompt templating | 🔴 Critical | 🟡 Medium | ✅ YES |
| Tenant config system | 🔴 Critical | 🟢 Low | ✅ YES |
| DB rename + tenant_id | 🟡 Important | 🟢 Low | ✅ YES |
| Email source plugins | 🟡 Important | 🟡 Medium | Phase 2 |
| SQLite → PostgreSQL | 🟡 Important | 🔴 High | Phase 2 |
| Onboarding wizard | 🟡 Important | 🔴 High | Phase 5 |
| Multi-country tax | 🟢 Nice to have | 🔴 High | Phase 5+ |
| Self-learning prompts | 🟢 Nice to have | 🔴 High | Phase 4+ |

---

## 🎯 The "Day 1" Checklist — Minimum for a Second Client

If you want to serve **just one more client** tomorrow, here's the absolute minimum:

- [ ] Move invoice validation regex to config
- [ ] Move PDF passwords to config  
- [ ] Move email senders/keywords to config
- [ ] Create `ERPAdapter` ABC + `WarsoftAdapter` implementation
- [ ] Template the OpenAI prompt (separate base from client-specific rules)
- [ ] Add `tenant_id` to database tables
- [ ] Create a tenant config JSON for Hummingbird (proving existing behavior works through config)
- [ ] Create a tenant config JSON for the new client
- [ ] Implement ERP adapter for new client's accounting system

**If the second client also uses Warsoft** — you only need steps 1-7 (the adapter is reusable).

---

## 💡 Product Positioning

Your system has a **genuine competitive advantage**: it combines email ingestion + AI PDF extraction + ERP reconciliation + auto-push in one flow. Most competitors handle only 1-2 of these steps.

Position it as:

> **"Automated Payment Reconciliation as a Service"**
> 
> Connect your email → We extract payment advices with AI → Match against your ERP invoices → Auto-mark as paid
> 
> Supported ERPs: Warsoft, Tally, Zoho Books, SAP (coming soon)
> 
> Zero manual data entry. 8 AM daily auto-reconciliation. 95%+ match accuracy.
