# Replay by fresh agents: summary

All 415 catalog actions, with the replay status the catalog keeps (the same numbers as the README and the UI). 167 passed actions were run by a fresh agent. `passed` means the product answered with data, and for a write that the app read the change back in the product. `not_run` gives the agent's reason when a batch tried it (most often: the account has no such item, so there is no real id to use). Batch runs: 27 (20261219T181304, 20261219T183149, 20261219T184243, 20261219T185044, 20261219T214407, 20261219T215314, 20261219T215346, 20261219T215936, 20261219T221137, 20261219T223438, 20261219T223835, 20261219T223943, 20261220T033521, 20261220T034931, 20261220T035012, 20261220T035835, 20261220T060547, 20261220T061443, 20261220T061759, 20261220T213954, 20261220T214340, 20261220T214612, 20261220T214719, 20261220T215815, 20261220T215912, 20261220T222636, 20261220T231006).

| Kind, visibility | passed | unverified | failed | not_run | total |
| --- | --- | --- | --- | --- | --- |
| read, both | 12 | 0 | 1 | 0 | 13 |
| read, private | 67 | 0 | 5 | 3 | 75 |
| read, public | 49 | 0 | 31 | 38 | 118 |
| write, both | 1 | 0 | 0 | 0 | 1 |
| write, private | 4 | 1 | 0 | 0 | 5 |
| write, public | 34 | 9 | 10 | 150 | 203 |
| **all** | **167** | **10** | **47** | **191** | **415** |

LLM use over all batch runs: 1810 calls, 24867836 input tokens (18830720 cached), 528740 output tokens.

Left out: 18 action(s) from older catalog versions (get_account_settings_crm_backend_api, get_agent_chats, get_agent_organization_info, get_all_accounts, get_all_attributes, get_all_task_types, get_attribute_group_view, get_attribute_rules, get_billing_organization_currency, get_contact_attributes_for_crm, get_email_templates, get_pipeline_templates, get_user_info_ai_support_saas_api_tickets, get_user_info_unified_objects, list_ai_agents, list_segment_lists, list_widgets, search_contacts_preview).

Actions that were run, or that a batch tried:

| Action | Visibility | Effect | Result | Fresh agent | Reason / check | Evidence | Batch run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| account_get_account | both | read | passed | yes | HTTP 200 | replays/20261220-215825.ad3522.account_get_account.json | 20261220T215815 |
| account_get_account_activity | public | read | failed | yes | HTTP 400: Upgrade to Enterprise plan to access this API. | replays/20261220-214739.d2243d.account_get_account_activity.json | 20261220T214719 |
| automation_get_workflow | public | read | not_run | no | no workflows in your account (automation_list_workflows returned total_workflows_count=0, so no workflowId) |  | 20261220T214719 |
| automation_get_workflow_metrics | public | read | not_run | no | no workflows in your account (automation_list_workflows returned total_workflows_count=0, so no workflowId) |  | 20261220T214719 |
| automation_list_workflows | public | read | passed | yes | HTTP 200 | replays/20261220-215031.c2a6e1.automation_list_workflows.json | 20261220T214719 |
| balance_get_active_balances_api | public | read | not_run | no | no loyalty programs in your account (program_get_lplist returned items=[] so pid missing) |  | 20261220T214719 |
| balance_get_balance_definition | public | read | not_run | no | no loyalty programs in your account (pid missing) |  | 20261220T214719 |
| balance_get_balance_definition_list | public | read | failed | yes | HTTP 422: Invalid loyalty program id | replays/20261220-214811.0765ea.balance_get_balance_definition_list.json | 20261220T222636 |
| balance_get_balance_limit | public | read | not_run | no | no loyalty programs in your account (pid missing; therefore no bdid/blid) |  | 20261220T214719 |
| balance_get_contact_balances | public | read | failed | yes | HTTP 400: Invalid loyalty program id: invalid format | replays/20261220-214812.24c5b8.balance_get_contact_balances.json | 20261220T222636 |
| balance_get_subscription_balances | public | read | not_run | no | no loyalty programs in your account (pid missing; therefore cid missing) |  | 20261220T214719 |
| balance_get_transaction_history_api | public | read | not_run | no | no loyalty program/balance definition IDs available in your account (needed for required pid, contactId, balanceDefinitionId) |  | 20261220T214719 |
| branding_get_brand | public | read | passed | yes | HTTP 200 | replays/20261220-214815.924dac.branding_get_brand.json | 20261220T214719 |
| branding_get_social_icons | public | read | passed | yes | HTTP 200 | replays/20261220-214816.169f3b.branding_get_social_icons.json | 20261220T214719 |
| companies_create_acompany | public | write | passed | yes | checked with companies_get_acompany: the new item (***) can be read back with companies_get_acompany | replays/20261220-061123.2551b2.companies_create_acompany.json | 20261220T060547 |
| companies_create_acompany_deal_attribute | public | write | failed | yes | check with deals_get_all_pipelines failed | replays/20261220-060600.3923c4.companies_create_acompany_deal_attribute.json | 20261220T060547 |
| companies_delete_acompany | public | delete | passed | yes | checked with companies_get_acompany: the item is gone | replays/20261220-061131.7691b4.companies_delete_acompany.json | 20261220T060547 |
| companies_get_acompany | public | read | passed | yes | HTTP 200 | replays/20261219-221358.c56eb3.companies_get_acompany.json | 20261220T214719 |
| companies_get_all_companies | both | read | failed | yes | HTTP 400: page value should be greater than 0 | replays/20261220-215928.0d0826.companies_get_all_companies.json | 20261220T215912 |
| companies_get_company_attributes | public | read | passed | yes | HTTP 200 | replays/20261220-214821.cbcdb9.companies_get_company_attributes.json | 20261220T214719 |
| companies_link_and_unlink_company_with_contact_and_deal | public | write | unverified | yes | HTTP 204 | replays/20261220-061129.13662a.companies_link_and_unlink_company_with_contact_and_deal.json | 20261220T060547 |
| companies_update_acompany | public | write | passed | yes | checked with companies_get_acompany: the item shows the 1 new value(s) | replays/20261220-035324.644475.companies_update_acompany.json | 20261220T035012 |
| consent_groups_get_consent_group | public | read | not_run | no | consent_groups_get_consent_groups returned 403 (CONSENT_GROUP_NOT_ENABLED), so no real consent-group id available |  | 20261220T214719 |
| consent_groups_get_consent_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-214824.cded19.consent_groups_get_consent_groups.json | 20261220T214719 |
| contacts_add_contact_to_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list shows the 1 sent value(s) | replays/20261220-231640.bbe018.contacts_add_contact_to_list.json | 20261220T035012 |
| contacts_create_attribute | public | write | unverified | yes | HTTP 201 | replays/20261220-214229.72fca3.contacts_create_attribute.json | 20261220T213954 |
| contacts_create_contact | public | write | passed | yes | checked with contacts_get_contact_info: the new item (27) can be read back with contacts_get_contact_info | replays/20261220-231634.198e14.contacts_create_contact.json | 20261220T060547 |
| contacts_create_folder | public | write | passed | yes | checked with contacts_get_folder: the new item (22) can be read back with contacts_get_folder | replays/20261220-035023.9157e7.contacts_create_folder.json | 20261220T035012 |
| contacts_create_list | public | write | passed | yes | checked with contacts_get_list: the new item (24) can be read back with contacts_get_list | replays/20261220-231638.806406.contacts_create_list.json | 20261220T035012 |
| contacts_delete_attribute | public | delete | unverified | yes | HTTP 204 | replays/20261220-214234.ebf3be.contacts_delete_attribute.json | 20261220T213954 |
| contacts_delete_contact | public | delete | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261220-061208.c1fd02.contacts_delete_contact.json | 20261220T060547 |
| contacts_delete_folder | public | delete | passed | yes | checked with contacts_get_folder: the item is gone | replays/20261220-035028.4f6f47.contacts_delete_folder.json | 20261220T035012 |
| contacts_delete_list | both | delete | passed | yes | checked with contacts_get_list: the item is gone | replays/20261220-035230.28b351.contacts_delete_list.json | 20261220T035012 |
| contacts_delete_multi_attribute_options | public | delete | unverified | yes | HTTP 204 | replays/20261220-214232.8115c0.contacts_delete_multi_attribute_options.json | 20261220T213954 |
| contacts_get_attributes | both | read | passed | yes | HTTP 200 | replays/20261220-231022.c82a90.contacts_get_attributes.json | 20261220T215815 |
| contacts_get_contact_info | public | read | passed | yes | HTTP 200 | replays/20261220-231643.18c169.contacts_get_contact_info.json | 20261220T214719 |
| contacts_get_contact_stats | public | read | passed | yes | HTTP 200 | replays/20261220-214850.b4616b.contacts_get_contact_stats.json | 20261220T214719 |
| contacts_get_contacts | both | read | passed | yes | HTTP 200 | replays/20261220-231530.6365e2.contacts_get_contacts.json | 20261220T215815 |
| contacts_get_contacts_from_list | public | read | passed | yes | HTTP 200 | replays/20261220-214835.be4835.contacts_get_contacts_from_list.json | 20261220T214719 |
| contacts_get_folder | public | read | passed | yes | HTTP 200 | replays/20261220-214917.01e001.contacts_get_folder.json | 20261220T214719 |
| contacts_get_folder_lists | public | read | passed | yes | HTTP 200 | replays/20261220-214918.e95c34.contacts_get_folder_lists.json | 20261220T214719 |
| contacts_get_folders | public | read | passed | yes | HTTP 200 | replays/20261220-231606.4fc9c0.contacts_get_folders.json | 20261220T214719 |
| contacts_get_list | public | read | passed | yes | HTTP 200 | replays/20261220-214930.4be9aa.contacts_get_list.json | 20261220T214719 |
| contacts_get_lists | both | read | passed | yes | HTTP 200 | replays/20261220-231605.b229ce.contacts_get_lists.json | 20261220T215815 |
| contacts_get_segments | public | read | passed | yes | HTTP 200 | replays/20261220-215443.0eda5c.contacts_get_segments.json | 20261220T214719 |
| contacts_remove_contact_from_list | public | write | passed | yes | checked with contacts_get_contacts_from_list: contacts_get_contacts_from_list no longer shows the 1 sent value(s) | replays/20261220-035224.739811.contacts_remove_contact_from_list.json | 20261220T035012 |
| contacts_update_attribute | public | write | failed | yes | HTTP 400: No inputs in the body | replays/20261220-061007.693bfb.contacts_update_attribute.json | 20261220T060547 |
| contacts_update_contact | public | write | passed | yes | checked with contacts_get_contact_info: the item can still be read | replays/20261220-060901.d4261a.contacts_update_contact.json | 20261220T060547 |
| contacts_update_folder | public | write | passed | yes | checked with contacts_get_folder: the item shows the 1 new value(s) | replays/20261220-035025.aa00c0.contacts_update_folder.json | 20261220T035012 |
| contacts_update_list | public | write | passed | yes | checked with contacts_get_list: the item shows the 1 new value(s) | replays/20261220-035056.c795f0.contacts_update_list.json | 20261220T035012 |
| conversations_get_amessage | public | read | not_run | no | Couldn’t obtain a real message id; list_agent_chats required a signed-in session and failed (“not connected”). |  | 20261220T214719 |
| conversations_get_an_automated_message | public | read | not_run | no | Couldn’t obtain a real pushed/automated message id; same list_agent_chats session issue. |  | 20261220T214719 |
| coupons_get_coupon_collection | public | read | not_run | no | Couldn’t obtain a real coupon collection UUID because coupons_get_coupon_collections failed (HTTP 403). |  | 20261220T214719 |
| coupons_get_coupon_collections | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-214935.57f0c0.coupons_get_coupon_collections.json | 20261220T214719 |
| create_view | private | write | passed | yes | checked with list_visible_views: the new item (109617) is in the list list_visible_views | replays/20261220-035946.553662.create_view.json | 20261220T035835 |
| custom_objects_get_associated_records | public | read | passed | yes | HTTP 200 | replays/20261219-220202.6129b8.custom_objects_get_associated_records.json | 20261220T214719 |
| custom_objects_getrecords | public | read | passed | yes | HTTP 200 | replays/20261220-033752.3f813b.custom_objects_getrecords.json | 20261220T214719 |
| deals_create_adeal | public | write | passed | yes | checked with deals_get_adeal: the new item (***) can be read back with deals_get_adeal | replays/20261220-061156.57fddc.deals_create_adeal.json | 20261220T060547 |
| deals_delete_adeal | public | delete | passed | yes | checked with deals_get_adeal: the item is gone | replays/20261220-061205.3aa3ea.deals_delete_adeal.json | 20261220T060547 |
| deals_get_adeal | public | read | failed | yes | HTTP 404: error in getDealInfo: deal not found | replays/20261220-035817.f4e806.deals_get_adeal.json | 20261220T214719 |
| deals_get_all_deals | both | read | passed | yes | HTTP 200 | replays/20261220-215829.0293a6.deals_get_all_deals.json | 20261220T215815 |
| deals_get_all_pipelines | both | read | passed | yes | HTTP 200 | replays/20261220-215830.fb529b.deals_get_all_pipelines.json | 20261220T215815 |
| deals_get_apipeline | public | read | passed | yes | HTTP 200 | replays/20261220-033748.b43441.deals_get_apipeline.json | 20261220T214719 |
| deals_get_deal_attributes | both | read | passed | yes | HTTP 200 | replays/20261220-215831.9bce3d.deals_get_deal_attributes.json | 20261220T215815 |
| deals_get_pipeline_stages | public | read | passed | yes | HTTP 200 | replays/20261220-033854.a229df.deals_get_pipeline_stages.json | 20261220T214719 |
| deals_link_and_unlink_adeal_with_contacts_and_companies | public | write | unverified | yes | HTTP 204 | replays/20261220-061203.974e60.deals_link_and_unlink_adeal_with_contacts_and_companies.json | 20261220T060547 |
| deals_update_adeal | public | write | failed | yes | check with deals_get_adeal failed | replays/20261220-035400.837e33.deals_update_adeal.json | 20261220T035012 |
| delete_crm_attributes_id | public | delete | failed | yes | HTTP 400 | replays/20261220-061453.65d364.delete_crm_attributes_id.json | 20261220T061443 |
| delete_view_order | private | delete | passed | yes | checked with list_visible_views: the item is no longer in the list list_visible_views | replays/20261220-035948.1b0468.delete_view_order.json | 20261220T035835 |
| domains_create_domain | public | write | failed | yes | check with domains_get_domain_configuration failed | replays/20261220-061019.071663.domains_create_domain.json | 20261220T060547 |
| domains_delete_domain | public | delete | passed | yes | checked with domains_get_domain_configuration: the item is gone | replays/20261220-061524.f741b3.domains_delete_domain.json | 20261220T061443 |
| domains_get_domain_configuration | public | read | failed | yes | HTTP 404: Domain does not exist | replays/20261220-061527.c17290.domains_get_domain_configuration.json | 20261220T214719 |
| domains_get_domains | both | read | passed | yes | HTTP 200 | replays/20261220-215831.d7572e.domains_get_domains.json | 20261220T215815 |
| ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220531.57f5c2.ecommerce_get_attributed_product_sales_for_asingle_brevo_campaign_or_workflow.json | 20261220T214719 |
| ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.782e2e.ecommerce_get_attribution_metrics_for_one_or_more_brevo_campaigns_or_workflows.json | 20261220T214719 |
| ecommerce_get_categories | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215033.9a63c4.ecommerce_get_categories.json | 20261220T214719 |
| ecommerce_get_category_info | public | read | not_run | no | category list couldn’t be retrieved (blocked by the same eCommerce activation 403), so no real category id could be used. |  | 20261220T214719 |
| ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220532.9ed612.ecommerce_get_detailed_attribution_metrics_for_asingle_brevo_campaign_or_workflow.json | 20261220T214719 |
| ecommerce_get_orders | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215124.4f77d4.ecommerce_get_orders.json | 20261220T214719 |
| ecommerce_get_product_info | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| ecommerce_get_products | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215130.e61746.ecommerce_get_products.json | 20261220T214719 |
| ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215135.4bdba7.ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account.json | 20261220T214719 |
| ecommerce_get_wishlists | public | read | failed | yes | HTTP 400 | replays/20261220-215141.57bd2a.ecommerce_get_wishlists.json | 20261220T214719 |
| email_campaigns_create_email_campaign | public | write | passed | yes | checked with email_campaigns_get_email_campaign: the new item (11) can be read back with email_campaigns_get_email_campaign | replays/20261220-214638.daeb04.email_campaigns_create_email_campaign.json | 20261220T214612 |
| email_campaigns_delete_email_campaign | public | delete | passed | yes | checked with email_campaigns_get_email_campaign: the item is gone | replays/20261220-214643.16abb9.email_campaigns_delete_email_campaign.json | 20261220T214612 |
| email_campaigns_get_ab_test_campaign_result | public | read | failed | yes | HTTP 400: Campaign is not an A/B test campaign | replays/20261219-220619.0579df.email_campaigns_get_ab_test_campaign_result.json | 20261220T214719 |
| email_campaigns_get_email_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-220618.5765b3.email_campaigns_get_email_campaign.json | 20261220T214719 |
| email_campaigns_get_email_campaigns | both | read | passed | yes | HTTP 200 | replays/20261220-215832.d5a86d.email_campaigns_get_email_campaigns.json | 20261220T215815 |
| email_campaigns_get_shared_template_url | public | read | passed | yes | HTTP 200 | replays/20261219-220618.226ddd.email_campaigns_get_shared_template_url.json | 20261220T214719 |
| email_campaigns_update_email_campaign | public | write | passed | yes | checked with email_campaigns_get_email_campaign: the item shows the 1 new value(s) | replays/20261220-214641.f0c98f.email_campaigns_update_email_campaign.json | 20261220T214612 |
| email_editor_convert_html | public | write | failed | yes | HTTP 422: the HTML could not be converted to a drag-and-drop design | replays/20261220-061319.9a71e2.email_editor_convert_html.json | 20261220T060547 |
| event_get_events | public | read | passed | yes | HTTP 200 | replays/20261220-215152.d07a0e.event_get_events.json | 20261220T214719 |
| external_feeds_create_external_feed | public | write | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-060638.3fd868.external_feeds_create_external_feed.json | 20261220T060547 |
| external_feeds_get_all_external_feeds | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215231.24f589.external_feeds_get_all_external_feeds.json | 20261220T214719 |
| external_feeds_get_external_feed_by_uuid | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| files_download_afile | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| files_get_all_files | public | read | passed | yes | HTTP 200 | replays/20261220-215233.39ad29.files_get_all_files.json | 20261220T214719 |
| files_get_file_details | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| get_account_analytics_info | private | read | passed | yes | HTTP 200 | replays/20261220-231021.64d01d.get_account_analytics_info.json | 20261220T231006 |
| get_account_apps_information | private | read | passed | yes | HTTP 200 | replays/20261220-231023.59a48c.get_account_apps_information.json | 20261220T231006 |
| get_account_details | private | read | failed | yes | HTTP 404 | replays/20261220-231024.8118aa.get_account_details.json | 20261220T231006 |
| get_account_files | private | read | failed | yes | HTTP 404 | replays/20261220-231027.25890b.get_account_files.json | 20261220T231006 |
| get_account_information | private | read | passed | yes | HTTP 200 | replays/20261220-231029.06798b.get_account_information.json | 20261220T231006 |
| get_account_permissions | private | read | passed | yes | HTTP 200 | replays/20261220-231541.58b895.get_account_permissions.json | 20261220T231006 |
| get_account_settings_account_management_backend | private | read | passed | yes | HTTP 200 | replays/20261220-231034.ff537b.get_account_settings_account_management_backend.json | 20261220T231006 |
| get_agent_organization | private | read | passed | yes | HTTP 200 | replays/20261220-231036.14b3c8.get_agent_organization.json | 20261220T231006 |
| get_ai_assistant_organization_info | private | read | passed | yes | HTTP 200 | replays/20261220-231037.dcbf56.get_ai_assistant_organization_info.json | 20261220T231006 |
| get_auth_info | private | read | passed | yes | HTTP 200 | replays/20261220-231016.1e0955.get_auth_info.json | 20261220T231006 |
| get_automation_catalog | public | read | passed | yes | HTTP 200 | replays/20261220-215236.ab8a11.get_automation_catalog.json | 20261220T214719 |
| get_automation_step_schema | public | read | passed | yes | HTTP 200 | replays/20261220-215239.ffbc17.get_automation_step_schema.json | 20261220T214719 |
| get_categories | private | read | passed | yes | HTTP 200 | replays/20261220-231056.5e46c0.get_categories.json | 20261220T231006 |
| get_client_info | private | read | passed | yes | HTTP 200 | replays/20261220-231540.ef3de2.get_client_info.json | 20261220T231006 |
| get_consent_groups_status | private | read | passed | yes | HTTP 200 | replays/20261220-231058.415ac2.get_consent_groups_status.json | 20261220T231006 |
| get_contact_association_paths | private | read | passed | yes | HTTP 200 | replays/20261220-231059.10954e.get_contact_association_paths.json | 20261220T231006 |
| get_contacts_settings | private | read | passed | yes | HTTP 200 | replays/20261220-231101.a6df63.get_contacts_settings.json | 20261220T231006 |
| get_conversion_goals_config | private | read | passed | yes | HTTP 200 | replays/20261220-231103.34e634.get_conversion_goals_config.json | 20261220T231006 |
| get_credit_and_plan_info | private | read | passed | yes | HTTP 200 | replays/20261220-231543.299db6.get_credit_and_plan_info.json | 20261220T231006 |
| get_crm_account_settings | private | read | passed | yes | HTTP 200 | replays/20261220-231109.28197f.get_crm_account_settings.json | 20261220T231006 |
| get_custom_objects_plan | private | read | passed | yes | HTTP 200 | replays/20261220-231544.b56a5a.get_custom_objects_plan.json | 20261220T231006 |
| get_custom_objects_schema | private | read | passed | yes | HTTP 200 | replays/20261220-231112.940b00.get_custom_objects_schema.json | 20261220T231006 |
| get_ecommerce_onboarding_info | private | read | passed | yes | HTTP 200 | replays/20261220-231141.bbf355.get_ecommerce_onboarding_info.json | 20261220T231006 |
| get_email_campaign_config | private | read | passed | yes | HTTP 200 | replays/20261220-231142.53d755.get_email_campaign_config.json | 20261220T231006 |
| get_expert_users | private | read | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261220-231143.67b765.get_expert_users.json | 20261220T231006 |
| get_folder_details | private | read | failed | yes | HTTP 400: invalid service: contacts | replays/20261220-231135.088c07.get_folder_details.json | 20261220T231006 |
| get_forms | private | read | passed | yes | HTTP 200 | replays/20261220-231138.e5e6c2.get_forms.json | 20261220T231006 |
| get_forms_account_info | private | read | passed | yes | HTTP 200 | replays/20261220-231143.63aa57.get_forms_account_info.json | 20261220T231006 |
| get_invitation_limit | private | read | passed | yes | HTTP 200 | replays/20261220-231543.b30e44.get_invitation_limit.json | 20261220T231006 |
| get_loyalty_programs | private | read | passed | yes | HTTP 200 | replays/20261220-231145.7c0665.get_loyalty_programs.json | 20261220T231006 |
| get_organization_config | private | read | passed | yes | HTTP 200 | replays/20261220-231146.733d0f.get_organization_config.json | 20261220T231006 |
| get_organization_currency | private | read | passed | yes | HTTP 200 | replays/20261220-231147.51c4e2.get_organization_currency.json | 20261220T231006 |
| get_organization_currency_2 | private | read | passed | yes | HTTP 200 | replays/20261220-231232.82db9e.get_organization_currency_2.json | 20261220T231006 |
| get_organization_info | private | read | passed | yes | HTTP 200 | replays/20261220-231232.cfceee.get_organization_info.json | 20261220T231006 |
| get_paginated_segment_count | private | read | not_run | no | invalid_input: “request body type text/plain is not supported yet” |  | 20261220T231006 |
| get_plan_info | private | read | passed | yes | HTTP 200 | replays/20261220-231542.31f75c.get_plan_info.json | 20261220T231006 |
| get_plan_manager_info | private | read | passed | yes | HTTP 200 | replays/20261220-231234.5c3330.get_plan_manager_info.json | 20261220T231006 |
| get_profile_information | private | read | passed | yes | HTTP 200 | replays/20261220-231235.6f17fe.get_profile_information.json | 20261220T231006 |
| get_segment_count | private | read | not_run | no | invalid_input: “request body type text/plain is not supported yet” |  | 20261220T231006 |
| get_segment_properties | private | read | passed | yes | HTTP 200 | replays/20261220-231235.01c291.get_segment_properties.json | 20261220T231006 |
| get_segment_settings | private | read | passed | yes | HTTP 200 | replays/20261220-231236.a174eb.get_segment_settings.json | 20261220T231006 |
| get_sender_validation_status | private | read | passed | yes | HTTP 200 | replays/20261220-231237.06b843.get_sender_validation_status.json | 20261220T231006 |
| get_sms_client_status | private | read | passed | yes | HTTP 200 | replays/20261220-231303.92268a.get_sms_client_status.json | 20261220T231006 |
| get_smstemplates | public | read | passed | yes | HTTP 200 | replays/20261220-215240.2a4e1e.get_smstemplates.json | 20261220T214719 |
| get_smtp_credentials | private | read | passed | yes | HTTP 200 | replays/20261220-231304.3f90f2.get_smtp_credentials.json | 20261220T231006 |
| get_smtp_keys | private | read | passed | yes | HTTP 200 | replays/20261220-231304.c27a32.get_smtp_keys.json | 20261220T231006 |
| get_ticketing_user_info | private | read | passed | yes | HTTP 200 | replays/20261220-231305.047329.get_ticketing_user_info.json | 20261220T231006 |
| get_two_factor_authentication_setup | private | read | passed | yes | HTTP 200 | replays/20261220-231306.de2ab2.get_two_factor_authentication_setup.json | 20261220T231006 |
| get_unified_segment_events | private | read | passed | yes | HTTP 200 | replays/20261220-231307.1ff8bb.get_unified_segment_events.json | 20261220T231006 |
| get_user_info_transactional_app_backend | private | read | passed | yes | HTTP 200 | replays/20261220-231307.745982.get_user_info_transactional_app_backend.json | 20261220T231006 |
| get_user_permissions | private | read | passed | yes | HTTP 200 | replays/20261220-231308.e8fea2.get_user_permissions.json | 20261220T231006 |
| get_user_privileges | private | read | passed | yes | HTTP 200 | replays/20261220-231309.25cdb5.get_user_privileges.json | 20261220T231006 |
| get_utm_settings | private | read | passed | yes | HTTP 200 | replays/20261220-231310.de48c8.get_utm_settings.json | 20261220T231006 |
| get_validation_info | private | read | passed | yes | HTTP 200 | replays/20261220-231321.5f65aa.get_validation_info.json | 20261220T231006 |
| get_whatsapp_account_info | private | read | passed | yes | HTTP 200 | replays/20261220-231325.410fcf.get_whatsapp_account_info.json | 20261220T231006 |
| inbound_parsing_get_inbound_email_attachment | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| inbound_parsing_get_inbound_email_events | public | read | passed | yes | HTTP 200 | replays/20261220-215242.2676f0.inbound_parsing_get_inbound_email_events.json | 20261220T214719 |
| inbound_parsing_get_inbound_email_events_by_uuid | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| list_active_senders | private | read | passed | yes | HTTP 200 | replays/20261220-231327.0a36c4.list_active_senders.json | 20261220T231006 |
| list_agent_chats | private | read | passed | yes | HTTP 200 | replays/20261220-231329.1420c1.list_agent_chats.json | 20261220T231006 |
| list_ai_agents_settings | private | read | passed | yes | HTTP 200 | replays/20261220-231330.f898cd.list_ai_agents_settings.json | 20261220T231006 |
| list_all_contact_owners | private | read | passed | yes | HTTP 200 | replays/20261220-231332.2a6f31.list_all_contact_owners.json | 20261220T231006 |
| list_attribute_group_views | private | read | passed | yes | HTTP 200 | replays/20261220-231343.eba02e.list_attribute_group_views.json | 20261220T231006 |
| list_attribute_rules | private | read | failed | yes | HTTP 400: get request data: object type is not valid | replays/20261220-231344.fa6354.list_attribute_rules.json | 20261220T231006 |
| list_contact_attributes_contacts_api_v2 | private | read | passed | yes | HTTP 200 | replays/20261220-231348.8c106f.list_contact_attributes_contacts_api_v2.json | 20261220T231006 |
| list_contact_folders | private | read | passed | yes | HTTP 200 | replays/20261220-231532.d36797.list_contact_folders.json | 20261220T231006 |
| list_contact_settings_attributes | private | read | passed | yes | HTTP 200 | replays/20261220-231405.45cc66.list_contact_settings_attributes.json | 20261220T231006 |
| list_crm_accounts | private | read | passed | yes | HTTP 200 | replays/20261220-231406.5869e2.list_crm_accounts.json | 20261220T231006 |
| list_crm_attributes | private | read | passed | yes | HTTP 200 | replays/20261220-231408.67ffda.list_crm_attributes.json | 20261220T231006 |
| list_email_templates | private | read | passed | yes | HTTP 200 | replays/20261220-231414.bfe580.list_email_templates.json | 20261220T231006 |
| list_event_dates | private | read | passed | yes | HTTP 200 | replays/20261220-231416.2b6c76.list_event_dates.json | 20261220T231006 |
| list_events | private | read | passed | yes | HTTP 200 | replays/20261220-231419.46e184.list_events.json | 20261220T231006 |
| list_hidden_views | private | read | passed | yes | HTTP 200 | replays/20261220-231421.34cd6b.list_hidden_views.json | 20261220T231006 |
| list_lists_and_segments | private | read | passed | yes | HTTP 200 | replays/20261220-231423.bd1275.list_lists_and_segments.json | 20261220T231006 |
| list_pipeline_templates | private | read | passed | yes | HTTP 200 | replays/20261220-231425.743ac9.list_pipeline_templates.json | 20261220T231006 |
| list_profile_forms | private | read | passed | yes | HTTP 200 | replays/20261220-231426.3b2749.list_profile_forms.json | 20261220T231006 |
| list_segments | private | read | passed | yes | HTTP 200 | replays/20261220-231443.aa571a.list_segments.json | 20261220T231006 |
| list_tags | private | read | passed | yes | HTTP 200 | replays/20261220-231444.f354bc.list_tags.json | 20261220T231006 |
| list_visible_views | private | read | passed | yes | HTTP 200 | replays/20261220-231446.8dbee9.list_visible_views.json | 20261220T231006 |
| log_email_activity | private | read | passed | yes | HTTP 201 | replays/20261220-231448.7d58a1.log_email_activity.json | 20261220T231006 |
| master_account_get_agroup_details | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| master_account_get_corporate_invited_users_list | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215303.22f947.master_account_get_corporate_invited_users_list.json | 20261220T214719 |
| master_account_get_corporate_user_permission | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261219-220709.4ff69f.master_account_get_corporate_user_permission.json | 20261220T214719 |
| master_account_get_sub_account_api_key | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| master_account_get_sub_account_details | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| master_account_get_sub_account_groups | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215302.013743.master_account_get_sub_account_groups.json | 20261220T214719 |
| master_account_get_the_details_of_requested_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215304.a7baa3.master_account_get_the_details_of_requested_master_account.json | 20261220T214719 |
| master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215304.ed194b.master_account_get_the_list_of_all_the_sub_accounts_of_the_master_account.json | 20261220T214719 |
| master_account_list_of_all_ips | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215305.42915e.master_account_list_of_all_ips.json | 20261220T214719 |
| master_account_list_sub_account_api_keys | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| notes_create_anote | public | write | passed | yes | checked with notes_get_anote: the new item (***) can be read back with notes_get_anote | replays/20261220-035444.0bbc4c.notes_create_anote.json | 20261220T035012 |
| notes_delete_anote | public | delete | passed | yes | checked with notes_get_anote: the item is gone | replays/20261220-035448.646082.notes_delete_anote.json | 20261220T035012 |
| notes_get_all_notes | public | read | passed | yes | HTTP 200 | replays/20261220-215325.972236.notes_get_all_notes.json | 20261220T214719 |
| notes_get_anote | public | read | passed | yes | HTTP 200 | replays/20261219-220802.a99bb1.notes_get_anote.json | 20261220T214719 |
| notes_update_anote | public | write | passed | yes | checked with notes_get_anote: the item shows the 1 new value(s) | replays/20261220-035446.425402.notes_update_anote.json | 20261220T035012 |
| payments_get_payment_request | public | read | not_run | no | no catalog action available to list payment request IDs; cannot obtain a real {id} |  | 20261220T214719 |
| process_get_process | public | read | passed | yes | HTTP 200 | replays/20261220-215345.f19c98.process_get_process.json | 20261220T214719 |
| process_get_processes | public | read | passed | yes | HTTP 200 | replays/20261220-215343.525192.process_get_processes.json | 20261220T214719 |
| program_create_new_lp | public | write | failed | yes | the product refused the credential (HTTP 401): check that it is valid and not expired | replays/20261219-215925.c9fa6c.program_create_new_lp.json | 20261219T215346 |
| program_get_loyalty_program_info | public | read | not_run | no | program_get_lplist returned no loyalty programs (no {pid} to use) |  | 20261220T214719 |
| program_get_lplist | public | read | passed | yes | HTTP 200 | replays/20261220-222647.0df28e.program_get_lplist.json | 20261220T214719 |
| program_get_parameter_subscription_info | public | read | not_run | no | no loyalty program {pid} available (from program_get_lplist items: []) |  | 20261220T214719 |
| reward_get_code_count | public | read | not_run | no | no loyalty program {pid} / code pool {cpid} available (program_get_lplist returned []) |  | 20261220T214719 |
| reward_get_reward_information | public | read | not_run | no | no loyalty program {pid} / reward {rid} available (program_get_lplist returned []) |  | 20261220T214719 |
| reward_get_reward_page_api | public | read | not_run | no | no loyalty programs found (needed {pid}) |  | 20261220T214719 |
| reward_get_voucher_for_acontact | public | read | not_run | no | no loyalty programs found (needed {pid}), so voucher lookup couldn’t be done |  | 20261220T214719 |
| search_segment_query_results | private | read | not_run | no | invalid_input: “request body type text/plain is not supported yet” |  | 20261220T231006 |
| segments_get_segment | public | read | not_run | no | segments_list_segments returned 0 segments (needed {segmentId}) |  | 20261220T214719 |
| segments_list_segment_folders | both | read | passed | yes | HTTP 200 | replays/20261220-215843.bb829e.segments_list_segment_folders.json | 20261220T215815 |
| segments_list_segments | public | read | passed | yes | HTTP 200 | replays/20261220-231223.6e1d3d.segments_list_segments.json | 20261220T214719 |
| senders_create_sender | public | write | failed | yes | HTTP 400: Your DMARC policy requires your domain to be authenticated before creating a sender with this domain. Authenticate domain and then create a sender. | replays/20261220-061043.f3f149.senders_create_sender.json | 20261220T060547 |
| senders_get_ips | public | read | passed | yes | HTTP 200 | replays/20261220-231222.b754e6.senders_get_ips.json | 20261220T214719 |
| senders_get_ips_from_sender | public | read | passed | yes | HTTP 200 | replays/20261220-215427.c2cb1f.senders_get_ips_from_sender.json | 20261220T214719 |
| senders_get_senders | public | read | passed | yes | HTTP 200 | replays/20261220-231222.15a736.senders_get_senders.json | 20261220T214719 |
| sms_campaigns_create_sms_campaign | public | write | passed | yes | checked with sms_campaigns_get_sms_campaign: the new item (8) can be read back with sms_campaigns_get_sms_campaign | replays/20261220-214149.2c40b1.sms_campaigns_create_sms_campaign.json | 20261220T213954 |
| sms_campaigns_delete_sms_campaign | public | delete | passed | yes | checked with sms_campaigns_get_sms_campaign: the item is gone | replays/20261220-214154.2bd150.sms_campaigns_delete_sms_campaign.json | 20261220T213954 |
| sms_campaigns_get_sms_campaign | public | read | passed | yes | HTTP 200 | replays/20261219-221244.488ab8.sms_campaigns_get_sms_campaign.json | 20261220T214719 |
| sms_campaigns_get_sms_campaigns | public | read | passed | yes | HTTP 200 | replays/20261220-215423.77b9f2.sms_campaigns_get_sms_campaigns.json | 20261220T214719 |
| sms_campaigns_update_sms_campaign | public | write | passed | yes | checked with sms_campaigns_get_sms_campaign: the item shows the 1 new value(s) | replays/20261220-214152.117efe.sms_campaigns_update_sms_campaign.json | 20261220T213954 |
| tasks_create_atask | public | write | passed | yes | checked with tasks_get_atask: the new item (***) can be read back with tasks_get_atask | replays/20261220-035516.4f07b6.tasks_create_atask.json | 20261220T035012 |
| tasks_delete_atask | public | delete | passed | yes | checked with tasks_get_atask: the item is gone | replays/20261220-035520.85fefd.tasks_delete_atask.json | 20261220T035012 |
| tasks_get_all_task_types | both | read | passed | yes | HTTP 200 | replays/20261220-215844.b9297f.tasks_get_all_task_types.json | 20261220T215815 |
| tasks_get_all_tasks | public | read | passed | yes | HTTP 200 | replays/20261220-215510.084a87.tasks_get_all_tasks.json | 20261220T214719 |
| tasks_get_atask | public | read | failed | yes | HTTP 404: get tasks: task not found | replays/20261219-221327.c4d1d1.tasks_get_atask.json | 20261220T214719 |
| tasks_update_atask | public | write | passed | yes | checked with tasks_get_atask: the item shows the 1 new value(s) | replays/20261220-035518.7e5ef8.tasks_update_atask.json | 20261220T035012 |
| tier_get_list_of_tier_groups | public | read | not_run | no | program_get_lplist returned no loyalty programs (missing pid) |  | 20261220T214719 |
| tier_get_loyalty_program_tier | public | read | not_run | no | program_get_lplist returned no loyalty programs (missing pid) |  | 20261220T214719 |
| tier_get_tier_group | public | read | not_run | no | no loyalty programs (missing pid), so no gid could be obtained |  | 20261220T214719 |
| transactional_emails_block_new_domain | public | write | unverified | yes | HTTP 201 | replays/20261220-214208.14d988.transactional_emails_block_new_domain.json | 20261220T213954 |
| transactional_emails_create_smtp_template | public | write | passed | yes | checked with transactional_emails_get_smtp_template: the new item (9) can be read back with transactional_emails_get_smtp_template | replays/20261220-214459.c90a70.transactional_emails_create_smtp_template.json | 20261220T214340 |
| transactional_emails_delete_blocked_domain | public | delete | unverified | yes | HTTP 204 | replays/20261220-214211.81724f.transactional_emails_delete_blocked_domain.json | 20261220T213954 |
| transactional_emails_delete_smtp_template | public | delete | passed | yes | checked with transactional_emails_get_smtp_template: the item is gone | replays/20261220-214456.4ab17a.transactional_emails_delete_smtp_template.json | 20261220T214340 |
| transactional_emails_get_aggregated_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261220-215514.029676.transactional_emails_get_aggregated_smtp_report.json | 20261220T214719 |
| transactional_emails_get_blocked_domains | public | read | passed | yes | HTTP 200 | replays/20261220-215516.399671.transactional_emails_get_blocked_domains.json | 20261220T214719 |
| transactional_emails_get_email_event_report | public | read | passed | yes | HTTP 200 | replays/20261220-215638.a436cb.transactional_emails_get_email_event_report.json | 20261220T214719 |
| transactional_emails_get_scheduled_email_by_id | public | read | not_run | no | no real batchId/messageId could be retrieved to use as {identifier} |  | 20261220T214719 |
| transactional_emails_get_smtp_report | public | read | passed | yes | HTTP 200 | replays/20261220-215533.655f73.transactional_emails_get_smtp_report.json | 20261220T214719 |
| transactional_emails_get_smtp_template | public | read | passed | yes | HTTP 200 | replays/20261220-215536.d044d4.transactional_emails_get_smtp_template.json | 20261220T214719 |
| transactional_emails_get_smtp_templates | public | read | passed | yes | HTTP 200 | replays/20261220-215617.805d43.transactional_emails_get_smtp_templates.json | 20261220T214719 |
| transactional_emails_get_transac_blocked_contacts | public | read | passed | yes | HTTP 200 | replays/20261220-215619.bc0865.transactional_emails_get_transac_blocked_contacts.json | 20261220T214719 |
| transactional_emails_get_transac_email_content | public | read | not_run | no | missing required uuid (transactional emails listing/event endpoints returned empty {}) |  | 20261220T214719 |
| transactional_emails_get_transac_emails_list | public | read | failed | yes | HTTP 400: Please pass atleast one of the following filters: email, messageId, templateId | replays/20261220-215930.121425.transactional_emails_get_transac_emails_list.json | 20261220T215912 |
| transactional_emails_post_preview_smtp_email_templates | public | write | failed | yes | HTTP 400: Contact not found | replays/20261220-214044.2efddb.transactional_emails_post_preview_smtp_email_templates.json | 20261220T213954 |
| transactional_emails_update_smtp_template | public | write | passed | yes | checked with transactional_emails_get_smtp_template: the item shows the 2 new value(s) | replays/20261220-214502.2bc1e3.transactional_emails_update_smtp_template.json | 20261220T214340 |
| transactional_sms_get_sms_events | public | read | passed | yes | HTTP 200 | replays/20261220-215643.f71e7c.transactional_sms_get_sms_events.json | 20261220T214719 |
| transactional_sms_get_transac_aggregated_sms_report | public | read | passed | yes | HTTP 200 | replays/20261220-215646.6cb188.transactional_sms_get_transac_aggregated_sms_report.json | 20261220T214719 |
| transactional_sms_get_transac_sms_report | public | read | passed | yes | HTTP 200 | replays/20261220-215649.e717fb.transactional_sms_get_transac_sms_report.json | 20261220T214719 |
| transactional_whats_app_get_whatsapp_event_report | public | read | passed | yes | HTTP 200 | replays/20261220-215651.85629d.transactional_whats_app_get_whatsapp_event_report.json | 20261220T214719 |
| update_apple_mpp_setting | private | write | unverified | yes | HTTP 204 | replays/20261220-035916.5fa9a3.update_apple_mpp_setting.json | 20261220T035835 |
| update_batch_contacts | public | write | unverified | yes | HTTP 204 | replays/20261220-060938.9c5312.update_batch_contacts.json | 20261220T060547 |
| update_contacts_by_bulk_action | private | write | passed | yes | checked with contacts_get_contact_info: the item is gone | replays/20261220-231115.0b50e2.update_contacts_by_bulk_action.json |  |
| update_utm_settings | private | write | passed | yes | checked with get_utm_settings: the item shows the 1 new value(s) | replays/20261220-035847.fdb46f.update_utm_settings.json | 20261220T035835 |
| user_get_custom_role | public | read | not_run | no | couldn’t get a real roleId because custom roles are unavailable for this account (403) |  | 20261220T214719 |
| user_get_custom_roles | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215653.7947a3.user_get_custom_roles.json | 20261220T214719 |
| user_get_invited_users_list | both | read | passed | yes | HTTP 200 | replays/20261220-215844.d181d5.user_get_invited_users_list.json | 20261220T215815 |
| user_get_user_permission | public | read | failed | yes | HTTP 400 | replays/20261220-215801.26592d.user_get_user_permission.json | 20261220T214719 |
| validate_workflow | public | write | unverified | yes | HTTP 200 | replays/20261220-061309.2cd078.validate_workflow.json | 20261220T060547 |
| wallet_get_wallet_pass_install_url | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| webhooks_create_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the new item (2747841) can be read back with webhooks_get_webhook | replays/20261220-035540.59eb32.webhooks_create_webhook.json | 20261220T035012 |
| webhooks_delete_webhook | public | delete | passed | yes | checked with webhooks_get_webhook: the item is gone | replays/20261220-035545.147ce6.webhooks_delete_webhook.json | 20261220T035012 |
| webhooks_get_webhook | public | read | passed | yes | HTTP 200 | replays/20261219-221115.0004ce.webhooks_get_webhook.json | 20261220T214719 |
| webhooks_get_webhooks | public | read | failed | yes | HTTP 400: Webhook record does not exist | replays/20261220-215730.1a15a1.webhooks_get_webhooks.json | 20261220T214719 |
| webhooks_update_webhook | public | write | passed | yes | checked with webhooks_get_webhook: the item shows the 3 new value(s) | replays/20261220-035543.af265b.webhooks_update_webhook.json | 20261220T035012 |
| whats_app_campaigns_get_whats_app_campaign | public | read | not_run | no | the agent did not run it |  | 20261220T214719 |
| whats_app_campaigns_get_whats_app_campaigns | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215804.d3c5c1.whats_app_campaigns_get_whats_app_campaigns.json | 20261220T214719 |
| whats_app_campaigns_get_whats_app_config | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215802.a23b8f.whats_app_campaigns_get_whats_app_config.json | 20261220T214719 |
| whats_app_campaigns_get_whats_app_templates | public | read | failed | yes | the product refused the credential (HTTP 403): check that it is valid and not expired | replays/20261220-215806.674152.whats_app_campaigns_get_whats_app_templates.json | 20261220T214719 |
