-- Oracle OPERA Add-on - OPERA 5 User Activity Log template for Splunk DB Connect
--
-- UNVERIFIED: Oracle does not publish the table and column names behind the
-- OPERA 5 User Activity Log (docs/API_FACTS.md section 2.1, item U1).
-- Replace every <<PLACEHOLDER>> after mapping the schema on a TEST instance.
-- Do not run this against production before a DBA has reviewed it.
--
-- DB Connect input settings:
--   Mode: Rising column        Rising column: event_id
--   Sourcetype: oracle:opera5:useractivity
--   Timestamp column: event_time
--   Execution frequency: 300 seconds or more (avoid load on the PMS database)
--
-- The aliases below are the contract with props.conf. Keep them unchanged.

SELECT
    ual.<<ACTIVITY_ID_COLUMN>>            AS event_id,
    ual.<<ACTIVITY_DATETIME_COLUMN>>      AS event_time,
    ual.<<USER_COLUMN>>                   AS "user",
    ual.<<WORKSTATION_COLUMN>>            AS workstation,
    ual.<<RESORT_COLUMN>>                 AS property_code,
    ual.<<ACTION_TYPE_COLUMN>>            AS pms_event_name,
    ual.<<ACTION_DESCRIPTION_COLUMN>>     AS description,
    ual.<<RESERVATION_ID_COLUMN>>         AS reservation_id,
    <<FOLIO_ID_EXPRESSION>>               AS folio_id,
    <<AMOUNT_EXPRESSION>>                 AS amount,
    <<PAYMENT_METHOD_EXPRESSION>>         AS payment_method,
    -- Only the last 4 digits. Never select a full card number.
    SUBSTR(<<MASKED_CARD_EXPRESSION>>, -4) AS card_token_last4,
    <<RATE_CODE_EXPRESSION>>              AS rate_code,
    <<RATE_AMOUNT_EXPRESSION>>            AS rate_amount,
    <<AUTHORIZATION_EXPRESSION>>          AS authorization_id,
    <<TARGET_USER_EXPRESSION>>            AS target_user
FROM <<OPERA_SCHEMA>>.<<USER_ACTIVITY_TABLE>> ual
WHERE ual.<<ACTIVITY_ID_COLUMN>> > ?
ORDER BY ual.<<ACTIVITY_ID_COLUMN>> ASC
