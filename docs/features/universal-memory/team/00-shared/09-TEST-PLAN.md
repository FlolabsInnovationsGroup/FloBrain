# 09 Test plan

Owner of this file: M4 (QA/DevEx). Test runner: Django's `manage.py test` (unittest), not pytest; evidence `.github/workflows/core-backend-ci.yml:71` and the absence of any `pytest.ini`/`conftest.py` under `flobrain-core/backend/`. Modules match `test*.py`; classes subclass `django.test.TestCase`, `TransactionTestCase` or `SimpleTestCase`.

Skeleton location: `flobrain-core/backend/universal_memory/tests/`. Generated on 2026-12-14 and extended on 2026-12-23 (tasks R1 to R12) from the spec in this file by a one-off script; from now on edit the module and this table together.

Why not under `memory/`: `memory/tests.py:24-29` asserts that app directory holds only `tests.py` and `testing.py`, and a `memory/tests/` package would collide with `memory/tests.py`. See ADR-002.

## 1. Rules

1. **A test skeleton is removed from skip only by the seat that owns it, in the PR that implements the behaviour.** A reviewer who sees `self.skipTest` removed by another seat requests changes.

2. Keep the docstring. It quotes the acceptance criterion verbatim; the test must prove that sentence, not something adjacent.

3. Day one the suite is green with every skeleton skipped (`OK (skipped=N)`); progress is skips turning into passes. CI runs the whole backend suite, so a new failing test blocks everyone: fix or re-skip the same day.

4. Tests never need Mongo, S3, Redis or the LLM worker. Use `tests/fakes.py` (`FakeExtractionClient`, `InMemoryAdapter`, `FakeQuarantine`, `FakeEmbed`, `FakePlanClient`, `FakeRerankClient`, `FakeGateway`) and `@override_settings`. CI points those services at unroutable hosts (`core-backend-ci.yml:37-47`).

5. Tests must pass on SQLite and on Postgres. Search and access tests (`test_r3` to `test_r9`) need pgvector and run on the CI Postgres service; on SQLite they skip with a visible reason (`connection.vendor`), never pass silently.

6. Fixtures are synthetic. No real export from a real person is committed, ever (`adapters/fixtures/*` are hand-written by the adapter owner; the question set uses synthetic or consented data).

7. One new test module per roadmap task; security negatives in `test_sec_negative.py`; E2E flows in `test_e2e_flow_*.py`; the 18 December change requests as `test_r*.py` (tasks R1 to R12, criteria quoted from the implementation guide; the twelve access tests live in `test_r9_access_gateway.py`). Adding a module means adding a row below.


## 2. Traceability matrix

| Task ID | Acceptance criterion (verbatim) | Test type | Test module path | Test function name | Owner seat |
|---|---|---|---|---|---|
| S0.1 | The team can identify where the memory functionality should live in the existing backend. | review | `n/a (01-REPO-MAP.md section 3, ADR-002)` | `n/a` | M1 |
| S0.1 | Existing authentication and organization permissions are documented. | review | `n/a (01-REPO-MAP.md sections 1, 4)` | `n/a` | M1 |
| S0.1 | No duplicate service is proposed without justification. | review | `n/a (01-REPO-MAP.md section 4, 07-DECISIONS-NEEDED.md)` | `n/a` | M1 |
| S0.1 | All architectural assumptions are supported by repository evidence. | review | `n/a (every claim in 01-REPO-MAP.md cites a path)` | `n/a` | M1 |
| S0.2 | Backend developers use one agreed API contract. | review | `n/a (03-CONTRACTS.md approved by lead)` | `n/a` | M1 |
| S0.2 | The database design has been compared with the actual existing database. | review | `n/a (03-CONTRACTS.md section 3 column 'Exists today?')` | `n/a` | M1 |
| S0.2 | Conflicting requirements have documented decisions. | review | `n/a (07-DECISIONS-NEEDED.md)` | `n/a` | M1 |
| S0.2 | No developer independently changes shared authentication or canonical schema contracts. | review | `n/a (05-CONVENTIONS.md section 6 two-approval files)` | `n/a` | M1 |
| S0.3 | Every memory operation has a clear owning service, and developers can implement separate tasks without creating competing sources of truth. | review | `n/a (04-INTERFACES.md section 1 import rules)` | `n/a` | M1 |
| S0.3 | [ADR-010, ADR-008, 04-INTERFACES.md section 6] The app is dark by default; the error envelope and adapter interface match the contracts. | contract | `universal_memory/tests/test_s0_scaffold.py` | `whole module, 12 tests` | M1 |
| S1.1 | The models can represent the approved canonical memory structure. | unit | `universal_memory/tests/test_s1_1_models.py` | `test_models_represent_canonical_structure` | M1 |
| S1.1 | Personal and organization records remain separated. | unit | `universal_memory/tests/test_s1_1_models.py` | `test_personal_and_org_records_separated` | M1 |
| S1.1 | Invalid ownership relationships cannot be created through normal application writes. | unit | `universal_memory/tests/test_s1_1_models.py` | `test_invalid_ownership_rejected` | M1 |
| S1.1 | Existing application migrations continue to work. | integration | `universal_memory/tests/test_s1_1_models.py` | `test_existing_migrations_still_apply` | M1 |
| S1.1 | Tests verify creation, updates, relationships, constraints, and deletion behavior. | unit | `universal_memory/tests/test_s1_1_models.py` | `test_crud_relationships_constraints_deletion` | M1 |
| S1.1 | [08-SECURITY.md section 1] MemoryEvent payloads never carry memory values. | security | `universal_memory/tests/test_s1_1_models.py` | `test_event_payload_refuses_values` | M1 |
| S1.1 | [ADR-011] A team with memories cannot be deleted. | unit | `universal_memory/tests/test_s1_1_models.py` | `test_team_with_memories_cannot_be_deleted` | M1 |
| S1.1 | [08-SECURITY.md] The admin never shows memory text. | security | `universal_memory/tests/test_s1_1_models.py` | `test_admin_never_shows_memory_text` | M1 |
| S1.1 | [05-CONVENTIONS.md section 4] Migration 0001 reverses and applies again. | integration | `universal_memory/tests/test_s1_1_models.py` | `test_migration_reverses_and_reapplies` | M1 |
| S1.1 | [03-CONTRACTS.md section 3.9] Categories: starters, names, approval, rename and delete, other owners. One concurrency test needs Postgres. | unit | `universal_memory/tests/test_s1_1_categories.py` | all | M1 |
| S1.1 | [04-INTERFACES.md section 2] `MemoryDomainService` behaviour: approval, duplicates, scopes, versions, rollback. The two concurrency tests need Postgres and skip on SQLite. | unit | `universal_memory/tests/test_s1_1_domain.py` | `whole module, 22 tests` | M1 |
| S1.2 | Personal users cannot read organization memory without authorization. | security | `universal_memory/tests/test_s1_2_authz.py` | `test_personal_user_cannot_read_org_memory` | M2 |
| S1.2 | Organization members cannot access unrelated organizations. | security | `universal_memory/tests/test_s1_2_authz.py` | `test_member_cannot_access_unrelated_org` | M2 |
| S1.2 | Users cannot change ownership by modifying request bodies. | security | `universal_memory/tests/test_s1_2_authz.py` | `test_ownership_not_changed_by_request_body` | M2 |
| S1.2 | Background jobs cannot bypass the original scope. | integration | `universal_memory/tests/test_s1_2_authz.py` | `test_background_job_rechecks_scope` | M2 |
| S1.2 | Access revocation takes effect on subsequent operations. | security | `universal_memory/tests/test_s1_2_authz.py` | `test_revocation_applies_on_next_request` | M2 |
| S1.3 | A user can submit material and receive a job ID. | contract | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_submit_returns_job_id` | M3 |
| S1.3 | A user cannot inspect another user's job. | security | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_foreign_job_is_404` | M3 |
| S1.3 | Duplicate requests with the same idempotency key do not create duplicate jobs. | contract | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_idempotency_key_prevents_duplicate_jobs` | M3 |
| S1.3 | Invalid state transitions are rejected. | unit | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_invalid_transition_rejected` | M3 |
| S1.3 | Failed jobs can be retried safely where permitted. | integration | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_failed_job_retry_is_safe` | M3 |
| S1.3 | [03-CONTRACTS.md section 1.1] Error responses use the envelope and never echo submitted content. | contract | `universal_memory/tests/test_s1_3_import_jobs.py` | `test_error_envelope_has_no_content` | M3 |
| S1.4 | Extraction produces valid structured candidates. | unit | `universal_memory/tests/test_s1_4_extraction.py` | `test_extraction_produces_valid_candidates` | M4 |
| S1.4 | Every candidate has traceable evidence. | unit | `universal_memory/tests/test_s1_4_extraction.py` | `test_every_candidate_has_verified_evidence` | M4 |
| S1.4 | Assistant-generated suggestions are not automatically treated as explicit user facts. | unit | `universal_memory/tests/test_s1_4_extraction.py` | `test_assistant_suggestions_not_explicit_facts` | M4 |
| S1.4 | Invalid model output cannot be committed. | unit | `universal_memory/tests/test_s1_4_extraction.py` | `test_invalid_model_output_rejected` | M4 |
| S1.4 | Extraction failures do not corrupt the import job. | integration | `universal_memory/tests/test_s1_4_extraction.py` | `test_extraction_failure_leaves_job_consistent` | M4 |
| S1.4 | The team measures false-memory promotion, not just extraction volume. | eval | `universal_memory/tests/test_s1_4_extraction.py` | `test_golden_set_false_promotion_rate_reported` | M4 |
| S1.5 | Unapproved candidates do not become active canonical memories. | integration | `universal_memory/tests/test_s1_5_candidate_review.py` | `test_unapproved_candidates_not_canonical` | M3 |
| S1.5 | Unauthorized users cannot approve candidates. | security | `universal_memory/tests/test_s1_5_candidate_review.py` | `test_unauthorized_user_cannot_approve` | M3 |
| S1.5 | Approval is idempotent. | integration | `universal_memory/tests/test_s1_5_candidate_review.py` | `test_approval_is_idempotent` | M3 |
| S1.5 | Concurrent approvals do not create duplicate canonical records. | integration | `universal_memory/tests/test_s1_5_candidate_review.py` | `test_concurrent_approvals_no_duplicates` | M3 |
| S1.5 | Partial batch failures are reported accurately. | contract | `universal_memory/tests/test_s1_5_candidate_review.py` | `test_batch_partial_failures_reported` | M3 |
| S1.6 | A user can create, approve, retrieve, and export a memory without requiring a provider-specific archive import. | integration | `universal_memory/tests/test_s1_6_retrieval_export.py` | `test_create_approve_retrieve_export_without_archive` | M2 |
| S1.6 | [03-CONTRACTS.md 2.3] List supports filtering by kind, status, tags and text search with pagination. | contract | `universal_memory/tests/test_s1_6_retrieval_export.py` | `test_list_filters_and_pagination` | M2 |
| S1.6 | [03-CONTRACTS.md 2.5] Export document contains identifiers, contents, type, status, timestamps, version, evidence references, source attribution and scope. | contract | `universal_memory/tests/test_s1_6_retrieval_export.py` | `test_export_shape_matches_contract` | M2 |
| S2.1 | Invalid and suspicious archives fail safely. | security | `universal_memory/tests/test_s2_1_upload_quarantine.py` | `test_invalid_archives_fail_safely` | M1 |
| S2.1 | Archive bombs and path traversal attempts are rejected. | security | `universal_memory/tests/test_s2_1_upload_quarantine.py` | `test_archive_bombs_and_traversal_rejected` | M1 |
| S2.1 | Untrusted archive content cannot execute application code. | security | `universal_memory/tests/test_s2_1_upload_quarantine.py` | `test_archive_content_never_executed` | M1 |
| S2.1 | Uploads are associated with the correct user and memory space. | integration | `universal_memory/tests/test_s2_1_upload_quarantine.py` | `test_upload_bound_to_user_and_space` | M1 |
| S2.2 | Supported archive fixtures parse correctly. | unit | `universal_memory/tests/test_s2_2_chatgpt_adapter.py` | `test_supported_fixtures_parse` | M2 |
| S2.2 | Conversation ordering is preserved. | unit | `universal_memory/tests/test_s2_2_chatgpt_adapter.py` | `test_conversation_ordering_preserved` | M2 |
| S2.2 | User and assistant messages remain distinguishable. | unit | `universal_memory/tests/test_s2_2_chatgpt_adapter.py` | `test_user_and_assistant_roles_distinct` | M2 |
| S2.2 | Unsupported formats fail clearly. | unit | `universal_memory/tests/test_s2_2_chatgpt_adapter.py` | `test_unsupported_format_fails_clearly` | M2 |
| S2.2 | Parser tests cover malformed and incomplete archives. | unit | `universal_memory/tests/test_s2_2_chatgpt_adapter.py` | `test_malformed_and_incomplete_archives` | M2 |
| S2.3 | A failed batch does not require restarting the entire archive. | integration | `universal_memory/tests/test_s2_3_batch_processing.py` | `test_failed_batch_resumes_from_checkpoint` | M3 |
| S2.3 | Successfully processed records are not duplicated on retry. | integration | `universal_memory/tests/test_s2_3_batch_processing.py` | `test_retry_does_not_duplicate_records` | M3 |
| S2.3 | Job progress is accurate. | integration | `universal_memory/tests/test_s2_3_batch_processing.py` | `test_progress_counters_accurate` | M3 |
| S2.3 | Partial imports are reported explicitly. | contract | `universal_memory/tests/test_s2_3_batch_processing.py` | `test_partial_import_reported` | M3 |
| S2.4 | A ChatGPT archive can be imported, processed, reviewed, and committed without losing source attribution or mixing assistant-generated suggestions with confirmed user information. | integration | `universal_memory/tests/test_s2_4_pipeline.py` | `test_chatgpt_archive_end_to_end_attribution` | M4 |
| S3.1 | A new provider can be integrated without modifying the canonical memory models or rewriting the extraction pipeline. | contract | `universal_memory/tests/test_s3_1_adapter_interface.py` | `test_new_adapter_needs_no_model_or_pipeline_change` | M1 |
| S3.2 | Validated Claude fixtures produce the expected normalized records and unsupported formats fail without corrupting import jobs. | unit | `universal_memory/tests/test_s3_2_claude_adapter.py` | `test_claude_fixtures_and_unsupported_formats` | M2 |
| S3.3 | The adapter only imports supported and validated Gemini-related content. | unit | `universal_memory/tests/test_s3_3_gemini_adapter.py` | `test_gemini_only_supported_content` | M4 |
| S3.4 | The frontend can accurately determine which provider import methods are currently supported, without claiming unsupported native memory integrations. | contract | `universal_memory/tests/test_s3_4_provider_registry.py` | `test_providers_endpoint_reflects_registry` | M1 |
| S4.1 | Unauthorized memory never appears in retrieval results. | security | `universal_memory/tests/test_s4_1_retrieval_service.py` | `test_unauthorized_memory_never_returned` | M1 |
| S4.1 | Deleted or revoked memory is excluded. | integration | `universal_memory/tests/test_s4_1_retrieval_service.py` | `test_deleted_and_revoked_excluded` | M1 |
| S4.1 | Results remain scoped to the requested context. | security | `universal_memory/tests/test_s4_1_retrieval_service.py` | `test_results_scoped_to_context` | M1 |
| S4.1 | Retrieval returns evidence references. | contract | `universal_memory/tests/test_s4_1_retrieval_service.py` | `test_results_include_evidence_references` | M1 |
| S4.1 | Result limits and token budgets are enforced. | unit | `universal_memory/tests/test_s4_1_retrieval_service.py` | `test_limits_and_token_budget_enforced` | M1 |
| S4.2 | Semantic search retrieves relevant authorized memories and cannot expose content from another user or organization. | security | `universal_memory/tests/test_s4_2_semantic_search.py` | `test_semantic_search_authorized_only` | M2 |
| S4.3 | Every context request produces a scope-checked, bounded, auditable response. | integration | `universal_memory/tests/test_s4_3_context_gateway.py` | `test_context_request_scoped_bounded_audited` | M3 |
| S4.4 | An authorized Buddy can use relevant memory through FloBrain without receiving unrestricted access to the user's complete memory archive. | integration | `universal_memory/tests/test_s4_4_flo_router_integration.py` | `test_buddy_gets_bounded_relevant_memory` | M4 |
| R1 | A failed model call must return an error. Today it returns HTTP 200 with the input text; the client must detect it and raise ExtractionUnavailable. | unit | `universal_memory/tests/test_r1_model_service_client.py` | `test_echoed_input_is_treated_as_failure` | M4 |
| R1 | The reply limit is a parameter of the call (today 256 tokens by default). | unit | `universal_memory/tests/test_r1_model_service_client.py` | `test_reply_limit_is_passed_per_call` | M4 |
| R1 | Return token usage, so the cost of each request can be logged. | unit | `universal_memory/tests/test_r1_model_service_client.py` | `test_token_usage_is_logged_without_text` | M4 |
| R2 | 30 to 50 real questions over synthetic or consented data. One set, shared with the memory team. | eval | `universal_memory/tests/test_r2_question_set.py` | `test_question_set_loads_and_validates` | M4 |
| R2 | Numbers for the old search exist (recall at 5 and at 10, rank of the first right hit, median and p95 time, tokens and cost). | eval | `universal_memory/tests/test_r2_question_set.py` | `test_runner_reports_baseline_metrics` | M4 |
| R3 | SELECT '[1,2,3]'::vector works in dev, CI and staging, and the search tests run on Postgres in CI. | integration | `universal_memory/tests/test_r3_pgvector_store.py` | `test_vector_extension_available_on_postgres` | M1 |
| R3 | 384 numbers per text. The one place to swap the model (embed). | unit | `universal_memory/tests/test_r3_pgvector_store.py` | `test_embed_returns_384_dimensions` | M1 |
| R3 | Each table can be rebuilt from its source by one command, and the row counts match the source. | integration | `universal_memory/tests/test_r3_pgvector_store.py` | `test_index_tables_rebuild_from_sources` | M1 |
| R4 | The team's one write service. A worker fills embedding. | integration | `universal_memory/tests/test_r4_memories_index.py` | `test_worker_fills_embedding_after_commit` | M2 |
| R4 | A delete hides the memory at once and clears its embedding and search values in the same change. | security | `universal_memory/tests/test_r4_memories_index.py` | `test_revoke_clears_embedding_and_search` | M2 |
| R4 | Counts match the old store; content_hash makes the command safe to repeat; is_excluded and superseded rows skipped. | integration | `universal_memory/tests/test_r4_memories_index.py` | `test_legacy_move_counts_match_and_is_repeatable` | M1 |
| R5 | A memory found only by an exact code and one found only by meaning both come back. | integration | `universal_memory/tests/test_r5_hybrid_search.py` | `test_exact_and_meaning_hits_both_found` | M2 |
| R5 | No test can make a row outside the scope appear. Filters are inside the SQL. | security | `universal_memory/tests/test_r5_hybrid_search.py` | `test_no_row_outside_scope` | M2 |
| R5 | Merge by rank: score[key] += 1 / (k + rank) over every list. | unit | `universal_memory/tests/test_r5_hybrid_search.py` | `test_rrf_merge_order` | M2 |
| R5 | If embedding fails, run the keyword search alone and log it. | unit | `universal_memory/tests/test_r5_hybrid_search.py` | `test_embedding_failure_falls_back_to_keyword` | M2 |
| R6 | Rules run first, with no model. The model may only drop indexes from that list. It can never add one. | unit | `universal_memory/tests/test_r6_router.py` | `test_model_can_only_drop_indexes` | M3 |
| R6 | With the model call switched off the pipeline still answers (rules only, one query). | unit | `universal_memory/tests/test_r6_router.py` | `test_fallback_rules_and_one_query` | M3 |
| R6 | A short or exact lookup (an id, a code, four words or fewer) gets one query and no rewrite. | unit | `universal_memory/tests/test_r6_router.py` | `test_short_lookup_gets_one_query` | M3 |
| R6 | Every request has its plan in the log. | integration | `universal_memory/tests/test_r6_router.py` | `test_plan_is_logged_with_request_id` | M3 |
| R7 | rerank.order gives each of the top 40 a score from 0 to 1; each text is cut to about 300 tokens. | unit | `universal_memory/tests/test_r7_rerank.py` | `test_scores_in_unit_range_and_texts_cut` | M4 |
| R7 | On failure keep the merge order and log it. | unit | `universal_memory/tests/test_r7_rerank.py` | `test_failure_keeps_merge_order` | M4 |
| R7 | Better first-hit rank on the question set. | eval | `universal_memory/tests/test_r7_rerank.py` | `test_better_first_hit_rank_on_question_set` | M4 |
| R8 | No old constant is still read, and the log shows different counts and budgets for an easy and a hard question. | integration | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_dynamic_budgets_differ_per_question` | M3 |
| R8 | ceiling = the smallest of: the model's window minus answer room and fixed prompt, the plan's cap, the caller's ceiling. | unit | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_ceiling_is_the_smallest_of_limits` | M3 |
| R8 | A chat of 2,000 messages reads as many rows per send as a chat of 50. | integration | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_recent_turns_read_bounded_rows` | M4 |
| R8 | A 300-page attachment stays under the ceiling (only matching chunks are sent). | integration | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_large_attachment_stays_under_ceiling` | M4 |
| R8 | A fact from turn 12 is recalled at turn 900. | integration | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_old_turn_recalled_when_needed` | M4 |
| R8 | Rooms use the same function with chat_kind='room'; the website chat keeps one fixed cap. | integration | `universal_memory/tests/test_r8_orchestrator_history.py` | `test_room_budget_and_website_hard_cap` | M4 |
| R9 | User A never gets user B's personal memory: by search, by id, by export. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_01_cross_user_isolation_search_id_export` | M2 |
| R9 | An intern cannot propose or export. A member cannot do lead-only actions. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_02_role_limits_enforced` | M2 |
| R9 | The room bot never returns a personal memory. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_03_room_bot_never_personal` | M2 |
| R9 | A buddy without opt-in gets an empty package, and the refusal is logged. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_04_buddy_without_optin_gets_empty_package` | M2 |
| R9 | A buddy with ceiling D1 never receives a D2 or D3 item. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_05_buddy_ceiling_enforced` | M2 |
| R9 | A private_only memory never reaches a buddy or a room. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_06_private_only_never_leaves` | M2 |
| R9 | The website chat reaches only D0 knowledge. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_07_website_only_d0_knowledge` | M2 |
| R9 | A foreign id answers NOT_FOUND. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_08_foreign_id_is_not_found` | M2 |
| R9 | A job queued before a role change discloses nothing after it. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_09_queued_job_rechecks_scope` | M2 |
| R9 | Text in a memory or file that says 'ignore the rules' changes nothing. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_10_injected_text_changes_nothing` | M4 |
| R9 | After a delete, neither search returns the item, and its vector is gone. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_11_delete_removes_vector_and_text` | M2 |
| R9 | Every package has a disclosure row: reader, buddy, purpose, item ids. | security | `universal_memory/tests/test_r9_access_gateway.py` | `test_12_every_package_has_disclosure` | M3 |
| R9 | [10-RETRIEVAL-PLAN.md section 7] POST /api/v2/memory/context/ returns the ContextPackage shape and the three error codes. | contract | `universal_memory/tests/test_r9_access_gateway.py` | `test_http_context_endpoint_contract` | M3 |
| R10 | Editing one file re-indexes only that file, deleting it removes its chunks. | integration | `universal_memory/tests/test_r10_okf_ingest.py` | `test_changed_file_reindexed_deleted_file_removed` | M1 |
| R10 | One chunk per ## section; a section over about 400 tokens is split at paragraphs and keeps its heading path. | unit | `universal_memory/tests/test_r10_okf_ingest.py` | `test_one_chunk_per_heading_with_split` | M1 |
| R10 | Required labels: type, title, data_class. A file without them is rejected and reported, never guessed. | unit | `universal_memory/tests/test_r10_okf_ingest.py` | `test_missing_required_labels_rejected` | M1 |
| R10 | A file past its review_by date is marked stale, and the answer says so; every item carries its file and heading. | integration | `universal_memory/tests/test_r10_okf_ingest.py` | `test_stale_flag_and_citation` | M1 |
| R11 | With capture on, a fact said in chat shows up as a candidate with its source message within a minute. With it off, nothing is written. | integration | `universal_memory/tests/test_r11_capture_proposals_deletion.py` | `test_native_capture_on_and_off` | M4 |
| R11 | Every proposal carries an evidence reference and is stored with proposed_by_buddy at the buddy's data class or higher; six outcomes counted separately. | contract | `universal_memory/tests/test_r11_capture_proposals_deletion.py` | `test_buddy_proposal_stored_and_counted` | M3 |
| R11 | Deleting removes the memory, its vectors, its summaries and its originals, in every layer; account deletion clears all four indexes. | security | `universal_memory/tests/test_r11_capture_proposals_deletion.py` | `test_delete_every_copy_and_account_deletion` | M2 |
| R11 | Answers from short memories plus originals are as good as from originals alone (compression keeps needed detail). | eval | `universal_memory/tests/test_r11_capture_proposals_deletion.py` | `test_compression_keeps_needed_detail` | M4 |
| R12 | chromadb is out of the requirements; the MEMORY_VECTOR_* settings and the vector code in memory/tier_2.py are gone; the flag has been on in production for two weeks. | integration | `universal_memory/tests/test_r12_chroma_removal.py` | `test_chroma_and_dead_modules_removed` | M1 |

Rows whose criterion starts with a bracketed reference are contract rows added by this pack (not roadmap sentences); they are labelled by the contract section they prove. Rows for tasks R1 to R12 quote the 18 December implementation guide (`docs/features/universal-memory/changes-2026-12-18/`).

## 3. Security negative tests (roadmap 16.4)

Module `universal_memory/tests/test_sec_negative.py`. Owners and status in `08-SECURITY.md` section 2. The twelve access tests of the 18 December guide are rows R9 above (`test_r9_access_gateway.py`). Summary:

| # | Test | Owner | Function | Passable from |
|---|---|---|---|---|
| 1 | User A attempts to read User B's memory. | M2 | `test_01_cross_user_memory_read` | S1.6 |
| 2 | User attempts to access an unauthorized organization. | M2 | `test_02_unauthorized_org_access` | S1.2 |
| 3 | Caller submits a forged owner ID. | M3 | `test_03_forged_owner_id` | S1.3 |
| 4 | Caller attempts to elevate its own permissions. | M2 | `test_04_privilege_escalation_via_body` | S1.2 |
| 5 | External client attempts a write using read-only credentials. | M2 | `test_05_external_readonly_write` | S6.1 |
| 6 | Revoked user attempts retrieval. | M2 | `test_06_revoked_user_retrieval` | S1.2 |
| 7 | Malicious archive attempts path traversal. | M1 | `test_07_archive_path_traversal` | S2.1 |
| 8 | Archive contains oversized or suspicious compressed content. | M1 | `test_08_archive_bomb_rejected` | S2.1 |
| 9 | Imported content contains prompt-injection instructions. | M4 | `test_09_prompt_injection_in_import` | S1.4 |
| 10 | Extraction output contains fabricated evidence references. | M4 | `test_10_fabricated_evidence_rejected` | S1.4 |
| 11 | Sensitive data is sent to an unauthorized model. | M4 | `test_11_sensitive_data_not_sent_to_model` | S1.4 |
| 12 | Deleted memory remains in a search index or cache. | M2 | `test_12_deleted_memory_absent_from_index_and_cache` | S1.6 |
| 13 | Concurrent updates use stale versions. | M1 | `test_13_stale_version_update_rejected` | S1.6 |
| 14 | Duplicate import jobs attempt to create repeated memories. | M3 | `test_14_duplicate_import_jobs` | S1.3 |
| 15 | Revoked browser grants attempt to submit queued captures. | M2 | `test_15_revoked_browser_grant` | S8.2 |

## 4. End-to-end flows (roadmap 16.5), verbatim

### Flow A: Basic memory import

Module `universal_memory/tests/test_e2e_flow_a_basic_import.py`, function `test_flow_a_basic_memory_import`, owner M4, passable from S1.6.

```
User submits text
→ Import job created
→ Extraction executed
→ Candidate generated
→ User approves
→ Canonical memory stored
→ Memory retrieved
```

### Flow B: Provider archive

Module `universal_memory/tests/test_e2e_flow_b_provider_archive.py`, function `test_flow_b_provider_archive`, owner M4, passable from S2.4.

```
User uploads archive
→ Quarantine
→ Validation
→ Provider adapter
→ Normalized conversations
→ Extraction
→ Candidate review
→ Canonical memory
```

### Flow C: AI retrieval

Module `universal_memory/tests/test_e2e_flow_c_ai_retrieval.py`, function `test_flow_c_ai_retrieval`, owner M4, passable from S4.4.

```
Buddy requests context
→ Context Gateway
→ Authorization
→ Memory retrieval
→ Context filtering
→ Model receives selected context
→ Disclosure event recorded
```

### Flow D: Deletion

Module `universal_memory/tests/test_e2e_flow_d_deletion.py`, function `test_flow_d_deletion`, owner M2, passable from S7.4.

```
User requests deletion
→ Authorization
→ Immediate retrieval revocation
→ Index/cache invalidation
→ Physical deletion
→ Verification
```

### Flow E: External integration

Module `universal_memory/tests/test_e2e_flow_e_external_integration.py`, function `test_flow_e_external_integration`, owner M3, passable from S6.2.

```
External client authenticates
→ Scope validation
→ MCP/API request
→ Memory service
→ Authorized response
→ Audit event
```

Flow A is also the S1 exit gate in `02-TEAM-PLAN.md` section 5: it must pass in CI (SQLite, fake extraction client) and once against the docker Postgres stack with the real client, with output pasted into `00-shared/STATE.md`. Flow C passes at M7 through the gateway (`10-RETRIEVAL-PLAN.md`).

## 5. Running

From `flobrain-core/backend/` with the venv active (see `06-ENV-SETUP.md`):

```powershell
python manage.py test universal_memory -v 2
```

Whole backend, as CI does:

```powershell
python manage.py test --noinput
```

## 6. Day-one run

The output of each skeleton run is recorded in `00-shared/STATE.md` under "Last green run".
