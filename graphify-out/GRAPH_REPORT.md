# CME review map — scope and evidence boundary

Static source map of 34 selected files: 31 Python sources and three documents. No market data, notebook execution, training, or holdout results were inspected. Local dependencies outside this allowlist and external package implementations are out of scope. See `scope.json` for exact paths.

**Token usage:** actual host-agent usage was unavailable. Any zero token figures generated below are placeholders, not evidence of zero cost. Structural parsing uses no model calls; semantic extraction used one host subagent.

**Node provenance:** 792 nodes carry source paths; 174 are unsourced boundary/reference nodes (including built-in or external types/imports), not verified implementations.

**Graph health:** the raw extraction reports 450 dangling-endpoint edges, one self-loop, and 95 undirected same-endpoint edge collapses. The build materializes unresolved references as boundary nodes; the simple undirected graph merges parallel relations. This map is incomplete and is not a call-direction or runtime-enforcement proof. `extraction.json` preserves the raw relationships and `health.json` records diagnostics.

**Documentation status:** the session-policy plan is proposed, not proof of implementation. Read current source before relying on its claims; `02_labels.py` has newer semantics than historical plan descriptions. Inferred relations are hypotheses to check.

# Graph Report - machine-learning-for-trading  (2026-12-29)

## Corpus Check
- 34 files · ~116,094 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 966 nodes · 2244 edges · 43 communities (39 shown, 4 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 20 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Session Quality and Roll Tests
- Contract Identity and Carry
- Expected Sessions and Ledger
- Backtest Price Loading
- Temporal Model Features
- Artifact Identity and Digests
- Modeling Dataset Contracts
- Futures Data Access
- Temporal Cross Validation
- Documented Workflow and Proposed Policy
- Feature Visualization Helpers
- Carry and Financial Features
- Research Catalog Tests
- Artifact Quality Diagnostics
- Decision Replay Tests
- Artifact Specification Loading
- Research Workflow Entry Points
- Rebalance Schedules and Metrics
- Fold Preparation and Preprocessing
- Comparable Candidate Sets
- Futures Price Lineage
- Label Overlap Diagnostics
- Feature Artifact Agreement
- Market Configuration and Holdout
- Repository Path Helpers
- Model Catalog Execution
- Strategy Requests and Expiry
- Weights and Backtest Publication
- Feature Evaluation
- Validation Result Selection
- Session Based Momentum Windows
- Population Supersession Tests
- Feature Family Register
- Cross Fold Decision Equivalence
- Preview Prediction Selection
- Model Configuration Loading
- Backtest Configuration
- Feature Warmup and Coverage
- Fold IC Summaries
- Forward Return Construction

## God Nodes (most connected - your core abstractions)
1. `_study()` - 30 edges
2. `get_case_study_dir()` - 25 edges
3. `generate_cv_splits()` - 21 edges
4. `expected_sessions()` - 20 edges
5. `load_cme_futures()` - 18 edges
6. `load_modeling_dataset()` - 18 edges
7. `publish_product_weights()` - 17 edges
8. `run_official_backtest_requests()` - 17 edges
9. `observation_ledger()` - 16 edges
10. `value_digest()` - 14 edges

## Surprising Connections (you probably didn't know these)
- `Proposed planned weekly schedule` --references--> `resolve_decision_schedule()`  [EXTRACTED]
  WORKPLAN-cme-session-policy.md → case_studies/utils/backtest_loaders.py
- `Proposed preserved session index` --references--> `expected_sessions()`  [EXTRACTED]
  WORKPLAN-cme-session-policy.md → case_studies/utils/cme_sessions.py
- `Proposed observation ledger` --references--> `observation_ledger()`  [EXTRACTED]
  WORKPLAN-cme-session-policy.md → case_studies/utils/cme_sessions.py
- `term_structure()` --calls--> `annualized_carry()`  [EXTRACTED]
  case_studies/cme_futures/03_financial_features.py → data/futures/contracts.py
- `compute_carry()` --calls--> `annualized_carry()`  [EXTRACTED]
  case_studies/cme_futures/04_model_based_features.py → data/futures/contracts.py

## Import Cycles
- None detected.

## Communities (43 total, 4 thin omitted)

### Community 0 - "Session Quality and Roll Tests"
Cohesion: 0.07
Nodes (26): check_declared_exclusions(), classify_sessions(), incomplete_sessions(), session_coverage(), roll_factors(), _assert_gap_free_or_historical(), _features(), _inside_the_dates_range() (+18 more)

### Community 1 - "Contract Identity and Carry"
Cohesion: 0.05
Nodes (20): annualized_carry(), attach_contracts(), contract_month(), load_contract_symbols(), months_between(), resolve_contract_symbols(), _Client, _session() (+12 more)

### Community 2 - "Expected Sessions and Ledger"
Cohesion: 0.10
Nodes (29): _as_date(), _calendar_sessions(), expected_sessions(), load_quarantines(), observation_ledger(), off_calendar_observations(), _require(), _require_unique() (+21 more)

### Community 3 - "Backtest Price Loading"
Cohesion: 0.07
Nodes (20): aggregate_timestamped_returns_to_daily(), _calendar_days_per_period(), declared_rebalance_step(), _detect_entity_col(), _detect_time_col(), extract_daily_returns_frame(), _extract_session_aligned_returns(), get_rebalance_step() (+12 more)

### Community 4 - "Temporal Model Features"
Cohesion: 0.07
Nodes (17): _arima_apply(), _arima_fit(), _arima_one_product(), _arima_walk(), _as_date(), _build_temporal_eval_frame(), _date_lit(), _fft_window_features() (+9 more)

### Community 5 - "Artifact Identity and Digests"
Cohesion: 0.08
Nodes (14): digest_sidecar(), fold_digests(), _json_ready(), published_prediction_digest(), read_digest(), sidecar_path(), value_digest(), write_artifact() (+6 more)

### Community 6 - "Modeling Dataset Contracts"
Cohesion: 0.07
Nodes (19): load_label_spec(), resolve_label_buffer(), resolve_label_buffer_unit(), resolve_label_horizon(), make_wf_config(), _buffer_guards(), detect_label_type(), feature_storage_dtype() (+11 more)

### Community 7 - "Futures Data Access"
Cohesion: 0.07
Nodes (17): list_cme_products(), list_cot_products(), load_cme_futures(), _load_cme_futures_daily(), _load_cme_futures_hourly(), load_cot(), CFTC positioning: Tuesday observation, Friday release, _build_hive_fixture() (+9 more)

### Community 8 - "Temporal Cross Validation"
Cohesion: 0.09
Nodes (13): _assert_chronological(), earliest_train_start(), generate_cv_splits(), _horizon_for_config(), load_evaluation_config(), make_walk_forward_config(), _map_calendar_id(), most_recent_split() (+5 more)

### Community 9 - "Documented Workflow and Proposed Policy"
Cohesion: 0.09
Nodes (33): CME weekly carry strategy, Content-addressed research registry, Commission, spread and roll-slippage costs, Feature-label IC diagnostics, Carry, term-structure, momentum and roll-return features, Fixed margin-fraction approximation, 5-day and 21-day forward-return labels, 2024-2025 holdout stages (+25 more)

### Community 10 - "Feature Visualization Helpers"
Cohesion: 0.09
Nodes (12): clip_within_date(), _cycle(), drawdown_block(), plot_coverage_through_time(), plot_cross_sectional_dispersion(), plot_feature_distributions(), plot_redundancy_clusters(), plot_timing_contract() (+4 more)

### Community 11 - "Carry and Financial Features"
Cohesion: 0.11
Nodes (12): build_features(), calendar_features(), composite_features(), cross_sectional(), price_features(), term_structure(), trend_and_range(), compute_carry() (+4 more)

### Community 12 - "Research Catalog Tests"
Cohesion: 0.08
Nodes (12): model_request_catalog(), product_universe_table(), resolved_model_plan(), supersedes_declaration(), test_all_labels_is_read_from_the_sweep_declaration_and_not_restated(), test_an_empty_config_selection_is_blamed_on_the_caller_not_the_family(), test_every_declared_label_has_a_training_menu_for_every_family_requested(), test_every_declared_model_population_is_published_by_a_notebook() (+4 more)

### Community 13 - "Artifact Quality Diagnostics"
Cohesion: 0.13
Nodes (11): coverage_against(), cross_sectional_dispersion(), explain_column_gaps(), explain_missing(), flag_columns(), label_universe(), _numeric_columns(), profile_columns() (+3 more)

### Community 14 - "Decision Replay Tests"
Cohesion: 0.20
Nodes (16): _current_prediction(), _population(), _prediction(), _product_prices(), _study(), test_a_disagreeing_supersedes_is_left_for_the_registry_to_refuse(), test_a_narrowed_run_under_its_own_population_name_drops_the_builtin_hash(), test_a_reader_can_run_the_same_notebook_twice_on_a_clean_clone() (+8 more)

### Community 15 - "Artifact Specification Loading"
Cohesion: 0.21
Nodes (14): _artifact_root(), load_feature_spec(), _load_feature_spec_cached(), _load_label_spec_cached(), load_market_data_spec(), _load_market_data_spec_cached(), load_setup_config(), _load_setup_config_cached() (+6 more)

### Community 16 - "Research Workflow Entry Points"
Cohesion: 0.11
Nodes (3): _declared_sweep_labels(), official_prediction_catalog(), open_study()

### Community 17 - "Rebalance Schedules and Metrics"
Cohesion: 0.13
Nodes (8): compute_allocator_metrics(), compute_dsr_table(), _intraday_cadence_interval(), _on_the_clock(), _periods_per_year_from_ann_factor(), resolve_decision_schedule(), resolve_rebalance_timestamps(), thin_to_rebalance_dates()

### Community 18 - "Fold Preparation and Preprocessing"
Cohesion: 0.15
Nodes (7): fold_temporal_frame(), prepare_cv_folds(), prepare_single_fold(), reduce_to_top_entities(), replace_temporal_columns(), resolve_linear_params(), validate_temporal_split_geometry()

### Community 19 - "Comparable Candidate Sets"
Cohesion: 0.16
Nodes (9): candidate_set_name(), _create_comparable_set(), create_label_candidate_sets(), final_selection_candidate_set(), final_validation_candidate_set(), FuturesBacktestExecution, pre_overlay_candidate_set(), _union_members() (+1 more)

### Community 20 - "Futures Price Lineage"
Cohesion: 0.16
Nodes (10): load_futures_price_path(), selection_catalog(), _labelled_execution(), _stub_price_loaders(), test_a_union_that_adds_nothing_still_resolves_under_the_union_name(), test_final_selection_pool_spans_both_return_horizons(), test_price_path_audits_exactly_the_products_the_engine_load_sampled(), test_price_path_rejects_non_finite_or_non_positive_roll_ratios() (+2 more)

### Community 21 - "Label Overlap Diagnostics"
Cohesion: 0.14
Nodes (5): assert_values_agree(), _bootstrap_median_interval(), plot_persistence(), effective_sample_size(), panel_autocorrelation()

### Community 22 - "Feature Artifact Agreement"
Cohesion: 0.15
Nodes (8): _feature_artifact_digests(), _require_agreeing_feature_artifacts(), _member(), test_a_member_reading_a_different_feature_build_is_refused(), test_a_member_reading_an_extra_feature_artifact_is_refused(), test_a_member_recording_no_digest_for_a_role_is_refused(), test_a_role_recorded_as_a_bare_digest_string_normalizes_too(), test_the_two_feature_artifact_recording_shapes_normalize_to_one_reading()

### Community 23 - "Market Configuration and Holdout"
Cohesion: 0.12
Nodes (7): declares_rebalance_step(), get_benchmark_rebalance_thresholds(), load_contract_specs_from_yaml(), load_futures_market_contract(), append_holdout_fold_if_needed(), get_direction_labels(), _inclusive_end_of()

### Community 24 - "Repository Path Helpers"
Cohesion: 0.18
Nodes (6): display_path(), get_case_study_source_dir(), get_chapter_dir(), get_output_dir(), registry_readonly_uri(), require_chapter_inputs()

### Community 25 - "Model Catalog Execution"
Cohesion: 0.22
Nodes (5): expected_prediction_hashes(), resolve_model_requests(), run_model_catalog(), run_official_model_catalog(), run_resolved_model_requests()

### Community 26 - "Strategy Requests and Expiry"
Cohesion: 0.21
Nodes (8): _expiry_rules(), FuturesPricePath, strategy_request_frame(), test_a_preview_request_backtests_its_own_preview_prediction(), test_a_preview_run_is_refused_an_official_population(), test_expiry_rules_carry_the_configured_contract_terms(), test_expiry_rules_reject_unknown_and_incomplete_specifications(), test_visible_requests_snapshot_complete_canonical_backtests()

### Community 27 - "Weights and Backtest Publication"
Cohesion: 0.28
Nodes (6): publish_product_weights(), resolve_product_weights(), _resolved_allocation(), _resolved_signal(), run_official_backtest_requests(), selected_prediction()

### Community 28 - "Feature Evaluation"
Cohesion: 0.17
Nodes (3): assign_feature_family(), horizon_sessions(), shrinkage()

### Community 29 - "Validation Result Selection"
Cohesion: 0.30
Nodes (5): final_validation_results(), pre_overlay_results(), rank_by_validation_sharpe(), shortlist_signal_configurations(), stage_backtest_results()

### Community 32 - "Session Based Momentum Windows"
Cohesion: 0.22
Nodes (5): contiguous_run(), momentum_volatility_block(), trailing_return(), trailing_sharpe(), trailing_volatility()

### Community 33 - "Population Supersession Tests"
Cohesion: 0.20
Nodes (6): _pca_catalog(), _pca_request(), test_a_partial_resolved_set_cannot_snapshot_the_catalog_population(), test_official_model_catalog_defaults_to_superseding_nothing(), test_official_model_catalog_forwards_the_population_it_supersedes(), _create()

### Community 34 - "Feature Family Register"
Cohesion: 0.22
Nodes (4): assign_families(), families_from_config(), FeatureFamily, register_frame()

### Community 35 - "Cross Fold Decision Equivalence"
Cohesion: 0.22
Nodes (7): _audit_frame(), _engine_price_frame(), _multifold_frames(), _returns(), fake_backtest_prices(), fake_load_cme_futures(), test_product_decision_equivalence_holds_across_a_fold_boundary()

### Community 36 - "Preview Prediction Selection"
Cohesion: 0.25
Nodes (4): preview_prediction_candidates(), _labelled_prediction(), test_preview_prediction_selection_refuses_a_label_it_found_nothing_for(), test_the_preview_prediction_cap_is_per_label_not_global()

### Community 37 - "Model Configuration Loading"
Cohesion: 0.22
Nodes (4): ConfigError, _enrich_config(), _find_preset(), load_configs()

### Community 38 - "Backtest Configuration"
Cohesion: 0.25
Nodes (3): BacktestConfig, get_backtest_config(), _normalize_costs()

### Community 39 - "Feature Warmup and Coverage"
Cohesion: 0.29
Nodes (3): family_coverage(), has_value(), warmup_audit()

### Community 40 - "Fold IC Summaries"
Cohesion: 0.33
Nodes (3): _as_date(), _coverage_rows(), fold_mean_ics()

## Knowledge Gaps
- **11 isolated node(s):** `Separate session existence, price quality and rebalance permission`, `Proposed endpoint-based purge`, `Retrospective session-quality diagnostic`, `Proposed development-only data boundary`, `Expanding ARIMA and HMM features` (+6 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 437 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `load_cme_futures()` connect `Futures Data Access` to `Expected Sessions and Ledger`, `Backtest Price Loading`, `Temporal Model Features`, `Documented Workflow and Proposed Policy`, `Carry and Financial Features`, `Research Workflow Entry Points`, `Futures Price Lineage`, `Label and Feasibility Notebooks`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **What connects `Separate session existence, price quality and rebalance permission`, `Proposed endpoint-based purge`, `Retrospective session-quality diagnostic` to the rest of the system?**
  _11 weakly-connected nodes found - possible missing edges._
- **Should `Session Quality and Roll Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.06545879602571596 - nodes in this community are weakly interconnected._
- **Why does `resolve_decision_schedule()` connect `Rebalance Schedules and Metrics` to `Documented Workflow and Proposed Policy`, `Backtest Price Loading`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `Contract Identity and Carry` be split into smaller, more focused modules?**
  _Cohesion score 0.05380852550663871 - nodes in this community are weakly interconnected._
- **Why does `Proposed planned weekly schedule` connect `Documented Workflow and Proposed Policy` to `Rebalance Schedules and Metrics`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Should `Expected Sessions and Ledger` be split into smaller, more focused modules?**
  _Cohesion score 0.09502262443438914 - nodes in this community are weakly interconnected._