[ohip_polling://<name>]
account = Account to use for this input.
ext_system_code = External system code configured for POLLING in OPERA Cloud. Never reuse the streaming code (events would arrive out of sequence).
hotel_ids = Comma-separated OPERA hotel IDs to poll (x-hotelId). One call series per hotel.
http_method = HTTP method for FetchBusinessEvents. Check the int.json specification for your OPERA Cloud version. (Default: GET)
index = (Default: default)
interval = Time interval of the data input, in seconds. (Default: 60)
max_requests_per_minute = Client-side throttle per gateway. Oracle documents a maximum of 300 requests/minute for fetchBusinessEvents. (Default: 250)
