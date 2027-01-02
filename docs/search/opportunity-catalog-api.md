# Opportunity catalog API

The private catalog API requires the configured service bearer token.

## Resolve one catalog publication

`GET /api/v1/opportunities/by-id/{source_item_id}` resolves one stable source-item
UUID without pagination. The endpoint returns the current approved catalog item,
including its canonical publication URL and source ID. It verifies that the item
belongs to an operator-configured catalog source and re-evaluates that source’s
current `REDISTRIBUTE_CONTENT` authorization before returning metadata.

Unknown IDs and IDs from unconfigured sources return `404`; a source whose display
permission is no longer active returns `403`. The route is intended for trusted
service-to-service workflows such as validating an EventLink follow request. It
does not initiate a page fetch or imply periodic monitoring.
