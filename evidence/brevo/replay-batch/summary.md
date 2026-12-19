# Batch replay by fresh agents: summary

199 actions, latest result of each over 4 run(s) (20261219T181304, 20261219T183149, 20261219T184243, 20261219T185044). `passed` means a fresh agent ran it on a real account and the product answered with data; `not_run` gives the agent's reason (most often: the account has no such item, so there is no real id to use). Writes come from create-change-delete scenarios; a write passes only when the app read the change back in the product.

| Kind, visibility | passed | unverified | failed | not_run | total |
| --- | --- | --- | --- | --- | --- |
| read, both | 14 | 0 | 2 | 0 | 16 |
| read, private | 40 | 0 | 4 | 0 | 44 |
| read, public | 40 | 0 | 19 | 53 | 112 |
| write, public | 25 | 2 | 0 | 0 | 27 |
| **all** | **119** | **2** | **25** | **53** | **199** |

LLM use over all runs: 302 calls, 4051540 input tokens (3083520 cached), 79550 output tokens.

| Action | Visibility | Result | Route | Reason / check | Evidence | Run |
| --- | --- | --- | --- | --- | --- | --- |
| account_get_account | both | passed | public | HTTP 200 | replays/20261219-181320.aa6f60.account_get_account.json | 20261219T181304 |
| account_get_account_activity | public | failed | public | HTTP 400: Upgrade to Enterprise plan to access this API. | replays/20261219-181321.264180.account_get_account_activity.json | 20261219T181304 |
| automation_get_workflow | public | not_run |  | automation_list_workflows returned 0 workflows, so no real workflowId exists to use. |  | 20261219T181304 |
| automation_get_workflow_metrics | public | not_run |  | automation_list_workflows returned 0 workflows, so no real workflowId exists to use. |  | 20261219T181304 |
| automation_list_workflows | public | passed | public | HTTP 200 | replays/20261219-181341.c4b780.automation_list_workflows.json | 20261219T181304 |
| balance_get_active_balances_api | public | not_run |  | program_get_lplist returned 0 loyalty programs, so no real pid exists to use. |  | 20261219T181304 |
| balance_get_balance_definition | public | not_run |  | no real pid; therefore no way to read a real bdid first. |  | 20261219T181304 |
| balance_get_balance_definition_list | public | not_run |  | program_get_lplist returned 0 loyalty programs, so no real pid exists to use. |  | 20261219T181304 |
| balance_get_balance_limit | public | not_run |  | no real loyalty program/balance definition, so no real pid, bdid, or blid exists to use. |  | 20261219T181304 |
| balance_get_contact_balances | public | not_run |  | no real loyalty program exists, so no real pid and dependent balanceDefinitionId could be obtained. |  | 20261219T181304 |
| balance_get_subscription_balances | public | not_run |  | loyalty program list returned 0 items, so no real pid was available to supply. |  | 20261219T181304 |
| balance_get_transaction_history_api | public | not_run |  | loyalty program list returned 0 items, so no real pid was available to supply. |  | 20261219T181304 |
| branding_get_brand | public | passed | public | HTTP 200 | replays/20261219-181451.c6a71a.branding_get_brand.json | 20261219T181304 |
| branding_get_social_icons | public | passed | public | HTTP 200 | replays/20261219-181423.51eefb.branding_get_social_icons.json | 20261219T181304 |
| companies_create_acompany | public | passed | public | checked with companies_get_acompany: the new item (***) can be read back with companies_get_acompany | replays/20261219-184744.32fec8.companies_create_acompany.json | 20261219T184243 |
| companies_delete_acompany | public | passed | public | checked with companies_get_acompany: the item is gone | replays/20261219-184755.f1c68c.companies_delete_acompany.json | 20261219T184243 |
| companies_get_acompany | public | not_run |  | companies list returned 0 items, so no real company id was available. |  | 20261219T181304 |
| companies_get_all_companies | both | passed | public | HTTP 200 | replays/20261219-181428.7a933b.companies_get_all_companies.json | 20261219T181304 |
| companies_get_company_attributes | public | passed | public | HTTP 200 | replays/20261219-181423.0a2160.companies_get_company_attributes.json | 20261219T181304 |
| companies_update_acompany | public | passed | public | checked with companies_get_acompany: the item shows the new values | replays/20261219-184641.0f4e2c.companies_update_acompany.json | 20261219T184243 |
| consent_groups_get_consent_group | public | not_run |  | could not get a real consent-group id because listing consent groups returned 403 CONSENT_GROUP_NOT_ENABLED. |  | 20261219T181304 |
| consent_groups_get_consent_groups | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181421.e37581.consent_groups_get_consent_groups.json | 20261219T181304 |
| contacts_add_contact_to_list | public | passed | public | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s) | replays/20261219-184540.f8dab1.contacts_add_contact_to_list.json | 20261219T184243 |
| contacts_create_attribute | public | unverified | public | HTTP 201 | replays/20261219-184608.eef88b.contacts_create_attribute.json | 20261219T184243 |
| contacts_create_contact | public | passed | public | checked with contacts_get_contact_info: the new item (12) can be read back with contacts_get_contact_info | replays/20261219-184537.7b2bc6.contacts_create_contact.json | 20261219T184243 |
| contacts_create_folder | public | passed | public | checked with contacts_get_folder: the new item (13) can be read back with contacts_get_folder | replays/20261219-184359.7e8450.contacts_create_folder.json | 20261219T184243 |
| contacts_create_list | public | passed | public | checked with contacts_get_list: the new item (15) can be read back with contacts_get_list | replays/20261219-184532.9f09ed.contacts_create_list.json | 20261219T184243 |
| contacts_delete_attribute | public | unverified | public | HTTP 204 | replays/20261219-184610.6fa56e.contacts_delete_attribute.json | 20261219T184243 |
| contacts_delete_contact | public | passed | public | checked with contacts_get_contact_info: the item is gone | replays/20261219-184546.6c16a6.contacts_delete_contact.json | 20261219T184243 |
| contacts_delete_folder | public | passed | public | checked with contacts_get_folder: the item is gone | replays/20261219-184301.59a808.contacts_delete_folder.json | 20261219T184243 |
| contacts_delete_list | public | passed | public | checked with contacts_get_list: the item is gone | replays/20261219-184548.5a0968.contacts_delete_list.json | 20261219T184243 |
| contacts_get_attributes | both | passed | public | HTTP 200 | replays/20261219-181424.81a9c6.contacts_get_attributes.json | 20261219T181304 |
| contacts_get_contact_info | public | passed | public | HTTP 200 | replays/20261219-181533.a32b9e.contacts_get_contact_info.json | 20261219T181304 |
| contacts_get_contact_stats | public | passed | public | HTTP 200 | replays/20261219-181534.d5d3cd.contacts_get_contact_stats.json | 20261219T181304 |
| contacts_get_contacts | both | passed | public | HTTP 200 | replays/20261219-181527.b10ef7.contacts_get_contacts.json | 20261219T181304 |
| contacts_get_contacts_from_list | public | passed | public | HTTP 200 | replays/20261219-181535.180141.contacts_get_contacts_from_list.json | 20261219T181304 |
| contacts_get_folder | public | passed | public | HTTP 200 | replays/20261219-181536.369bf2.contacts_get_folder.json | 20261219T181304 |
| contacts_get_folder_lists | public | passed | public | HTTP 200 | replays/20261219-181536.3fc76a.contacts_get_folder_lists.json | 20261219T181304 |
| contacts_get_folders | public | passed | public | HTTP 200 | replays/20261219-181528.86cba1.contacts_get_folders.json | 20261219T181304 |
| contacts_get_list | public | passed | public | HTTP 200 | replays/20261219-181537.296d81.contacts_get_list.json | 20261219T181304 |
| contacts_get_lists | both | passed | public | HTTP 200 | replays/20261219-181527.0ca74d.contacts_get_lists.json | 20261219T181304 |
| contacts_get_segments | public | passed | public | HTTP 200 | replays/20261219-181529.82cd1b.contacts_get_segments.json | 20261219T181304 |
| contacts_remove_contact_from_list | public | passed | public | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list no longer shows the 1 sent value(s) | replays/20261219-184543.23cc7b.contacts_remove_contact_from_list.json | 20261219T184243 |
| contacts_update_folder | public | passed | public | checked with contacts_get_folder: the item shows the new values | replays/20261219-184258.e7ab7b.contacts_update_folder.json | 20261219T184243 |
| contacts_update_list | public | passed | public | checked with contacts_get_list: the item shows the new values | replays/20261219-184405.1acb05.contacts_update_list.json | 20261219T184243 |
| conversations_get_amessage | public | not_run |  | get_agent_chats returned 0 chats, so no real message id was available. |  | 20261219T181304 |
| conversations_get_an_automated_message | public | not_run |  | get_agent_chats returned 0 chats and no read action exposed a real pushed-message id. |  | 20261219T181304 |
| coupons_get_coupon_collection | public | not_run |  | could not obtain a real collection id because coupons_get_coupon_collections was refused by the product. |  | 20261219T181304 |
| coupons_get_coupon_collections | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181621.31ec15.coupons_get_coupon_collections.json | 20261219T181304 |
| custom_objects_get_associated_records | public | passed | public | HTTP 200 | replays/20261219-181655.e9ad0c.custom_objects_get_associated_records.json | 20261219T181304 |
| custom_objects_getrecords | public | not_run |  | get_account_apps_information showed isEnterprise=false, so this Enterprise-only endpoint had no usable custom object type to run with. |  | 20261219T181304 |
| deals_create_adeal | public | passed | public | checked with deals_get_adeal: the new item (***) can be read back with deals_get_adeal | replays/20261219-184706.664a08.deals_create_adeal.json | 20261219T184243 |
| deals_delete_adeal | public | passed | public | checked with deals_get_adeal: the item is gone | replays/20261219-184711.799585.deals_delete_adeal.json | 20261219T184243 |
| deals_get_adeal | public | not_run |  | deals_get_all_deals returned 0 deals, so no real deal id was available. |  | 20261219T181304 |
| deals_get_all_deals | both | passed | public | HTTP 200 | replays/20261219-181622.840d2a.deals_get_all_deals.json | 20261219T181304 |
| deals_get_all_pipelines | both | passed | public | HTTP 200 | replays/20261219-181623.4410dc.deals_get_all_pipelines.json | 20261219T181304 |
| deals_get_apipeline | public | passed | public | HTTP 200 | replays/20261219-181655.722ba2.deals_get_apipeline.json | 20261219T181304 |
| deals_get_deal_attributes | both | passed | public | HTTP 200 | replays/20261219-181914.f1deee.deals_get_deal_attributes.json | 20261219T181304 |
| deals_get_pipeline_stages | public | passed | public | HTTP 200 | replays/20261219-181915.518fc5.deals_get_pipeline_stages.json | 20261219T181304 |
| deals_update_adeal | public | passed | public | checked with deals_get_adeal: the item shows the new values | replays/20261219-184709.cd35ec.deals_update_adeal.json | 20261219T184243 |
| domains_get_domain_configuration | public | not_run |  | the agent did not run it |  | 20261219T181304 |
| domains_get_domains | both | passed | public | HTTP 200 | replays/20261219-181750.2a312d.domains_get_domains.json | 20261219T181304 |
| ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow | public | not_run |  | no real campaign/workflow ID available; automation_list_workflows returned 0 workflows, email_campaigns_get_email_campaigns returned count 0, and sms_campaigns_get_sms_campaigns returned no items. |  | 20261219T183149 |
| ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-183217.d2e827.ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows.json | 20261219T183149 |
| ecommerce_get_categories | both | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181752.25a514.ecommerce_get_categories.json | 20261219T181304 |
| ecommerce_get_category_info | public | not_run |  | the agent did not run it |  | 20261219T181304 |
| ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow | public | not_run |  | no real campaign/workflow ID available from the listing actions above. |  | 20261219T183149 |
| ecommerce_get_orders | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181754.c3fc04.ecommerce_get_orders.json | 20261219T181304 |
| ecommerce_get_product_info | public | not_run |  | needs a real product id, but ecommerce_get_products itself failed with 403 (Your eCommerce section is not yet activated), so no real product id was available. |  | 20261219T181304 |
| ecommerce_get_products | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181946.c7f3de.ecommerce_get_products.json | 20261219T181304 |
| ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-183220.be9fa6.ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account.json | 20261219T183149 |
| ecommerce_get_wishlists | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181959.dfaded.ecommerce_get_wishlists.json | 20261219T181304 |
| email_campaigns_get_ab_test_campaign_result | public | not_run |  | needs a real campaignId, but email_campaigns_get_email_campaigns returned count: 0, so no real campaign id exists in the account result set. |  | 20261219T181304 |
| email_campaigns_get_email_campaign | public | not_run |  | needs a real campaignId, but email_campaigns_get_email_campaigns returned count: 0. |  | 20261219T181304 |
| email_campaigns_get_email_campaigns | both | passed | public | HTTP 200 | replays/20261219-181946.2fbc65.email_campaigns_get_email_campaigns.json | 20261219T181304 |
| email_campaigns_get_shared_template_url | public | passed | public | HTTP 200 | replays/20261219-182051.23b6bd.email_campaigns_get_shared_template_url.json | 20261219T181304 |
| event_get_events | both | passed | public | HTTP 200 | replays/20261219-181948.cddcd3.event_get_events.json | 20261219T181304 |
| external_feeds_get_all_external_feeds | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181948.0b3eaa.external_feeds_get_all_external_feeds.json | 20261219T181304 |
| external_feeds_get_external_feed_by_uuid | public | not_run |  | could not get a real feed UUID because external_feeds_get_all_external_feeds was refused with HTTP 403 (Enterprise-only feature on this account). |  | 20261219T181304 |
| files_download_afile | public | not_run |  | files_get_all_files returned an empty array, so there was no real CRM file ID to use. |  | 20261219T181304 |
| files_get_all_files | public | passed | public | HTTP 200 | replays/20261219-182125.2d92c0.files_get_all_files.json | 20261219T181304 |
| files_get_file_details | public | not_run |  | files_get_all_files returned no files, so there was no real CRM file ID to use. |  | 20261219T181304 |
| get_account_apps_information | private | passed | private | HTTP 200 | replays/20261219-182136.b4697d.get_account_apps_information.json | 20261219T181304 |
| get_account_files | private | failed | private | HTTP 404 | replays/20261219-182146.5f84f7.get_account_files.json | 20261219T181304 |
| get_account_permissions | private | passed | private | HTTP 200 | replays/20261219-182137.94dde6.get_account_permissions.json | 20261219T181304 |
| get_account_settings_account_management_backend | private | passed | private | HTTP 200 | replays/20261219-182138.bce591.get_account_settings_account_management_backend.json | 20261219T181304 |
| get_account_settings_crm_backend_api | private | passed | private | HTTP 200 | replays/20261219-182138.ad7bf9.get_account_settings_crm_backend_api.json | 20261219T181304 |
| get_agent_chats | private | passed | private | HTTP 200 | replays/20261219-182139.26238c.get_agent_chats.json | 20261219T181304 |
| get_agent_organization_info | private | passed | private | HTTP 200 | replays/20261219-182211.10cf74.get_agent_organization_info.json | 20261219T181304 |
| get_ai_assistant_organization_info | private | passed | private | HTTP 200 | replays/20261219-182212.4dceba.get_ai_assistant_organization_info.json | 20261219T181304 |
| get_all_accounts | private | passed | private | HTTP 200 | replays/20261219-182212.a5cd13.get_all_accounts.json | 20261219T181304 |
| get_all_attributes | private | passed | private | HTTP 200 | replays/20261219-182213.ae892d.get_all_attributes.json | 20261219T181304 |
| get_all_task_types | private | passed | private | HTTP 200 | replays/20261219-182214.e2baed.get_all_task_types.json | 20261219T181304 |
| get_attribute_group_view | private | passed | private | HTTP 200 | replays/20261219-182220.f8896c.get_attribute_group_view.json | 20261219T181304 |
| get_attribute_rules | private | failed | private | HTTP 400: get request data: object type is not valid | replays/20261219-182221.8e4e5a.get_attribute_rules.json | 20261219T181304 |
| get_auth_info | private | passed | private | HTTP 200 | replays/20261219-182214.9567ee.get_auth_info.json | 20261219T181304 |
| get_billing_organization_currency | private | passed | private | HTTP 200 | replays/20261219-182215.d67c76.get_billing_organization_currency.json | 20261219T181304 |
| get_client_info | private | passed | private | HTTP 200 | replays/20261219-182216.fd1429.get_client_info.json | 20261219T181304 |
| get_conversion_goals_config | private | passed | private | HTTP 200 | replays/20261219-182244.691e7e.get_conversion_goals_config.json | 20261219T181304 |
| get_ecommerce_onboarding_info | private | passed | private | HTTP 200 | replays/20261219-182245.ff5950.get_ecommerce_onboarding_info.json | 20261219T181304 |
| get_email_campaign_config | private | passed | private | HTTP 200 | replays/20261219-182246.7f8e67.get_email_campaign_config.json | 20261219T181304 |
| get_email_templates | private | failed | private | HTTP 424: do request with json response: {"error":"parse request: enter template status from active/inactive"}  | replays/20261219-182246.d239a3.get_email_templates.json | 20261219T181304 |
| get_expert_users | private | failed | private | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-182247.0c1cb2.get_expert_users.json | 20261219T181304 |
| get_forms | private | passed | private | HTTP 200 | replays/20261219-182248.40f1a8.get_forms.json | 20261219T181304 |
| get_invitation_limit | private | passed | private | HTTP 200 | replays/20261219-182249.7ba466.get_invitation_limit.json | 20261219T181304 |
| get_loyalty_programs | private | passed | private | HTTP 200 | replays/20261219-182249.593050.get_loyalty_programs.json | 20261219T181304 |
| get_organization_config | private | passed | private | HTTP 200 | replays/20261219-182250.0c70c3.get_organization_config.json | 20261219T181304 |
| get_organization_currency | private | passed | private | HTTP 200 | replays/20261219-182251.f99f5e.get_organization_currency.json | 20261219T181304 |
| get_organization_info | private | passed | private | HTTP 200 | replays/20261219-182317.ebad03.get_organization_info.json | 20261219T181304 |
| get_pipeline_templates | private | passed | private | HTTP 200 | replays/20261219-182318.dc45d1.get_pipeline_templates.json | 20261219T181304 |
| get_plan_info | private | passed | private | HTTP 200 | replays/20261219-182319.e1eba7.get_plan_info.json | 20261219T181304 |
| get_plan_manager_info | private | passed | private | HTTP 200 | replays/20261219-182320.b4b24d.get_plan_manager_info.json | 20261219T181304 |
| get_profile_information | private | passed | private | HTTP 200 | replays/20261219-182320.615dc7.get_profile_information.json | 20261219T181304 |
| get_sms_client_status | private | passed | private | HTTP 200 | replays/20261219-182326.f6488a.get_sms_client_status.json | 20261219T181304 |
| get_smtp_credentials | private | passed | private | HTTP 200 | replays/20261219-182321.2f6862.get_smtp_credentials.json | 20261219T181304 |
| get_smtp_keys | private | passed | private | HTTP 200 | replays/20261219-182322.86756e.get_smtp_keys.json | 20261219T181304 |
| get_two_factor_authentication_setup | private | passed | private | HTTP 200 | replays/20261219-182323.42c3d0.get_two_factor_authentication_setup.json | 20261219T181304 |
| get_user_info_ai_support_saas_api_tickets | private | passed | private | HTTP 200 | replays/20261219-182324.114212.get_user_info_ai_support_saas_api_tickets.json | 20261219T181304 |
| get_user_info_transactional_app_backend | private | passed | private | HTTP 200 | replays/20261219-182341.c76438.get_user_info_transactional_app_backend.json | 20261219T181304 |
| get_user_info_unified_objects | private | passed | private | HTTP 200 | replays/20261219-182342.cb3c22.get_user_info_unified_objects.json | 20261219T181304 |
| get_user_permissions | private | passed | private | HTTP 200 | replays/20261219-182342.51ad03.get_user_permissions.json | 20261219T181304 |
| get_user_privileges | private | passed | private | HTTP 200 | replays/20261219-182343.6ff426.get_user_privileges.json | 20261219T181304 |
| get_utm_settings | private | passed | private | HTTP 200 | replays/20261219-182344.b0daca.get_utm_settings.json | 20261219T181304 |
| get_validation_info | private | passed | private | HTTP 200 | replays/20261219-182344.127221.get_validation_info.json | 20261219T181304 |
| inbound_parsing_get_inbound_email_attachment | public | not_run |  | no real downloadToken available because inbound events listing returned events: []. |  | 20261219T181304 |
| inbound_parsing_get_inbound_email_events | public | passed | public | HTTP 200 | replays/20261219-182345.0931f7.inbound_parsing_get_inbound_email_events.json | 20261219T181304 |
| inbound_parsing_get_inbound_email_events_by_uuid | public | not_run |  | no real uuid available because inbound events listing returned events: []. |  | 20261219T181304 |
| list_ai_agents | private | passed | private | HTTP 200 | replays/20261219-182346.77f85b.list_ai_agents.json | 20261219T181304 |
| list_widgets | private | passed | private | HTTP 200 | replays/20261219-182416.f96135.list_widgets.json | 20261219T181304 |
| master_account_get_agroup_details | public | not_run |  | needs a real group id, but master_account_get_sub_account_groups returned 403 (Current account is not a corporate user), so no valid group id was available. |  | 20261219T181304 |
| master_account_get_corporate_invited_users_list | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182417.51bab6.master_account_get_corporate_invited_users_list.json | 20261219T181304 |
| master_account_get_corporate_user_permission | public | not_run |  | needs a real admin user email, but the admin-user list call failed with 403, so no valid email could be taken from account data. |  | 20261219T181304 |
| master_account_get_sub_account_api_key | public | not_run |  | needs a real subAccountId and keyId; I could not obtain a real sub-account id/key because corporate sub-account listing/access was unavailable. |  | 20261219T181304 |
| master_account_get_sub_account_details | public | not_run |  | needs a real sub-account id, but no sub-account list could be executed for this account. |  | 20261219T181304 |
| master_account_get_sub_account_groups | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182417.be7bdf.master_account_get_sub_account_groups.json | 20261219T181304 |
| master_account_get_the_details_of_requested_master_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182418.65d900.master_account_get_the_details_of_requested_master_account.json | 20261219T181304 |
| master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-183221.3f7300.master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account.json | 20261219T183149 |
| master_account_list_of_all_ips | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182419.5a61e8.master_account_list_of_all_ips.json | 20261219T181304 |
| master_account_list_sub_account_api_keys | public | not_run |  | loaded it, but I could not obtain a real subAccountId: the catalog exposed the sub-account list action in search, but the tool itself was not callable here, so there was no account-backed ID to use. |  | 20261219T181304 |
| notes_create_anote | public | passed | public | checked with notes_get_anote: the new item (***) can be read back with notes_get_anote | replays/20261219-184746.1ee27b.notes_create_anote.json | 20261219T184243 |
| notes_delete_anote | public | passed | public | checked with notes_get_anote: the item is gone | replays/20261219-184752.1d6dba.notes_delete_anote.json | 20261219T184243 |
| notes_get_all_notes | public | passed | public | HTTP 200 | replays/20261219-182526.7ba2a2.notes_get_all_notes.json | 20261219T181304 |
| notes_get_anote | public | not_run |  | depends on a real note ID from notes_get_all_notes, and that list came back empty. |  | 20261219T181304 |
| notes_update_anote | public | passed | public | checked with notes_get_anote: the item shows the new values | replays/20261219-184749.a6757c.notes_update_anote.json | 20261219T184243 |
| payments_get_payment_request | public | not_run |  | loaded it, but I found no readable catalog action to list payment requests, so I had no real payment request ID from your account to supply. |  | 20261219T181304 |
| process_get_process | public | passed | public | HTTP 200 | replays/20261219-182545.97ba4c.process_get_process.json | 20261219T181304 |
| process_get_processes | public | passed | public | HTTP 200 | replays/20261219-182527.f478f0.process_get_processes.json | 20261219T181304 |
| program_get_loyalty_program_info | public | not_run |  | depends on a real loyalty program pid, and program_get_lplist returned no programs. |  | 20261219T181304 |
| program_get_lplist | public | passed | public | HTTP 200 | replays/20261219-182527.82d6ff.program_get_lplist.json | 20261219T181304 |
| program_get_parameter_subscription_info | public | not_run |  | depends on a real loyalty program pid, and there were no programs available from program_get_lplist. |  | 20261219T181304 |
| reward_get_code_count | public | not_run |  | depends on both a real loyalty program pid and code-pool cpid; the program list was empty, so there was no real account value to use. |  | 20261219T181304 |
| reward_get_reward_information | public | not_run |  | program_get_lplist returned no loyalty programs, so there was no real pid and therefore no way to obtain a real rid. |  | 20261219T181304 |
| reward_get_reward_page_api | public | not_run |  | program_get_lplist returned no loyalty programs, so there was no real pid. |  | 20261219T181304 |
| reward_get_voucher_for_acontact | public | not_run |  | contacts_get_contacts returned a real contact (id 11), but program_get_lplist returned no loyalty programs, so there was no real pid. |  | 20261219T181304 |
| segments_get_segment | public | not_run |  | segments_list_segments returned count: 0, so there was no real segmentId. |  | 20261219T181304 |
| segments_list_segment_folders | public | passed | public | HTTP 200 | replays/20261219-182627.5144cb.segments_list_segment_folders.json | 20261219T181304 |
| segments_list_segments | both | passed | public | HTTP 200 | replays/20261219-182628.66131b.segments_list_segments.json | 20261219T181304 |
| senders_get_ips | public | passed | public | HTTP 200 | replays/20261219-182628.ab5734.senders_get_ips.json | 20261219T181304 |
| senders_get_ips_from_sender | public | passed | public | HTTP 200 | replays/20261219-182639.677265.senders_get_ips_from_sender.json | 20261219T181304 |
| senders_get_senders | public | passed | public | HTTP 200 | replays/20261219-182629.ff02f8.senders_get_senders.json | 20261219T181304 |
| sms_campaigns_get_sms_campaign | public | not_run |  | sms_campaigns_get_sms_campaigns did not return any usable real campaign ID, so there was no real campaignId. |  | 20261219T181304 |
| sms_campaigns_get_sms_campaigns | public | passed | public | HTTP 200 | replays/20261219-182703.775bb5.sms_campaigns_get_sms_campaigns.json | 20261219T181304 |
| tasks_create_atask | public | passed | public | checked with tasks_get_atask: the new item (***) can be read back with tasks_get_atask | replays/20261219-185110.de6b80.tasks_create_atask.json | 20261219T185044 |
| tasks_delete_atask | public | passed | public | checked with tasks_get_atask: the item is gone | replays/20261219-185116.825cfd.tasks_delete_atask.json | 20261219T185044 |
| tasks_get_all_task_types | both | passed | public | HTTP 200 | replays/20261219-182704.0c5775.tasks_get_all_task_types.json | 20261219T181304 |
| tasks_get_all_tasks | public | passed | public | HTTP 200 | replays/20261219-182705.a62c64.tasks_get_all_tasks.json | 20261219T181304 |
| tasks_get_atask | public | not_run |  | requires a real task id, but tasks_get_all_tasks returned no tasks in this account. |  | 20261219T181304 |
| tasks_update_atask | public | passed | public | checked with tasks_get_atask: the item shows the new values | replays/20261219-185113.47e69e.tasks_update_atask.json | 20261219T185044 |
| tier_get_list_of_tier_groups | public | not_run |  | requires a real loyalty program pid, but program_get_lplist returned no loyalty programs. |  | 20261219T181304 |
| tier_get_loyalty_program_tier | public | not_run |  | requires a real loyalty program pid, but program_get_lplist returned no loyalty programs. |  | 20261219T181304 |
| tier_get_tier_group | public | not_run |  | requires real pid and gid, but there were no loyalty programs to list groups from. |  | 20261219T181304 |
| transactional_emails_get_aggregated_smtp_report | public | passed | public | HTTP 200 | replays/20261219-182706.edbd27.transactional_emails_get_aggregated_smtp_report.json | 20261219T181304 |
| transactional_emails_get_blocked_domains | public | passed | public | HTTP 200 | replays/20261219-182707.70f1c5.transactional_emails_get_blocked_domains.json | 20261219T181304 |
| transactional_emails_get_email_event_report | public | passed | public | HTTP 200 | replays/20261219-182707.be6fba.transactional_emails_get_email_event_report.json | 20261219T181304 |
| transactional_emails_get_scheduled_email_by_id | public | not_run |  | no real scheduled-email batchId or messageId could be discovered from your account data. |  | 20261219T181304 |
| transactional_emails_get_smtp_report | public | passed | public | HTTP 200 | replays/20261219-182740.14af73.transactional_emails_get_smtp_report.json | 20261219T181304 |
| transactional_emails_get_smtp_template | public | passed | public | HTTP 200 | replays/20261219-182750.4e2269.transactional_emails_get_smtp_template.json | 20261219T181304 |
| transactional_emails_get_smtp_templates | public | passed | public | HTTP 200 | replays/20261219-182740.95fdb2.transactional_emails_get_smtp_templates.json | 20261219T181304 |
| transactional_emails_get_transac_blocked_contacts | public | passed | public | HTTP 200 | replays/20261219-182741.1cfac1.transactional_emails_get_transac_blocked_contacts.json | 20261219T181304 |
| transactional_emails_get_transac_email_content | public | not_run |  | no real email uuid could be obtained because transactional email list/event reads returned no email log data. |  | 20261219T181304 |
| transactional_emails_get_transac_emails_list | public | passed | public | HTTP 200 | replays/20261219-182751.4cb348.transactional_emails_get_transac_emails_list.json | 20261219T181304 |
| transactional_sms_get_sms_events | public | passed | public | HTTP 200 | replays/20261219-182742.5cd27f.transactional_sms_get_sms_events.json | 20261219T181304 |
| transactional_sms_get_transac_aggregated_sms_report | public | passed | public | HTTP 200 | replays/20261219-182743.b1eb81.transactional_sms_get_transac_aggregated_sms_report.json | 20261219T181304 |
| transactional_sms_get_transac_sms_report | public | passed | public | HTTP 200 | replays/20261219-182743.4d2689.transactional_sms_get_transac_sms_report.json | 20261219T181304 |
| transactional_whats_app_get_whatsapp_event_report | public | passed | public | HTTP 200 | replays/20261219-182837.886d61.transactional_whats_app_get_whatsapp_event_report.json | 20261219T181304 |
| user_get_custom_role | public | not_run |  | could not supply a real roleId because user_get_custom_roles returned HTTP 403 (custom roles are only available for enterprise sub-accounts). |  | 20261219T181304 |
| user_get_custom_roles | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182838.e75fa9.user_get_custom_roles.json | 20261219T181304 |
| user_get_invited_users_list | both | passed | public | HTTP 200 | replays/20261219-182839.eb1d93.user_get_invited_users_list.json | 20261219T181304 |
| user_get_user_permission | public | failed | public | HTTP 400 | replays/20261219-182857.0aea35.user_get_user_permission.json | 20261219T181304 |
| wallet_get_wallet_pass_install_url | public | not_run |  | I got a real contactId (11) from contacts_get_contacts, but found no catalog read/list action to obtain a real passId. |  | 20261219T181304 |
| webhooks_create_webhook | public | passed | public | checked with webhooks_get_webhook: the new item (2747646) can be read back with webhooks_get_webhook | replays/20261219-184912.b9a618.webhooks_create_webhook.json | 20261219T184243 |
| webhooks_delete_webhook | public | passed | public | checked with webhooks_get_webhook: the item is gone | replays/20261219-184924.966f1f.webhooks_delete_webhook.json | 20261219T184243 |
| webhooks_get_webhook | public | not_run |  | could not supply a real webhookId because webhooks_get_webhooks returned HTTP 400 document_not_found and no webhook records. |  | 20261219T181304 |
| webhooks_get_webhooks | public | failed | public | HTTP 400: Webhook record does not exist | replays/20261219-182840.c0a116.webhooks_get_webhooks.json | 20261219T181304 |
| webhooks_update_webhook | public | passed | public | checked with webhooks_get_webhook: the item shows the new values | replays/20261219-184917.952b6e.webhooks_update_webhook.json | 20261219T184243 |
| whats_app_campaigns_get_whats_app_campaign | public | not_run |  | could not supply a real campaignId because whats_app_campaigns_get_whats_app_campaigns returned HTTP 403 (plan not eligible for using whatsapp). |  | 20261219T181304 |
| whats_app_campaigns_get_whats_app_campaigns | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182840.140dd6.whats_app_campaigns_get_whats_app_campaigns.json | 20261219T181304 |
| whats_app_campaigns_get_whats_app_config | both | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182924.41dfbd.whats_app_campaigns_get_whats_app_config.json | 20261219T181304 |
| whats_app_campaigns_get_whats_app_templates | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182925.3b4744.whats_app_campaigns_get_whats_app_templates.json | 20261219T181304 |
