# Repository validation — initial full research inventory

The existing required GitHub Actions job, `coex-bootstrap-check`, exercises the schema, identity, storage, history, and production-format checks using clearly fictional test fixtures. The job verifies the exact proposal and test-merge trees, or a committed main snapshot. The native route permits only the first complete metadata-only inventory from the empty preparation tree. It does not grant owner approval, allocate identifiers or publish material automatically. The checks are technical tests, not an editorial decision, source verification, rights clearance or release approval.

Repository changes must be submitted as reviewed, protected pull requests. The current sole-maintainer phase requires explicit owner approval of the exact reviewed base/head and scope. No external App, credentials, registration service, check-publication API or deployment. The owner reviews workflow and dependency changes separately and checks the actual Actions run for the current PR. Native Actions does not authenticate an independent verifier when a candidate edits its workflow. No untrusted write access or research intake is authorised.

The prior bootstrap files and licence notices remain. Subject to explicit owner approval of this technical integration, the project-authored validation software (scripts, schemas, tests, configuration, and corresponding workflow) is proposed for designation under the existing [MIT Licence](LICENSES/MIT.txt). Fictional fixtures are not CoEx research, allocated project identifiers, factual citations or contributor records. The original research licence remains separate. External Python packages retain their own licences and are not bundled.

Local verification using reviewed Python 3.12 dependencies:
```sh
python -m pip install -r requirements-dev.txt
for test in schema review storage identity loader production ci acceptance; do
  python -B "tests/run_${test}_tests.py" || exit 1
done
```

Review the GitHub Actions result and existing required-check protection before merging. The complete initial inventory file scope is deliberately explicit; future changes require a reviewed technical update. Do not upload private source exports, review bundles or credentials. Technical pull requests must contain no real research.

## Pilot correction and withdrawal rehearsal

This is a technical rehearsal for the approved, **unpublished** pilot hierarchy, not an enabled live route. The existing `validate_maintenance` function in `scripts/validate_production.py` reuses committed-object, schema, graph, ledger and historical validation. It requires the explicit operation (`correction` or `withdrawal`) and exact existing target IDs. The native Actions data path permits the first metadata-only registration only; live maintenance remains disabled. These cases run within `tests/run_production_tests.py` in disposable fictional Git histories only. No actual owner approval is simulated as authoritative.

- **Correction:** amend only an existing approved collection, section, topic or planned question's title, summary, parent or order. Confirm it is the same inquiry. Preserve the ID, route, source provenance, attribution, rights, legacy references, all accepted prose/revision metadata, methodology and ledger bytes. No additions, publication, Discussion activation or other technical changes in that proposal.
- **Withdrawal:** retain the record and all its other fields, set `lifecycle` to `retired` and `publication_state` to `withdrawn`, and retire the corresponding allocation without removing it or incrementing the sequence. A whole affected approved hierarchy can be withdrawn together if no retained live record depends on it. Reject stranded children, non-withdrawn relationships or related approved/publication records. Do not silently cascade changes, reactivate or recycle retired identities, rewrite an earlier revision, or use a destructive revert.
- **Owner control:** once live operations are separately authorised, review a single direct-child proposal from current main; document exact base, head, full tree, operation, target IDs, public-safe reason, retained rights and dependency assessment in the PR. Require current validation and existing branch protection. Verify ordered parents and identical tree after any authorised merge. Changes in base, head, scope or rights invalidate the decision; stop and review again. The helper performs technical checks only, not editorial or rights authentication.
- **Limit:** retirement is a lifecycle decision, not a takedown or revocation of historical Git exposure. It retains already cleared content and historical metadata. The rehearsal does not modify published material, withdraw methodology, edit historical revisions, delete records, activate Discussions or resolve disputed rights. Any material that may not remain public requires separate containment/redaction and restoration review, and the project must not proceed until that path is resolved. No publication/renderer behavior is claimed.

## First controlled registration — native technical scope

The same required Actions job and read-only workflow are unchanged. On the empty
48-file main, a registration proposal must be a single direct-child commit
adding exactly 8,924 canonical files: one collection, 17 sections, 325 topics,
8,578 planned questions, one allocation ledger, and approved methodology v0.11
JSON and corresponding Markdown guidance. Every section contains at least one
topic and every topic at least one question; each question has its governing
question in its summary, its distinct historical number and an ID-based route,
with no individual WordPress post/URL alias, Discussion, opening or synthesis.
Each section and topic retains its distinct historical WordPress post ID and URL.
Historical section, topic and question numbers must be distinct within each type
and agree with parent mappings; historical gaps and lettered identifiers are
not renumbered. Permanent ID allocations remain contiguous and independent.
Committed blobs are read in bounded verified batches for full-inventory scale.
The existing production-format schema, ledger, provenance and history checks
remain mandatory. The method inventory is exactly seven lenses, forty factors
and three principles. All 48 existing files must be preserved byte-for-byte in
the data PR. No relationships, publication records, body files, extra allocations,
raw source material or mixed technical changes are admitted.

The checker verifies structure, scope and declared metadata, not the exact
historical source text or actual rights. The owner's separate private review
must confirm all 8,578 exact inventory questions, supporting metadata, methodology,
provenance, rights and source fingerprints **before the public branch/PR is
pushed**. Public Git history itself is disclosure. Owner approval of exact
base/head/tree and scope, current required check, normal merge and exact
post-merge verification remain mandatory. No code fabricates an approval.
Validate the accepted 8,972-file main from exact committed objects. Subsequent
data changes, including corrections, withdrawals, expansions and deletion of
the inventory, fail closed in this route until separately reviewed technical policy
changes; technical-only PRs may continue with every accepted data file intact.

All tests generate explicitly fictional production-format records inside
temporary local repositories. No actual research or allocated IDs are shipped
by the technical overlay. This route authorises no publication, deployment,
Discussion activation, unrelated intake or WordPress change. Only the separate
owner-approved initial metadata registration is within scope.
