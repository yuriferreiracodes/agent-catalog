# End-to-end check: brevo

Run at 2026-12-20T03:33:44+00:00 against a real account, through the app's HTTP API. Result: **PASS**.

| Step | Result | Summary |
| --- | --- | --- |
| connections | PASS | API key ok, session ok |
| public API coverage | PASS | 335/335 official operations exact, coverage 100.0%, 0 mismatches, 0 missing, 0 duplicates |
| fresh agent: public actions | PASS | 2 public action(s) passed by a fresh agent (contacts_get_contacts, contacts_get_lists) |
| fresh agent: private actions | PASS | 5 private action(s) passed by a fresh agent (get_account_permissions, get_plan_info, get_custom_objects_plan, get_invitation_limit, get_credit_and_plan_info) |
| fresh agent: Eduardo (writes) | PASS | 3 write(s) approved and passed (contacts_create_contact, contacts_create_list, contacts_add_contact_to_list); contact found in the product, in Newsletter ([21]) |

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
- search: count contacts total -> 10 actions
- search: get contacts total count -> 10 actions
- search: contact count endpoint -> 10 actions
- load: contacts_get_contacts, contacts_get_lists, list_contact_folders
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- action list_contact_folders via private: HTTP 200 -> passed
- assistant: Your Brevo account currently has **2 contacts** and **2 contact lists**. I checked this using the `contacts_get_contacts` endpoint (which returned `count: 2`) and the `contacts_get_lists` endpoint (which returned `count: 2`); I also cross-verified the lists total via `list_contact_folders` (`total_list_count: 2`).

**answer**: Your Brevo account currently has **2 contacts** and **2 contact lists**. I checked this using the `contacts_get_contacts` endpoint (which returned `count: 2`) and the `contacts_get_lists` endpoint (which returned `count: 2`); I also cross-verified the lists total via `list_contact_folders` (`total_list_count: 2`).

**runs**:

- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033404.a17d12.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033405.b17d53.contacts_get_lists.json"}
- {"action": "list_contact_folders", "visibility": "private", "route": "private", "endpoint": "GET https://contacts-api-v2.brevo.com/lists/get-folders", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033406.7d6190.list_contact_folders.json"}


## fresh agent: private actions

**question**: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?

**steps**:

- user: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?
- search: account permissions limits plan -> 10 actions
- load: get_account_permissions, get_credit_and_plan_info, get_plan_info, get_custom_objects_plan, get_invitation_limit
- action get_account_permissions via private: HTTP 200 -> passed
- action get_plan_info via private: HTTP 200 -> passed
- action get_custom_objects_plan via private: HTTP 200 -> passed
- action get_invitation_limit via private: HTTP 200 -> passed
- action get_credit_and_plan_info via private: HTTP 200 -> passed
- assistant: Your account is on the **Free** plan (pricing version **v5 / ss_v5**): **email credits/limit = 300** (remaining **300**), **email consumption quota per hour = 100**, and **SMS/WhatsApp are disabled (smsCredits=0, whatsappCredits=0)**; your **marketing contacts limit = 100,000**. For access/feature permissions, the account allows **templates/email/sender_ip_domain: “any”**, uses **transactional emails via shared IP (transactional_by_shared_ip=true)** but **no dedicated IP (dedicated_ip=false)**, with **sender-ip permissions disabled** (sender-ip=false), and several security features enabled/disabled as follows: **entri domain authentication=true**, **new DKIM authentication=true**, while **unique DKIM key pool=false** and some newer editor/workflow flags are **false**. Limits also include **custom objects object_limit=50 but custom objects are not active** (**custom_object_status=false**, **customObjectsAvailable=false**, addon not eligible) and **user invitation limit = 1**; additionally, phone/call features are not available (**can_use_phone=false**).

**answer**: Your account is on the **Free** plan (pricing version **v5 / ss_v5**): **email credits/limit = 300** (remaining **300**), **email consumption quota per hour = 100**, and **SMS/WhatsApp are disabled (smsCredits=0, whatsappCredits=0)**; your **marketing contacts limit = 100,000**. For access/feature permissions, the account allows **templates/email/sender_ip_domain: “any”**, uses **transactional emails via shared IP (transactional_by_shared_ip=true)** but **no dedicated IP (dedicated_ip=false)**, with **sender-ip permissions disabled** (sender-ip=false), and several security features enabled/disabled as follows: **entri domain authentication=true**, **new DKIM authentication=true**, while **unique DKIM key pool=false** and some newer editor/workflow flags are **false**. Limits also include **custom objects object_limit=50 but custom objects are not active** (**custom_object_status=false**, **customObjectsAvailable=false**, addon not eligible) and **user invitation limit = 1**; additionally, phone/call features are not available (**can_use_phone=false**).

**runs**:

- {"action": "get_account_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://ip-management-api.brevo.com/api/account/permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033414.2de657.get_account_permissions.json"}
- {"action": "get_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://phone-management-api.brevo.com/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033415.34cc7c.get_plan_info.json"}
- {"action": "get_custom_objects_plan", "visibility": "private", "route": "private", "endpoint": "GET https://unified-objects.brevo.com/app/objects/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033415.48bcac.get_custom_objects_plan.json"}
- {"action": "get_invitation_limit", "visibility": "private", "route": "private", "endpoint": "GET https://user-management-api.brevo.com/user/invitation/limit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033416.27d3df.get_invitation_limit.json"}
- {"action": "get_credit_and_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://sidebar-backend.brevo.com/sidebar/api/v2/credit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261220-033417.80e7f3.get_credit_and_plan_info.json"}

**without_credentials**:

- {"action": "get_account_permissions", "refused": true, "note": "without credentials: HTTP 401"}
- {"action": "get_plan_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_custom_objects_plan", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_invitation_limit", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_credit_and_plan_info", "refused": true, "note": "without credentials: HTTP 403"}


## fresh agent: Eduardo (writes)

**request**: Create a contact for Eduardo ***) and add him to the Newsletter list

**steps**:

- user: Create a contact for Eduardo ***) and add him to the Newsletter list
- search: create contact email -> 10 actions
- search: add contact to list -> 10 actions
- search: get contact by email -> 10 actions
- load: contacts_create_contact, contacts_get_contact_info, contacts_get_lists, contacts_get_list, contacts_add_contact_to_list, list_contact_folders, contacts_create_folder, contacts_create_list
- action contacts_get_contact_info via public: HTTP 404: Contact does not exist -> failed
- action contacts_get_lists via public: HTTP 200 -> passed
- action list_contact_folders via private: HTTP 200 -> passed
- action contacts_create_contact via public: HTTP 201 -> passed
- action contacts_create_list via public: HTTP 201 -> passed
- action contacts_add_contact_to_list via public: HTTP 201 -> passed
- assistant: I created the contact **Eduardo ***)** (it didn’t exist yet) and created a new contact list named **“Newsletter”**. Then I added Eduardo to that **Newsletter** list. All results were verified by: (1) reading back the newly created contact, (2) reading back the newly created **Newsletter** list, and (3) confirming Eduardo appears in the list membership.

**answer**: I created the contact **Eduardo ***)** (it didn’t exist yet) and created a new contact list named **“Newsletter”**. Then I added Eduardo to that **Newsletter** list. All results were verified by: (1) reading back the newly created contact, (2) reading back the newly created **Newsletter** list, and (3) confirming Eduardo appears in the list membership.

**runs**:

- {"action": "contacts_get_contact_info", "effect": "read", "status": "failed", "check": null, "evidence": "replays/20261220-033434.cd20e0.contacts_get_contact_info.json"}
- {"action": "contacts_get_lists", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261220-033434.e0c95a.contacts_get_lists.json"}
- {"action": "list_contact_folders", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261220-033436.7cd4d4.list_contact_folders.json"}
- {"action": "contacts_create_contact", "effect": "write", "status": "passed", "check": "checked with contacts_get_contact_info: the new item (21) can be read back with contacts_get_contact_info", "evidence": "replays/20261220-033455.8fe204.contacts_create_contact.json"}
- {"action": "contacts_create_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_list: the new item (21) can be read back with contacts_get_list", "evidence": "replays/20261220-033458.5db51a.contacts_create_list.json"}
- {"action": "contacts_add_contact_to_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s)", "evidence": "replays/20261220-033501.02c964.contacts_add_contact_to_list.json"}

**independent_check**: {"contact": "contacts_get_contact_info: passed (HTTP 200)", "contact_list_ids": [21], "contact_list_names": ["Newsletter"], "in_newsletter": true, "lists_created_in_this_run": [21], "evidence": "replays/20261220-033504.591f5f.contacts_get_contact_info.json"}

**cleanup**:

- contacts_delete_contact: passed (HTTP 204)
- contacts_delete_list 21: passed (HTTP 204)
