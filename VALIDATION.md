# Repository validation — preparation phase

The existing required GitHub Actions job, `coex-bootstrap-check`, exercises the schema, identity, storage, history, and production-format checks using clearly fictional test fixtures. The canonical directories contain only placeholders. The job verifies the exact proposal and test-merge trees, or a committed main snapshot. It rejects canonical research data during this preparation phase; later owner-authorised changes are needed before actual registration. The checks are technical tests, not an editorial decision, source verification, rights clearance or release approval.

Repository changes must be submitted as reviewed, protected pull requests. The current sole-maintainer phase requires explicit owner approval of the exact reviewed base/head and scope. No external App, credentials, registration service, check-publication API or deployment. The owner reviews workflow and dependency changes separately and checks the actual Actions run for the current PR. Native Actions does not authenticate an independent verifier when a candidate edits its workflow. No untrusted write access or research intake is authorised.

The prior bootstrap files and licence notices remain. Subject to explicit owner approval of this technical integration, the project-authored validation software (scripts, schemas, tests, configuration, and corresponding workflow) is proposed for designation under the existing [MIT Licence](LICENSES/MIT.txt). Fictional fixtures are not CoEx research, allocated project identifiers, factual citations or contributor records. The original research licence remains separate. External Python packages retain their own licences and are not bundled.

Local verification using reviewed Python 3.12 dependencies:
```sh
python -m pip install -r requirements-dev.txt
for test in schema review storage identity loader production ci acceptance; do
  python -B "tests/run_${test}_tests.py" || exit 1
done
```

Review the GitHub Actions result and existing required-check protection before merging. The workflow's preparation-only file scope is deliberately explicit; future changes to scope require a reviewed technical update. Do not upload private source exports, review bundles, credentials or real research.

## Pilot correction and withdrawal rehearsal

This is a technical rehearsal for the approved, **unpublished** pilot hierarchy, not an enabled live route. The existing `validate_maintenance` function in `scripts/validate_production.py` reuses committed-object, schema, graph, ledger and historical validation. It requires the explicit operation (`correction` or `withdrawal`) and exact existing target IDs. The native Actions data path still rejects all registration; these new cases run within `tests/run_production_tests.py` in disposable fictional Git histories only. No actual owner approval is simulated as authoritative.

- **Correction:** amend only an existing approved collection, section, topic or planned question's title, summary, parent or order. Confirm it is the same inquiry. Preserve the ID, route, source provenance, attribution, rights, legacy references, all accepted prose/revision metadata, methodology and ledger bytes. No additions, publication, Discussion activation or other technical changes in that proposal.
- **Withdrawal:** retain the record and all its other fields, set `lifecycle` to `retired` and `publication_state` to `withdrawn`, and retire the corresponding allocation without removing it or incrementing the sequence. A whole affected approved hierarchy can be withdrawn together if no retained live record depends on it. Reject stranded children, non-withdrawn relationships or related approved/publication records. Do not silently cascade changes, reactivate or recycle retired identities, rewrite an earlier revision, or use a destructive revert.
- **Owner control:** once live operations are separately authorised, review a single direct-child proposal from current main; document exact base, head, full tree, operation, target IDs, public-safe reason, retained rights and dependency assessment in the PR. Require current validation and existing branch protection. Verify ordered parents and identical tree after any authorised merge. Changes in base, head, scope or rights invalidate the decision; stop and review again. The helper performs technical checks only, not editorial or rights authentication.
- **Limit:** retirement is a lifecycle decision, not a takedown or revocation of historical Git exposure. It retains already cleared content and historical metadata. The rehearsal does not modify published material, withdraw methodology, edit historical revisions, delete records, activate Discussions or resolve disputed rights. Any material that may not remain public requires separate containment/redaction and restoration review, and the project must not proceed until that path is resolved. No publication/renderer behavior is claimed.
