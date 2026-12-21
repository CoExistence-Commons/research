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
