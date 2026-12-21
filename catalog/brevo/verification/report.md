# Catalog verification

**Result: PASS**. Coverage: **100.0%** of the official operations are in the catalog with no difference.

## Summary

- Official specs: 16 documents, 335 operations
- Catalog public/both actions: 335
- Matched operations: 335 (exact: 335)
- Missing from catalog: 0
- Extra in catalog (not in official spec): 0
- Field/schema mismatches: 0
- Duplicate actions (errors): 0

## Coverage by category

| Category | Official | Matched | Exact | Missing | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| Automation | 6 | 6 | 6 | 0 | 100.0% |
| Contacts | 1 | 1 | 1 | 0 | 100.0% |
| SMS Templates | 1 | 1 | 1 | 0 | 100.0% |
| Transactional SMS | 1 | 1 | 1 | 0 | 100.0% |
| account | 2 | 2 | 2 | 0 | 100.0% |
| automation | 3 | 3 | 3 | 0 | 100.0% |
| balance | 18 | 18 | 18 | 0 | 100.0% |
| branding | 6 | 6 | 6 | 0 | 100.0% |
| companies | 11 | 11 | 11 | 0 | 100.0% |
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

- Actions: 415
- By visibility: both 14, private 80, public 321
- By replay status: failed 47, not_run 191, passed 167, unverified 10

## What was compared

- operations: 335
- parameters: 617
- request_bodies: 146
- request_schemas: 146
- response_schemas: 1172
- responses: 1175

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
- https://api.brevo.com/v3/swagger_definition_v3.yml

## Duplicates

- warning same_name `delete an attribute`: contacts_delete_attribute, delete_crm_attributes_id
- warning same_name `get organization currency`: get_organization_currency, get_organization_currency_2

## Declared in more than one official spec (info, 315)

- POST /smtp/email (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/emails (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/emails/{uuid} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smtp/email/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/emailStatus/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/deleteHardbounces (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/statistics/reports (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/statistics/events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/statistics/aggregatedReport (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smtp/log/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/templates (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/templates (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/templates/{templateId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /smtp/templates/{templateId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smtp/templates/{templateId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/templates/{templateId}/sendTest (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/template/preview (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/template/user-templates (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /smtp/template/user-templates/{templateId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/template/convert-html (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/blockedContacts (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smtp/blockedContacts/{email} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smtp/blockedDomains (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smtp/blockedDomains (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smtp/blockedDomains/{domain} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /inbound/events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /inbound/events/{uuid} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /inbound/attachments/{downloadToken} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /transactionalSMS/send (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /transactionalSMS/statistics/aggregatedReport (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /transactionalSMS/statistics/reports (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /transactionalSMS/statistics/events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /whatsapp/sendMessage (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /whatsapp/statistics/events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /emailCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /emailCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /emailCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /emailCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns/{campaignId}/sendNow (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns/{campaignId}/sendTest (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /emailCampaigns/{campaignId}/status (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /emailCampaigns/{campaignId}/sharedUrl (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns/{campaignId}/exportRecipients (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns/{campaignId}/sendReport (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /emailCampaigns/{campaignId}/abTestCampaignResult (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /emailCampaigns/images (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /branding/brand (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /branding/brand (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /branding/brand-fetch (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /branding/account/website (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /branding/social-icons (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /branding/social-icons (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smsCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smsCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /smsCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /smsCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /smsCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smsCampaigns/{campaignId}/sendNow (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /smsCampaigns/{campaignId}/status (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smsCampaigns/{campaignId}/sendTest (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smsCampaigns/{campaignId}/exportRecipients (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /smsCampaigns/{campaignId}/sendReport (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /whatsappCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /whatsappCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /whatsappCampaigns/{campaignId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /whatsappCampaigns/template-list (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /whatsappCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /whatsappCampaigns (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /whatsappCampaigns/config (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /whatsappCampaigns/template (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /whatsappCampaigns/template/approval/{templateId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/attributes/{attributeCategory}/{attributeName} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /contacts/attributes/{attributeCategory}/{attributeName} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/attributes/{attributeCategory}/{attributeName} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/attributes (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/attributes/{attributeType}/{multipleChoiceAttribute}/{multipleChoiceAttributeOption} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/lists (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/lists (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/lists/{listId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /contacts/lists/{listId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/lists/{listId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/lists/{listId}/contacts (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/lists/{listId}/contacts/remove (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/lists/{listId}/contacts/add (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/folders (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/folders (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/folders/{folderId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /contacts/folders/{folderId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/folders/{folderId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/folders/{folderId}/lists (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/doubleOptinConfirmation (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /contacts/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/{identifier} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/{identifier}/campaignStats (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/segments (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/export (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/import (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/consent-groups (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /contacts/consent-groups (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /contacts/consent-groups/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /contacts/consent-groups/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /contacts/consent-groups/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /events (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /events/batch (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /objects/{object_type}/batch/upsert (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /objects/{object_type}/records (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /objects/{object_type}/batch/delete (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /objects/{object_type}/associated-records (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /senders (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /senders (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /senders/{senderId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /senders/{senderId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /senders/{senderId}/validate (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /senders/ips (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /senders/{senderId}/ips (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /senders/domains (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /senders/domains (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /senders/domains/{domainName} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /senders/domains/{domainName} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /senders/domains/{domainName}/authenticate (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /webhooks (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /webhooks (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /webhooks/{webhookId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /webhooks/{webhookId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /webhooks/{webhookId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /webhooks/export (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /account (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /organization/activities (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/subAccount (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/subAccount (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/subAccount/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /corporate/subAccount/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/subAccount/{id}/plan (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/subAccounts/plan (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/ssoToken (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/subAccount/ssoToken (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/masterAccount (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/subAccount/key (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/subAccount/{subAccountId}/key (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/subAccount/{subAccountId}/key (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/subAccount/{subAccountId}/key/{keyId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/subAccount/{subAccountId}/key/{keyId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /corporate/subAccount/{subAccountId}/key/{keyId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/subAccount/{id}/applications/toggle (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/group (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/ip (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/subAccount/ip/associate (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/subAccount/ip/dissociate (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/group/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/group/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /corporate/group/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/group/unlink/{groupId}/subAccounts (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /corporate/user/invitation/send (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/user/invitation/{action}/{email} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /corporate/user/revoke/{email} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/invited/users (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/user/{email}/permissions (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /corporate/user/{email}/permissions (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /corporate/groups (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /organization/invited/users (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /organization/user/{email}/permissions (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /organization/user/invitation/revoke/{email} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /organization/user/invitation/{action}/{email} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /organization/user/invitation/send (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /organization/user/update/permissions (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /organization/roles (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /organization/roles (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /organization/roles/{roleId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /organization/roles/{roleId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /organization/roles/{roleId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /processes (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /processes/{processId} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /feeds (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /feeds (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /feeds/{uuid} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PUT /feeds/{uuid} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /feeds/{uuid} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /companies (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /companies (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /companies/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PATCH /companies/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /companies/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /crm/attributes (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/attributes/companies (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PATCH /companies/link-unlink/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /companies/import (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/pipeline/details (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/pipeline/details/{pipelineID} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/pipeline/details/all (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/attributes/deals (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/deals (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- POST /crm/deals (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- GET /crm/deals/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- PATCH /crm/deals/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
- DELETE /crm/deals/{id} (also in https://api.brevo.com/v3/swagger_definition_v3.yml)
