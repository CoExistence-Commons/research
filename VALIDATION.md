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

## Stage 5.3 — reviewed editorial context and illustrative scenario revisions

This section supersedes the complete post-registration freeze only for **new,
versioned context and scenario revision pairs**. All original 8,921 entity
records, identity allocations, historical references, methodology, and existing
approved editorial revisions remain byte-for-byte protected. No live research
activation, Discussion mapping, question wording change, reparenting, removal,
additional entity allocation, synthesis, deployment, or WordPress integration
is enabled by this route.

- The existing publication schema and bucket convention support two additional
  kinds: `context` (registered section/subtopic only) and `scenario` (registered
  question only). A revision is a JSON metadata/Markdown body pair in the existing
  research hierarchy, e.g.
  `research/COEX-S/0001-0500/COEX-S0001/context-v001.{json,md}` and
  `research/COEX-Q/0001-0500/COEX-Q0001/scenario-v001.{json,md}`.
  These are supplementary editorial records, not opening or synthesis records,
  and do not replace the registered governing research question. The original
  question can remain planned.
- Context Markdown must contain exactly the two labels
  `## Governing philosophical question` and `## Description`, separated from
  their plain-text contents by blank lines. Scenarios contain bounded plain
  text and must explicitly declare `fictional: true`. Plain-text fields do not
  allow raw HTML, code, headings or external links. A future renderer must still
  escape content; structural validation does not establish scholarly quality.
- Both kinds require `publication_state: approved`, named attribution and
  approver, approval timestamps, independently cleared original-record rights
  under CC BY-NC-SA 4.0, and explicit fingerprinted provenance. The new mandatory
  `body_sha256` binds the exact Markdown bytes, and `source_entity_sha256` binds
  the exact existing canonical entity JSON. Context provenance is editorial
  and/or WordPress with recorded fingerprints; scenarios use editorial
  provenance and identify the hypothetical illustration. The validator does
  not itself verify original authorship, the truth of assertions, scenario
  neutrality, rights or consent.
- New revisions are positive, contiguous within entity/kind, with exact
  previous_version and canonical paired paths. A content PR may only add such
  pairs. It cannot edit any pre-existing file, including earlier versions,
  code, workflows, the original inventory, licences and methodology. Technical
  PRs may continue to modify existing allowed technical files with all accepted
  data (including the new revision pairs) preserved. A normal exact two-parent
  merge, same-tree binding, up-to-date base and required Actions check are still
  mandatory on PR and main.
- **A public branch itself discloses content.** Before any real editorial pair
  is pushed, the project owner must separately review and approve the exact
  proposed data, including original source rights, appropriate attribution and
  licence scope, and confirm the exact commit/tree for public Git registration.
  The private workbench is not the canonical repository and its draft contents
  are not owner-approved merely by being saved there. The required check tests
  shape, scope and history; it cannot authenticate a self-declared owner
  approval. Do not generate fictional approval evidence for live data.
- The technical overlay itself includes no real editorial content, original
  descriptions, scenarios, logo assets, private drafts or original exports.
  Software/test changes follow the existing MIT software convention. New
  actual editorial registration, site generator integration and public-site
  deployment are separate decisions. No production renderer added here. Do not
  publish a private draft overlay or use this route to migrate full analyses.

## Stage 7.3 — research activation overlays (technical gate)

This section extends Stage 5.3 only for separately approved first activations.
The canonical entity records retain their exact registered bytes (including
the original planned lifecycle, null Discussion mapping and no synthesis).
A validated, accepted activation overlay supplies the **effective** active
state and canonical Discussion link. Editorial fingerprint binding and
all existing licence, identity, methodology and historical controls remain
unchanged. A renderer must derive the effective state from the accepted
overlay; it must not treat the unchanged source question as the effective state
when an overlay exists. This infrastructure change itself activates nothing.

### Record and path

Each registered question may acquire one immutable JSON record at
`registry/activations/{range}/{id}/activation-v001.json`, using the existing
500-ID buckets. Only version 1, event `activate`, is admitted. The exact
required members are:

- `schema_version` ("1.0"), `entity_id`, `version` (integer 1), `event`
  ("activate").
- `source_entity_sha256`: SHA-256 of the exact registered question JSON.
- `discussion`: exactly `repository`, `number`, `node_id`, `url`, `title`,
  `category`. The repository is CoExistence-Commons/research and the URL must
  match its positive Discussion number exactly. The title is the exact original
  registered title prefixed by the permanent ID in square brackets and a space.
  The category is the existing Research category for the parent section (strip
  the historical "Section N: " prefix; Section 12 uses the existing corrected
  spelling "Dependency" in Discussions, not the registered "Dependancy").
  Discussion numbers and node IDs are globally unique across activation records.
- `opening_sha256`: SHA-256 of the exact UTF-8 opening Markdown returned by
  GitHub (not rendered HTML, not comments or private archives).
- `discussion_verified_at`, `approved_at`: UTC ISO timestamps to whole seconds
  with trailing Z; approval cannot precede verification.
- `approved_by`: owner-reviewed public approver name, not private contact
  information or a signature.

The record has a strict field set and an 8 KiB byte limit. No actual posts,
credentials, contributor submissions, approval receipts or archival exports
are included. One question cannot be activated twice or share a Discussion.
Activation history cannot be rewritten or deleted. A batch may only ADD
activation overlays, one per selected question. No mixed editorial, technical,
synthesis, relationship, inventory or general registration changes. The
ordinary registration validator refuses activation changes; the native trusted
repository gate handles the narrowly scoped addition. Existing editorial
revisions can still append in a separate PR after activation. Legacy pilot
maintenance fails closed after activation. Correction, suspension, reassignment,
retirement and synthesis require separately reviewed lifecycle policy.

### Owner-controlled operational procedure (not enabled by the ZIP)

1. Verify the approved Participation and Community Guidelines are posted,
   the private contact route works, and moderation is ready. Keep general
   research submissions closed until separately approved.
2. Select exact question IDs and inspect the approved current entity/edition.
   Obtain owner approval before creating any actual Discussion. Search existing
   Discussions by exact ID; do not create duplicates. Use the corresponding
   section category, with the exact ID and title. Use only approved public
   metadata and a neutral opening; do not include unapproved analyses,
   scenarios, personal details or material from private drafts. Stage opening
   and controlled invitation separately if needed.
3. Independently inspect the actual live GitHub Discussion's repository,
   number, node ID, URL, category, exact title, opening Markdown, and state.
   Record the opening hash and the actual verification timestamp. The checks
   are offline and cannot authenticate a self-declared attestation, confirm
   that a Discussion exists, confirm its content, or ensure it remains open.
4. Prepare an offline single-parent candidate from the exact current protected
   main, with only the new overlay files. Review the exact candidate, rights,
   Discussion bindings and owner decision before any public push. Required
   Actions success, normal merge ancestry, exact tree and post-merge verification
   remain mandatory. Record the effective active state only from accepted main.
5. Update the canonical portal, search and deployment tooling to derive and
   verify effective states before deploying any activation. Existing Stage 5.4–5.7
   tools are pinned to the older technical checkpoint and must not be bypassed
   to accommodate the new technical revision. Coordinate with concurrent
   editorial work before moving those tools to the new checkpoint.

This first infrastructure-only PR permits no public opening, live activation,
new research identifiers, synthesis, automated moderation or WordPress change.


## Native community Discussion forms (Step B.2)

The populated repository may contain up to four non-executable UTF-8 YAML
files under `.github/DISCUSSION_TEMPLATE/`, matching the approved category
slugs: research-proposals, research-corpus, lexikon and
project-methodology-feedback. No other new technical path is allowed.
Each form is limited to 32 KiB and must not be empty. The owner reviews
the actual form fields and GitHub rendering before inviting contributions.
The scope check is not a YAML semantic validator or a contribution licence
agreement.

A form-only technical PR may add, update or remove any of these four
files. No concurrent change to another path is allowed in that PR.
An editorial or activation batch must preserve every existing template
byte-for-byte, and cannot add or remove a template. Existing canonical
inventory, methodology, historical overlays, required check and workflow
remain protected. This amendment adds no actual forms or Discussions, does
not launch collaboration, and does not grant permission to register
new Lexikon or Corpus records.
