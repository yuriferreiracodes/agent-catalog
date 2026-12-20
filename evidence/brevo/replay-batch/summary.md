# Replay by fresh agents: summary

All 404 catalog actions, with the replay status the catalog keeps (the same numbers as the README and the UI). 153 passed actions were run by a fresh agent. `passed` means the product answered with data, and for a write that the app read the change back in the product. `not_run` gives the agent's reason when a batch tried it (most often: the account has no such item, so there is no real id to use). Batch runs: 12 (20261219T181304, 20261219T183149, 20261219T184243, 20261219T185044, 20261219T214407, 20261219T215314, 20261219T215346, 20261219T215936, 20261219T221137, 20261219T223438, 20261219T223835, 20261219T223943).

| Kind, visibility | passed | unverified | failed | not_run | total |
| --- | --- | --- | --- | --- | --- |
| read, both | 13 | 0 | 0 | 0 | 13 |
| read, private | 59 | 1 | 4 | 11 | 75 |
| read, public | 48 | 0 | 26 | 41 | 115 |
| write, both | 1 | 0 | 0 | 0 | 1 |
| write, private | 4 | 1 | 0 | 0 | 5 |
| write, public | 28 | 2 | 1 | 164 | 195 |
| **all** | **153** | **4** | **31** | **216** | **404** |

LLM use over all batch runs: 717 calls, 9140399 input tokens (6772608 cached), 172154 output tokens.

Left out: 18 action(s) from older catalog versions (get_account_settings_crm_backend_api, get_agent_chats, get_agent_organization_info, get_all_accounts, get_all_attributes, get_all_task_types, get_attribute_group_view, get_attribute_rules, get_billing_organization_currency, get_contact_attributes_for_crm, get_email_templates, get_pipeline_templates, get_user_info_ai_support_saas_api_tickets, get_user_info_unified_objects, list_ai_agents, list_segment_lists, list_widgets, search_contacts_preview).

Actions that were run, or that a batch tried:

| Action | Visibility | Effect | Result | Fresh agent | Reason / check | Evidence | Batch run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| account_get_account | both | read | passed | yes | HTTP 200 | replays/20261219-220707.4f4faa.account_get_account.json | 20261219T181304 |
| account_get_account_activity | public | read | failed | yes | HTTP 400: Upgrade to Enterprise plan to access this API. | replays/20261219-220002.3e6d1c.account_get_account_activity.json | 20261219T215936 |
| automation_get_workflow | public | read | not_run | no | automation_list_workflows returned no workflows, so there was no real workflowId to use. |  | 20261219T215936 |
| automation_get_workflow_metrics | public | read | not_run | no | automation_list_workflows returned no workflows, so there was no real workflowId to use. |  | 20261219T215936 |
| automation_list_workflows | public | read | passed | yes | HTTP 200 | replays/20261219-220404.d485f7.automation_list_workflows.json | 20261219T215936 |
| balance_get_active_balances_api | public | read | not_run | no | program_get_lplist returned no loyalty programs, so there was no real pid/balanceDefinitionId to use. |  | 20261219T215936 |
| balance_get_balance_definition | public | read | not_run | no | program_get_lplist returned no loyalty programs, so there was no real pid/bdid to use. |  | 20261219T215936 |
| balance_get_balance_definition_list | public | read | not_run | no | program_get_lplist returned no loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| balance_get_balance_limit | public | read | not_run | no | no loyalty program existed, so no real pid, bdid, or blid could be sourced. |  | 20261219T215936 |
| balance_get_contact_balances | public | read | not_run | no | no loyalty program existed, so no real pid/balanceDefinitionId could be sourced. |  | 20261219T215936 |
| balance_get_subscription_balances | public | read | not_run | no | although a real contact ID 1 exists, program_get_lplist returned no loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| balance_get_transaction_history_api | public | read | not_run | no | program_get_lplist returned 0 loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| branding_get_brand | public | read | passed | yes | HTTP 200 | replays/20261219-220102.be9fc3.branding_get_brand.json | 20261219T215936 |
| branding_get_social_icons | public | read | passed | yes | HTTP 200 | replays/20261219-220102.c6b99e.branding_get_social_icons.json | 20261219T215936 |
| companies_create_acompany | public | write | passed | yes | checked with companies_get_acompany: the new item (***) can be read back with companies_get_acompany | replays/20261219-215356.36d206.companies_create_acompany.json | 20261219T215346 |
| companies_delete_acompany | public | delete | passed | yes | checked with companies_get_acompany: the item is gone | replays/20261219-221409.8c8bba.companies_delete_acompany.json | 20261219T221137 |
| companies_get_acompany | public | read | passed | yes | HTTP 200 | replays/20261219-221358.c56eb3.companies_get_acompany.json | 20261219T215936 |
| companies_get_all_companies | both | read | passed | yes | HTTP 200 | replays/20261219-221355.f03352.companies_get_all_companies.json | 20261219T181304 |
| companies_get_company_attributes | public | read | passed | yes | HTTP 200 | replays/20261219-220045.f876ff.companies_get_company_attributes.json | 20261219T215936 |
| companies_update_acompany | public | write | passed | yes | checked with companies_get_acompany: the item shows the new values | replays/20261219-184641.0f4e2c.companies_update_acompany.json | 20261219T184243 |
| consent_groups_get_consent_group | public | read | not_run | no | get_consent_groups_status showed consent groups disabled, and no real consent-group id was available to use. |  | 20261219T215936 |
| consent_groups_get_consent_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220046.a42673.consent_groups_get_consent_groups.json | 20261219T215936 |
| contacts_add_contact_to_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s) | replays/20261219-184540.f8dab1.contacts_add_contact_to_list.json | 20261219T184243 |
| contacts_create_attribute | public | write | unverified | yes | HTTP 201 | replays/20261219-184608.eef88b.contacts_create_attribute.json | 20261219T184243 |
| contacts_create_contact | public | write | passed | yes | checked with contacts_get_contact_info: the new item (12) can be read back with contacts_get_contact_info | replays/20261219-215153.be50ac.contacts_create_contact.json | 20261219T184243 |
| contacts_create_folder | public | write | passed | yes | checked with contacts_get_folder: the new item (13) can be read back with contacts_get_folder | replays/20261219-184359.7e8450.contacts_create_folder.json | 20261219T184243 |
| contacts_create_list | public | write | passed | yes | checked with contacts_get_list: the new item (15) can be read back with contacts_get_list | replays/20261219-215150.542d8d.contacts_create_list.json | 20261219T184243 |
| contacts_delete_attribute | public | delete | unverified | yes | HTTP 204 | replays/20261219-184610.6fa56e.contacts_delete_attribute.json | 20261219T184243 |
| contacts_delete_contact | public | delete | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261219-194206.ab7ebf.contacts_delete_contact.json | 20261219T184243 |
| contacts_delete_folder | public | delete | passed | yes | checked with contacts_get_folder: the item is gone | replays/20261219-184301.59a808.contacts_delete_folder.json | 20261219T184243 |
| contacts_delete_list | both | delete | passed | yes | checked with contacts_get_list: the item is gone | replays/20261219-184551.fd3df5.contacts_delete_list.json | 20261219T184243 |
| contacts_get_attributes | both | read | passed | yes | HTTP 200 | replays/20261219-215145.d5e5bf.contacts_get_attributes.json | 20261219T181304 |
| contacts_get_contact_info | public | read | passed | yes | HTTP 200 | replays/20261219-220045.77f93c.contacts_get_contact_info.json | 20261219T215936 |
| contacts_get_contact_stats | public | read | passed | yes | HTTP 200 | replays/20261219-220050.37a9ec.contacts_get_contact_stats.json | 20261219T215936 |
| contacts_get_contacts | both | read | passed | yes | HTTP 200 | replays/20261219-221103.e32f4a.contacts_get_contacts.json | 20261219T181304 |
| contacts_get_contacts_from_list | public | read | passed | yes | HTTP 200 | replays/20261219-220047.ad6bd5.contacts_get_contacts_from_list.json | 20261219T215936 |
| contacts_get_folder | public | read | passed | yes | HTTP 200 | replays/20261219-184336.acd83d.contacts_get_folder.json | 20261219T215936 |
| contacts_get_folder_lists | public | read | passed | yes | HTTP 200 | replays/20261219-181536.3fc76a.contacts_get_folder_lists.json | 20261219T215936 |
| contacts_get_folders | public | read | passed | yes | HTTP 200 | replays/20261219-220327.2266fa.contacts_get_folders.json | 20261219T215936 |
| contacts_get_list | public | read | passed | yes | HTTP 200 | replays/20261219-220158.935e62.contacts_get_list.json | 20261219T215936 |
| contacts_get_lists | both | read | passed | yes | HTTP 200 | replays/20261219-220136.e5a98a.contacts_get_lists.json | 20261219T181304 |
| contacts_get_segments | public | read | passed | yes | HTTP 200 | replays/20261219-220839.d6bcb6.contacts_get_segments.json | 20261219T215936 |
| contacts_remove_contact_from_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list no longer shows the 1 sent value(s) | replays/20261219-184543.23cc7b.contacts_remove_contact_from_list.json | 20261219T184243 |
| contacts_update_folder | public | write | passed | yes | checked with contacts_get_folder: the item shows the new values | replays/20261219-184258.e7ab7b.contacts_update_folder.json | 20261219T184243 |
| contacts_update_list | public | write | passed | yes | checked with contacts_get_list: the item shows the new values | replays/20261219-184405.1acb05.contacts_update_list.json | 20261219T184243 |
| conversations_get_amessage | public | read | not_run | no | list_agent_chats returned no chats, so no real message ID was available |  | 20261219T215936 |
| conversations_get_an_automated_message | public | read | not_run | no | no real automated message ID was available from the account/session |  | 20261219T215936 |
| coupons_get_coupon_collection | public | read | not_run | no | prerequisite coupons_get_coupon_collections failed with HTTP 403, so no real collection ID was available |  | 20261219T215936 |
| coupons_get_coupon_collections | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220138.fb3525.coupons_get_coupon_collections.json | 20261219T215936 |
| create_view | private | write | passed | yes | checked with list_visible_views: the new item (109582) is in the list list_visible_views | replays/20261219-224003.7fb151.create_view.json | 20261219T223943 |
| custom_objects_get_associated_records | public | read | passed | yes | HTTP 200 | replays/20261219-220202.6129b8.custom_objects_get_associated_records.json | 20261219T215936 |
| custom_objects_getrecords | public | read | passed | yes | HTTP 200 | replays/20261219-220522.41643b.custom_objects_getrecords.json | 20261219T215936 |
| deals_create_adeal | public | write | passed | yes | checked with deals_get_adeal: the new item (***) can be read back with deals_get_adeal | replays/20261219-215416.08e217.deals_create_adeal.json | 20261219T215346 |
| deals_delete_adeal | public | delete | passed | yes | checked with deals_get_adeal: the item is gone | replays/20261219-221345.c17138.deals_delete_adeal.json | 20261219T221137 |
| deals_get_adeal | public | read | passed | yes | HTTP 200 | replays/20261219-221342.5639e4.deals_get_adeal.json | 20261219T215936 |
| deals_get_all_deals | both | read | passed | yes | HTTP 200 | replays/20261219-221336.097a9e.deals_get_all_deals.json | 20261219T181304 |
| deals_get_all_pipelines | both | read | passed | yes | HTTP 200 | replays/20261219-220400.62117f.deals_get_all_pipelines.json | 20261219T181304 |
| deals_get_apipeline | public | read | passed | yes | HTTP 200 | replays/20261219-220518.765db9.deals_get_apipeline.json | 20261219T215936 |
| deals_get_deal_attributes | both | read | passed | yes | HTTP 200 | replays/20261219-181914.f1deee.deals_get_deal_attributes.json | 20261219T181304 |
| deals_get_pipeline_stages | public | read | passed | yes | HTTP 200 | replays/20261219-181915.518fc5.deals_get_pipeline_stages.json | 20261219T181304 |
| deals_update_adeal | public | write | passed | yes | checked with deals_get_adeal: the item shows the new values | replays/20261219-184709.cd35ec.deals_update_adeal.json | 20261219T184243 |
| delete_view_order | private | delete | passed | yes | checked with list_visible_views: the item is no longer in the list list_visible_views | replays/20261219-224006.6dd759.delete_view_order.json | 20261219T223943 |
| domains_get_domain_configuration | public | read | not_run | no | domains_get_domains returned count 0, so there was no real domain name to use. |  | 20261219T215936 |
| domains_get_domains | both | read | passed | yes | HTTP 200 | replays/20261219-220401.0b9f4f.domains_get_domains.json | 20261219T181304 |
| ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220531.57f5c2.ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow.json | 20261219T215936 |
| ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.782e2e.ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows.json | 20261219T215936 |
| ecommerce_get_categories | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220402.888940.ecommerce_get_categories.json | 20261219T181304 |
| ecommerce_get_category_info | public | read | not_run | no | ecommerce_get_categories returned 403 (Your eCommerce section is not yet activated), so no real category id was available. |  | 20261219T215936 |
| ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.9ed612.ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow.json | 20261219T215936 |
| ecommerce_get_orders | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220406.651d6e.ecommerce_get_orders.json | 20261219T215936 |
| ecommerce_get_product_info | public | read | not_run | no | ecommerce_get_products returned 403 (Your eCommerce section is not yet activated), so no real product id was available. |  | 20261219T215936 |
| ecommerce_get_products | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220607.5d58a4.ecommerce_get_products.json | 20261219T215936 |
| ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220608.06c2b4.ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account.json | 20261219T215936 |
| ecommerce_get_wishlists | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220617.5b9fc3.ecommerce_get_wishlists.json | 20261219T215936 |
| email_campaigns_create_email_campaign | public | write | passed | yes | checked with email_campaigns_get_email_campaign: the new item (5) can be read back with email_campaigns_get_email_campaign | replays/20261219-215608.b8e0ef.email_campaigns_create_email_campaign.json | 20261219T215346 |
| email_campaigns_delete_email_campaign | public | delete | passed | yes | checked with email_campaigns_get_email_campaign: the item is gone | replays/20261219-221305.1810ad.email_campaigns_delete_email_campaign.json | 20261219T221137 |
| email_campaigns_get_ab_test_campaign_result | public | read | failed | yes | HTTP 400: Campaign is not an A/B test campaign | replays/20261219-220619.0579df.email_campaigns_get_ab_test_campaign_result.json | 20261219T215936 |
| email_campaigns_get_email_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-220618.5765b3.email_campaigns_get_email_campaign.json | 20261219T215936 |
| email_campaigns_get_email_campaigns | both | read | passed | yes | HTTP 200 | replays/20261219-221300.9d201d.email_campaigns_get_email_campaigns.json | 20261219T181304 |
| email_campaigns_get_shared_template_url | public | read | passed | yes | HTTP 200 | replays/20261219-220618.226ddd.email_campaigns_get_shared_template_url.json | 20261219T215936 |
| event_get_events | public | read | passed | yes | HTTP 200 | replays/20261219-181948.cddcd3.event_get_events.json | 20261219T181304 |
| external_feeds_get_all_external_feeds | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220609.f5e546.external_feeds_get_all_external_feeds.json | 20261219T215936 |
| external_feeds_get_external_feed_by_uuid | public | read | not_run | no | could not run because no real feed UUID was available after the list endpoint was refused. |  | 20261219T215936 |
| files_download_afile | public | read | not_run | no | could not run because files_get_all_files returned no file IDs. |  | 20261219T215936 |
| files_get_all_files | public | read | passed | yes | HTTP 200 | replays/20261219-220645.86d275.files_get_all_files.json | 20261219T215936 |
| files_get_file_details | public | read | not_run | no | files_get_all_files returned HTTP 200 with no files, so there was no real file id to use. |  | 20261219T215936 |
| get_account_apps_information | private | read | passed | yes | HTTP 200 | replays/20261219-215105.574eea.get_account_apps_information.json | 20261219T214407 |
| get_account_files | private | read | failed | yes | HTTP 404 | replays/20261219-214443.ef102a.get_account_files.json | 20261219T214407 |
| get_account_permissions | private | read | passed | yes | HTTP 200 | replays/20261219-215101.9b7df4.get_account_permissions.json | 20261219T214407 |
| get_account_settings_account_management_backend | private | read | passed | yes | HTTP 200 | replays/20261219-214430.f98f66.get_account_settings_account_management_backend.json | 20261219T214407 |
| get_agent_organization | private | read | passed | yes | HTTP 200 | replays/20261219-214431.6c9c6c.get_agent_organization.json | 20261219T214407 |
| get_ai_assistant_organization_info | private | read | passed | yes | HTTP 200 | replays/20261219-214431.f5a86e.get_ai_assistant_organization_info.json | 20261219T214407 |
| get_auth_info | private | read | passed | yes | HTTP 200 | replays/20261219-214432.c8aaab.get_auth_info.json | 20261219T214407 |
| get_client_info | private | read | passed | yes | HTTP 200 | replays/20261219-215637.5ba230.get_client_info.json | 20261219T214407 |
| get_consent_groups_status | private | read | passed | yes | HTTP 200 | replays/20261219-220033.78b18f.get_consent_groups_status.json | 20261219T214407 |
| get_contact_association_paths | private | read | passed | yes | HTTP 200 | replays/20261219-214434.ab51e5.get_contact_association_paths.json | 20261219T214407 |
| get_contacts_settings | private | read | passed | yes | HTTP 200 | replays/20261219-214516.da98fc.get_contacts_settings.json | 20261219T214407 |
| get_conversion_goals_config | private | read | passed | yes | HTTP 200 | replays/20261219-214517.39b754.get_conversion_goals_config.json | 20261219T214407 |
| get_credit_and_plan_info | private | read | passed | yes | HTTP 200 | replays/20261219-215106.02a086.get_credit_and_plan_info.json | 20261219T214407 |
| get_crm_account_settings | private | read | passed | yes | HTTP 200 | replays/20261219-214519.ee4680.get_crm_account_settings.json | 20261219T214407 |
| get_custom_objects_plan | private | read | passed | yes | HTTP 200 | replays/20261219-220405.9286b6.get_custom_objects_plan.json | 20261219T214407 |
| get_custom_objects_schema | private | read | passed | yes | HTTP 200 | replays/20261219-220406.372ca5.get_custom_objects_schema.json | 20261219T214407 |
| get_ecommerce_onboarding_info | private | read | passed | yes | HTTP 200 | replays/20261219-214521.ccb715.get_ecommerce_onboarding_info.json | 20261219T214407 |
| get_email_campaign_config | private | read | passed | yes | HTTP 200 | replays/20261219-214522.9bb33d.get_email_campaign_config.json | 20261219T214407 |
| get_expert_users | private | read | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-214523.b417a7.get_expert_users.json | 20261219T214407 |
| get_folder_details | private | read | failed | yes | HTTP 400: invalid service: contacts | replays/20261219-214716.711530.get_folder_details.json | 20261219T214407 |
| get_forms | private | read | passed | yes | HTTP 200 | replays/20261219-214715.1b261e.get_forms.json | 20261219T214407 |
| get_invitation_limit | private | read | passed | yes | HTTP 200 | replays/20261219-215104.ab1538.get_invitation_limit.json | 20261219T214407 |
| get_loyalty_programs | private | read | passed | yes | HTTP 200 | replays/20261219-220837.7eb222.get_loyalty_programs.json | 20261219T214407 |
| get_organization_config | private | read | passed | yes | HTTP 200 | replays/20261219-214559.d4859f.get_organization_config.json | 20261219T214407 |
| get_organization_currency | private | read | passed | yes | HTTP 200 | replays/20261219-214559.666875.get_organization_currency.json | 20261219T214407 |
| get_organization_currency_2 | private | read | passed | yes | HTTP 200 | replays/20261219-214614.8e372f.get_organization_currency_2.json | 20261219T214407 |
| get_organization_info | private | read | passed | yes | HTTP 200 | replays/20261219-214601.988285.get_organization_info.json | 20261219T214407 |
| get_plan_info | private | read | passed | yes | HTTP 200 | replays/20261219-215102.ed9568.get_plan_info.json | 20261219T214407 |
| get_plan_manager_info | private | read | passed | yes | HTTP 200 | replays/20261219-214602.cb2c28.get_plan_manager_info.json | 20261219T214407 |
| get_profile_information | private | read | passed | yes | HTTP 200 | replays/20261219-215105.a3eed3.get_profile_information.json | 20261219T214407 |
| get_segment_properties | private | read | passed | yes | HTTP 200 | replays/20261219-215743.618ae1.get_segment_properties.json | 20261219T214407 |
| get_segment_settings | private | read | passed | yes | HTTP 200 | replays/20261219-223518.429dfe.get_segment_settings.json |  |
| get_sender_validation_status | private | read | passed | yes | HTTP 200 | replays/20261219-214808.cc9d0e.get_sender_validation_status.json | 20261219T214407 |
| get_sms_client_status | private | read | passed | yes | HTTP 200 | replays/20261219-215641.87db0b.get_sms_client_status.json | 20261219T214407 |
| get_smtp_credentials | private | read | passed | yes | HTTP 200 | replays/20261219-214748.f36862.get_smtp_credentials.json | 20261219T214407 |
| get_smtp_keys | private | read | passed | yes | HTTP 200 | replays/20261219-214749.cc2238.get_smtp_keys.json | 20261219T214407 |
| get_ticketing_user_info | private | read | passed | yes | HTTP 200 | replays/20261219-214750.158a31.get_ticketing_user_info.json | 20261219T214407 |
| get_two_factor_authentication_setup | private | read | passed | yes | HTTP 200 | replays/20261219-214750.131809.get_two_factor_authentication_setup.json | 20261219T214407 |
| get_unified_segment_events | private | read | passed | yes | HTTP 200 | replays/20261219-214751.27b2c0.get_unified_segment_events.json | 20261219T214407 |
| get_user_info_transactional_app_backend | private | read | passed | yes | HTTP 200 | replays/20261219-214752.6a348f.get_user_info_transactional_app_backend.json | 20261219T214407 |
| get_user_permissions | private | read | passed | yes | HTTP 200 | replays/20261219-214900.5706ed.get_user_permissions.json | 20261219T214407 |
| get_user_privileges | private | read | passed | yes | HTTP 200 | replays/20261219-215103.174cf7.get_user_privileges.json | 20261219T214407 |
| get_utm_settings | private | read | passed | yes | HTTP 200 | replays/20261219-223445.fa444f.get_utm_settings.json | 20261219T214407 |
| get_validation_info | private | read | passed | yes | HTTP 200 | replays/20261219-214902.2c86ec.get_validation_info.json | 20261219T214407 |
| inbound_parsing_get_inbound_email_attachment | public | read | not_run | no | inbound_parsing_get_inbound_email_events returned HTTP 200 with events: [], so there was no real attachment downloadToken. |  | 20261219T215936 |
| inbound_parsing_get_inbound_email_events | public | read | passed | yes | HTTP 200 | replays/20261219-220648.a51819.inbound_parsing_get_inbound_email_events.json | 20261219T215936 |
| inbound_parsing_get_inbound_email_events_by_uuid | public | read | not_run | no | inbound events listing returned no events, so there was no real uuid to use. |  | 20261219T215936 |
| list_active_senders | private | read | passed | yes | HTTP 200 | replays/20261219-215637.a99c65.list_active_senders.json | 20261219T214407 |
| list_agent_chats | private | read | passed | yes | HTTP 200 | replays/20261219-220139.955dbe.list_agent_chats.json | 20261219T214407 |
| list_ai_agents_settings | private | read | passed | yes | HTTP 200 | replays/20261219-214905.56e425.list_ai_agents_settings.json | 20261219T214407 |
| list_all_contact_owners | private | read | passed | yes | HTTP 200 | replays/20261219-214905.47efcc.list_all_contact_owners.json | 20261219T214407 |
| list_attribute_group_views | private | read | passed | yes | HTTP 200 | replays/20261219-214910.7e67ae.list_attribute_group_views.json | 20261219T214407 |
| list_attribute_rules | private | read | passed | yes | HTTP 200 | replays/20261219-214910.242594.list_attribute_rules.json | 20261219T214407 |
| list_contact_attributes_contacts_api_v2 | private | read | passed | yes | HTTP 200 | replays/20261219-214928.50f7e1.list_contact_attributes_contacts_api_v2.json | 20261219T214407 |
| list_contact_folders | private | read | passed | yes | HTTP 200 | replays/20261219-214929.00395f.list_contact_folders.json | 20261219T214407 |
| list_crm_accounts | private | read | passed | yes | HTTP 200 | replays/20261219-214930.896046.list_crm_accounts.json | 20261219T214407 |
| list_crm_attributes | private | read | passed | yes | HTTP 200 | replays/20261219-214930.dbcc66.list_crm_attributes.json | 20261219T214407 |
| list_email_templates | private | read | failed | yes | HTTP 424: do request with json response: {"error":"parse request: invalid thumblink value: only 'true' is allowed"}  | replays/20261219-214931.d9ade3.list_email_templates.json | 20261219T214407 |
| list_event_dates | private | read | passed | yes | HTTP 200 | replays/20261219-214932.192745.list_event_dates.json | 20261219T214407 |
| list_events | private | read | passed | yes | HTTP 200 | replays/20261219-214932.db06ee.list_events.json | 20261219T214407 |
| list_hidden_views | private | read | passed | yes | HTTP 200 | replays/20261219-224011.08c676.list_hidden_views.json | 20261219T214407 |
| list_lists_and_segments | private | read | passed | yes | HTTP 200 | replays/20261219-214934.08f1b8.list_lists_and_segments.json | 20261219T214407 |
| list_pipeline_templates | private | read | passed | yes | HTTP 200 | replays/20261219-214935.07433c.list_pipeline_templates.json | 20261219T214407 |
| list_profile_forms | private | read | passed | yes | HTTP 200 | replays/20261219-214956.c24bef.list_profile_forms.json | 20261219T214407 |
| list_tags | private | read | passed | yes | HTTP 200 | replays/20261219-214958.b6bfef.list_tags.json | 20261219T214407 |
| list_visible_views | private | read | passed | yes | HTTP 200 | replays/20261219-223951.95c32e.list_visible_views.json | 20261219T214407 |
| log_email_activity | private | read | unverified | no | HTTP 201 | replays/20261219-055514.12d270.log_email_activity.json |  |
| master_account_get_agroup_details | public | read | not_run | no | master_account_get_sub_account_groups was refused with HTTP 403 (Current account is not a corporate user), so no real group id was available. |  | 20261219T215936 |
| master_account_get_corporate_invited_users_list | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220647.a6316b.master_account_get_corporate_invited_users_list.json | 20261219T215936 |
| master_account_get_corporate_user_permission | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220709.4ff69f.master_account_get_corporate_user_permission.json | 20261219T215936 |
| master_account_get_sub_account_api_key | public | read | not_run | no | sub-account listing was refused with HTTP 403 (Current account is not a corporate user), so there was no real subAccountId, and therefore no real keyId to use. |  | 20261219T215936 |
| master_account_get_sub_account_details | public | read | not_run | no | sub-account listing was refused with HTTP 403 (Current account is not a corporate user), so there was no real sub-account id. |  | 20261219T215936 |
| master_account_get_sub_account_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220646.a67764.master_account_get_sub_account_groups.json | 20261219T215936 |
| master_account_get_the_details_of_requested_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220745.b79b59.master_account_get_the_details_of_requested_master_account.json | 20261219T215936 |
| master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220745.d9f839.master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account.json | 20261219T215936 |
| master_account_list_of_all_ips | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220746.6f83a0.master_account_list_of_all_ips.json | 20261219T215936 |
| master_account_list_sub_account_api_keys | public | read | not_run | no | needs a real subAccountId, but the sub-account list action was refused with 403 so no real ID was available. |  | 20261219T215936 |
| notes_create_anote | public | write | passed | yes | checked with notes_get_anote: the new item (***) can be read back with notes_get_anote | replays/20261219-215438.dd57f1.notes_create_anote.json | 20261219T215346 |
| notes_delete_anote | public | delete | passed | yes | checked with notes_get_anote: the item is gone | replays/20261219-221406.dc0e84.notes_delete_anote.json | 20261219T221137 |
| notes_get_all_notes | public | read | passed | yes | HTTP 200 | replays/20261219-221359.d51fba.notes_get_all_notes.json | 20261219T215936 |
| notes_get_anote | public | read | passed | yes | HTTP 200 | replays/20261219-220802.a99bb1.notes_get_anote.json | 20261219T215936 |
| notes_update_anote | public | write | passed | yes | checked with notes_get_anote: the item shows the new values | replays/20261219-184749.a6757c.notes_update_anote.json | 20261219T184243 |
| payments_get_payment_request | public | read | not_run | no | needs a real payment request ID, and no catalog list/read action exposed payment request IDs to source one from your account. |  | 20261219T215936 |
| process_get_process | public | read | passed | yes | HTTP 200 | replays/20261219-220802.dbec77.process_get_process.json | 20261219T215936 |
| process_get_processes | public | read | passed | yes | HTTP 200 | replays/20261219-220747.21e17c.process_get_processes.json | 20261219T215936 |
| program_create_new_lp | public | write | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-215925.c9fa6c.program_create_new_lp.json | 20261219T215346 |
| program_get_loyalty_program_info | public | read | not_run | no | loyalty program list returned 0 items, so no real pid was available. |  | 20261219T215936 |
| program_get_lplist | public | read | passed | yes | HTTP 200 | replays/20261219-221151.f321cb.program_get_lplist.json | 20261219T215936 |
| program_get_parameter_subscription_info | public | read | not_run | no | needs a real pid, but both loyalty-program list reads returned no programs in the account. |  | 20261219T215936 |
| reward_get_code_count | public | read | not_run | no | needs real pid and cpid, but there is no loyalty program to source them from. |  | 20261219T215936 |
| reward_get_reward_information | public | read | not_run | no | needs real pid and rid, but there is no loyalty program/reward to source them from. |  | 20261219T215936 |
| reward_get_reward_page_api | public | read | not_run | no | needs a real pid, but no loyalty program exists in the account. |  | 20261219T215936 |
| reward_get_voucher_for_acontact | public | read | not_run | no | I found a real contact id 1, but the action also needs a real loyalty program pid, and none exist. |  | 20261219T215936 |
| segments_get_segment | public | read | not_run | no | needs a real segmentId, but segment listing returned 0 segments. |  | 20261219T215936 |
| segments_list_segment_folders | both | read | passed | yes | HTTP 200 | replays/20261219-215705.e182a9.segments_list_segment_folders.json | 20261219T181304 |
| segments_list_segments | public | read | passed | yes | HTTP 200 | replays/20261219-221227.1d22a7.segments_list_segments.json | 20261219T181304 |
| senders_get_ips | public | read | passed | yes | HTTP 200 | replays/20261219-220841.37ff59.senders_get_ips.json | 20261219T215936 |
| senders_get_ips_from_sender | public | read | passed | yes | HTTP 200 | replays/20261219-220848.3dd106.senders_get_ips_from_sender.json | 20261219T215936 |
| senders_get_senders | public | read | passed | yes | HTTP 200 | replays/20261219-220839.aea9de.senders_get_senders.json | 20261219T215936 |
| sms_campaigns_create_sms_campaign | public | write | passed | yes | checked with sms_campaigns_get_sms_campaign: the new item (6) can be read back with sms_campaigns_get_sms_campaign | replays/20261219-215650.4bf378.sms_campaigns_create_sms_campaign.json | 20261219T215346 |
| sms_campaigns_delete_sms_campaign | public | delete | passed | yes | checked with sms_campaigns_get_sms_campaign: the item is gone | replays/20261219-221248.ae41b9.sms_campaigns_delete_sms_campaign.json | 20261219T221137 |
| sms_campaigns_get_sms_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-221244.488ab8.sms_campaigns_get_sms_campaign.json | 20261219T215936 |
| sms_campaigns_get_sms_campaigns | public | read | passed | yes | HTTP 200 | replays/20261219-221243.8bc9f5.sms_campaigns_get_sms_campaigns.json | 20261219T215936 |
| tasks_create_atask | public | write | passed | yes | checked with tasks_get_atask: the new item (***) can be read back with tasks_get_atask | replays/20261219-215506.aec26f.tasks_create_atask.json | 20261219T215346 |
| tasks_delete_atask | public | delete | passed | yes | checked with tasks_get_atask: the item is gone | replays/20261219-221324.7ceb52.tasks_delete_atask.json | 20261219T221137 |
| tasks_get_all_task_types | both | read | passed | yes | HTTP 200 | replays/20261219-215454.621ce5.tasks_get_all_task_types.json | 20261219T181304 |
| tasks_get_all_tasks | public | read | passed | yes | HTTP 200 | replays/20261219-221319.3e3087.tasks_get_all_tasks.json | 20261219T215936 |
| tasks_get_atask | public | read | failed | yes | HTTP 404: get tasks: task not found | replays/20261219-221327.c4d1d1.tasks_get_atask.json | 20261219T215936 |
| tasks_update_atask | public | write | passed | yes | checked with tasks_get_atask: the item shows the new values | replays/20261219-185113.47e69e.tasks_update_atask.json | 20261219T185044 |
| tier_get_list_of_tier_groups | public | read | not_run | no | requires real pid, but program_get_lplist returned no loyalty programs. |  | 20261219T215936 |
| tier_get_loyalty_program_tier | public | read | not_run | no | requires real pid, but program_get_lplist returned no loyalty programs. |  | 20261219T215936 |
| tier_get_tier_group | public | read | not_run | no | requires real pid and gid, but no loyalty program existed to list tier groups from. |  | 20261219T215936 |
| transactional_emails_get_aggregated_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261219-220919.4362dc.transactional_emails_get_aggregated_smtp_report.json | 20261219T215936 |
| transactional_emails_get_blocked_domains | public | read | passed | yes | HTTP 200 | replays/20261219-220920.bcb8b8.transactional_emails_get_blocked_domains.json | 20261219T215936 |
| transactional_emails_get_email_event_report | public | read | passed | yes | HTTP 200 | replays/20261219-221022.098794.transactional_emails_get_email_event_report.json | 20261219T215936 |
| transactional_emails_get_scheduled_email_by_id | public | read | not_run | no | no real scheduled email batchId/messageId could be found from account reads |  | 20261219T215936 |
| transactional_emails_get_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261219-220956.e016ac.transactional_emails_get_smtp_report.json | 20261219T215936 |
| transactional_emails_get_smtp_template | public | read | passed | yes | HTTP 200 | replays/20261219-221001.320263.transactional_emails_get_smtp_template.json | 20261219T215936 |
| transactional_emails_get_smtp_templates | public | read | passed | yes | HTTP 200 | replays/20261219-220955.275914.transactional_emails_get_smtp_templates.json | 20261219T215936 |
| transactional_emails_get_transac_blocked_contacts | public | read | passed | yes | HTTP 200 | replays/20261219-220957.d0def7.transactional_emails_get_transac_blocked_contacts.json | 20261219T215936 |
| transactional_emails_get_transac_email_content | public | read | not_run | no | no real transactional email uuid was available from account reads |  | 20261219T215936 |
| transactional_emails_get_transac_emails_list | public | read | passed | yes | HTTP 200 | replays/20261219-221009.b699eb.transactional_emails_get_transac_emails_list.json | 20261219T215936 |
| transactional_sms_get_sms_events | public | read | passed | yes | HTTP 200 | replays/20261219-220957.d0007a.transactional_sms_get_sms_events.json | 20261219T215936 |
| transactional_sms_get_transac_aggregated_sms_report | public | read | passed | yes | HTTP 200 | replays/20261219-220958.4b13ea.transactional_sms_get_transac_aggregated_sms_report.json | 20261219T215936 |
| transactional_sms_get_transac_sms_report | public | read | passed | yes | HTTP 200 | replays/20261219-220958.40d24c.transactional_sms_get_transac_sms_report.json | 20261219T215936 |
| transactional_whats_app_get_whatsapp_event_report | public | read | passed | yes | HTTP 200 | replays/20261219-221101.b778cb.transactional_whats_app_get_whatsapp_event_report.json | 20261219T215936 |
| update_apple_mpp_setting | private | write | unverified | yes | HTTP 204 | replays/20261219-223521.2b6f3b.update_apple_mpp_setting.json | 20261219T223438 |
| update_contacts_by_bulk_action | private | write | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261219-203447.52f2b3.update_contacts_by_bulk_action.json |  |
| update_utm_settings | private | write | passed | yes | checked with get_utm_settings: the item shows the 1 new value(s) | replays/20261219-223455.893c29.update_utm_settings.json | 20261219T223438 |
| user_get_custom_role | public | read | not_run | no | Needs a real roleId, but user_get_custom_roles was refused with HTTP 403 (“custom roles are only available for enterprise sub-accounts”), so no roleId could be sourced. |  | 20261219T215936 |
| user_get_custom_roles | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221102.092519.user_get_custom_roles.json | 20261219T215936 |
| user_get_invited_users_list | both | read | passed | yes | HTTP 200 | replays/20261219-221103.b24c9d.user_get_invited_users_list.json | 20261219T181304 |
| user_get_user_permission | public | read | failed | yes | HTTP 400 | replays/20261219-221114.593680.user_get_user_permission.json | 20261219T215936 |
| wallet_get_wallet_pass_install_url | public | read | not_run | no | Needs both a real passId and contactId; I found contactId 1 via contacts_get_contacts, but the catalog exposed no wallet pass listing/read action to source a real passId. |  | 20261219T215936 |
| webhooks_create_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the new item (2747708) can be read back with webhooks_get_webhook | replays/20261219-215802.214bc3.webhooks_create_webhook.json | 20261219T215346 |
| webhooks_delete_webhook | public | delete | passed | yes | checked with webhooks_get_webhook: the item is gone | replays/20261219-221218.3d2908.webhooks_delete_webhook.json | 20261219T221137 |
| webhooks_get_webhook | public | read | passed | yes | HTTP 200 | replays/20261219-221115.0004ce.webhooks_get_webhook.json | 20261219T215936 |
| webhooks_get_webhooks | public | read | failed | no | HTTP 400: Webhook record does not exist | replays/20261219-221425.c9a047.webhooks_get_webhooks.json | 20261219T215936 |
| webhooks_update_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the item shows the new values | replays/20261219-184917.952b6e.webhooks_update_webhook.json | 20261219T184243 |
| whats_app_campaigns_get_whats_app_campaign | public | read | not_run | no | Needs a real campaignId, but whats_app_campaigns_get_whats_app_campaigns was refused with HTTP 403 (“plan not eligible for using whatsapp”), so no campaignId could be sourced. |  | 20261219T215936 |
| whats_app_campaigns_get_whats_app_campaigns | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221105.b96d97.whats_app_campaigns_get_whats_app_campaigns.json | 20261219T215936 |
| whats_app_campaigns_get_whats_app_config | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182924.41dfbd.whats_app_campaigns_get_whats_app_config.json | 20261219T181304 |
| whats_app_campaigns_get_whats_app_templates | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221105.0fdaca.whats_app_campaigns_get_whats_app_templates.json | 20261219T215936 |
