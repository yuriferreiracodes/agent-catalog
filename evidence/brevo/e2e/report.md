# End-to-end check: brevo

Run at 2026-12-19T18:59:06+00:00 against a real account, through the app's HTTP API. Result: **PASS**.

| Step | Result | Summary |
| --- | --- | --- |
| connections | PASS | API key ok, session ok |
| public API coverage | PASS | 324/324 official operations exact, coverage 100.0%, 0 mismatches, 0 missing, 0 duplicates |
| fresh agent: public actions | PASS | 2 public action(s) passed by a fresh agent (contacts_get_contacts, contacts_get_lists) |
| fresh agent: private actions | PASS | 7 private action(s) passed by a fresh agent (get_account_permissions, get_plan_info, get_plan_manager_info, get_client_info, get_profile_information, get_invitation_limit, get_user_permissions) |
| fresh agent: Eduardo (writes) | PASS | 2 write(s) approved and passed (contacts_create_list, contacts_create_contact); contact found in Brevo, in lists [17] |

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
- search: contacts list all contacts count -> 10 actions
- search: contact lists list all lists count -> 10 actions
- load: contacts_get_contacts, contacts_get_lists
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- assistant: Your account has 2 contacts and 2 contact lists. I checked this by reading the contacts collection and the lists collection directly in Brevo with `limit=1`, then using the `count` returned by each endpoint rather than estimating from the page results.

**answer**: Your account has 2 contacts and 2 contact lists. I checked this by reading the contacts collection and the lists collection directly in Brevo with `limit=1`, then using the `count` returned by each endpoint rather than estimating from the page results.

**runs**:

- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185920.d5efb8.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185921.4c2691.contacts_get_lists.json"}


## fresh agent: private actions

**question**: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?

**steps**:

- user: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?
- search: account permissions -> 10 actions
- search: account limits -> 10 actions
- search: plan details -> 10 actions
- search: profile account -> 10 actions
- load: get_account_permissions, get_plan_info, get_plan_manager_info, get_client_info, get_profile_information, get_invitation_limit, get_user_permissions
- action get_account_permissions via private: HTTP 200 -> passed
- action get_plan_info via private: HTTP 200 -> passed
- action get_plan_manager_info via private: HTTP 200 -> passed
- action get_client_info via private: HTTP 200 -> passed
- action get_profile_information via private: HTTP 200 -> passed
- action get_invitation_limit via private: HTTP 200 -> passed
- action get_user_permissions via private: HTTP 200 -> passed
- assistant: I checked your account only with private web-app reads: `get_account_permissions`, `get_plan_info`, `get_plan_manager_info`, `get_invitation_limit`, `get_profile_information`, `get_user_permissions`, and `get_client_info`. Your account is owner-controlled and non-enterprise/free, with account permissions showing `template`, `email`, and `sender_ip_domain` = `any`; sender IP enabled; dedicated IP disabled; transactional sending by shared IP enabled; branded domains enabled; DKIM/domain-auth features partly enabled; and current-user permissions including `manage_program`, `publish_program`, `manage_balance`, `manage_tier`, `manage_rewards`, and `manage_rules`. Your main limits are: invitation limit `1`, phone-line free slots `0`, phone/call features disabled, CRM pipeline addon enabled with max `1` and used `1`, and CRM deals enabled with max `50` and used `0`; I checked these by cross-reading the permissions endpoint with the plan and plan-manager endpoints, which also showed the account as active on a free plan through `2027-01-18` (while `/plan` returned `plan: no_plan`, so I relied on `/crm/backend/plan-manager-info` for the concrete plan state).

**answer**: I checked your account only with private web-app reads: `get_account_permissions`, `get_plan_info`, `get_plan_manager_info`, `get_invitation_limit`, `get_profile_information`, `get_user_permissions`, and `get_client_info`. Your account is owner-controlled and non-enterprise/free, with account permissions showing `template`, `email`, and `sender_ip_domain` = `any`; sender IP enabled; dedicated IP disabled; transactional sending by shared IP enabled; branded domains enabled; DKIM/domain-auth features partly enabled; and current-user permissions including `manage_program`, `publish_program`, `manage_balance`, `manage_tier`, `manage_rewards`, and `manage_rules`. Your main limits are: invitation limit `1`, phone-line free slots `0`, phone/call features disabled, CRM pipeline addon enabled with max `1` and used `1`, and CRM deals enabled with max `50` and used `0`; I checked these by cross-reading the permissions endpoint with the plan and plan-manager endpoints, which also showed the account as active on a free plan through `2027-01-18` (while `/plan` returned `plan: no_plan`, so I relied on `/crm/backend/plan-manager-info` for the concrete plan state).

**runs**:

- {"action": "get_account_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://ip-management-api.brevo.com/api/account/permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185931.2addde.get_account_permissions.json"}
- {"action": "get_plan_info", "visibility": "private", "route": "private", "endpoint": "GET https://phone-management-api.brevo.com/plan", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185932.0f20e0.get_plan_info.json"}
- {"action": "get_plan_manager_info", "visibility": "private", "route": "private", "endpoint": "GET https://crm-backend-api.brevo.com/crm/backend/plan-manager-info", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185935.896ba6.get_plan_manager_info.json"}
- {"action": "get_client_info", "visibility": "private", "route": "private", "endpoint": "GET https://marketing-common-api.brevo.com/client/info", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185936.472700.get_client_info.json"}
- {"action": "get_profile_information", "visibility": "private", "route": "private", "endpoint": "GET https://onboarding-backend-api.brevo.com/profile/information", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185937.7973cb.get_profile_information.json"}
- {"action": "get_invitation_limit", "visibility": "private", "route": "private", "endpoint": "GET https://user-management-api.brevo.com/user/invitation/limit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185937.92ced0.get_invitation_limit.json"}
- {"action": "get_user_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://loyalty-api.brevo.com/loyalty/get-user-permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-185938.25074d.get_user_permissions.json"}

**without_credentials**:

- {"action": "get_account_permissions", "refused": true, "note": "without credentials: HTTP 401"}
- {"action": "get_plan_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_plan_manager_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_client_info", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_profile_information", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_invitation_limit", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_user_permissions", "refused": true, "note": "without credentials: HTTP 403"}


## fresh agent: Eduardo (writes)

**request**: Create a contact for Eduardo ***) and add him to the Newsletter list

**steps**:

- user: Create a contact for Eduardo ***) and add him to the Newsletter list
- search: lists -> 10 actions
- search: create contact -> 10 actions
- search: contacts email -> 10 actions
- search: folders contacts -> 10 actions
- search: add contacts to list -> 10 actions
- load: contacts_get_lists, contacts_get_contact_info, contacts_create_contact, contacts_create_list, contacts_create_folder, contacts_update_contact
- action contacts_get_lists via public: HTTP 200 -> passed
- action contacts_get_contact_info via public: HTTP 404: Contact does not exist -> failed
- action contacts_create_list via public: HTTP 201 -> passed
- action contacts_create_contact via public: HTTP 201 -> passed
- assistant: I first checked the named items: the Newsletter list did not exist, and *** did not exist as a contact. I then created the Newsletter list in existing folder 10 and created the contact *** with that new list attached. The new list was checked by Brevo’s read-back validation with `contacts_get_list`, and the new contact was checked by read-back with `contacts_get_contact_info`; the list membership was applied in the contact creation call using Newsletter list ID 17.

**answer**: I first checked the named items: the Newsletter list did not exist, and *** did not exist as a contact. I then created the Newsletter list in existing folder 10 and created the contact *** with that new list attached. The new list was checked by Brevo’s read-back validation with `contacts_get_list`, and the new contact was checked by read-back with `contacts_get_contact_info`; the list membership was applied in the contact creation call using Newsletter list ID 17.

**runs**:

- {"action": "contacts_get_lists", "effect": "read", "status": "passed", "check": null, "evidence": "replays/20261219-190014.9c5375.contacts_get_lists.json"}
- {"action": "contacts_get_contact_info", "effect": "read", "status": "failed", "check": null, "evidence": "replays/20261219-190014.78ebe1.contacts_get_contact_info.json"}
- {"action": "contacts_create_list", "effect": "write", "status": "passed", "check": "checked with contacts_get_list: the new item (17) can be read back with contacts_get_list", "evidence": "replays/20261219-190026.cd3f48.contacts_create_list.json"}
- {"action": "contacts_create_contact", "effect": "write", "status": "passed", "check": "checked with contacts_get_contact_info: the new item (13) can be read back with contacts_get_contact_info", "evidence": "replays/20261219-190029.1b8101.contacts_create_contact.json"}

**independent_check**: {"contact": "contacts_get_contact_info: passed (HTTP 200)", "contact_list_ids": [17], "lists_created_in_this_run": [17], "evidence": "replays/20261219-190036.ec5f64.contacts_get_contact_info.json"}

**cleanup**:

- contacts_delete_contact: passed (HTTP 204)
- contacts_delete_list 17: passed (HTTP 204)
