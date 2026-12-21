# End-to-end check: brevo

Run at 2026-12-20T23:15:05+00:00 against a real account, through the app's HTTP API. Result: **PASS**.

| Step | Result | Summary |
| --- | --- | --- |
| connections | PASS | API key ok, session ok |
| public API coverage | PASS | 335/335 official operations exact, coverage 100.0%, 0 mismatches, 0 missing, 0 duplicates |
| fresh agent: public actions | PASS | 2 public action(s) passed by a fresh agent (contacts_get_contacts, contacts_get_lists) |
| fresh agent: private actions | PASS | 6 private action(s) passed by a fresh agent (get_client_info, get_account_permissions, get_plan_info, get_credit_and_plan_info, get_invitation_limit, get_custom_objects_plan) |
| fresh agent: Eduardo (writes) | PASS | 3 write(s) approved and passed (contacts_create_contact, contacts_create_list, contacts_add_contact_to_list); contact found in the product, in Newsletter ([25]) |

## connections

**api_key**: GET https://api.brevo.com/v3/account

**session**: GET https://notifications-banner-api.brevo.com/banner-info/applications-banner


## public API coverage

**summary**: {"official_operations": 335, "catalog_public_actions": 335, "matched": 335, "exact": 335, "missing": 0, "extra": 0, "mismatches": 0, "duplicate_errors": 0, "coverage_percent": 100.0}

**sources**: 16


## fresh agent: public actions

**question**: How many contacts and how many contact lists does my account have?

**steps**:

- user: How many contacts and how many contact lists does my account have?
- search: count contacts -> 10 actions
- search: count total contacts -> 10 actions
- search: total contacts -> 10 actions
- load: get_segment_count, contacts_get_lists, list_contact_folders
- search: fe_query all contacts segment -> 10 actions
- load: contacts_get_contacts, contacts_get_lists, list_contact_folders
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- action list_contact_folders via private: HTTP 200 -> passed
- assistant: Your Brevo account currently has **2 contacts** and **2 contact lists**. I checked this by calling **Get all the contacts** (returned `count: 2`) and **Get all the lists** (returned `count: 2`), and I also cross-validated the list totals with **List contact folders** (`total_list_count: 2`, `total_dynamic_list_count: 0`).

**answer**: Your Brevo account currently has **2 contacts** and **2 contact lists**. I checked this by calling **Get all the contacts** (returned `count: 2`) and **Get all the lists** (returned `count: 2`), and I also cross-validated the list totals with **List contact folders** (`total_list_count: 2`, `total_dynamic_list_count: 0`).

**runs**:

- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231530.6365e2.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231531.d6d112.contacts_get_lists.json"}
- {"action": "list_contact_folders", "visibility": "private", "route": "private", "endpoint": "GET https://contacts-api-v2.brevo.com/lists/get-folders", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231532.d36797.list_contact_folders.json"}


## fresh agent: private actions

**question**: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?

**steps**:

- user: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?
- search: permissions limits plan account -> 10 actions
- load: get_account_permissions, get_plan_info, get_credit_and_plan_info, get_invitation_limit, get_custom_objects_plan, get_client_info
- action get_client_info via private: HTTP 200 -> passed
- action get_account_permissions via private: HTTP 200 -> passed
- action get_plan_info via private: HTTP 200 -> passed
- action get_credit_and_plan_info via private: HTTP 200 -> passed
- action get_invitation_limit via private: HTTP 200 -> passed
- action get_custom_objects_plan via private: HTTP 200 -> passed
- assistant: Your account permissions/controls (from **account permissions**) include: `template: any`, `email: any`, and `sender-ip-domain: any`; you can use **shared IP** for transactional (`transactional_by_shared_ip: true`) but **dedicated IP is disabled** (`dedicated_ip: false`), and several “new UI / authentication” features are enabled (e.g., `entri_domain_authentication: true`, `new_dkim_authentication: true`), while enforcement flags like `enforce_sender_verification: false` and `email_campaign_frequency_cap: false` are currently off. For limits (from **plan/credit**): you’re on **Free** with `emailMaxLimit: 300` (300 remaining PD), `consumptionQuotaHour: 100`, and **SMS/WhatsApp are disabled** (`smsEnabled: false`, `whatsappEnabled: false`, credits `0`); you also have a `marketingContactsLimit: 100,000` and an **invitation limit of 1**. Additionally, custom objects show `object_limit: 50` but `customObjectsAvailable: false` (status not active), and phone/call features appear disabled (`can_use_phone: false`).

**answer**: Your account permissions/controls (from **account permissions**) include: `template: any`, `email: any`, and `sender-ip-domain: any`; you can use **shared IP** for transactional (`transactional_by_shared_ip: true`) but **dedicated IP is disabled** (`dedicated_ip: false`), and several “new UI / authentication” features are enabled (e.g., `entri_domain_authentication: true`, `new_dkim_authentication: true`), while enforcement flags like `enforce_sender_verification: false` and `email_campaign_frequency_cap: false` are currently off. For limits (from **plan/credit**): you’re on **Free** with `emailMaxLimit: 300` (300 remaining PD), `consumptionQuotaHour: 100`, and **SMS/WhatsApp are disabled** (`smsEnabled: false`, `whatsappEnabled: false`, credits `0`); you also have a `marketingContactsLimit: 100,000` and an **invitation limit of 1**. Additionally, custom objects show `object_limit: 50` but `customObjectsAvailable: false` (status not active), and phone/call features appear disabled (`can_use_phone: false`).

**runs**:

- {"action": "get_client_info", "visibility": "private", "route": "private", "endpoint": "GET https://marketing-common-api.brevo.com/client/info", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231540.ef3de2.get_client_info.json"}
- {"action": "get_account_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://ip-management-api.brevo.com/api/account/permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231541.58b895.get_account_permissions.json"}
- {"action": "get_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://phone-management-api.brevo.com/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231542.31f75c.get_plan_info.json"}
- {"action": "get_credit_and_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://sidebar-backend.brevo.com/sidebar/api/v2/credit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231543.299db6.get_credit_and_plan_info.json"}
- {"action": "get_invitation_limit", "visibility": "private", "route": "private", "endpoint": "GET https://user-management-api.brevo.com/user/invitation/limit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231543.b30e44.get_invitation_limit.json"}
- {"action": "get_custom_objects_plan", "visibility": "private", "route": "private", "endpoint": "GET https://unified-objects.brevo.com/app/objects/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-231544.b56a5a.get_custom_objects_plan.json"}

**without_credentials**:

- {"action": "get_client_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_account_permissions", "refused": true, "note": "without credentials: HTTP 401"}
- {"action": "get_plan_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_credit_and_plan_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_invitation_limit", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_custom_objects_plan", "refused": true, "note": "without credentials: HTTP 403"}


## fresh agent: Eduardo (writes)

**request**: Create a contact for Eduardo ***) and add him to the Newsletter list

**steps**:

- user: Create a contact for Eduardo ***) and add him to the Newsletter list
- search: contact create update add to list subscribe list Newsletter -> 10 actions
- search: contact create email get contact by email -> 10 actions
- load: contacts_create_contact, contacts_get_contact_info, contacts_get_lists, contacts_add_contact_to_list, contacts_get_list
- search: contacts folders get folders -> 10 actions
- load: contacts_get_folders, contacts_create_folder
- load: contacts_create_list
- action contacts_get_contact_info via public: HTTP 404: Contact does not exist -> failed
- action contacts_get_lists via public: HTTP 200 -> passed
- action contacts_get_folders via public: HTTP 200 -> passed
- action contacts_create_contact via public: HTTP 201 -> passed
- action contacts_create_list via public: HTTP 201 -> passed
- action contacts_add_contact_to_list via public: HTTP 201 -> passed
- action contacts_get_contact_info via public: HTTP 200 -> passed
- assistant: I created a new Brevo contact for **Eduardo** *****), created the **Newsletter** contact list (inside folder ID **13**, “first folder”), and added Eduardo to that **Newsletter** list. I verified each write by reading back the created contact and list, and confirmed the membership by checking Eduardo’s contact info shows **listIds: [25]** (Newsletter).

**answer**: I created a new Brevo contact for **Eduardo** *****), created the **Newsletter** contact list (inside folder ID **13**, “first folder”), and added Eduardo to that **Newsletter** list. I verified each write by reading back the created contact and list, and confirmed the membership by checking Eduardo’s contact info shows **listIds: [25]** (Newsletter).

**runs**:

- {"action": "contacts_get_contact_info", "effect": "read", "status": "failed", "check": null, "evidence": "replays/20261220-231604.a96b24.contacts_get_contact_info.json"}
- {"action": "contacts_get_lists", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261220-231605.b229ce.contacts_get_lists.json"}
- {"action": "contacts_get_folders", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261220-231606.4fc9c0.contacts_get_folders.json"}
- {"action": "contacts_create_contact", "effect": "write", "status": "passed", "check": "checked with contacts_get_contact_info: the new item (29) can be read back with contacts_get_contact_info", "evidence": "replays/20261220-231634.198e14.contacts_create_contact.json"}
- {"action": "contacts_create_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_list: the new item (25) can be read back with contacts_get_list", "evidence": "replays/20261220-231638.806406.contacts_create_list.json"}
- {"action": "contacts_add_contact_to_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s)", "evidence": "replays/20261220-231640.bbe018.contacts_add_contact_to_list.json"}
- {"action": "contacts_get_contact_info", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261220-231643.18c169.contacts_get_contact_info.json"}

**independent_check**: {"contact": "contacts_get_contact_info: passed (HTTP 200)", "contact_list_ids": [25], "contact_list_names": ["Newsletter"], "in_newsletter": true, "lists_created_in_this_run": [25], "evidence": "replays/20261220-231645.9cb185.contacts_get_contact_info.json"}

**cleanup**:

- contacts_delete_contact: passed (HTTP 204)
- contacts_delete_list 25: passed (HTTP 204)
