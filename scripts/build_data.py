"""Writes the sample corpus (a fictional product) and the request sets."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# doc id: (topic, three facts)
DOCS = {
 "auth-sso": ("single sign-on", "Single sign-on now supports SAML 2.0 and OpenID Connect providers.", "Only workspace owners can enable single sign-on for a workspace.", "Password login stays available for 14 days after single sign-on is enabled."),
 "auth-mfa": ("multi-factor authentication", "Multi-factor authentication supports authenticator apps and security keys.", "SMS codes are no longer accepted as a second factor.", "Each user receives 8 recovery codes during enrolment."),
 "api-rate-limits": ("API rate limits", "The API allows 600 requests per minute for each access token.", "Requests over the limit receive HTTP status 429 with a retry header.", "Bulk endpoints count as 5 requests against the rate limit."),
 "api-pagination": ("API pagination", "List endpoints now use cursor pagination instead of page numbers.", "The default page size is 50 records and the maximum is 200.", "Clients that send page numbers receive an error, so this is a breaking change."),
 "api-webhooks": ("webhooks", "Webhooks are signed with an HMAC SHA-256 header.", "Failed webhook deliveries are retried 5 times with exponential backoff.", "Developers can replay any delivery from the last 7 days."),
 "billing-invoices": ("invoices", "Invoices are generated on the first day of each month.", "Administrators can download invoices as PDF files from the billing page.", "A purchase order number can be added to every invoice."),
 "billing-seats": ("seat billing", "New seats are charged on a pro rata basis for the current month.", "Removing a seat takes effect at the next billing cycle.", "Guest users do not consume a paid seat."),
 "data-export": ("data export", "Workspace data can be exported as CSV or JSON.", "Export links expire 24 hours after they are created.", "Only administrators can start a full workspace export."),
 "data-retention": ("data retention", "Deleted projects are kept for 30 days before permanent removal.", "Retention periods can be set from 90 days to 7 years.", "Legal holds override every retention rule."),
 "audit-logs": ("audit logs", "Audit logs record sign-ins, permission changes and exports.", "Audit log entries are kept for 365 days on the enterprise plan.", "Logs can be streamed to an external monitoring system."),
 "roles": ("roles and permissions", "Custom roles can be built from 24 separate permissions.", "The viewer role cannot edit or delete any record.", "Role changes take effect at the next request without a new sign-in."),
 "notifications": ("notifications", "Users can mute notifications for individual projects.", "Email digests are sent daily at 8 in the morning local time.", "Mentions always trigger a notification even in muted projects."),
 "mobile-offline": ("mobile offline mode", "The mobile app now lets users view and edit tasks while offline.", "Offline edits sync automatically when the connection returns.", "Attachments larger than 25 MB are not stored for offline use."),
 "search": ("search", "Search now covers task comments and attachment names.", "Filters can be saved and shared with other members.", "Results are limited to records the user is allowed to see."),
 "integrations-chat": ("chat integration", "The chat integration posts task updates to a selected channel.", "Users can create a task from any chat message.", "Workspace administrators must approve the integration before use."),
 "integrations-calendar": ("calendar sync", "Calendar sync sends due dates to external calendars.", "Sync runs every 15 minutes.", "Changes made in the external calendar are not copied back."),
 "sdk-python": ("Python SDK", "Version 3 of the Python SDK requires Python 3.10 or newer.", "The SDK retries idempotent requests 3 times by default.", "The old client class was removed, which breaks existing imports."),
 "sdk-javascript": ("JavaScript SDK", "The JavaScript SDK now ships with TypeScript type definitions.", "Every method returns a promise instead of accepting a callback.", "The package size was reduced to 42 KB."),
 "attachments": ("file attachments", "The maximum attachment size is 100 MB per file.", "Uploaded files are scanned for malware before download is allowed.", "Image previews are generated for PNG and JPEG files."),
 "templates": ("project templates", "Any project can be saved as a template.", "Templates keep task structure and assignee roles but not comments.", "Administrators can restrict who publishes templates."),
 "dashboards": ("dashboards", "Dashboards support up to 12 widgets each.", "Widgets refresh every 5 minutes.", "Dashboards can be shared as read-only links inside the workspace."),
 "accessibility": ("accessibility", "All main screens can be operated with the keyboard alone.", "A high contrast theme is available in personal settings.", "Screen reader labels were added to every form field."),
}

(ROOT / "corpus").mkdir(exist_ok=True)
for name, (topic, *facts) in DOCS.items():
    body = f"Product notes about {topic}.\n\n" + "\n".join(facts)
    (ROOT / "corpus" / f"{name}.txt").write_text(body + "\n", encoding="utf-8")

topics = [(t, f) for t, *f in DOCS.values()]
requests = {
    "contexts": [f"Write a release note for {t}. Notes: {' '.join(f[:2])}" for t, f in topics]
                + [f"Write an administrator release note for {t}. Notes: {' '.join(f[1:])}" for t, f in topics[:8]],
    "dev": [f"What is new in {t}?" for t, _ in topics[:5]],
    "held_out": [f"Release note covering {t} changes" for t, _ in topics]
                + [f"Summarise updates to {t} for administrators" for t, _ in topics[:8]],
}
(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "data" / "requests.json").write_text(json.dumps(requests, indent=2), encoding="utf-8")
print(len(DOCS), {k: len(v) for k, v in requests.items()})
