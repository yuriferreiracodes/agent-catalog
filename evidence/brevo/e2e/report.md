# End-to-end check: brevo

Run at 2026-12-19T06:06:09+00:00 against a real account, through the app's HTTP API. Result: **PASS**.

| Step | Result | Summary |
| --- | --- | --- |
| connections | PASS | API key ok, session ok |
| public API coverage | PASS | 324/324 official operations exact, coverage 100.0%, 0 mismatches, 0 missing, 0 duplicates |
| fresh agent: public actions | PASS | 2 public action(s) passed by a fresh agent (contacts_get_contacts, contacts_get_lists) |
| fresh agent: private actions | PASS | 6 private action(s) passed by a fresh agent (get_account_permissions, get_invitation_limit, get_user_permissions, get_utm_settings, get_email_campaign_config, get_user_info_unified_objects) |

## connections

**api_key**: GET https://api.brevo.com/v3/account

**session**: GET https://contacts-api.brevo.com/contact/backend/contacts/lists_and_segments


## public API coverage

**summary**: {"official_operations": 324, "catalog_public_actions": 324, "matched": 324, "exact": 324, "missing": 0, "extra": 0, "mismatches": 0, "duplicate_errors": 0, "coverage_percent": 100.0}

**sources**: 15


## fresh agent: public actions

**question**: How many contacts and how many contact lists does my account have?

**steps**:

- user: How many contacts and how many contact lists does my account have?
- search: get contacts -> 10 actions
- load: contacts_get_contacts, contacts_get_lists
- action contacts_get_contacts via public: invalid inputs for contacts_get_contacts: (root): Additional properties are not allowed ('limit' was unexpected) -> not_run
- action contacts_get_lists via public: invalid inputs for contacts_get_lists: (root): Additional properties are not allowed ('limit' was unexpected) -> not_run
- action contacts_get_contacts via public: HTTP 200 -> passed
- action contacts_get_lists via public: HTTP 200 -> passed
- assistant: Your account has 1 contact and 1 contact list. The contact list is named "Sua primeira lista."

**answer**: Your account has 1 contact and 1 contact list. The contact list is named "Sua primeira lista."

**runs**:

- {"action": "contacts_get_contacts", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060625.6d393b.contacts_get_contacts.json"}
- {"action": "contacts_get_lists", "visibility": "both", "route": "public", "endpoint": "GET https://api.brevo.com/v3/contacts/lists", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060625.f29bf3.contacts_get_lists.json"}


## fresh agent: private actions

**question**: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?

**steps**:

- user: Use only the web app's private actions (visibility private), not the public API: what permissions and limits does my account have?
- search: permissions limits -> 8 actions
- load: get_account_permissions, get_invitation_limit, get_user_permissions, get_utm_settings, get_email_campaign_config, get_user_info_unified_objects
- action get_account_permissions via private: HTTP 200 -> passed
- action get_invitation_limit via private: HTTP 200 -> passed
- action get_user_permissions via private: HTTP 200 -> passed
- action get_utm_settings via private: HTTP 200 -> passed
- action get_email_campaign_config via private: HTTP 200 -> passed
- action get_user_info_unified_objects via private: HTTP 200 -> passed
- assistant: Your account permissions and limits are as follows: - Account permissions include broad access to templates, email sending, and sender IP/domain management. - You have sender IP enabled but no dedicated IP. - Transactional emails can be sent via shared IP. - Various new UI features and authentication options are enabled. - Invitation limit for users is 1. - Your user permissions include managing programs, balances, tiers, rewards, and rules, and you are the owner of the account. - UTM tracking is currently disabled, but several default UTM parameters are enabled and mandatory. - Your account is on a FREE MARKETING plan with a maximum email sending limit depending on the plan type (e.g., 40,000 for Lite, 3,000,000 for Diamond). - You have 300 remaining email sends per day. - Your account is not branded, not premium, and not dedicated. - You have access to email, SMS, Facebook Ads, and push notifications with full CRUD and send permissions. - Your user ID is 13202883, and you have access to custom objects and contact attributes. If you need details on any specific permission or limit, please let me know.

**answer**: Your account permissions and limits are as follows: - Account permissions include broad access to templates, email sending, and sender IP/domain management. - You have sender IP enabled but no dedicated IP. - Transactional emails can be sent via shared IP. - Various new UI features and authentication options are enabled. - Invitation limit for users is 1. - Your user permissions include managing programs, balances, tiers, rewards, and rules, and you are the owner of the account. - UTM tracking is currently disabled, but several default UTM parameters are enabled and mandatory. - Your account is on a FREE MARKETING plan with a maximum email sending limit depending on the plan type (e.g., 40,000 for Lite, 3,000,000 for Diamond). - You have 300 remaining email sends per day. - Your account is not branded, not premium, and not dedicated. - You have access to email, SMS, Facebook Ads, and push notifications with full CRUD and send permissions. - Your user ID is 13202883, and you have access to custom objects and contact attributes. If you need details on any specific permission or limit, please let me know.

**runs**:

- {"action": "get_account_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://ip-management-api.brevo.com/api/account/permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060631.5e0fa7.get_account_permissions.json"}
- {"action": "get_invitation_limit", "visibility": "private", "route": "private", "endpoint": "GET https://user-management-api.brevo.com/user/invitation/limit", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060632.f259b6.get_invitation_limit.json"}
- {"action": "get_user_permissions", "visibility": "private", "route": "private", "endpoint": "GET https://loyalty-api.brevo.com/loyalty/get-user-permissions", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060633.8ec22c.get_user_permissions.json"}
- {"action": "get_utm_settings", "visibility": "private", "route": "private", "endpoint": "GET https://marketing-common-api.brevo.com/settings/utm-settings", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060634.8e16ab.get_utm_settings.json"}
- {"action": "get_email_campaign_config", "visibility": "private", "route": "private", "endpoint": "GET https://email-campaigns-backend.brevo.com/email-campaign/api/config", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060634.ffa9a7.get_email_campaign_config.json"}
- {"action": "get_user_info_unified_objects", "visibility": "private", "route": "private", "endpoint": "GET https://unified-objects.brevo.com/app/objects/user/info", "status": "passed", "by_fresh_agent": true, "evidence": "replays/20261219-060635.c36925.get_user_info_unified_objects.json"}

**without_credentials**:

- {"action": "get_account_permissions", "refused": true, "note": "without credentials: HTTP 401"}
- {"action": "get_invitation_limit", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_user_permissions", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_utm_settings", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_email_campaign_config", "refused": true, "note": "without credentials: HTTP 403"}
- {"action": "get_user_info_unified_objects", "refused": true, "note": "without credentials: HTTP 403"}
