/* What role does this table play in the medallion architecture?
 *
 * These are labels for the warehouse releases. All public SQL still
 * uses the warehouse schema. The portable ZIP has its own named schemas.
 * Bronze holds the original files locally. A typed copy of a source row,
 * even with its original worksheet coordinates, belongs to Silver here.
 */
const medallion = (() => {
  "use strict";
  const descriptions = new Map([
    ["bronze", "Original files and capture receipts stay in the local archive."],
    ["silver", "Standardized records preserve IDs, reporting periods, and source references."],
    ["gold", "Checked measures and comparisons power dashboards, investigations, and research."]
  ]);

  // Classify by the model's purpose. A prefix alone cannot distinguish a
  // typed CMS summary from a comparison calculated across several sources.
  const silver = new Set([
    // financial_silver.sql and the typed inputs to financial_research.sql.
    "financial_reports", "financial_statements", "financial_pairs", "financial_cells",
    "financial_history", "financial_exhibit", "financial_research_editions",
    "financial_research_reports",

    // Provider records, linkage decisions, geography, and payment rules.
    "claims_provider", "claims_service", "claims_service_summary", "claims_utilization",
    "claims_periods", "claims_origins_zip", "claims_origins_counties",
    "claims_origins_tracts", "claims_origins_weights", "claims_origins_contributions",
    "claims_rates", "claims_rule", "claims_volume",

    // CMS publishes the fiscal series separately. Keep its national totals
    // distinct from the calendar series and the study's matched input rows.
    "claims_legacy_service", "claims_legacy_national", "inpatient_provider",
    "inpatient_service", "inpatient_study",
    "inpatient_geo", "outpatient_geo", "outpatient_provider", "claims_psps",
    "medicare_enrollment", "medicare_geography", "quality_intervals", "quality_national"
  ]);
  const gold = new Set([
    "financial_dashboard", "financial_comparisons", "financial_maine",
    "financial_ranking", "financial_replication",

    // The seven analytical products in docs/claims.md and their historical
    // counterparts, including the study estimates under alternate weights.
    "claims_finance", "claims_common", "claims_mix", "claims_origins_summary",
    "claims_payment", "claims_volume_check", "claims_scenarios",
    "inpatient_finance", "inpatient_common", "inpatient_mix", "inpatient_year",
    "inpatient_results", "inpatient_sensitivity", "joint_activity"
  ]);

  return Object.freeze({
    // Leave new tables unlabeled until their source and purpose are reviewed.
    layer(name) { return silver.has(name) ? "silver" : gold.has(name) ? "gold" : null; },
    description(layer) { return descriptions.get(layer) ?? null; }
  });
})();
