# End-to-end check: brevo

Run at 2026-12-19T21:50:29+00:00 against a real account, through the app's HTTP API. Result: **PASS**.

| Step | Result | Summary |
| --- | --- | --- |
| connections | PASS | API key ok, session ok |
| public API coverage | PASS | 324/324 official operations exact, coverage 100.0%, 0 mismatches, 0 missing, 0 duplicates |
| fresh agent: public actions | PASS | 4 public action(s) passed by a fresh agent (contacts_get_contacts, contacts_get_lists, contacts_get_contacts, contacts_get_lists) |
| fresh agent: private actions | PASS | 8 private action(s) passed by a fresh agent (get_account_permissions, get_plan_info, get_user_privileges, get_client_info, get_invitation_limit, get_profile_information, get_account_apps_information, get_credit_and_plan_info) |
| fresh agent: Eduardo (writes) | PASS | 2 write(s) approved and passed (contacts_create_list, contacts_create_contact); contact found in the product, in Newsletter ([18]) |

## connections

**api_key**: GET https://api.brevo.com/v3/account

**session**: GET https://onboarding-api-v2.brevo.com/dashboard-contacts


## public API coverage

**summary**: {"official_operations": 324, "catalog_public_actions": 324, "matched": 324, "exact": 324, "missing": 0, "extra": 0, "mismatches": 0, "duplicate_errors": 0, "coverage_percent": 100.0}

**sources**: 15


## fresh agent: public actions

**question**: How many contacts and how many contact lists does my account have?

**steps**:

- user: How many contacts and how many contact lists does my account have?
- search: contacts lists count -> 10 actions
- search: get contacts lists -> 10 actions
- search: contacts -> 10 actions
- search: lists -> 10 actions
- load: contacts_get_contacts, contacts_get_lists
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- assistant: Your account has 1 contact and 2 contact lists. I checked this by reading the contacts endpoint and the lists endpoint directly; the lists endpoint returned `count: 2`, and for contacts I verified `count: 1` and confirmed there were no additional contacts at the next offset.

**answer**: Your account has 1 contact and 2 contact lists. I checked this by reading the contacts endpoint and the lists endpoint directly; the lists endpoint returned `count: 2`, and for contacts I verified `count: 1` and confirmed there were no additional contacts at the next offset.

**runs**:

- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215043.4d4ad4.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215044.6ae4da.contacts_get_lists.json"}
- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215049.2ac390.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215049.00c244.contacts_get_lists.json"}


## fresh agent: private actions

**question**: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?

**steps**:

- user: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?
- search: permissions user roles account private -> 10 actions
- search: plan limits credits quotas private -> 10 actions
- search: account settings organization private -> 10 actions
- search: profile current user private -> 10 actions
- load: get_account_permissions, get_credit_and_plan_info, get_plan_info, get_user_privileges, get_client_info, get_invitation_limit, get_profile_information, get_account_apps_information
- action get_account_permissions via private: HTTP 200 -> passed
- action get_plan_info via private: HTTP 200 -> passed
- action get_user_privileges via private: HTTP 200 -> passed
- action get_client_info via private: HTTP 200 -> passed
- action get_invitation_limit via private: HTTP 200 -> passed
- action get_profile_information via private: HTTP 200 -> passed
- action get_account_apps_information via private: HTTP 200 -> passed
- action get_credit_and_plan_info via private: HTTP 200 -> passed
- assistant: Using only private web-app actions, I checked your account with `get_account_permissions`, `get_user_privileges`, `get_credit_and_plan_info`, `get_plan_info`, `get_invitation_limit`, `get_client_info`, `get_profile_information`, and `get_account_apps_information`: you are the account owner, on a self-serve non-enterprise account, with activated apps for automation, email campaigns, transactional email, CRM, phone, meetings, and WhatsApp; your user privileges are enabled for API access, contacts CRUD/view/import/export/lists/forms, templates CRUD/send, campaigns/email/facebook CRUD/send, SMS CRUD/send, workflows CRUD/activate/settings, organization members, and CRM/companies management and reports. Account-level feature permissions show `template`, `email`, and `sender_ip_domain` set to `any`, sender IP enabled, transactional email over shared IP enabled, branded domains and domain/DKIM auth enabled, but dedicated IP is not enabled, custom objects are unavailable, and phone-plan features are off with 0 free phone-line slots. Your current limits/quotas are: Free email plan, 300 emails/day remaining out of 300, 100 emails/hour quota, 100,000 marketing contacts limit with 0 used, 0 SMS credits, 0 WhatsApp credits, 0 impressions, sales deals left 0, and invitation limit 1; I verified each of these directly from the private read responses above rather than the public API.

**answer**: Using only private web-app actions, I checked your account with `get_account_permissions`, `get_user_privileges`, `get_credit_and_plan_info`, `get_plan_info`, `get_invitation_limit`, `get_client_info`, `get_profile_information`, and `get_account_apps_information`: you are the account owner, on a self-serve non-enterprise account, with activated apps for automation, email campaigns, transactional email, CRM, phone, meetings, and WhatsApp; your user privileges are enabled for API access, contacts CRUD/view/import/export/lists/forms, templates CRUD/send, campaigns/email/facebook CRUD/send, SMS CRUD/send, workflows CRUD/activate/settings, organization members, and CRM/companies management and reports. Account-level feature permissions show `template`, `email`, and `sender_ip_domain` set to `any`, sender IP enabled, transactional email over shared IP enabled, branded domains and domain/DKIM auth enabled, but dedicated IP is not enabled, custom objects are unavailable, and phone-plan features are off with 0 free phone-line slots. Your current limits/quotas are: Free email plan, 300 emails/day remaining out of 300, 100 emails/hour quota, 100,000 marketing contacts limit with 0 used, 0 SMS credits, 0 WhatsApp credits, 0 impressions, sales deals left 0, and invitation limit 1; I verified each of these directly from the private read responses above rather than the public API.

**runs**:

- {"action": "get_account_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://ip-management-api.brevo.com/api/account/permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215101.9b7df4.get_account_permissions.json"}
- {"action": "get_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://phone-management-api.brevo.com/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215102.ed9568.get_plan_info.json"}
- {"action": "get_user_privileges", "visibility": "private", "route": "private", "endpoint": "GET https://marketing-notification.brevo.com/marketing/user-privilege", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215103.174cf7.get_user_privileges.json"}
- {"action": "get_client_info", "visibility": "private", "route": "private", "endpoint": "GET https://marketing-common-api.brevo.com/client/info", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215103.9ed76f.get_client_info.json"}
- {"action": "get_invitation_limit", "visibility": "private", "route": "private", "endpoint": "GET https://user-management-api.brevo.com/user/invitation/limit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215104.ab1538.get_invitation_limit.json"}
- {"action": "get_profile_information", "visibility": "private", "route": "private", "endpoint": "GET https://onboarding-backend-api.brevo.com/profile/information", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215105.a3eed3.get_profile_information.json"}
- {"action": "get_account_apps_information", "visibility": "private", "route": "private", "endpoint": "GET https://account-app.brevo.com/account/apps/information", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215105.574eea.get_account_apps_information.json"}
- {"action": "get_credit_and_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://sidebar-backend.brevo.com/sidebar/api/v2/credit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-215106.02a086.get_credit_and_plan_info.json"}

**without_credentials**:

- {"action": "get_account_permissions", "refused": true, "note": "without credentials: HTTP 401"}
- {"action": "get_plan_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_user_privileges", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_client_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_invitation_limit", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_profile_information", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_account_apps_information", "refused": true, "note": "without credentials: HTTP 302"}
- {"action": "get_credit_and_plan_info", "refused": true, "note": "without credentials: HTTP 403"}


## fresh agent: Eduardo (writes)

**request**: Create a contact for Eduardo ***) and add him to the Newsletter list

**steps**:

- user: Create a contact for Eduardo ***) and add him to the Newsletter list
- search: contacts email create get contact lists -> 10 actions
- search: lists get list create list contacts -> 10 actions
- search: get contact by email create contact update contact add to list -> 10 actions
- search: contacts create update listIds email -> 10 actions
- search: contact info email identifier get contact -> 10 actions
- search: contacts folders get all folders -> 10 actions
- load: contacts_get_lists, contacts_get_folders, contacts_get_contact_info, contacts_create_contact, contacts_update_contact, contacts_create_list, contacts_create_folder, contacts_get_contacts_from_list
- action contacts_get_lists via public: HTTP 200 -> passed
- action contacts_get_folders via public: HTTP 200 -> passed
- action contacts_get_contact_info via public: HTTP 404: Contact does not exist -> failed
- load: contacts_get_attributes
- action contacts_get_attributes via public: HTTP 200 -> passed
- action contacts_create_list via public: HTTP 201 -> passed
- action contacts_create_contact via public: HTTP 201 -> passed
- action contacts_get_contacts_from_list via public: HTTP 200 -> passed
- assistant: I created the missing **Newsletter** list in the existing folder **first folder**, then created the contact ***** with **NOME = Eduardo** and added him to that list. I checked the results by reading back the new list after creation, reading back the new contact after creation, and confirming with the list-contacts read that ***** is now in **Newsletter**.

**answer**: I created the missing **Newsletter** list in the existing folder **first folder**, then created the contact ***** with **NOME = Eduardo** and added him to that list. I checked the results by reading back the new list after creation, reading back the new contact after creation, and confirming with the list-contacts read that ***** is now in **Newsletter**.

**runs**:

- {"action": "contacts_get_lists", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261219-215135.aa0f93.contacts_get_lists.json"}
- {"action": "contacts_get_folders", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261219-215135.78b000.contacts_get_folders.json"}
- {"action": "contacts_get_contact_info", "effect": "read", "status": "failed", "check": null, "evidence": "replays/20261219-215136.a4faa2.contacts_get_contact_info.json"}
- {"action": "contacts_get_attributes", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261219-215145.d5e5bf.contacts_get_attributes.json"}
- {"action": "contacts_create_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_list: the new item (18) can be read back with contacts_get_list", "evidence": "replays/20261219-215150.542d8d.contacts_create_list.json"}
- {"action": "contacts_create_contact", "effect": "write", "status": "passed", "check": "checked with contacts_get_contact_info: the new item (18) can be read back with contacts_get_contact_info", "evidence": "replays/20261219-215153.be50ac.contacts_create_contact.json"}
- {"action": "contacts_get_contacts_from_list", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261219-215157.ae843b.contacts_get_contacts_from_list.json"}

**independent_check**: {"contact": "contacts_get_contact_info: passed (HTTP 200)", "contact_list_ids": [18], "contact_list_names": ["Newsletter"], "in_newsletter": true, "lists_created_in_this_run": [18], "evidence": "replays/20261219-215200.cd14fc.contacts_get_contact_info.json"}

**cleanup**:

- contacts_delete_contact: passed (HTTP 204)
- contacts_delete_list 18: passed (HTTP 204)
