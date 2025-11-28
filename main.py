from datetime import date
from typing import List, Optional, Literal, Dict, Any, Union

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr
from pydantic import Field

from crm_adapter import (
    record_call_start,
    record_call_result,
    resend_invoice,
    update_contact,
    log_inbound_call,
)

# ---------- App ----------

app = FastAPI(title="Mainline AR Backend", version="1.0.0")


# ---------- Shared Schemas ----------

class InvoiceInfo(BaseModel):
    invoice_number: str
    amount: float
    due_date: Optional[date] = None
    days_overdue: Optional[int] = None
    description: Optional[str] = None


class ContactInfo(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None  # e.g. "AP", "Owner", "Manager"


class CallbackPreference(BaseModel):
    preferred_date: Optional[date] = None
    preferred_time_range: Optional[str] = None  # "9-11AM", etc.
    timezone: Optional[str] = None


# ---------- 1. (Optional) Call Start ----------

class CallStartPayload(BaseModel):
    task_id: str
    direction: Literal["outbound", "inbound"] = "outbound"
    to_phone: str

    account_id: Optional[str] = None
    account_name: Optional[str] = None
    contact: Optional[ContactInfo] = None
    invoices: List[InvoiceInfo] = []
    metadata: Dict[str, Any] = Field(default_factory=dict)


@app.post("/vapi/call-start")
def vapi_call_start(payload: CallStartPayload):
    """
    Optional: can be called by Vapi / your system when a call is initiated.
    Currently just logs to CRM adapter.
    """
    record_call_start(payload.task_id, payload.dict())
    return {"status": "ok"}


# ---------- 2. Call Result (Core Endpoint) ----------

class CallResultPayload(BaseModel):
    """
    This is called by Vapi `call-result` tool at the END of every call.
    Your Vapi configuration currently sends (at minimum):

    - task_id (string, required in tool)
    - outcome (string, required in tool)
    - Optional: notes, reason, call_id, new_contact, promise_date,
               voicemail_left, confirmed_email, callback_preference,
               transfer_to_accounting
    """

    task_id: Optional[str] = None
    call_id: Optional[str] = None

    # Direction defaults to outbound (AI collection calls),
    # but inbound calls can set "inbound" later if needed.
    direction: Literal["outbound", "inbound"] = "outbound"

    # Outcome MUST be one of these; keep in sync with your prompt + Vapi config.
    outcome: Literal[
        "connected_right_person",
        "connected_wrong_person",
        "no_answer",
        "voicemail_left",
        "promise_to_pay",
        "dispute",
        "needs_invoice_resent",
        "callback_requested",
        "refused",
        "other",
    ]

    outcome_detail: Optional[str] = None

    invoices: List[InvoiceInfo] = []

    # If the client commits to a date:
    promise_date: Optional[date] = None

    expected_payment_method: Optional[str] = None  # e.g. "etransfer", "cheque"

    # High-level reason label: did_not_receive / waiting_approval / dispute / cash_flow_issue / forgot / other
    reason: Optional[str] = None

    confirmed_email: Optional[EmailStr] = None
    new_contact: Optional[ContactInfo] = None

    transfer_to_accounting: bool = False

    # Vapi tool currently sends this as a string; support both string and structured.
    callback_preference: Optional[Union[str, CallbackPreference]] = None

    voicemail_left: bool = False

    notes: Optional[str] = None

    # Raw / debug payload if you choose to send it from Vapi later:
    raw: Optional[Dict[str, Any]] = None


@app.post("/vapi/call-result")
def vapi_call_result(payload: CallResultPayload):
    """
    Core logging endpoint for all AR assistant outcomes.
    Called exactly once at the end of the call.
    """

    # If new_contact is provided here, we can opportunistically sync it.
    if payload.new_contact:
        # Use whatever identifier we have: prefer explicit account, else task_id.
        account_id = payload.task_id
        account_name = None
        update_contact(
            account_id=account_id,
            account_name=account_name,
            new_contact=payload.new_contact.dict(exclude_none=True),
        )

    data = payload.dict(exclude_none=True)
    record_call_result(data)

    return {"status": "ok"}


# ---------- 3. Resend Invoice ----------

class ResendInvoicePayload(BaseModel):
    """
    Aligns with your Vapi `resend-invoice` tool:

    - task_id:     string (optional)
    - invoice_number: string (required)
    - send_to_email: string (required)
    """
    task_id: Optional[str] = None
    invoice_number: str
    send_to_email: EmailStr
    requested_by: Optional[str] = "vapi"


@app.post("/vapi/resend-invoice")
def vapi_resend_invoice(payload: ResendInvoicePayload):
    success = resend_invoice(payload.invoice_number, payload.send_to_email)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to resend invoice")
    return {"status": "ok"}


# ---------- 4. Update Contact ----------

class UpdateContactPayload(BaseModel):
    """
    Aligns with your Vapi `update-contact` tool:

    - task_id: string (required in Vapi tool)
    - new_contact: { name, phone, email, role }
    """

    task_id: Optional[str] = None
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    new_contact: ContactInfo


@app.post("/vapi/update-contact")
def vapi_update_contact(payload: UpdateContactPayload):
    # Prefer explicit account_id / account_name if provided.
    account_id = payload.account_id or payload.task_id
    account_name = payload.account_name

    if not (account_id or account_name):
        raise HTTPException(status_code=400, detail="Missing account identifier")

    update_contact(
        account_id=account_id,
        account_name=account_name,
        new_contact=payload.new_contact.dict(exclude_none=True),
    )
    return {"status": "ok"}


# ---------- 5. (Optional) Inbound Call Log ----------

class InboundCallLogPayload(BaseModel):
    from_phone: str
    reason: Optional[str] = None
    invoices: List[InvoiceInfo] = []
    callback_preference: Optional[CallbackPreference] = None
    notes: Optional[str] = None


@app.post("/vapi/inbound-log")
def vapi_inbound_log(payload: InboundCallLogPayload):
    log_inbound_call(payload.dict(exclude_none=True))
    return {"status": "ok"}


# ---------- Healthcheck ----------

@app.get("/health")
def health():
    return {"status": "ok"}
