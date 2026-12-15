- projectname - querycraft
- used pw commandsto create
- git repo initialize kia and named the default branch to main
- opened it in vsc by code . in powershell
- created readme.md and notes
- staged both be4 commit

## phase 0 - repo and issue setup (2026-12-15)

### what
- pushed `feature/sql-tokenizer` and merged PR #3 into `main`.
- issue #2 closed automatically when the PR merged.
- reset `feature/sql-parser` to the new `main` so parser work starts clean.
- created the issue backlog from #4 to #13.

### why
- finish the tokenizer as a reviewable PR before starting new code.
- keep `main` clean and branch every new issue from it.
- one issue per chat keeps each change small and easy to review.

### how
- ran `python -m pytest tests/test_tokenizer.py -q` (9 passed) before pushing.
- opened PR #3 and squash-merged it with `gh pr merge 3 --squash --delete-branch`.
- github shares numbering between issues and prs, so the pr took #3 and the issues became #4 to #13; retitled each issue to match its real number.
- backlog: #4 parser, #5 storage, #6 planner/executor, #7 indexing, #8 api, #9 ui shell, #10 ui integration, #11 frontend tests/e2e, #12 docs, #13 ci.
