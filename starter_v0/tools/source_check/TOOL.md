---
name: source_check
track: team
kind: local_quality_check
requires_env: []
inputs: [items, min_sources]
outputs: [source_count, domains, warnings]
side_effect: false
---
# source_check

Checks already-collected research items for basic source diversity and missing fields.
It does not fetch new data and should only be used when the user asks to audit,
verify, or check the quality/diversity of gathered sources.
