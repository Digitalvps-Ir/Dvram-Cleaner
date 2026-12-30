# Optional X28 upload counters

Use --network before --reader when starting a new tracker CSV. Repeat the option when resuming that CSV. Without it the original schema and remote query are unchanged. The two optional columns are ccmni1 tx_bytes and tx_dropped. Missing counters stay empty. Feed samples.csv to DvScope 0.2.0 on the workstation. An interval average can hide short bursts. The local interface drop counter is not an end-to-end packet loss measurement.
