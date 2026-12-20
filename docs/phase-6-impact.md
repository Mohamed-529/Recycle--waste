# Impact measurement

GET /api/impact/summary requires a scoped dispatcher or verifier and timezone-aware start and end parameters for a half-open window of at most 366 days. An optional dataset parameter selects operational (default) or demo. A facility declares demo in its receipt submission for seeded workflows. Legacy verified facility receipts without a dataset field are treated as operational.

The summary counts unique verified receipts attached to closed recovery sites. MongoDB sums integer gram measurements by material. The API returns decimal kilograms to three decimal places, separately from estimates. The measured result represents accepted net mass at the facility. Estimated volume is null because the workflow records no volume measurements.

Optional WASTE_IMPACT_FACTORS_PATH is an operator-owned JSON list of factors by tenant and material. Each entry provides region, source URL, version, baseline, alternative, validity dates, unit kgCO2e/kg, and avoided, low and high factors. Use an authoritative methodology appropriate for the recorded geography and material. The estimate is kg times the factor, rounded half-even to 0.001 kg CO2e. No aggregate CO2e estimate is returned for incomplete or conflicting coverage. Defaults contain no estimates. [EPA WARM methodology](https://www.epa.gov/warm/documentation-waste-reduction-model-warm)
