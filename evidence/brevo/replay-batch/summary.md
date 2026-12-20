# Replay by fresh agents: summary

All 415 catalog actions, with the replay status the catalog keeps (the same numbers as the README and the UI). 162 passed actions were run by a fresh agent. `passed` means the product answered with data, and for a write that the app read the change back in the product. `not_run` gives the agent's reason when a batch tried it (most often: the account has no such item, so there is no real id to use). Batch runs: 19 (20261219T181304, 20261219T183149, 20261219T184243, 20261219T185044, 20261219T214407, 20261219T215314, 20261219T215346, 20261219T215936, 20261219T221137, 20261219T223438, 20261219T223835, 20261219T223943, 20261220T033521, 20261220T034931, 20261220T035012, 20261220T035835, 20261220T060547, 20261220T061443, 20261220T061759).

| Kind, visibility | passed | unverified | failed | not_run | total |
| --- | --- | --- | --- | --- | --- |
| read, both | 13 | 0 | 0 | 0 | 13 |
| read, private | 66 | 0 | 6 | 3 | 75 |
| read, public | 49 | 0 | 29 | 40 | 118 |
| write, both | 1 | 0 | 0 | 0 | 1 |
| write, private | 4 | 1 | 0 | 0 | 5 |
| write, public | 29 | 6 | 9 | 159 | 203 |
| **all** | **162** | **7** | **44** | **202** | **415** |

LLM use over all batch runs: 1365 calls, 17419965 input tokens (13098880 cached), 378794 output tokens.

Left out: 18 action(s) from older catalog versions (get_account_settings_crm_backend_api, get_agent_chats, get_agent_organization_info, get_all_accounts, get_all_attributes, get_all_task_types, get_attribute_group_view, get_attribute_rules, get_billing_organization_currency, get_contact_attributes_for_crm, get_email_templates, get_pipeline_templates, get_user_info_ai_support_saas_api_tickets, get_user_info_unified_objects, list_ai_agents, list_segment_lists, list_widgets, search_contacts_preview).

Actions that were run, or that a batch tried:

| Action | Visibility | Effect | Result | Fresh agent | Reason / check | Evidence | Batch run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| account_get_account | both | read | passed | yes | HTTP 200 | replays/20261220-033546.b2ce42.account_get_account.json | 20261220T033521 |
| account_get_account_activity | public | read | failed | yes | HTTP 400: Upgrade to Enterprise plan to access this API. | replays/20261220-033548.7d14e6.account_get_account_activity.json | 20261220T033521 |
| automation_get_workflow | public | read | not_run | no | skipped (automation_list_workflows returned total_workflows_count=0, so no workflowId) |  | 20261220T033521 |
| automation_get_workflow_metrics | public | read | not_run | no | skipped (no workflowId available; automation_list_workflows returned empty) |  | 20261220T033521 |
| automation_list_workflows | public | read | passed | yes | HTTP 200 | replays/20261220-061242.7faa26.automation_list_workflows.json | 20261220T033521 |
| balance_get_active_balances_api | public | read | not_run | no | skipped (program_get_lplist returned items=[], so no loyalty program pid to provide required pid/contactId/balanceDefinitionId) |  | 20261220T033521 |
| balance_get_balance_definition | public | read | not_run | no | skipped (no pid available; program_get_lplist returned empty) |  | 20261220T033521 |
| balance_get_balance_definition_list | public | read | not_run | no | skipped (no pid available; program_get_lplist returned empty) |  | 20261220T033521 |
| balance_get_balance_limit | public | read | not_run | no | skipped (no pid/bdid/blid available; program_get_lplist returned empty) |  | 20261220T033521 |
| balance_get_contact_balances | public | read | not_run | no | skipped (no pid available; program_get_lplist returned empty) |  | 20261220T033521 |
| balance_get_subscription_balances | public | read | not_run | no | no loyalty programs found (pid missing; program_get_lplist and get_loyalty_programs returned items=[]) |  | 20261220T033521 |
| balance_get_transaction_history_api | public | read | not_run | no | no loyalty programs found (pid missing; program_get_lplist and get_loyalty_programs returned items=[]) |  | 20261220T033521 |
| branding_get_brand | public | read | passed | yes | HTTP 200 | replays/20261220-033626.b5674a.branding_get_brand.json | 20261220T033521 |
| branding_get_social_icons | public | read | passed | yes | HTTP 200 | replays/20261220-033626.52679b.branding_get_social_icons.json | 20261220T033521 |
| companies_create_acompany | public | write | passed | yes | checked with companies_get_acompany: the new item (***) can be read back with companies_get_acompany | replays/20261220-061123.2551b2.companies_create_acompany.json | 20261220T060547 |
| companies_create_acompany_deal_attribute | public | write | failed | yes | check with deals_get_all_pipelines failed | replays/20261220-060600.3923c4.companies_create_acompany_deal_attribute.json | 20261220T060547 |
| companies_delete_acompany | public | delete | passed | yes | checked with companies_get_acompany: the item is gone | replays/20261220-061131.7691b4.companies_delete_acompany.json | 20261220T060547 |
| companies_get_acompany | public | read | passed | yes | HTTP 200 | replays/20261219-221358.c56eb3.companies_get_acompany.json | 20261220T033521 |
| companies_get_all_companies | both | read | passed | yes | HTTP 200 | replays/20261220-061105.098938.companies_get_all_companies.json | 20261220T033521 |
| companies_get_company_attributes | public | read | passed | yes | HTTP 200 | replays/20261220-033629.f36e18.companies_get_company_attributes.json | 20261220T033521 |
| companies_link_and_unlink_company_with_contact_and_deal | public | write | unverified | yes | HTTP 204 | replays/20261220-061129.13662a.companies_link_and_unlink_company_with_contact_and_deal.json | 20261220T060547 |
| companies_update_acompany | public | write | passed | yes | checked with companies_get_acompany: the item shows the 1 new value(s) | replays/20261220-035324.644475.companies_update_acompany.json | 20261220T035012 |
| consent_groups_get_consent_group | public | read | not_run | no | consent groups not enabled (consent_groups_get_consent_groups returned 403 CONSENT_GROUP_NOT_ENABLED) |  | 20261220T033521 |
| consent_groups_get_consent_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-060616.342a99.consent_groups_get_consent_groups.json | 20261220T033521 |
| contacts_add_contact_to_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s) | replays/20261220-035222.bd27c2.contacts_add_contact_to_list.json | 20261220T035012 |
| contacts_create_attribute | public | write | unverified | yes | HTTP 201 | replays/20261220-061006.2cabb7.contacts_create_attribute.json | 20261220T060547 |
| contacts_create_contact | public | write | passed | yes | checked with contacts_get_contact_info: the new item (27) can be read back with contacts_get_contact_info | replays/20261220-061159.09cf2e.contacts_create_contact.json | 20261220T060547 |
| contacts_create_folder | public | write | passed | yes | checked with contacts_get_folder: the new item (22) can be read back with contacts_get_folder | replays/20261220-035023.9157e7.contacts_create_folder.json | 20261220T035012 |
| contacts_create_list | public | write | passed | yes | checked with contacts_get_list: the new item (24) can be read back with contacts_get_list | replays/20261220-035217.7e2e51.contacts_create_list.json | 20261220T035012 |
| contacts_delete_attribute | public | delete | unverified | yes | HTTP 204 | replays/20261220-061606.3439a4.contacts_delete_attribute.json | 20261220T061443 |
| contacts_delete_contact | public | delete | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261220-061208.c1fd02.contacts_delete_contact.json | 20261220T060547 |
| contacts_delete_folder | public | delete | passed | yes | checked with contacts_get_folder: the item is gone | replays/20261220-035028.4f6f47.contacts_delete_folder.json | 20261220T035012 |
| contacts_delete_list | both | delete | passed | yes | checked with contacts_get_list: the item is gone | replays/20261220-035230.28b351.contacts_delete_list.json | 20261220T035012 |
| contacts_get_attributes | both | read | passed | yes | HTTP 200 | replays/20261220-061608.1b7719.contacts_get_attributes.json | 20261220T033521 |
| contacts_get_contact_info | public | read | failed | yes | HTTP 404: Contact does not exist | replays/20261220-061148.412589.contacts_get_contact_info.json | 20261220T033521 |
| contacts_get_contact_stats | public | read | passed | yes | HTTP 200 | replays/20261220-033718.0662f3.contacts_get_contact_stats.json | 20261220T033521 |
| contacts_get_contacts | both | read | passed | yes | HTTP 200 | replays/20261220-061103.c5b021.contacts_get_contacts.json | 20261220T033521 |
| contacts_get_contacts_from_list | public | read | passed | yes | HTTP 200 | replays/20261220-033720.2e35bc.contacts_get_contacts_from_list.json | 20261220T033521 |
| contacts_get_folder | public | read | passed | yes | HTTP 200 | replays/20261220-033707.c093a4.contacts_get_folder.json | 20261220T033521 |
| contacts_get_folder_lists | public | read | passed | yes | HTTP 200 | replays/20261220-035121.d81a05.contacts_get_folder_lists.json | 20261220T033521 |
| contacts_get_folders | public | read | passed | yes | HTTP 200 | replays/20261220-035017.790f8d.contacts_get_folders.json | 20261220T033521 |
| contacts_get_list | public | read | passed | yes | HTTP 200 | replays/20261220-053053.f2843e.contacts_get_list.json | 20261220T033521 |
| contacts_get_lists | both | read | passed | yes | HTTP 200 | replays/20261220-061251.9650e3.contacts_get_lists.json | 20261220T033521 |
| contacts_get_segments | public | read | passed | yes | HTTP 200 | replays/20261220-034246.7c279e.contacts_get_segments.json | 20261220T033521 |
| contacts_remove_contact_from_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list no longer shows the 1 sent value(s) | replays/20261220-035224.739811.contacts_remove_contact_from_list.json | 20261220T035012 |
| contacts_update_attribute | public | write | failed | yes | HTTP 400: No inputs in the body | replays/20261220-061007.693bfb.contacts_update_attribute.json | 20261220T060547 |
| contacts_update_contact | public | write | passed | yes | checked with contacts_get_contact_info: the item can still be read | replays/20261220-060901.d4261a.contacts_update_contact.json | 20261220T060547 |
| contacts_update_folder | public | write | passed | yes | checked with contacts_get_folder: the item shows the 1 new value(s) | replays/20261220-035025.aa00c0.contacts_update_folder.json | 20261220T035012 |
| contacts_update_list | public | write | passed | yes | checked with contacts_get_list: the item shows the 1 new value(s) | replays/20261220-035056.c795f0.contacts_update_list.json | 20261220T035012 |
| conversations_get_amessage | public | read | not_run | no | couldn’t get any real message id (list_agent_chats returned chats: []). |  | 20261220T033521 |
| conversations_get_an_automated_message | public | read | not_run | no | couldn’t get any real automated message id (list_agent_chats returned chats: []). |  | 20261220T033521 |
| coupons_get_coupon_collection | public | read | not_run | no | couldn’t get any real collection UUID (coupons_get_coupon_collections failed with HTTP 403 auth_failed). |  | 20261220T033521 |
| coupons_get_coupon_collections | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033742.fd9c59.coupons_get_coupon_collections.json | 20261220T033521 |
| create_view | private | write | passed | yes | checked with list_visible_views: the new item (109617) is in the list list_visible_views | replays/20261220-035946.553662.create_view.json | 20261220T035835 |
| custom_objects_get_associated_records | public | read | passed | yes | HTTP 200 | replays/20261219-220202.6129b8.custom_objects_get_associated_records.json | 20261220T033521 |
| custom_objects_getrecords | public | read | passed | yes | HTTP 200 | replays/20261220-033752.3f813b.custom_objects_getrecords.json | 20261220T033521 |
| deals_create_adeal | public | write | passed | yes | checked with deals_get_adeal: the new item (***) can be read back with deals_get_adeal | replays/20261220-061156.57fddc.deals_create_adeal.json | 20261220T060547 |
| deals_delete_adeal | public | delete | passed | yes | checked with deals_get_adeal: the item is gone | replays/20261220-061205.3aa3ea.deals_delete_adeal.json | 20261220T060547 |
| deals_get_adeal | public | read | failed | yes | HTTP 404: error in getDealInfo: deal not found | replays/20261220-035817.f4e806.deals_get_adeal.json | 20261220T033521 |
| deals_get_all_deals | both | read | passed | yes | HTTP 200 | replays/20261220-061147.275907.deals_get_all_deals.json | 20261220T033521 |
| deals_get_all_pipelines | both | read | passed | yes | HTTP 200 | replays/20261220-035344.f206bb.deals_get_all_pipelines.json | 20261220T033521 |
| deals_get_apipeline | public | read | passed | yes | HTTP 200 | replays/20261220-033748.b43441.deals_get_apipeline.json | 20261220T033521 |
| deals_get_deal_attributes | both | read | passed | yes | HTTP 200 | replays/20261220-061448.b672b7.deals_get_deal_attributes.json | 20261220T033521 |
| deals_get_pipeline_stages | public | read | passed | yes | HTTP 200 | replays/20261220-033854.a229df.deals_get_pipeline_stages.json | 20261220T033521 |
| deals_link_and_unlink_adeal_with_contacts_and_companies | public | write | unverified | yes | HTTP 204 | replays/20261220-061203.974e60.deals_link_and_unlink_adeal_with_contacts_and_companies.json | 20261220T060547 |
| deals_update_adeal | public | write | failed | yes | check with deals_get_adeal failed | replays/20261220-035400.837e33.deals_update_adeal.json | 20261220T035012 |
| delete_crm_attributes_id | public | delete | failed | yes | HTTP 400 | replays/20261220-061453.65d364.delete_crm_attributes_id.json | 20261220T061443 |
| delete_view_order | private | delete | passed | yes | checked with list_visible_views: the item is no longer in the list list_visible_views | replays/20261220-035948.1b0468.delete_view_order.json | 20261220T035835 |
| domains_create_domain | public | write | failed | yes | check with domains_get_domain_configuration failed | replays/20261220-061019.071663.domains_create_domain.json | 20261220T060547 |
| domains_delete_domain | public | delete | passed | yes | checked with domains_get_domain_configuration: the item is gone | replays/20261220-061524.f741b3.domains_delete_domain.json | 20261220T061443 |
| domains_get_domain_configuration | public | read | failed | yes | HTTP 404: Domain does not exist | replays/20261220-061527.c17290.domains_get_domain_configuration.json | 20261220T033521 |
| domains_get_domains | both | read | passed | yes | HTTP 200 | replays/20261220-061518.7a0906.domains_get_domains.json | 20261220T033521 |
| ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220531.57f5c2.ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow.json | 20261220T033521 |
| ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.782e2e.ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows.json | 20261220T033521 |
| ecommerce_get_categories | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033827.7cd1bf.ecommerce_get_categories.json | 20261220T033521 |
| ecommerce_get_category_info | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.9ed612.ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow.json | 20261220T033521 |
| ecommerce_get_orders | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033833.34fcf7.ecommerce_get_orders.json | 20261220T033521 |
| ecommerce_get_product_info | public | read | not_run | no | no productId available because ecommerce_get_products failed (403: eCommerce not activated) |  | 20261220T033521 |
| ecommerce_get_products | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033927.11f6ea.ecommerce_get_products.json | 20261220T033521 |
| ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033926.40e112.ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account.json | 20261220T033521 |
| ecommerce_get_wishlists | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-033942.00f396.ecommerce_get_wishlists.json | 20261220T033521 |
| email_campaigns_create_email_campaign | public | write | passed | yes | checked with email_campaigns_get_email_campaign: the new item (5) can be read back with email_campaigns_get_email_campaign | replays/20261219-215608.b8e0ef.email_campaigns_create_email_campaign.json | 20261219T215346 |
| email_campaigns_delete_email_campaign | public | delete | passed | yes | checked with email_campaigns_get_email_campaign: the item is gone | replays/20261219-221305.1810ad.email_campaigns_delete_email_campaign.json | 20261219T221137 |
| email_campaigns_get_ab_test_campaign_result | public | read | failed | yes | HTTP 400: Campaign is not an A/B test campaign | replays/20261219-220619.0579df.email_campaigns_get_ab_test_campaign_result.json | 20261220T033521 |
| email_campaigns_get_email_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-220618.5765b3.email_campaigns_get_email_campaign.json | 20261220T033521 |
| email_campaigns_get_email_campaigns | both | read | passed | yes | HTTP 200 | replays/20261220-061037.996a09.email_campaigns_get_email_campaigns.json | 20261220T033521 |
| email_campaigns_get_shared_template_url | public | read | passed | yes | HTTP 200 | replays/20261219-220618.226ddd.email_campaigns_get_shared_template_url.json | 20261220T033521 |
| email_editor_convert_html | public | write | failed | yes | HTTP 422: the HTML could not be converted to a drag-and-drop design | replays/20261220-061319.9a71e2.email_editor_convert_html.json | 20261220T060547 |
| event_get_events | public | read | passed | yes | HTTP 200 | replays/20261220-033928.3aa98f.event_get_events.json | 20261220T033521 |
| external_feeds_create_external_feed | public | write | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-060638.3fd868.external_feeds_create_external_feed.json | 20261220T060547 |
| external_feeds_get_all_external_feeds | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-060629.664f02.external_feeds_get_all_external_feeds.json | 20261220T033521 |
| external_feeds_get_external_feed_by_uuid | public | read | not_run | no | no feed UUID available (listing external feeds failed with HTTP 403: Enterprise-only feature) |  | 20261220T033521 |
| files_download_afile | public | read | not_run | no | no file id available (files_get_all_files returned empty list) |  | 20261220T033521 |
| files_get_all_files | public | read | passed | yes | HTTP 200 | replays/20261220-034013.d52e87.files_get_all_files.json | 20261220T033521 |
| files_get_file_details | public | read | not_run | no | no file id available (files_get_all_files returned empty list) |  | 20261220T033521 |
| get_account_analytics_info | private | read | passed | yes | HTTP 200 | replays/20261220-034019.dc7041.get_account_analytics_info.json | 20261220T033521 |
| get_account_apps_information | private | read | passed | yes | HTTP 200 | replays/20261220-034020.93a07b.get_account_apps_information.json | 20261220T033521 |
| get_account_details | private | read | failed | yes | HTTP 404 | replays/20261220-034021.435238.get_account_details.json | 20261220T033521 |
| get_account_files | private | read | failed | yes | HTTP 404 | replays/20261220-034022.2966f5.get_account_files.json | 20261220T033521 |
| get_account_information | private | read | passed | yes | HTTP 200 | replays/20261220-034022.9724db.get_account_information.json | 20261220T033521 |
| get_account_permissions | private | read | passed | yes | HTTP 200 | replays/20261220-034023.148c1f.get_account_permissions.json | 20261220T033521 |
| get_account_settings_account_management_backend | private | read | passed | yes | HTTP 200 | replays/20261220-034044.deb974.get_account_settings_account_management_backend.json | 20261220T033521 |
| get_agent_organization | private | read | passed | yes | HTTP 200 | replays/20261220-034044.a03338.get_agent_organization.json | 20261220T033521 |
| get_ai_assistant_organization_info | private | read | passed | yes | HTTP 200 | replays/20261220-034045.788cf2.get_ai_assistant_organization_info.json | 20261220T033521 |
| get_auth_info | private | read | passed | yes | HTTP 200 | replays/20261220-034046.92e0c4.get_auth_info.json | 20261220T033521 |
| get_automation_catalog | public | read | passed | yes | HTTP 200 | replays/20261220-034047.001e09.get_automation_catalog.json | 20261220T033521 |
| get_automation_step_schema | public | read | passed | yes | HTTP 200 | replays/20261220-061301.f0e10e.get_automation_step_schema.json | 20261220T033521 |
| get_categories | private | read | passed | yes | HTTP 200 | replays/20261220-034047.89b050.get_categories.json | 20261220T033521 |
| get_client_info | private | read | passed | yes | HTTP 200 | replays/20261220-034322.471889.get_client_info.json | 20261220T033521 |
| get_consent_groups_status | private | read | passed | yes | HTTP 200 | replays/20261220-060615.8822ee.get_consent_groups_status.json | 20261220T033521 |
| get_contact_association_paths | private | read | passed | yes | HTTP 200 | replays/20261220-034049.b34943.get_contact_association_paths.json | 20261220T033521 |
| get_contacts_settings | private | read | passed | yes | HTTP 200 | replays/20261220-034106.b25531.get_contacts_settings.json | 20261220T033521 |
| get_conversion_goals_config | private | read | passed | yes | HTTP 200 | replays/20261220-034122.853ef9.get_conversion_goals_config.json | 20261220T033521 |
| get_credit_and_plan_info | private | read | passed | yes | HTTP 200 | replays/20261220-034133.dfc25d.get_credit_and_plan_info.json | 20261220T033521 |
| get_crm_account_settings | private | read | passed | yes | HTTP 200 | replays/20261220-034123.b77ee5.get_crm_account_settings.json | 20261220T033521 |
| get_custom_objects_plan | private | read | passed | yes | HTTP 200 | replays/20261220-034124.3ed210.get_custom_objects_plan.json | 20261220T033521 |
| get_custom_objects_schema | private | read | passed | yes | HTTP 200 | replays/20261220-034125.9890de.get_custom_objects_schema.json | 20261220T033521 |
| get_ecommerce_onboarding_info | private | read | passed | yes | HTTP 200 | replays/20261220-034126.990b68.get_ecommerce_onboarding_info.json | 20261220T033521 |
| get_email_campaign_config | private | read | passed | yes | HTTP 200 | replays/20261220-034126.4ed187.get_email_campaign_config.json | 20261220T033521 |
| get_expert_users | private | read | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261220-034127.17749b.get_expert_users.json | 20261220T033521 |
| get_folder_details | private | read | failed | yes | HTTP 400: invalid service: contacts | replays/20261220-034135.612013.get_folder_details.json | 20261220T033521 |
| get_forms | private | read | passed | yes | HTTP 200 | replays/20261220-034200.c3dab7.get_forms.json | 20261220T033521 |
| get_forms_account_info | private | read | passed | yes | HTTP 200 | replays/20261220-034201.215e83.get_forms_account_info.json | 20261220T033521 |
| get_invitation_limit | private | read | passed | yes | HTTP 200 | replays/20261220-034202.a2f169.get_invitation_limit.json | 20261220T033521 |
| get_loyalty_programs | private | read | passed | yes | HTTP 200 | replays/20261220-034203.24c28f.get_loyalty_programs.json | 20261220T033521 |
| get_organization_config | private | read | passed | yes | HTTP 200 | replays/20261220-034206.1cce21.get_organization_config.json | 20261220T033521 |
| get_organization_currency | private | read | passed | yes | HTTP 200 | replays/20261220-034206.4e3cf0.get_organization_currency.json | 20261220T033521 |
| get_organization_currency_2 | private | read | passed | yes | HTTP 200 | replays/20261220-034207.5923ed.get_organization_currency_2.json | 20261220T033521 |
| get_organization_info | private | read | passed | yes | HTTP 200 | replays/20261220-034208.77a120.get_organization_info.json | 20261220T033521 |
| get_paginated_segment_count | private | read | not_run | no | invalid_input; “request body type text/plain is not supported yet” |  | 20261220T033521 |
| get_plan_info | private | read | passed | yes | HTTP 200 | replays/20261220-034209.a89af5.get_plan_info.json | 20261220T033521 |
| get_plan_manager_info | private | read | passed | yes | HTTP 200 | replays/20261220-034235.1c00b6.get_plan_manager_info.json | 20261220T033521 |
| get_profile_information | private | read | passed | yes | HTTP 200 | replays/20261220-024226.8d6e58.get_profile_information.json | 20261220T033521 |
| get_segment_count | private | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| get_segment_properties | private | read | passed | yes | HTTP 200 | replays/20261220-060700.e03f88.get_segment_properties.json | 20261220T033521 |
| get_segment_settings | private | read | passed | yes | HTTP 200 | replays/20261220-035911.855f01.get_segment_settings.json | 20261220T033521 |
| get_sender_validation_status | private | read | passed | yes | HTTP 200 | replays/20261219-214808.cc9d0e.get_sender_validation_status.json | 20261220T033521 |
| get_sms_client_status | private | read | passed | yes | HTTP 200 | replays/20261219-215641.87db0b.get_sms_client_status.json | 20261220T033521 |
| get_smstemplates | public | read | passed | yes | HTTP 200 | replays/20261220-034304.bd044f.get_smstemplates.json | 20261220T033521 |
| get_smtp_credentials | private | read | passed | yes | HTTP 200 | replays/20261219-214748.f36862.get_smtp_credentials.json | 20261220T033521 |
| get_smtp_keys | private | read | passed | yes | HTTP 200 | replays/20261219-214749.cc2238.get_smtp_keys.json | 20261220T033521 |
| get_ticketing_user_info | private | read | passed | yes | HTTP 200 | replays/20261220-034350.61b446.get_ticketing_user_info.json | 20261220T033521 |
| get_two_factor_authentication_setup | private | read | passed | yes | HTTP 200 | replays/20261220-034351.bb6698.get_two_factor_authentication_setup.json | 20261220T033521 |
| get_unified_segment_events | private | read | passed | yes | HTTP 200 | replays/20261220-034352.f87019.get_unified_segment_events.json | 20261220T033521 |
| get_user_info_transactional_app_backend | private | read | passed | yes | HTTP 200 | replays/20261220-034352.25d646.get_user_info_transactional_app_backend.json | 20261220T033521 |
| get_user_permissions | private | read | passed | yes | HTTP 200 | replays/20261220-034353.3a6727.get_user_permissions.json | 20261220T033521 |
| get_user_privileges | private | read | passed | yes | HTTP 200 | replays/20261220-034354.53ddea.get_user_privileges.json | 20261220T033521 |
| get_utm_settings | private | read | passed | yes | HTTP 200 | replays/20261220-035849.671919.get_utm_settings.json | 20261220T033521 |
| get_validation_info | private | read | passed | yes | HTTP 200 | replays/20261220-034355.2aecb8.get_validation_info.json | 20261220T033521 |
| get_whatsapp_account_info | private | read | passed | yes | HTTP 200 | replays/20261220-034356.d33f8c.get_whatsapp_account_info.json | 20261220T033521 |
| inbound_parsing_get_inbound_email_attachment | public | read | not_run | no | required downloadToken could not be obtained because inbound_parsing_get_inbound_email_events returned events: []. |  | 20261220T033521 |
| inbound_parsing_get_inbound_email_events | public | read | passed | yes | HTTP 200 | replays/20261220-034413.1b0e82.inbound_parsing_get_inbound_email_events.json | 20261220T033521 |
| inbound_parsing_get_inbound_email_events_by_uuid | public | read | not_run | no | Could not find a real uuid because inbound_parsing_get_inbound_email_events returned an empty list. |  | 20261220T033521 |
| list_active_senders | private | read | passed | yes | HTTP 200 | replays/20261220-034416.eb6d8f.list_active_senders.json | 20261220T033521 |
| list_agent_chats | private | read | passed | yes | HTTP 200 | replays/20261220-034418.897826.list_agent_chats.json | 20261220T033521 |
| list_ai_agents_settings | private | read | passed | yes | HTTP 200 | replays/20261220-034419.abffea.list_ai_agents_settings.json | 20261220T033521 |
| list_all_contact_owners | private | read | passed | yes | HTTP 200 | replays/20261220-034420.de1926.list_all_contact_owners.json | 20261220T033521 |
| list_attribute_group_views | private | read | passed | yes | HTTP 200 | replays/20261220-034422.3b7566.list_attribute_group_views.json | 20261220T033521 |
| list_attribute_rules | private | read | passed | yes | HTTP 200 | replays/20261220-034953.e4ac64.list_attribute_rules.json | 20261220T034931 |
| list_contact_attributes_contacts_api_v2 | private | read | passed | yes | HTTP 200 | replays/20261220-034425.ab8534.list_contact_attributes_contacts_api_v2.json | 20261220T033521 |
| list_contact_folders | private | read | passed | yes | HTTP 200 | replays/20261220-035215.4aafd4.list_contact_folders.json | 20261220T033521 |
| list_contact_settings_attributes | private | read | passed | yes | HTTP 200 | replays/20261220-034443.9fb4fd.list_contact_settings_attributes.json | 20261220T033521 |
| list_crm_accounts | private | read | passed | yes | HTTP 200 | replays/20261220-034444.93ba56.list_crm_accounts.json | 20261220T033521 |
| list_crm_attributes | private | read | passed | yes | HTTP 200 | replays/20261220-061459.01bad8.list_crm_attributes.json | 20261220T033521 |
| list_email_templates | private | read | failed | yes | HTTP 424: do request with json response: {"error":"parse request: invalid thumblink value: only 'true' is allowed"}  | replays/20261220-034445.1929a3.list_email_templates.json | 20261220T033521 |
| list_event_dates | private | read | passed | yes | HTTP 200 | replays/20261220-034446.46a952.list_event_dates.json | 20261220T033521 |
| list_events | private | read | passed | yes | HTTP 200 | replays/20261220-034447.e50d30.list_events.json | 20261220T033521 |
| list_hidden_views | private | read | passed | yes | HTTP 200 | replays/20261220-035936.a2de08.list_hidden_views.json | 20261220T033521 |
| list_lists_and_segments | private | read | passed | yes | HTTP 200 | replays/20261220-034448.54776a.list_lists_and_segments.json | 20261220T033521 |
| list_pipeline_templates | private | read | passed | yes | HTTP 200 | replays/20261220-034449.44df53.list_pipeline_templates.json | 20261220T033521 |
| list_profile_forms | private | read | passed | yes | HTTP 200 | replays/20261220-034450.0beeea.list_profile_forms.json | 20261220T033521 |
| list_segments | private | read | passed | yes | HTTP 200 | replays/20261220-034516.512772.list_segments.json | 20261220T033521 |
| list_tags | private | read | passed | yes | HTTP 200 | replays/20261220-034517.15fcb2.list_tags.json | 20261220T033521 |
| list_visible_views | private | read | failed | yes | HTTP 400 | replays/20261220-035935.ff591b.list_visible_views.json | 20261220T033521 |
| log_email_activity | private | read | passed | yes | HTTP 201 | replays/20261220-034521.6af5ec.log_email_activity.json | 20261220T033521 |
| master_account_get_agroup_details | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| master_account_get_corporate_invited_users_list | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034528.bbd70f.master_account_get_corporate_invited_users_list.json | 20261220T033521 |
| master_account_get_corporate_user_permission | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220709.4ff69f.master_account_get_corporate_user_permission.json | 20261220T033521 |
| master_account_get_sub_account_api_key | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| master_account_get_sub_account_details | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| master_account_get_sub_account_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034523.3ea5b9.master_account_get_sub_account_groups.json | 20261220T033521 |
| master_account_get_the_details_of_requested_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034552.b50171.master_account_get_the_details_of_requested_master_account.json | 20261220T033521 |
| master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034554.3527ab.master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account.json | 20261220T033521 |
| master_account_list_of_all_ips | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034556.739e99.master_account_list_of_all_ips.json | 20261220T033521 |
| master_account_list_sub_account_api_keys | public | read | not_run | no | dependency missing: subAccountId couldn’t be retrieved (corporate 403) |  | 20261220T033521 |
| notes_create_anote | public | write | passed | yes | checked with notes_get_anote: the new item (***) can be read back with notes_get_anote | replays/20261220-035444.0bbc4c.notes_create_anote.json | 20261220T035012 |
| notes_delete_anote | public | delete | passed | yes | checked with notes_get_anote: the item is gone | replays/20261220-035448.646082.notes_delete_anote.json | 20261220T035012 |
| notes_get_all_notes | public | read | passed | yes | HTTP 200 | replays/20261220-034557.360e3c.notes_get_all_notes.json | 20261220T033521 |
| notes_get_anote | public | read | passed | yes | HTTP 200 | replays/20261219-220802.a99bb1.notes_get_anote.json | 20261220T033521 |
| notes_update_anote | public | write | passed | yes | checked with notes_get_anote: the item shows the 1 new value(s) | replays/20261220-035446.425402.notes_update_anote.json | 20261220T035012 |
| payments_get_payment_request | public | read | not_run | no | dependency missing: there’s no “list payment requests” action available to obtain a real payment request id |  | 20261220T033521 |
| process_get_process | public | read | passed | yes | HTTP 200 | replays/20261220-034601.8ceaf7.process_get_process.json | 20261220T033521 |
| process_get_processes | public | read | passed | yes | HTTP 200 | replays/20261220-034559.86a2db.process_get_processes.json | 20261220T033521 |
| program_create_new_lp | public | write | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-215925.c9fa6c.program_create_new_lp.json | 20261219T215346 |
| program_get_loyalty_program_info | public | read | not_run | no | dependency missing: program_get_lplist returned no loyalty program items (no pid to use) |  | 20261220T033521 |
| program_get_lplist | public | read | passed | yes | HTTP 200 | replays/20261220-034728.cee828.program_get_lplist.json | 20261220T033521 |
| program_get_parameter_subscription_info | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| reward_get_code_count | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| reward_get_reward_information | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| reward_get_reward_page_api | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| reward_get_voucher_for_acontact | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| search_segment_query_results | private | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| segments_get_segment | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| segments_list_segment_folders | both | read | passed | yes | HTTP 200 | replays/20261220-060659.e380b4.segments_list_segment_folders.json | 20261220T033521 |
| segments_list_segments | public | read | passed | yes | HTTP 200 | replays/20261220-060658.9d3144.segments_list_segments.json | 20261220T033521 |
| senders_create_sender | public | write | failed | yes | HTTP 400: Your DMARC policy requires your domain to be authenticated before creating a sender with this domain. Authenticate domain and then create a sender. | replays/20261220-061043.f3f149.senders_create_sender.json | 20261220T060547 |
| senders_get_ips | public | read | passed | yes | HTTP 200 | replays/20261220-034653.5d09ee.senders_get_ips.json | 20261220T033521 |
| senders_get_ips_from_sender | public | read | passed | yes | HTTP 200 | replays/20261220-034657.577513.senders_get_ips_from_sender.json | 20261220T033521 |
| senders_get_senders | public | read | passed | yes | HTTP 200 | replays/20261220-061038.162b12.senders_get_senders.json | 20261220T033521 |
| sms_campaigns_create_sms_campaign | public | write | passed | yes | checked with sms_campaigns_get_sms_campaign: the new item (6) can be read back with sms_campaigns_get_sms_campaign | replays/20261219-215650.4bf378.sms_campaigns_create_sms_campaign.json | 20261219T215346 |
| sms_campaigns_delete_sms_campaign | public | delete | passed | yes | checked with sms_campaigns_get_sms_campaign: the item is gone | replays/20261219-221248.ae41b9.sms_campaigns_delete_sms_campaign.json | 20261219T221137 |
| sms_campaigns_get_sms_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-221244.488ab8.sms_campaigns_get_sms_campaign.json | 20261220T033521 |
| sms_campaigns_get_sms_campaigns | public | read | passed | yes | HTTP 200 | replays/20261220-034658.432e41.sms_campaigns_get_sms_campaigns.json | 20261220T033521 |
| tasks_create_atask | public | write | passed | yes | checked with tasks_get_atask: the new item (***) can be read back with tasks_get_atask | replays/20261220-035516.4f07b6.tasks_create_atask.json | 20261220T035012 |
| tasks_delete_atask | public | delete | passed | yes | checked with tasks_get_atask: the item is gone | replays/20261220-035520.85fefd.tasks_delete_atask.json | 20261220T035012 |
| tasks_get_all_task_types | both | read | passed | yes | HTTP 200 | replays/20261220-035502.507975.tasks_get_all_task_types.json | 20261220T033521 |
| tasks_get_all_tasks | public | read | passed | yes | HTTP 200 | replays/20261220-035503.be5d85.tasks_get_all_tasks.json | 20261220T033521 |
| tasks_get_atask | public | read | failed | yes | HTTP 404: get tasks: task not found | replays/20261219-221327.c4d1d1.tasks_get_atask.json | 20261220T033521 |
| tasks_update_atask | public | write | passed | yes | checked with tasks_get_atask: the item shows the 1 new value(s) | replays/20261220-035518.7e5ef8.tasks_update_atask.json | 20261220T035012 |
| tier_get_list_of_tier_groups | public | read | not_run | no | program_get_lplist returned no loyalty programs (no pid available) |  | 20261220T033521 |
| tier_get_loyalty_program_tier | public | read | not_run | no | program_get_lplist returned no loyalty programs (no pid available) |  | 20261220T033521 |
| tier_get_tier_group | public | read | not_run | no | no loyalty programs found (program_get_lplist returned empty), so pid/gid for tier group couldn’t be obtained |  | 20261220T033521 |
| transactional_emails_get_aggregated_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261220-034733.47729e.transactional_emails_get_aggregated_smtp_report.json | 20261220T033521 |
| transactional_emails_get_blocked_domains | public | read | passed | yes | HTTP 200 | replays/20261220-034733.3ca184.transactional_emails_get_blocked_domains.json | 20261220T033521 |
| transactional_emails_get_email_event_report | public | read | passed | yes | HTTP 200 | replays/20261220-034734.3c178e.transactional_emails_get_email_event_report.json | 20261220T033521 |
| transactional_emails_get_scheduled_email_by_id | public | read | not_run | no | couldn’t find any scheduled/sent transactional email IDs (no messageId/uuid available to use as identifier) |  | 20261220T033521 |
| transactional_emails_get_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261220-034735.d177f7.transactional_emails_get_smtp_report.json | 20261220T033521 |
| transactional_emails_get_smtp_template | public | read | passed | yes | HTTP 200 | replays/20261220-061812.9c1ba2.transactional_emails_get_smtp_template.json | 20261220T061759 |
| transactional_emails_get_smtp_templates | public | read | passed | yes | HTTP 200 | replays/20261220-061810.13b497.transactional_emails_get_smtp_templates.json | 20261220T033521 |
| transactional_emails_get_transac_blocked_contacts | public | read | passed | yes | HTTP 200 | replays/20261220-034736.c3bb7c.transactional_emails_get_transac_blocked_contacts.json | 20261220T033521 |
| transactional_emails_get_transac_email_content | public | read | not_run | no | couldn’t obtain a real transactional email uuid/messageId to query (transac emails list returned empty for available filters) |  | 20261220T033521 |
| transactional_emails_get_transac_emails_list | public | read | passed | yes | HTTP 200 | replays/20261220-034827.866ada.transactional_emails_get_transac_emails_list.json | 20261220T033521 |
| transactional_sms_get_sms_events | public | read | passed | yes | HTTP 200 | replays/20261220-034817.d8cd28.transactional_sms_get_sms_events.json | 20261220T033521 |
| transactional_sms_get_transac_aggregated_sms_report | public | read | passed | yes | HTTP 200 | replays/20261220-034818.8e35be.transactional_sms_get_transac_aggregated_sms_report.json | 20261220T033521 |
| transactional_sms_get_transac_sms_report | public | read | passed | yes | HTTP 200 | replays/20261220-034819.78d944.transactional_sms_get_transac_sms_report.json | 20261220T033521 |
| transactional_whats_app_get_whatsapp_event_report | public | read | passed | yes | HTTP 200 | replays/20261220-034819.b5fdd1.transactional_whats_app_get_whatsapp_event_report.json | 20261220T033521 |
| update_apple_mpp_setting | private | write | unverified | yes | HTTP 204 | replays/20261220-035916.5fa9a3.update_apple_mpp_setting.json | 20261220T035835 |
| update_batch_contacts | public | write | unverified | yes | HTTP 204 | replays/20261220-060938.9c5312.update_batch_contacts.json | 20261220T060547 |
| update_contacts_by_bulk_action | private | write | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261219-203447.52f2b3.update_contacts_by_bulk_action.json |  |
| update_utm_settings | private | write | passed | yes | checked with get_utm_settings: the item shows the 1 new value(s) | replays/20261220-035847.fdb46f.update_utm_settings.json | 20261220T035835 |
| user_get_custom_role | public | read | not_run | no | Could not run because user_get_custom_roles is forbidden (enterprise-only), so no real roleId could be obtained. |  | 20261220T033521 |
| user_get_custom_roles | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-060759.1cc28d.user_get_custom_roles.json | 20261220T033521 |
| user_get_invited_users_list | both | read | passed | yes | HTTP 200 | replays/20261220-034821.1ea7fb.user_get_invited_users_list.json | 20261220T033521 |
| user_get_user_permission | public | read | failed | yes | HTTP 400 | replays/20261220-034836.4fcd55.user_get_user_permission.json | 20261220T033521 |
| validate_workflow | public | write | unverified | yes | HTTP 200 | replays/20261220-061309.2cd078.validate_workflow.json | 20261220T060547 |
| wallet_get_wallet_pass_install_url | public | read | not_run | no | Could not run because no “list wallet passes / get passId” action existed to obtain a real passId (required by the endpoint). |  | 20261220T033521 |
| webhooks_create_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the new item (2747841) can be read back with webhooks_get_webhook | replays/20261220-035540.59eb32.webhooks_create_webhook.json | 20261220T035012 |
| webhooks_delete_webhook | public | delete | passed | yes | checked with webhooks_get_webhook: the item is gone | replays/20261220-035545.147ce6.webhooks_delete_webhook.json | 20261220T035012 |
| webhooks_get_webhook | public | read | passed | yes | HTTP 200 | replays/20261219-221115.0004ce.webhooks_get_webhook.json | 20261220T033521 |
| webhooks_get_webhooks | public | read | failed | yes | HTTP 400: Webhook record does not exist | replays/20261220-035534.eb15e0.webhooks_get_webhooks.json | 20261220T033521 |
| webhooks_update_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the item shows the 3 new value(s) | replays/20261220-035543.af265b.webhooks_update_webhook.json | 20261220T035012 |
| whats_app_campaigns_get_whats_app_campaign | public | read | not_run | no | the agent did not run it |  | 20261220T033521 |
| whats_app_campaigns_get_whats_app_campaigns | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034851.2d7d1e.whats_app_campaigns_get_whats_app_campaigns.json | 20261220T033521 |
| whats_app_campaigns_get_whats_app_config | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034851.61d61e.whats_app_campaigns_get_whats_app_config.json | 20261220T033521 |
| whats_app_campaigns_get_whats_app_templates | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-034852.82e989.whats_app_campaigns_get_whats_app_templates.json | 20261220T033521 |
