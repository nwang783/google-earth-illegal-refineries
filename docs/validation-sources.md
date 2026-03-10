# Validation Sources

This MVP repo ships with a small placeholder validation catalog in `data/validation/known_sites.geojson`.

## Included tiers

- `tier_1`: public-report-derived hydrocarbon disturbance references used as starter anchors for demo tuning.
- `tier_2`: analyst-reviewed suspicious clearings or river-adjacent industrial signatures used to exercise the demo pipeline.
- `tier_3`: negative controls or non-target infrastructure for qualitative comparison during review.

## Important note

The current catalog is intentionally lightweight and demo-oriented. Before using this project for any external claim-making or operational workflow, replace the placeholder entries with a properly sourced ledger that includes:

- source URL or publication identifier
- capture or report date
- georeferencing method
- confidence level and caveats
- reviewer initials or provenance notes
