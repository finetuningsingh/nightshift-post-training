# Contributing

Nightshift is a paused research project, kept open so others can inspect it and build on it. One person maintains it in their spare time. Small, focused fixes are the easiest to review.

## What helps

- A bug you can reproduce offline
- A mistake in a calculation, a claim or the documentation
- A gap in the sandbox, auditor, budget or replication checks
- Better tests for existing behavior

Open an [issue](https://github.com/finetuningsingh/nightshift-post-training/issues) before you start on a feature, a new provider, a new dependency or a change to an experiment's decision rule. That way you find out whether it fits before you spend time on it. Questions go in issues too.

Report vulnerabilities through [the private process](SECURITY.md).

## Make a change

Read [what leaves your machine](docs/security.md#what-leaves-your-machine) first. You need Linux on x86-64, Git, Python 3.12 and Docker. You do not need a model account or a GPU.

1. Fork and clone the repository, then create a branch.
2. Run the checks before you change anything, so you know they pass on your machine.

   ```sh
   bash scripts/check.sh
   ```

3. Fix one problem. Add a test that fails without the fix and passes with it.
4. Run `git add` on any new files, because the checks only see files that Git tracks. Then run `bash scripts/check.sh` again.
5. Open a pull request. Say what was wrong, what you changed, what you ran and what you did not check.

[The development guide](docs/development.md) shows how to run a single test and where the code lives.

## Keep it safe and reproducible

- Run tests and demos in the offline container. Nightshift executes generated code.
- Treat test inputs as data. Give hostile strings to the function under test, never to a shell.
- Do not spend money or use live accounts to test a pull request. If a change can only be confirmed live, say that it is unconfirmed.
- Use invented data. Leave out keys, session transcripts, private prompts, evaluation rows, recorded provider responses, model weights and personal paths.
- Label simulated results, and do not present them as evidence that a model improved.
- Update the documentation in the same pull request when you change a command, a setting, network access, stored data or a security control.

## License and authorship

Contributions are accepted under the [MIT license](LICENSE). By submitting one, you confirm that you have the right to do so. There is no separate agreement to sign.

You may use AI tools. You must understand the change, have tested it and have the right to submit it.

If you copy or adapt someone else's work, add its source, revision, copyright, license and your changes to [NOTICE](NOTICE). Material under another license keeps that license. Ask in an issue first if you are unsure whether it is compatible.

## Review

The maintainer, [@finetuningsingh](https://github.com/finetuningsingh), decides what is merged. Replies may take a while, and some good changes will not fit a paused project. You are free to fork it.

Be respectful and keep criticism about the work. The maintainer may close or remove abusive posts. Report harassment through [GitHub's abuse form](https://docs.github.com/en/communities/maintaining-your-safety-on-github/reporting-abuse-or-spam).
