# Release checklist

- [ ] Replace any placeholder owner/repository references in docs as needed.
- [ ] Review MIT copyright attribution.
- [ ] Run Python compile and unit tests.
- [ ] Run `claude plugin validate ./plugins/kor-hoca`.
- [ ] Run `claude plugin validate .` for the marketplace.
- [ ] Test local load with `claude --plugin-dir ./plugins/kor-hoca`.
- [ ] Run Blender render and mesh audit on a sample `.blend` in a Blender-equipped environment.
- [ ] Inspect sample reports for local paths or sensitive project details.
- [ ] Publish repository as Public.
- [ ] Confirm GitHub Actions passes.
- [ ] Create release tag `v3.1.1` after validation.
