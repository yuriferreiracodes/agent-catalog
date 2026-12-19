# Batch replay by fresh agents: summary

244 actions, latest result of each over 12 run(s) (20261219T181304, 20261219T183149, 20261219T184243, 20261219T185044, 20261219T214407, 20261219T215314, 20261219T215346, 20261219T215936, 20261219T221137, 20261219T223438, 20261219T223835, 20261219T223943). `passed` means a fresh agent ran it on a real account and the product answered with data; `not_run` gives the agent's reason (most often: the account has no such item, so there is no real id to use). Writes come from create-change-delete scenarios; a write passes only when the app read the change back in the product.

| Kind, visibility | passed | unverified | failed | not_run | total |
| --- | --- | --- | --- | --- | --- |
| read, both | 14 | 0 | 2 | 0 | 16 |
| read, private | 73 | 0 | 6 | 1 | 80 |
| read, public | 47 | 0 | 22 | 43 | 112 |
| write, private | 3 | 1 | 0 | 0 | 4 |
| write, public | 29 | 2 | 1 | 0 | 32 |
| **all** | **166** | **3** | **31** | **44** | **244** |

LLM use over all runs: 717 calls, 9140399 input tokens (6772608 cached), 172154 output tokens.

| Action | Visibility | Result | Route | Reason / check | Evidence | Run |
| --- | --- | --- | --- | --- | --- | --- |
| account_get_account | both | passed | public | HTTP 200 | replays/20261219-181320.aa6f60.account_get_account.json | 20261219T181304 |
| account_get_account_activity | public | failed | public | HTTP 400: Upgrade to Enterprise plan to access this API. | replays/20261219-220002.3e6d1c.account_get_account_activity.json | 20261219T215936 |
| automation_get_workflow | public | not_run |  | automation_list_workflows returned no workflows, so there was no real workflowId to use. |  | 20261219T215936 |
| automation_get_workflow_metrics | public | not_run |  | automation_list_workflows returned no workflows, so there was no real workflowId to use. |  | 20261219T215936 |
| automation_list_workflows | public | passed | public | HTTP 200 | replays/20261219-215957.c0f65a.automation_list_workflows.json | 20261219T215936 |
| balance_get_active_balances_api | public | not_run |  | program_get_lplist returned no loyalty programs, so there was no real pid/balanceDefinitionId to use. |  | 20261219T215936 |
| balance_get_balance_definition | public | not_run |  | program_get_lplist returned no loyalty programs, so there was no real pid/bdid to use. |  | 20261219T215936 |
| balance_get_balance_definition_list | public | not_run |  | program_get_lplist returned no loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| balance_get_balance_limit | public | not_run |  | no loyalty program existed, so no real pid, bdid, or blid could be sourced. |  | 20261219T215936 |
| balance_get_contact_balances | public | not_run |  | no loyalty program existed, so no real pid/balanceDefinitionId could be sourced. |  | 20261219T215936 |
| balance_get_subscription_balances | public | not_run |  | although a real contact ID 1 exists, program_get_lplist returned no loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| balance_get_transaction_history_api | public | not_run |  | program_get_lplist returned 0 loyalty programs, so there was no real pid to use. |  | 20261219T215936 |
| branding_get_brand | public | passed | public | HTTP 200 | replays/20261219-220102.be9fc3.branding_get_brand.json | 20261219T215936 |
| branding_get_social_icons | public | passed | public | HTTP 200 | replays/20261219-220102.c6b99e.branding_get_social_icons.json | 20261219T215936 |
| companies_create_acompany | public | passed | public | checked with companies_get_acompany: the new item (***) can be read back with companies_get_acompany | replays/20261219-215356.36d206.companies_create_acompany.json | 20261219T215346 |
| companies_delete_acompany | public | passed | public | checked with companies_get_acompany: the item is gone | replays/20261219-221409.8c8bba.companies_delete_acompany.json | 20261219T221137 |
| companies_get_acompany | public | passed | public | HTTP 200 | replays/20261219-220103.fc1422.companies_get_acompany.json | 20261219T215936 |
| companies_get_all_companies | both | passed | public | HTTP 200 | replays/20261219-181428.7a933b.companies_get_all_companies.json | 20261219T181304 |
| companies_get_company_attributes | public | passed | public | HTTP 200 | replays/20261219-220045.f876ff.companies_get_company_attributes.json | 20261219T215936 |
| companies_update_acompany | public | passed | public | checked with companies_get_acompany: the item shows the new values | replays/20261219-184641.0f4e2c.companies_update_acompany.json | 20261219T184243 |
| consent_groups_get_consent_group | public | not_run |  | get_consent_groups_status showed consent groups disabled, and no real consent-group id was available to use. |  | 20261219T215936 |
| consent_groups_get_consent_groups | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220046.a42673.consent_groups_get_consent_groups.json | 20261219T215936 |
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
| contacts_get_contact_info | public | passed | public | HTTP 200 | replays/20261219-220045.77f93c.contacts_get_contact_info.json | 20261219T215936 |
| contacts_get_contact_stats | public | passed | public | HTTP 200 | replays/20261219-220050.37a9ec.contacts_get_contact_stats.json | 20261219T215936 |
| contacts_get_contacts | both | passed | public | HTTP 200 | replays/20261219-181527.b10ef7.contacts_get_contacts.json | 20261219T181304 |
| contacts_get_contacts_from_list | public | passed | public | HTTP 200 | replays/20261219-220047.ad6bd5.contacts_get_contacts_from_list.json | 20261219T215936 |
| contacts_get_folder | public | not_run |  | real folder IDs were found from contacts_get_folders, but this loaded action was not callable in this session |  | 20261219T215936 |
| contacts_get_folder_lists | public | not_run |  | real folder IDs were found from contacts_get_folders, but this loaded action was not callable in this session |  | 20261219T215936 |
| contacts_get_folders | public | passed | public | HTTP 200 | replays/20261219-220136.ff06a9.contacts_get_folders.json | 20261219T215936 |
| contacts_get_list | public | passed | public | HTTP 200 | replays/20261219-220158.935e62.contacts_get_list.json | 20261219T215936 |
| contacts_get_lists | both | passed | public | HTTP 200 | replays/20261219-181527.0ca74d.contacts_get_lists.json | 20261219T181304 |
| contacts_get_segments | public | passed | public | HTTP 200 | replays/20261219-220137.8acfb1.contacts_get_segments.json | 20261219T215936 |
| contacts_remove_contact_from_list | public | passed | public | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list no longer shows the 1 sent value(s) | replays/20261219-184543.23cc7b.contacts_remove_contact_from_list.json | 20261219T184243 |
| contacts_update_folder | public | passed | public | checked with contacts_get_folder: the item shows the new values | replays/20261219-184258.e7ab7b.contacts_update_folder.json | 20261219T184243 |
| contacts_update_list | public | passed | public | checked with contacts_get_list: the item shows the new values | replays/20261219-184405.1acb05.contacts_update_list.json | 20261219T184243 |
| conversations_get_amessage | public | not_run |  | list_agent_chats returned no chats, so no real message ID was available |  | 20261219T215936 |
| conversations_get_an_automated_message | public | not_run |  | no real automated message ID was available from the account/session |  | 20261219T215936 |
| coupons_get_coupon_collection | public | not_run |  | prerequisite coupons_get_coupon_collections failed with HTTP 403, so no real collection ID was available |  | 20261219T215936 |
| coupons_get_coupon_collections | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220138.fb3525.coupons_get_coupon_collections.json | 20261219T215936 |
| create_view | private | passed | private | checked with list_visible_views: the new item (109582) is in the list list_visible_views | replays/20261219-224003.7fb151.create_view.json | 20261219T223943 |
| custom_objects_get_associated_records | public | passed | public | HTTP 200 | replays/20261219-220202.6129b8.custom_objects_get_associated_records.json | 20261219T215936 |
| custom_objects_getrecords | public | passed | public | HTTP 200 | replays/20261219-220522.41643b.custom_objects_getrecords.json | 20261219T215936 |
| deals_create_adeal | public | passed | public | checked with deals_get_adeal: the new item (***) can be read back with deals_get_adeal | replays/20261219-215416.08e217.deals_create_adeal.json | 20261219T215346 |
| deals_delete_adeal | public | passed | public | checked with deals_get_adeal: the item is gone | replays/20261219-221345.c17138.deals_delete_adeal.json | 20261219T221137 |
| deals_get_adeal | public | passed | public | HTTP 200 | replays/20261219-220515.9eda06.deals_get_adeal.json | 20261219T215936 |
| deals_get_all_deals | both | passed | public | HTTP 200 | replays/20261219-181622.840d2a.deals_get_all_deals.json | 20261219T181304 |
| deals_get_all_pipelines | both | passed | public | HTTP 200 | replays/20261219-181623.4410dc.deals_get_all_pipelines.json | 20261219T181304 |
| deals_get_apipeline | public | passed | public | HTTP 200 | replays/20261219-220518.765db9.deals_get_apipeline.json | 20261219T215936 |
| deals_get_deal_attributes | both | passed | public | HTTP 200 | replays/20261219-181914.f1deee.deals_get_deal_attributes.json | 20261219T181304 |
| deals_get_pipeline_stages | public | passed | public | HTTP 200 | replays/20261219-181915.518fc5.deals_get_pipeline_stages.json | 20261219T181304 |
| deals_update_adeal | public | passed | public | checked with deals_get_adeal: the item shows the new values | replays/20261219-184709.cd35ec.deals_update_adeal.json | 20261219T184243 |
| delete_view_order | private | passed | private | checked with list_visible_views: the item is no longer in the list list_visible_views | replays/20261219-224006.6dd759.delete_view_order.json | 20261219T223943 |
| domains_get_domain_configuration | public | not_run |  | domains_get_domains returned count 0, so there was no real domain name to use. |  | 20261219T215936 |
| domains_get_domains | both | passed | public | HTTP 200 | replays/20261219-181750.2a312d.domains_get_domains.json | 20261219T181304 |
| ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220531.57f5c2.ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow.json | 20261219T215936 |
| ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.782e2e.ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows.json | 20261219T215936 |
| ecommerce_get_categories | both | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-181752.25a514.ecommerce_get_categories.json | 20261219T181304 |
| ecommerce_get_category_info | public | not_run |  | ecommerce_get_categories returned 403 (Your eCommerce section is not yet activated), so no real category id was available. |  | 20261219T215936 |
| ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.9ed612.ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow.json | 20261219T215936 |
| ecommerce_get_orders | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220406.651d6e.ecommerce_get_orders.json | 20261219T215936 |
| ecommerce_get_product_info | public | not_run |  | ecommerce_get_products returned 403 (Your eCommerce section is not yet activated), so no real product id was available. |  | 20261219T215936 |
| ecommerce_get_products | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220607.5d58a4.ecommerce_get_products.json | 20261219T215936 |
| ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220608.06c2b4.ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account.json | 20261219T215936 |
| ecommerce_get_wishlists | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220617.5b9fc3.ecommerce_get_wishlists.json | 20261219T215936 |
| email_campaigns_create_email_campaign | public | passed | public | checked with email_campaigns_get_email_campaign: the new item (5) can be read back with email_campaigns_get_email_campaign | replays/20261219-215608.b8e0ef.email_campaigns_create_email_campaign.json | 20261219T215346 |
| email_campaigns_delete_email_campaign | public | passed | public | checked with email_campaigns_get_email_campaign: the item is gone | replays/20261219-221305.1810ad.email_campaigns_delete_email_campaign.json | 20261219T221137 |
| email_campaigns_get_ab_test_campaign_result | public | failed | public | HTTP 400: Campaign is not an A/B test campaign | replays/20261219-220619.0579df.email_campaigns_get_ab_test_campaign_result.json | 20261219T215936 |
| email_campaigns_get_email_campaign | public | passed | public | HTTP 200 | replays/20261219-220618.5765b3.email_campaigns_get_email_campaign.json | 20261219T215936 |
| email_campaigns_get_email_campaigns | both | passed | public | HTTP 200 | replays/20261219-181946.2fbc65.email_campaigns_get_email_campaigns.json | 20261219T181304 |
| email_campaigns_get_shared_template_url | public | passed | public | HTTP 200 | replays/20261219-220618.226ddd.email_campaigns_get_shared_template_url.json | 20261219T215936 |
| event_get_events | both | passed | public | HTTP 200 | replays/20261219-181948.cddcd3.event_get_events.json | 20261219T181304 |
| external_feeds_get_all_external_feeds | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220609.f5e546.external_feeds_get_all_external_feeds.json | 20261219T215936 |
| external_feeds_get_external_feed_by_uuid | public | not_run |  | could not run because no real feed UUID was available after the list endpoint was refused. |  | 20261219T215936 |
| files_download_afile | public | not_run |  | could not run because files_get_all_files returned no file IDs. |  | 20261219T215936 |
| files_get_all_files | public | passed | public | HTTP 200 | replays/20261219-220610.806a03.files_get_all_files.json | 20261219T215936 |
| files_get_file_details | public | not_run |  | files_get_all_files returned HTTP 200 with no files, so there was no real file id to use. |  | 20261219T215936 |
| get_account_apps_information | private | passed | private | HTTP 200 | replays/20261219-214428.d987e6.get_account_apps_information.json | 20261219T214407 |
| get_account_files | private | failed | private | HTTP 404 | replays/20261219-214443.ef102a.get_account_files.json | 20261219T214407 |
| get_account_permissions | private | passed | private | HTTP 200 | replays/20261219-214429.957a75.get_account_permissions.json | 20261219T214407 |
| get_account_settings_account_management_backend | private | passed | private | HTTP 200 | replays/20261219-214430.f98f66.get_account_settings_account_management_backend.json | 20261219T214407 |
| get_account_settings_crm_backend_api | private | passed | private | HTTP 200 | replays/20261219-182138.ad7bf9.get_account_settings_crm_backend_api.json | 20261219T181304 |
| get_agent_chats | private | passed | private | HTTP 200 | replays/20261219-182139.26238c.get_agent_chats.json | 20261219T181304 |
| get_agent_organization | private | passed | private | HTTP 200 | replays/20261219-214431.6c9c6c.get_agent_organization.json | 20261219T214407 |
| get_agent_organization_info | private | passed | private | HTTP 200 | replays/20261219-182211.10cf74.get_agent_organization_info.json | 20261219T181304 |
| get_ai_assistant_organization_info | private | passed | private | HTTP 200 | replays/20261219-214431.f5a86e.get_ai_assistant_organization_info.json | 20261219T214407 |
| get_all_accounts | private | passed | private | HTTP 200 | replays/20261219-182212.a5cd13.get_all_accounts.json | 20261219T181304 |
| get_all_attributes | private | passed | private | HTTP 200 | replays/20261219-182213.ae892d.get_all_attributes.json | 20261219T181304 |
| get_all_task_types | private | passed | private | HTTP 200 | replays/20261219-182214.e2baed.get_all_task_types.json | 20261219T181304 |
| get_attribute_group_view | private | passed | private | HTTP 200 | replays/20261219-182220.f8896c.get_attribute_group_view.json | 20261219T181304 |
| get_attribute_rules | private | failed | private | HTTP 400: get request data: object type is not valid | replays/20261219-182221.8e4e5a.get_attribute_rules.json | 20261219T181304 |
| get_auth_info | private | passed | private | HTTP 200 | replays/20261219-214432.c8aaab.get_auth_info.json | 20261219T214407 |
| get_billing_organization_currency | private | passed | private | HTTP 200 | replays/20261219-182215.d67c76.get_billing_organization_currency.json | 20261219T181304 |
| get_client_info | private | passed | private | HTTP 200 | replays/20261219-214433.a9895c.get_client_info.json | 20261219T214407 |
| get_consent_groups_status | private | passed | private | HTTP 200 | replays/20261219-214433.dfc3eb.get_consent_groups_status.json | 20261219T214407 |
| get_contact_association_paths | private | passed | private | HTTP 200 | replays/20261219-214434.ab51e5.get_contact_association_paths.json | 20261219T214407 |
| get_contact_attributes_for_crm | private | passed | private | HTTP 200 | replays/20261219-214516.ab0cae.get_contact_attributes_for_crm.json | 20261219T214407 |
| get_contacts_settings | private | passed | private | HTTP 200 | replays/20261219-214516.da98fc.get_contacts_settings.json | 20261219T214407 |
| get_conversion_goals_config | private | passed | private | HTTP 200 | replays/20261219-214517.39b754.get_conversion_goals_config.json | 20261219T214407 |
| get_credit_and_plan_info | private | passed | private | HTTP 200 | replays/20261219-214518.2b2187.get_credit_and_plan_info.json | 20261219T214407 |
| get_crm_account_settings | private | passed | private | HTTP 200 | replays/20261219-214519.ee4680.get_crm_account_settings.json | 20261219T214407 |
| get_custom_objects_plan | private | passed | private | HTTP 200 | replays/20261219-214520.313624.get_custom_objects_plan.json | 20261219T214407 |
| get_custom_objects_schema | private | passed | private | HTTP 200 | replays/20261219-214520.fc60cc.get_custom_objects_schema.json | 20261219T214407 |
| get_ecommerce_onboarding_info | private | passed | private | HTTP 200 | replays/20261219-214521.ccb715.get_ecommerce_onboarding_info.json | 20261219T214407 |
| get_email_campaign_config | private | passed | private | HTTP 200 | replays/20261219-214522.9bb33d.get_email_campaign_config.json | 20261219T214407 |
| get_email_templates | private | failed | private | HTTP 424: do request with json response: {"error":"parse request: enter template status from active/inactive"}  | replays/20261219-182246.d239a3.get_email_templates.json | 20261219T181304 |
| get_expert_users | private | failed | private | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-214523.b417a7.get_expert_users.json | 20261219T214407 |
| get_folder_details | private | failed | private | HTTP 400: invalid service: contacts | replays/20261219-214716.711530.get_folder_details.json | 20261219T214407 |
| get_forms | private | passed | private | HTTP 200 | replays/20261219-214715.1b261e.get_forms.json | 20261219T214407 |
| get_invitation_limit | private | passed | private | HTTP 200 | replays/20261219-214716.f6cb7e.get_invitation_limit.json | 20261219T214407 |
| get_loyalty_programs | private | passed | private | HTTP 200 | replays/20261219-214558.2056eb.get_loyalty_programs.json | 20261219T214407 |
| get_organization_config | private | passed | private | HTTP 200 | replays/20261219-214559.d4859f.get_organization_config.json | 20261219T214407 |
| get_organization_currency | private | passed | private | HTTP 200 | replays/20261219-214559.666875.get_organization_currency.json | 20261219T214407 |
| get_organization_currency_2 | private | passed | private | HTTP 200 | replays/20261219-214600.a9cf61.get_organization_currency_2.json | 20261219T214407 |
| get_organization_info | private | passed | private | HTTP 200 | replays/20261219-214601.988285.get_organization_info.json | 20261219T214407 |
| get_pipeline_templates | private | passed | private | HTTP 200 | replays/20261219-182318.dc45d1.get_pipeline_templates.json | 20261219T181304 |
| get_plan_info | private | passed | private | HTTP 200 | replays/20261219-214602.e27542.get_plan_info.json | 20261219T214407 |
| get_plan_manager_info | private | passed | private | HTTP 200 | replays/20261219-214602.cb2c28.get_plan_manager_info.json | 20261219T214407 |
| get_profile_information | private | not_run |  | action was found and loaded, but not exposed as a callable tool in this interface after loading. |  | 20261219T214407 |
| get_segment_properties | private | passed | private | HTTP 200 | replays/20261219-214747.1b6b74.get_segment_properties.json | 20261219T214407 |
| get_sender_validation_status | private | passed | private | HTTP 200 | replays/20261219-214801.ac4d3d.get_sender_validation_status.json | 20261219T214407 |
| get_sms_client_status | private | passed | private | HTTP 200 | replays/20261219-214800.5b9c27.get_sms_client_status.json | 20261219T214407 |
| get_smtp_credentials | private | passed | private | HTTP 200 | replays/20261219-214748.f36862.get_smtp_credentials.json | 20261219T214407 |
| get_smtp_keys | private | passed | private | HTTP 200 | replays/20261219-214749.cc2238.get_smtp_keys.json | 20261219T214407 |
| get_ticketing_user_info | private | passed | private | HTTP 200 | replays/20261219-214750.158a31.get_ticketing_user_info.json | 20261219T214407 |
| get_two_factor_authentication_setup | private | passed | private | HTTP 200 | replays/20261219-214750.131809.get_two_factor_authentication_setup.json | 20261219T214407 |
| get_unified_segment_events | private | passed | private | HTTP 200 | replays/20261219-214751.27b2c0.get_unified_segment_events.json | 20261219T214407 |
| get_user_info_ai_support_saas_api_tickets | private | passed | private | HTTP 200 | replays/20261219-182324.114212.get_user_info_ai_support_saas_api_tickets.json | 20261219T181304 |
| get_user_info_transactional_app_backend | private | passed | private | HTTP 200 | replays/20261219-214752.6a348f.get_user_info_transactional_app_backend.json | 20261219T214407 |
| get_user_info_unified_objects | private | passed | private | HTTP 200 | replays/20261219-182342.cb3c22.get_user_info_unified_objects.json | 20261219T181304 |
| get_user_permissions | private | passed | private | HTTP 200 | replays/20261219-214900.5706ed.get_user_permissions.json | 20261219T214407 |
| get_user_privileges | private | passed | private | HTTP 200 | replays/20261219-214901.06917e.get_user_privileges.json | 20261219T214407 |
| get_utm_settings | private | passed | private | HTTP 200 | replays/20261219-214902.e55101.get_utm_settings.json | 20261219T214407 |
| get_validation_info | private | passed | private | HTTP 200 | replays/20261219-214902.2c86ec.get_validation_info.json | 20261219T214407 |
| inbound_parsing_get_inbound_email_attachment | public | not_run |  | inbound_parsing_get_inbound_email_events returned HTTP 200 with events: [], so there was no real attachment downloadToken. |  | 20261219T215936 |
| inbound_parsing_get_inbound_email_events | public | passed | public | HTTP 200 | replays/20261219-220648.a51819.inbound_parsing_get_inbound_email_events.json | 20261219T215936 |
| inbound_parsing_get_inbound_email_events_by_uuid | public | not_run |  | inbound events listing returned no events, so there was no real uuid to use. |  | 20261219T215936 |
| list_active_senders | private | passed | private | HTTP 200 | replays/20261219-214903.cc6e0c.list_active_senders.json | 20261219T214407 |
| list_agent_chats | private | passed | private | HTTP 200 | replays/20261219-214904.15d179.list_agent_chats.json | 20261219T214407 |
| list_ai_agents | private | passed | private | HTTP 200 | replays/20261219-182346.77f85b.list_ai_agents.json | 20261219T181304 |
| list_ai_agents_settings | private | passed | private | HTTP 200 | replays/20261219-214905.56e425.list_ai_agents_settings.json | 20261219T214407 |
| list_all_contact_owners | private | passed | private | HTTP 200 | replays/20261219-214905.47efcc.list_all_contact_owners.json | 20261219T214407 |
| list_attribute_group_views | private | passed | private | HTTP 200 | replays/20261219-214910.7e67ae.list_attribute_group_views.json | 20261219T214407 |
| list_attribute_rules | private | passed | private | HTTP 200 | replays/20261219-214910.242594.list_attribute_rules.json | 20261219T214407 |
| list_contact_attributes_contacts_api_v2 | private | passed | private | HTTP 200 | replays/20261219-214928.50f7e1.list_contact_attributes_contacts_api_v2.json | 20261219T214407 |
| list_contact_folders | private | passed | private | HTTP 200 | replays/20261219-214929.00395f.list_contact_folders.json | 20261219T214407 |
| list_crm_accounts | private | passed | private | HTTP 200 | replays/20261219-214930.896046.list_crm_accounts.json | 20261219T214407 |
| list_crm_attributes | private | passed | private | HTTP 200 | replays/20261219-214930.dbcc66.list_crm_attributes.json | 20261219T214407 |
| list_email_templates | private | failed | private | HTTP 424: do request with json response: {"error":"parse request: invalid thumblink value: only 'true' is allowed"}  | replays/20261219-214931.d9ade3.list_email_templates.json | 20261219T214407 |
| list_event_dates | private | passed | private | HTTP 200 | replays/20261219-214932.192745.list_event_dates.json | 20261219T214407 |
| list_events | private | passed | private | HTTP 200 | replays/20261219-214932.db06ee.list_events.json | 20261219T214407 |
| list_hidden_views | private | passed | private | HTTP 200 | replays/20261219-214933.2766c9.list_hidden_views.json | 20261219T214407 |
| list_lists_and_segments | private | passed | private | HTTP 200 | replays/20261219-214934.08f1b8.list_lists_and_segments.json | 20261219T214407 |
| list_pipeline_templates | private | passed | private | HTTP 200 | replays/20261219-214935.07433c.list_pipeline_templates.json | 20261219T214407 |
| list_profile_forms | private | passed | private | HTTP 200 | replays/20261219-214956.c24bef.list_profile_forms.json | 20261219T214407 |
| list_segment_lists | private | passed | private | HTTP 200 | replays/20261219-214957.6d4940.list_segment_lists.json | 20261219T214407 |
| list_tags | private | passed | private | HTTP 200 | replays/20261219-214958.b6bfef.list_tags.json | 20261219T214407 |
| list_visible_views | private | passed | private | HTTP 200 | replays/20261219-214958.b3870c.list_visible_views.json | 20261219T214407 |
| list_widgets | private | passed | private | HTTP 200 | replays/20261219-182416.f96135.list_widgets.json | 20261219T181304 |
| master_account_get_agroup_details | public | not_run |  | master_account_get_sub_account_groups was refused with HTTP 403 (Current account is not a corporate user), so no real group id was available. |  | 20261219T215936 |
| master_account_get_corporate_invited_users_list | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220647.a6316b.master_account_get_corporate_invited_users_list.json | 20261219T215936 |
| master_account_get_corporate_user_permission | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220709.4ff69f.master_account_get_corporate_user_permission.json | 20261219T215936 |
| master_account_get_sub_account_api_key | public | not_run |  | sub-account listing was refused with HTTP 403 (Current account is not a corporate user), so there was no real subAccountId, and therefore no real keyId to use. |  | 20261219T215936 |
| master_account_get_sub_account_details | public | not_run |  | sub-account listing was refused with HTTP 403 (Current account is not a corporate user), so there was no real sub-account id. |  | 20261219T215936 |
| master_account_get_sub_account_groups | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220646.a67764.master_account_get_sub_account_groups.json | 20261219T215936 |
| master_account_get_the_details_of_requested_master_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220745.b79b59.master_account_get_the_details_of_requested_master_account.json | 20261219T215936 |
| master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220745.d9f839.master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account.json | 20261219T215936 |
| master_account_list_of_all_ips | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220746.6f83a0.master_account_list_of_all_ips.json | 20261219T215936 |
| master_account_list_sub_account_api_keys | public | not_run |  | needs a real subAccountId, but the sub-account list action was refused with 403 so no real ID was available. |  | 20261219T215936 |
| notes_create_anote | public | passed | public | checked with notes_get_anote: the new item (***) can be read back with notes_get_anote | replays/20261219-215438.dd57f1.notes_create_anote.json | 20261219T215346 |
| notes_delete_anote | public | passed | public | checked with notes_get_anote: the item is gone | replays/20261219-221406.dc0e84.notes_delete_anote.json | 20261219T221137 |
| notes_get_all_notes | public | passed | public | HTTP 200 | replays/20261219-220747.012ac2.notes_get_all_notes.json | 20261219T215936 |
| notes_get_anote | public | passed | public | HTTP 200 | replays/20261219-220802.a99bb1.notes_get_anote.json | 20261219T215936 |
| notes_update_anote | public | passed | public | checked with notes_get_anote: the item shows the new values | replays/20261219-184749.a6757c.notes_update_anote.json | 20261219T184243 |
| payments_get_payment_request | public | not_run |  | needs a real payment request ID, and no catalog list/read action exposed payment request IDs to source one from your account. |  | 20261219T215936 |
| process_get_process | public | passed | public | HTTP 200 | replays/20261219-220802.dbec77.process_get_process.json | 20261219T215936 |
| process_get_processes | public | passed | public | HTTP 200 | replays/20261219-220747.21e17c.process_get_processes.json | 20261219T215936 |
| program_create_new_lp | public | failed | public | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-215925.c9fa6c.program_create_new_lp.json | 20261219T215346 |
| program_get_loyalty_program_info | public | not_run |  | loyalty program list returned 0 items, so no real pid was available. |  | 20261219T215936 |
| program_get_lplist | public | passed | public | HTTP 200 | replays/20261219-220851.184a56.program_get_lplist.json | 20261219T215936 |
| program_get_parameter_subscription_info | public | not_run |  | needs a real pid, but both loyalty-program list reads returned no programs in the account. |  | 20261219T215936 |
| reward_get_code_count | public | not_run |  | needs real pid and cpid, but there is no loyalty program to source them from. |  | 20261219T215936 |
| reward_get_reward_information | public | not_run |  | needs real pid and rid, but there is no loyalty program/reward to source them from. |  | 20261219T215936 |
| reward_get_reward_page_api | public | not_run |  | needs a real pid, but no loyalty program exists in the account. |  | 20261219T215936 |
| reward_get_voucher_for_acontact | public | not_run |  | I found a real contact id 1, but the action also needs a real loyalty program pid, and none exist. |  | 20261219T215936 |
| search_contacts_preview | private | passed | private | HTTP 200 | replays/20261219-214959.c05ce5.search_contacts_preview.json | 20261219T214407 |
| segments_get_segment | public | not_run |  | needs a real segmentId, but segment listing returned 0 segments. |  | 20261219T215936 |
| segments_list_segment_folders | public | passed | public | HTTP 200 | replays/20261219-182627.5144cb.segments_list_segment_folders.json | 20261219T181304 |
| segments_list_segments | both | passed | public | HTTP 200 | replays/20261219-182628.66131b.segments_list_segments.json | 20261219T181304 |
| senders_get_ips | public | passed | public | HTTP 200 | replays/20261219-220841.37ff59.senders_get_ips.json | 20261219T215936 |
| senders_get_ips_from_sender | public | passed | public | HTTP 200 | replays/20261219-220848.3dd106.senders_get_ips_from_sender.json | 20261219T215936 |
| senders_get_senders | public | passed | public | HTTP 200 | replays/20261219-220839.aea9de.senders_get_senders.json | 20261219T215936 |
| sms_campaigns_create_sms_campaign | public | passed | public | checked with sms_campaigns_get_sms_campaign: the new item (6) can be read back with sms_campaigns_get_sms_campaign | replays/20261219-215650.4bf378.sms_campaigns_create_sms_campaign.json | 20261219T215346 |
| sms_campaigns_delete_sms_campaign | public | passed | public | checked with sms_campaigns_get_sms_campaign: the item is gone | replays/20261219-221248.ae41b9.sms_campaigns_delete_sms_campaign.json | 20261219T221137 |
| sms_campaigns_get_sms_campaign | public | passed | public | HTTP 200 | replays/20261219-220927.a9049f.sms_campaigns_get_sms_campaign.json | 20261219T215936 |
| sms_campaigns_get_sms_campaigns | public | passed | public | HTTP 200 | replays/20261219-220917.fb7c9b.sms_campaigns_get_sms_campaigns.json | 20261219T215936 |
| tasks_create_atask | public | passed | public | checked with tasks_get_atask: the new item (***) can be read back with tasks_get_atask | replays/20261219-215506.aec26f.tasks_create_atask.json | 20261219T215346 |
| tasks_delete_atask | public | passed | public | checked with tasks_get_atask: the item is gone | replays/20261219-221324.7ceb52.tasks_delete_atask.json | 20261219T221137 |
| tasks_get_all_task_types | both | passed | public | HTTP 200 | replays/20261219-182704.0c5775.tasks_get_all_task_types.json | 20261219T181304 |
| tasks_get_all_tasks | public | passed | public | HTTP 200 | replays/20261219-220918.0027c3.tasks_get_all_tasks.json | 20261219T215936 |
| tasks_get_atask | public | passed | public | HTTP 200 | replays/20261219-220927.2e8c4f.tasks_get_atask.json | 20261219T215936 |
| tasks_update_atask | public | passed | public | checked with tasks_get_atask: the item shows the new values | replays/20261219-185113.47e69e.tasks_update_atask.json | 20261219T185044 |
| tier_get_list_of_tier_groups | public | not_run |  | requires real pid, but program_get_lplist returned no loyalty programs. |  | 20261219T215936 |
| tier_get_loyalty_program_tier | public | not_run |  | requires real pid, but program_get_lplist returned no loyalty programs. |  | 20261219T215936 |
| tier_get_tier_group | public | not_run |  | requires real pid and gid, but no loyalty program existed to list tier groups from. |  | 20261219T215936 |
| transactional_emails_get_aggregated_smtp_report | public | passed | public | HTTP 200 | replays/20261219-220919.4362dc.transactional_emails_get_aggregated_smtp_report.json | 20261219T215936 |
| transactional_emails_get_blocked_domains | public | passed | public | HTTP 200 | replays/20261219-220920.bcb8b8.transactional_emails_get_blocked_domains.json | 20261219T215936 |
| transactional_emails_get_email_event_report | public | passed | public | HTTP 200 | replays/20261219-220921.964bfc.transactional_emails_get_email_event_report.json | 20261219T215936 |
| transactional_emails_get_scheduled_email_by_id | public | not_run |  | no real scheduled email batchId/messageId could be found from account reads |  | 20261219T215936 |
| transactional_emails_get_smtp_report | public | passed | public | HTTP 200 | replays/20261219-220956.e016ac.transactional_emails_get_smtp_report.json | 20261219T215936 |
| transactional_emails_get_smtp_template | public | passed | public | HTTP 200 | replays/20261219-221001.320263.transactional_emails_get_smtp_template.json | 20261219T215936 |
| transactional_emails_get_smtp_templates | public | passed | public | HTTP 200 | replays/20261219-220955.275914.transactional_emails_get_smtp_templates.json | 20261219T215936 |
| transactional_emails_get_transac_blocked_contacts | public | passed | public | HTTP 200 | replays/20261219-220957.d0def7.transactional_emails_get_transac_blocked_contacts.json | 20261219T215936 |
| transactional_emails_get_transac_email_content | public | not_run |  | no real transactional email uuid was available from account reads |  | 20261219T215936 |
| transactional_emails_get_transac_emails_list | public | passed | public | HTTP 200 | replays/20261219-221002.c7c413.transactional_emails_get_transac_emails_list.json | 20261219T215936 |
| transactional_sms_get_sms_events | public | passed | public | HTTP 200 | replays/20261219-220957.d0007a.transactional_sms_get_sms_events.json | 20261219T215936 |
| transactional_sms_get_transac_aggregated_sms_report | public | passed | public | HTTP 200 | replays/20261219-220958.4b13ea.transactional_sms_get_transac_aggregated_sms_report.json | 20261219T215936 |
| transactional_sms_get_transac_sms_report | public | passed | public | HTTP 200 | replays/20261219-220958.40d24c.transactional_sms_get_transac_sms_report.json | 20261219T215936 |
| transactional_whats_app_get_whatsapp_event_report | public | passed | public | HTTP 200 | replays/20261219-221101.b778cb.transactional_whats_app_get_whatsapp_event_report.json | 20261219T215936 |
| update_apple_mpp_setting | private | unverified | private | HTTP 204 | replays/20261219-223516.780e5c.update_apple_mpp_setting.json | 20261219T223438 |
| update_utm_settings | private | passed | private | checked with get_utm_settings: the item shows the 1 new value(s) | replays/20261219-223453.6d3ddb.update_utm_settings.json | 20261219T223438 |
| user_get_custom_role | public | not_run |  | Needs a real roleId, but user_get_custom_roles was refused with HTTP 403 (“custom roles are only available for enterprise sub-accounts”), so no roleId could be sourced. |  | 20261219T215936 |
| user_get_custom_roles | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221102.092519.user_get_custom_roles.json | 20261219T215936 |
| user_get_invited_users_list | both | passed | public | HTTP 200 | replays/20261219-182839.eb1d93.user_get_invited_users_list.json | 20261219T181304 |
| user_get_user_permission | public | failed | public | HTTP 400 | replays/20261219-221114.593680.user_get_user_permission.json | 20261219T215936 |
| wallet_get_wallet_pass_install_url | public | not_run |  | Needs both a real passId and contactId; I found contactId 1 via contacts_get_contacts, but the catalog exposed no wallet pass listing/read action to source a real passId. |  | 20261219T215936 |
| webhooks_create_webhook | public | passed | public | checked with webhooks_get_webhook: the new item (2747708) can be read back with webhooks_get_webhook | replays/20261219-215802.214bc3.webhooks_create_webhook.json | 20261219T215346 |
| webhooks_delete_webhook | public | passed | public | checked with webhooks_get_webhook: the item is gone | replays/20261219-221218.3d2908.webhooks_delete_webhook.json | 20261219T221137 |
| webhooks_get_webhook | public | passed | public | HTTP 200 | replays/20261219-221115.0004ce.webhooks_get_webhook.json | 20261219T215936 |
| webhooks_get_webhooks | public | passed | public | HTTP 200 | replays/20261219-221104.642a73.webhooks_get_webhooks.json | 20261219T215936 |
| webhooks_update_webhook | public | passed | public | checked with webhooks_get_webhook: the item shows the new values | replays/20261219-184917.952b6e.webhooks_update_webhook.json | 20261219T184243 |
| whats_app_campaigns_get_whats_app_campaign | public | not_run |  | Needs a real campaignId, but whats_app_campaigns_get_whats_app_campaigns was refused with HTTP 403 (“plan not eligible for using whatsapp”), so no campaignId could be sourced. |  | 20261219T215936 |
| whats_app_campaigns_get_whats_app_campaigns | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221105.b96d97.whats_app_campaigns_get_whats_app_campaigns.json | 20261219T215936 |
| whats_app_campaigns_get_whats_app_config | both | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-182924.41dfbd.whats_app_campaigns_get_whats_app_config.json | 20261219T181304 |
| whats_app_campaigns_get_whats_app_templates | public | failed | public | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-221105.0fdaca.whats_app_campaigns_get_whats_app_templates.json | 20261219T215936 |
