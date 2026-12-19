# Catalog verification

**Result: PASS**. Coverage: **100.0%** of the official operations are in the catalog with no difference.

## Summary

- Official specs: 15 documents, 324 operations
- Catalog public/both actions: 324
- Matched operations: 324 (exact: 324)
- Missing from catalog: 0
- Extra in catalog (not in official spec): 0
- Field/schema mismatches: 0
- Duplicate actions (errors): 0

## Coverage by category

| Category | Official | Matched | Exact | Missing | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| account | 2 | 2 | 2 | 0 | 100.0% |
| automation | 3 | 3 | 3 | 0 | 100.0% |
| balance | 18 | 18 | 18 | 0 | 100.0% |
| branding | 6 | 6 | 6 | 0 | 100.0% |
| companies | 9 | 9 | 9 | 0 | 100.0% |
| consentGroups | 5 | 5 | 5 | 0 | 100.0% |
| contacts | 29 | 29 | 29 | 0 | 100.0% |
| conversations | 10 | 10 | 10 | 0 | 100.0% |
| coupons | 5 | 5 | 5 | 0 | 100.0% |
| customObjects | 4 | 4 | 4 | 0 | 100.0% |
| deals | 11 | 11 | 11 | 0 | 100.0% |
| domains | 5 | 5 | 5 | 0 | 100.0% |
| ecommerce | 26 | 26 | 26 | 0 | 100.0% |
| emailCampaigns | 13 | 13 | 13 | 0 | 100.0% |
| emailEditor | 3 | 3 | 3 | 0 | 100.0% |
| event | 3 | 3 | 3 | 0 | 100.0% |
| externalFeeds | 5 | 5 | 5 | 0 | 100.0% |
| files | 5 | 5 | 5 | 0 | 100.0% |
| inboundParsing | 3 | 3 | 3 | 0 | 100.0% |
| masterAccount | 31 | 31 | 31 | 0 | 100.0% |
| notes | 5 | 5 | 5 | 0 | 100.0% |
| payments | 3 | 3 | 3 | 0 | 100.0% |
| process | 2 | 2 | 2 | 0 | 100.0% |
| program | 12 | 12 | 12 | 0 | 100.0% |
| reward | 10 | 10 | 10 | 0 | 100.0% |
| segments | 7 | 7 | 7 | 0 | 100.0% |
| senders | 7 | 7 | 7 | 0 | 100.0% |
| smsCampaigns | 10 | 10 | 10 | 0 | 100.0% |
| tasks | 6 | 6 | 6 | 0 | 100.0% |
| tier | 10 | 10 | 10 | 0 | 100.0% |
| transactionalEmails | 22 | 22 | 22 | 0 | 100.0% |
| transactionalSms | 4 | 4 | 4 | 0 | 100.0% |
| transactionalWhatsApp | 2 | 2 | 2 | 0 | 100.0% |
| user | 11 | 11 | 11 | 0 | 100.0% |
| wallet | 2 | 2 | 2 | 0 | 100.0% |
| webhooks | 6 | 6 | 6 | 0 | 100.0% |
| whatsAppCampaigns | 9 | 9 | 9 | 0 | 100.0% |

## Catalog

- Actions: 370
- By visibility: both 17, private 46, public 307
- By replay status: failed 25, not_run 221, passed 121, unverified 3

## What was compared

- operations: 324
- parameters: 607
- request_bodies: 139
- request_schemas: 139
- response_schemas: 1124
- responses: 1124

## Sources

- https://developers.brevo.com/openapi/email-api.json
- https://developers.brevo.com/openapi/transactional-sms.json
- https://developers.brevo.com/openapi/transactional-whatsapp.json
- https://developers.brevo.com/openapi/marketing-campaigns.json
- https://developers.brevo.com/openapi/contact-management.json
- https://developers.brevo.com/openapi/segments-management.json
- https://developers.brevo.com/openapi/events.json
- https://developers.brevo.com/openapi/object-management.json
- https://developers.brevo.com/openapi/accounts-and-settings.json
- https://developers.brevo.com/openapi/sales-crm.json
- https://developers.brevo.com/openapi/conversations.json
- https://developers.brevo.com/openapi/ecommerce.json
- https://developers.brevo.com/openapi/loyalty.json
- https://developers.brevo.com/openapi/wallet.json
- https://developers.brevo.com/openapi/automation.json

## Duplicates

- warning same_name `get account settings`: get_account_settings_account_management_backend, get_account_settings_crm_backend_api
- warning same_name `get all task types`: get_all_task_types, tasks_get_all_task_types
- warning same_name `get user information`: get_user_info_ai_support_saas_api_tickets, get_user_info_transactional_app_backend, get_user_info_unified_objects
