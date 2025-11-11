from typing import Dict, Any, Optional


def record_call_start(task_id: str, payload: Dict[str, Any]) -> None:
    # Here you would:
    # - Insert a "call started" row in your CRM/DB
    # - Or log to your AR tracking table
    print(f"[CRM] Call start for task {task_id}: {payload}")


def record_call_result(data: Dict[str, Any]) -> None:
    # Here you would:
    # - Upsert call outcome into your AR system
    # - Link by task_id, update status, store promise_date, etc.
    print(f"[CRM] Call result: {data}")


def resend_invoice(invoice_number: str, email: str) -> bool:
    # Here you would:
    # - Trigger your real email system / ERP / Inspect Point / QB logic
    # - For now, just log it out.
    print(f"[CRM] Resend invoice {invoice_number} to {email}")
    return True


def update_contact(
    account_id: Optional[str],
    account_name: Optional[str],
    new_contact: Dict[str, Any],
) -> None:
    # Here you would:
    # - Attach this contact to the account in CRM/DB
    # - Use account_id or account_name or task_id mapping
    print(f"[CRM] Update contact for {account_id or account_name}: {new_contact}")


def log_inbound_call(data: Dict[str, Any]) -> None:
    # Here you would:
    # - Create inbound call record linked to phone/account
    # - Possibly enqueue a follow-up task
    print(f"[CRM] Inbound call log: {data}")
