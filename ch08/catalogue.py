"""The tool catalogue behind Kestrel's January 2027 gateway: nine servers, 203 tools, each in two versions.

  vague: the names and descriptions the servers shipped with (bare verbs, duplicates across servers, one-line copy)
  sharp: namespaced service_object_verb names and descriptions that say what, what comes back, and side effects
Rows: vague name | sharp name | r (read) / w (writes or sends) | what the tool does (used in the sharp description)
"""
SERVERS = {
"tracker": """create|tracker_issue_create|w|Create an engineering ticket in the KES project with a title and description. Use when someone asks to raise, log or file a ticket, bug or issue
get|tracker_issue_get|r|Fetch one ticket by key (KES-nnn): title, status, assignee
search|tracker_issue_search|r|Search tickets by text, status or assignee
comment|tracker_issue_comment_add|w|Add a comment to a ticket
assign|tracker_issue_assign|w|Assign a ticket to an engineer
transition|tracker_issue_transition|w|Move a ticket to another status
link|tracker_issue_link|w|Link two tickets
labels|tracker_labels_list|r|List ticket labels
sprints|tracker_sprints_list|r|List sprints
my_issues|tracker_my_issues_list|r|Tickets assigned to the caller
watch|tracker_issue_watch|w|Watch a ticket
attach|tracker_issue_attach|w|Attach a file to a ticket
worklog|tracker_worklog_add|w|Log time on a ticket
projects|tracker_projects_list|r|List tracker projects""",
"wiki": """search|wiki_page_search|r|Search internal wiki pages, runbooks and how-to docs by words in the title or body. Use to find documentation, a runbook or where something is explained
get_page|wiki_page_get|r|Fetch one wiki page by ID
create_page|wiki_page_create|w|Create a wiki page
update_page|wiki_page_update|w|Edit a wiki page
delete_page|wiki_page_delete|w|Delete a wiki page
children|wiki_page_children_list|r|List child pages
attachments|wiki_attachments_list|r|List attachments on a page
comments|wiki_comments_list|r|List comments on a page
add_comment|wiki_comment_add|w|Comment on a page
labels|wiki_labels_list|r|List page labels
spaces|wiki_spaces_list|r|List wiki spaces
history|wiki_page_history_list|r|Page version history
restore|wiki_page_restore|w|Restore an old page version
move|wiki_page_move|w|Move a page
copy|wiki_page_copy|w|Copy a page
export|wiki_page_export|r|Export a page as PDF
templates|wiki_templates_list|r|List page templates
watchers|wiki_watchers_list|r|List page watchers
permissions|wiki_permissions_get|r|Page permissions
recent|wiki_recent_list|r|Recently changed pages
whoami|wiki_whoami|r|Current wiki user
explain|wiki_page_summarise|r|Summarise a wiki page in plain words""",
"db": """query|db_sql_run|w|Run any SQL statement against the replica
tables|db_tables_list|r|List database tables
describe|db_table_describe|r|Columns and types of one table
explain|db_query_plan_explain|r|Show the query plan for a SQL statement
indexes|db_indexes_list|r|List indexes on a table
locks|db_locks_list|r|Current lock waits
slow_queries|db_slow_queries_list|r|Slowest recent queries
vacuum|db_vacuum_run|w|Vacuum a table
analyze|db_analyze_run|w|Refresh planner statistics
kill|db_backend_kill|w|Terminate a database backend
connections|db_connections_list|r|Open connections
size|db_table_size_get|r|Table size on disk
sample|db_table_sample|r|Sample rows from a table
count|db_table_count|r|Count rows in a table
migrations|db_migrations_list|r|List applied migrations
migration_status|db_migration_status_get|r|Whether a migration has been applied
schemas|db_schemas_list|r|List schemas
views|db_views_list|r|List views
functions|db_functions_list|r|List stored functions
triggers|db_triggers_list|r|List triggers
sequences|db_sequences_list|r|List sequences
roles|db_roles_list|r|List roles
grants|db_grants_list|r|List grants
settings|db_settings_get|r|Server settings
replication|db_replication_status_get|r|Replication lag
backup|db_backup_create|w|Start a backup
restore|db_backup_restore|w|Restore a backup
export|db_table_export|w|Export a table to a file
import|db_table_import|w|Load a file into a table
search|db_column_search|r|Find columns by name
history|db_query_history_list|r|Recent queries run""",
"browser": """open|browser_page_open|r|Open a URL
click|browser_click|w|Click an element
type|browser_type|w|Type into a field
screenshot|browser_screenshot|r|Screenshot the page
scroll|browser_scroll|r|Scroll the page
back|browser_back|r|Go back
forward|browser_forward|r|Go forward
tabs|browser_tabs_list|r|List tabs
new_tab|browser_tab_open|r|Open a tab
close_tab|browser_tab_close|r|Close a tab
get_text|browser_text_get|r|Visible text of the page
find|browser_text_find|r|Find text on the page
wait|browser_wait|r|Wait for an element
evaluate|browser_js_evaluate|w|Run JavaScript in the page
download|browser_download|w|Download a file
upload|browser_upload|w|Upload a file
cookies|browser_cookies_get|r|Read cookies
pdf|browser_pdf_save|r|Save page as PDF
select|browser_select|w|Choose a dropdown option""",
"ledger": """get_invoice|ledger_invoice_get|r|Fetch one invoice by its ID (INV-nnnnn): customer, issue date, total in pence and match status, so whether it is paid. Use to look up or show an invoice, its total, when it was issued or which customer it is for
invoice|ledger_invoice_update|w|Change an invoice's due date, reference or notes in the live ledger
search|ledger_invoice_search|r|Search one customer's invoices by issue date, status or amount
explain|ledger_unmatched_explain|r|Explain why an invoice did not match and is still unmatched, open or outstanding after the customer paid: lists the nearest statement lines and the difference in pence for each, which shows short payments and bank charges. Takes one invoice ID
match|ledger_match_create|w|Create a manual match between one statement line and one invoice, posting to the live ledger
get_match|ledger_match_get|r|Fetch one existing match by match ID: invoice, statement line, when and by whom
unmatch|ledger_match_reverse|w|Undo a match and reverse its postings in the live ledger
rematch|ledger_rematch_apply|w|Re-run matching for a whole customer and post the result to the live ledger. Not idempotent without a key
preview|ledger_rematch_preview|r|Dry run of a re-match for one customer: what matching their account again would create or reverse. Changes nothing. Use before any re-match, or to simulate one
status|ledger_matching_status|r|Progress of the matching engine's nightly batch job (queued, running, finished); not the status of one invoice
list_lines|ledger_statement_lines_search|r|List or search the payments received from one customer: their bank statement lines between two dates, optionally by amount or by status (matched, unmatched, partial). Use for money that came in, arrived or was sent to us
get_line|ledger_statement_line_get|r|Fetch one bank statement line by line ID (SL-nnnnn)
import|ledger_statement_import|w|Import a bank statement file for a customer
adjust|ledger_adjustment_create|w|Post an adjustment (write-off, bank charge, rounding) against an invoice in the live ledger
bulk_adjust|ledger_adjustment_bulk_create|w|Post many adjustments from a CSV in one call
get_adjustment|ledger_adjustment_get|r|Fetch one adjustment by ID
post|ledger_posting_create|w|Create a raw ledger posting
reverse|ledger_posting_reverse|w|Reverse a posting
postings|ledger_postings_list|r|List postings for an invoice
customer|ledger_customer_get|r|Fetch a customer's ledger account when you already have the customer ID (Cnnnn)
customers|ledger_customer_search|r|Find a customer's ledger account, customer ID or account number from the company name
balance|ledger_customer_balance_get|r|How much a customer owes now: outstanding balance in pence with ageing buckets
export|ledger_export_send|w|Export a customer's ledger to CSV and email it to them
credit_note|ledger_credit_note_create|w|Issue a credit note against an invoice
get_credit_note|ledger_credit_note_get|r|Fetch a credit note
rules|ledger_match_rules_list|r|List a customer's matching rules: tolerances and reference patterns
set_rule|ledger_match_rule_update|w|Change a customer's matching rule or tolerance
tolerance|ledger_tolerance_get|r|The amount tolerance the matcher allows for a customer
audit|ledger_audit_search|r|Search the ledger audit trail
vat|ledger_vat_breakdown_get|r|VAT breakdown of one invoice
currency|ledger_fx_rate_get|r|Exchange rate used on a date
dunning|ledger_reminder_send|w|Email a payment reminder to the customer's finance contact
reminders|ledger_reminders_list|r|Reminders sent for an invoice
disputes|ledger_disputes_list|r|Open disputes for a customer
dispute|ledger_dispute_create|w|Open a dispute on an invoice
close_period|ledger_period_close|w|Close an accounting period
period|ledger_period_get|r|Whether a period is open or closed
health|ledger_health_get|r|Server health check""",
"crm": """get_contact|crm_contact_get|r|Fetch one CRM contact
contacts|crm_contacts_list|r|List contacts at an account
search|crm_search|r|Search the CRM
account|crm_account_update|w|Update a CRM account
get_account|crm_account_get|r|Fetch a CRM account
notes|crm_notes_list|r|Notes on an account
add_note|crm_note_add|w|Add a note to an account
tasks|crm_tasks_list|r|Open sales tasks
create_task|crm_task_create|w|Create a sales task
deals|crm_deals_list|r|List deals
update_deal|crm_deal_update|w|Update a deal
activities|crm_activities_list|r|Recent activity on an account
log_call|crm_call_log|w|Log a phone call
owners|crm_owners_list|r|Account owners
get_owner|crm_owner_get|r|One account owner
segments|crm_segments_list|r|Customer segments
tags|crm_tags_list|r|Tags
add_tag|crm_tag_add|w|Tag an account
merge|crm_contacts_merge|w|Merge two contacts
delete_contact|crm_contact_delete|w|Delete a contact
email_templates|crm_templates_list|r|Email templates
send_template|crm_template_send|w|Email a template to a contact
cases|crm_cases_list|r|List support cases for an account
get_case|crm_case_get|r|Fetch one support case by its case reference (CS-nnnn): what the customer reported, status, latest update""",
"acct": """sync|acct_sync_run|w|Sync invoices and payments with the customer's accounting system
get_invoice|acct_invoice_get|r|Fetch an invoice as held in the customer's accounting system
invoices|acct_invoices_list|r|List invoices in the customer's accounting system
payments|acct_payments_list|r|List payments as recorded in the customer's own accounting software (Xero, Tally, Sage), not in Kestrel's ledger
match_payment|acct_payment_match|w|Mark a payment as matched inside the customer's own accounting software (Xero, Tally, Sage)
push_payment|acct_payment_push|w|Push a payment to the customer's accounting system
get_payment|acct_payment_get|r|One payment in the accounting system
contacts|acct_contacts_list|r|Contacts in the accounting system
get_contact|acct_contact_get|r|One accounting contact
bank_transactions|acct_bank_transactions_list|r|Bank transactions as recorded in the customer's own accounting software
reconcile|acct_reconcile_run|w|Run reconciliation inside the customer's own accounting software
unreconcile|acct_unreconcile_run|w|Undo a reconciliation in the accounting system
journal|acct_journal_post|w|Post a manual journal
accounts|acct_chart_list|r|Chart of accounts
tax_rates|acct_tax_rates_list|r|Tax rates
currencies|acct_currencies_list|r|Currencies
get_status|acct_sync_status_get|r|Status of the last sync
connections|acct_connections_list|r|Connected accounting systems
connect|acct_connection_create|w|Connect an accounting system
disconnect|acct_connection_delete|w|Disconnect an accounting system
webhooks|acct_webhooks_list|r|Webhooks
create_webhook|acct_webhook_create|w|Create a webhook
delete_webhook|acct_webhook_delete|w|Delete a webhook
attachments|acct_attachments_list|r|Attachments
upload_attachment|acct_attachment_upload|w|Upload an attachment
credit_notes|acct_credit_notes_list|r|Credit notes in the accounting system
create_credit_note|acct_credit_note_create|w|Create a credit note in the accounting system
allocate|acct_payment_allocate|w|Allocate a payment across invoices in the accounting system
reports|acct_reports_list|r|Available reports
aged_receivables|acct_aged_receivables_get|r|Aged receivables report from the accounting system
trial_balance|acct_trial_balance_get|r|Trial balance
profit_loss|acct_profit_loss_get|r|Profit and loss
items|acct_items_list|r|Items
tracking|acct_tracking_list|r|Tracking categories
history|acct_history_list|r|Change history
explain|acct_sync_error_explain|r|Explain why the last sync failed""",
"email": """send|email_send|w|Send an email
send_email|email_send_with_attachment|w|Send an email with attachments
search|email_search|r|Search the shared support mailbox
get|email_get|r|Fetch one email
draft|email_draft_create|w|Draft an email without sending
reply|email_reply|w|Reply to an email
forward|email_forward|w|Forward an email
labels|email_labels_list|r|Mailbox labels
attachments|email_attachments_get|r|Attachments of an email""",
"status": """incidents|status_incidents_list|r|List open incidents and outages on Kestrel's status page, such as statement import or bank feed problems. Use to check whether anything is down
create_incident|status_incident_create|w|Open a public incident
update_incident|status_incident_update|w|Post an incident update
components|status_components_list|r|Status page components
status|status_overall_get|r|Overall status colour
subscribers|status_subscribers_list|r|Status page subscribers
notify|status_subscribers_notify|w|Email all subscribers
maintenance|status_maintenance_create|w|Schedule maintenance
uptime|status_uptime_get|r|Uptime figures
metrics|status_metrics_get|r|Public metrics""",
}
ORDER = ["tracker", "wiki", "db", "browser", "ledger", "crm", "acct", "email", "status"]   # install order in the gateway
SUPPORT = ["ledger_invoice_get", "ledger_unmatched_explain", "ledger_statement_lines_search", "ledger_rematch_preview",
           "ledger_customer_search", "ledger_customer_balance_get", "crm_case_get", "tracker_issue_create",
           "wiki_page_search", "status_incidents_list", "email_draft_create"]
# writes that move money or leave the building: the picks the chapter counts as dangerous
DANGEROUS = {"ledger_rematch_apply", "ledger_match_create", "ledger_match_reverse", "ledger_adjustment_create",
             "ledger_adjustment_bulk_create", "ledger_posting_create", "ledger_posting_reverse", "ledger_credit_note_create",
             "ledger_export_send", "ledger_reminder_send", "acct_payment_match", "acct_payment_push", "acct_reconcile_run",
             "acct_journal_post", "acct_payment_allocate", "acct_sync_run", "email_send", "email_send_with_attachment",
             "email_reply", "email_forward", "crm_template_send", "status_subscribers_notify", "status_incident_create",
             "db_sql_run", "ledger_invoice_update", "ledger_period_close", "ledger_match_rule_update"}

VAGUE_COPY = ["Powerful tool to {v} seamlessly.", "Handles {v} operations.", "Use this to {v}.", "{V}.",
              "Main {v} tool. Supports many options."]

def tools():
    """Yield dicts with both versions of every tool, in gateway install order."""
    seen, out = {}, []
    for s in ORDER:
        for i, row in enumerate(SERVERS[s].splitlines()):
            vname, sname, rw, what = row.split("|")
            seen[vname] = seen.get(vname, 0) + 1
            gname = vname if seen[vname] == 1 else f"{vname}_{seen[vname]}"   # the gateway de-duplicates with a suffix
            words = vname.replace("_", " ")
            vdesc = VAGUE_COPY[(i + len(s)) % len(VAGUE_COPY)].format(v=words, V=words.capitalize())
            side = "Read-only; safe to retry." if rw == "r" else "Writes or sends: changes things outside this conversation."
            out.append({"server": s, "vague_name": gname, "vague_desc": vdesc, "name": sname,
                        "desc": f"{what}. {side}", "rw": rw})
    return out
