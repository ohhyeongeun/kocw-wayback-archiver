# Rattle Formal Verification Pilot (`kocw-wayback-archiver`)

> **Disclaimer:** Uncompiled experimental stub following `anthropics/rattle` research-preview syntax.

## Verified Invariant Targets
- **Politeness Floor (`clamped_delay_ms`)**: Never drops below `min_delay_ms` and caps exponential backoff at `max_delay_ms`.
- **Retry Safety (`should_retry_http`)**: Only retries transient `429` and `5xx` errors while `attempt < max_attempts`.
