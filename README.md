Hotel PMS Add-on for Splunk (TA-hotel-pms-for-splunk) 1.2.0

**Download:** [TA-hotel-pms-for-splunk-1.2.0.tgz](https://github.com/zmour/TA-hotel-pms-for-splunk/releases/latest)
One add-on for hotel PMS: Oracle OPERA Cloud and OPERA 5 today; Mews, Cloudbeds,
apaleo, protel and others planned. Community add-on, not affiliated with the PMS vendors.
Author: Ali Zemour - support: ali.zemour@gmail.com
License: Apache License 2.0

WHAT IT DOES
Collects and normalizes hotel PMS activity for security, fraud and PCI DSS use
cases. Each PMS has its own input type and account type. Field names follow the
Hospitality data model (included in the app Hotel PMS Fraud & PCI Audit for Splunk) and the
CIM Authentication and Change models. Every event carries pms_vendor
(oracle_opera_cloud, oracle_opera5...) so the app can filter by PMS.

SOURCES AND SOURCETYPES
- OPERA Cloud: OHIP Business Events, Polling API (modular input "ohip_polling")
  sourcetype oracle:operacloud:businessevent
- OPERA 5 (on-premises): User Activity Log through Splunk DB Connect
  sourcetype oracle:opera5:useractivity  (SQL template: README/dbconnect/)
- Add-on collection health: sourcetype hospitality:addon:health

INSTALLATION
- OPERA Cloud: install on a heavy forwarder or on Splunk Cloud (inputs data
  manager / IDM or Victoria search head), plus search heads.
- OPERA 5: install on the DB Connect heavy forwarder and on search heads.
- Create the index of your choice and set the macro hospitality_index in
  the app hotel_pms_fraud_for_splunk to point to it.

OPERA CLOUD (OHIP) CONFIGURATION
1. In the OHIP Developer Portal, note gateway URL, clientId, clientSecret,
   EnterpriseID, Scope and your application key.
2. In OPERA Cloud, create an external system code DEDICATED to polling and
   configure its business events. Never reuse the code of a streaming
   integration: Oracle states events would arrive out of sequence.
3. Add-on > Configuration > Oracle OPERA Cloud (OHIP): add the account (secrets are
   stored encrypted in storage/passwords).
4. Add-on > Inputs: create an "Oracle OPERA Cloud - OHIP Business Events
   (Polling)" input with the
   external system code and hotel IDs.
Limits respected: 20 events per call, at most 300 requests per minute per
gateway (default throttle 250). The OHIP Streaming API is not used: OHIP
accepts a single consumer per stream and the add-on must never compete with
a production integration.

OPERA 5 CONFIGURATION
Map the placeholders of README/dbconnect/opera5_user_activity.sql on a test
instance, then create a DB Connect rising-column input with sourcetype
oracle:opera5:useractivity.

EVENT MAPPING (lookups/hosp_opera_event_map.csv)
Maps vendor event names to hotel_action, object_category and CIM action.
Rows marked verified=false are placeholders: edit them (copy the lookup to
local/ or use the Lookup Editor) with the real names from your environment.
lookups/hosp_opera_users.csv resolves the OHIP publisherId to a user login.

LIMITATIONS
- OHIP Business Events are not documented to contain logins or card-number
  views; detections that need them work only on OPERA 5 data.
- createdDateTime has no timezone in Oracle's examples: interpreted as UTC.
- The OHIP acknowledgement semantics are not documented on the pages used;
  the add-on de-duplicates by businessEventId on the client side.
- Detail element names used to extract amount, rate code, payment method and
  card last 4 digits are not documented by Oracle and may need adjusting in
  local/props.conf.

PRIVACY
No full card number is ever extracted. A SEDCMD masks 13-19 digit sequences
in OPERA 5 events at parsing time.

Release notes
-------------
1.2.0
- New icon and logo.
- Proxy: if the proxy settings cannot be read, the collection now stops and logs the error instead of silently going out without the proxy.

## License

Apache-2.0. Bundled libraries keep their own license.
