# Mining Validation Sources

This MVP repo ships with a separate placeholder mining validation catalog in `data/validation/mining_sites.geojson`.

## Included tiers

- `tier_1`: likely or documented alluvial mining references used as starter anchors for tuning mine-mode scoring.
- `tier_2`: analyst-reviewed disturbance candidates that show combinations of clearing, bare soil, ponding, or sediment signals.
- `tier_3`: negative controls such as oxbow lakes, fish ponds, or other non-target water features.

## Important note

This catalog is intentionally lightweight and demo-oriented. Before using mine-mode outputs for any external claim-making or operational workflow, replace the placeholder entries with properly sourced cases that record:

- source URL or publication identifier
- capture or report date
- georeferencing method
- disturbance type and caveats
- reviewer initials or provenance notes
