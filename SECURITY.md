# Security policy

Nightshift is a research archive that runs code written by language models. One person maintains it. The response times below are targets for that one person, and there is no on-call support.

## Report a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/finetuningsingh/nightshift-post-training/security/advisories/new). Please do not put vulnerability details in a public issue, discussion or pull request.

If the private form is unavailable, open a public issue that says only that you need a private contact. Leave out the affected component and how the problem works. The maintainer will arrange a private channel.

A useful report includes

- the commit or release you tested
- your Python version, operating system and the isolation mode printed by `python3 -m nightshift doctor`
- the smallest input that shows the problem, and what you expected
- what an attacker gains, and what access they need first

Remove API keys, login files, private prompts and evaluation data from logs before you send them. If you found someone else's data, stop there and say so in the report without copying it.

## What happens next

| Step | Target |
| --- | --- |
| Acknowledge the report | Within 7 days |
| Say whether it is accepted, and how serious it looks | As soon as it has been reproduced |
| Release a fix or publish a mitigation | Within 90 days of the report |

If a fix will take longer than 90 days, the maintainer will tell you why and agree a disclosure date with you. Please keep the details private until a fix is out or that date arrives. Accepted vulnerabilities are published as GitHub security advisories that name the affected and fixed versions. You will be credited if you want to be. There is no bug bounty.

## Supported versions

Security fixes go to the latest release. Before the first release, they go to the latest commit on `main`. Older commits and the code as it ran in the historical studies receive no fixes.

## Research limits and safe harbour

Test on your own machine, with your own accounts and synthetic data. Use an isolated container or virtual machine with no credentials in it.

Please do not

- test against the maintainer's accounts, servers or rented machines
- attack Meta, Thunder Compute, Vast.ai, Hugging Face, GitHub or any other third party through this project
- access, change or keep other people's data
- run denial-of-service, spam or social engineering tests

If you follow this policy in good faith, the maintainer considers your research authorized and will not take or support legal action against you over it. This covers Nightshift only. The maintainer cannot grant permission on behalf of other companies or projects.

## Expected behavior

These follow from the design, and a report about one of them alone will be closed with a pointer here. The [security model](docs/security.md) explains each one.

- A task is code. Running a task, its grader or its data generator gives that code the access of your user account, subject to the isolation mode.
- Process isolation is best effort. In every mode, experiment code can write to paths outside its workspace that your user can write to.
- In `unshare-net` and `none`, experiment code can read the trusted grader, the labels and the ledger. In `none` it can also use the network.
- `nightshift serve RUN_DIR --allow-remote` serves the dashboard without authentication.
- The ledger's hash chain detects edits by comparison. Someone who can rewrite the whole file can produce a new consistent chain unless you recorded the head elsewhere.
- A training recipe runs with the full access of the login user on the rented machine it was sent to.
- The CORAL researcher container has network access and a copy of one Muse login, so an agent inside it can use that login.

## What should never happen

Please report any of these privately.

- A model API key, provider token or login file appears in a ledger, log, report, dashboard response or exception message.
- An API key is sent to a host other than the configured one, follows a redirect, or is sent to a remote model API over plain HTTP by the chat client, Responses client or lab metering proxy.
- Under `userns`, experiment code reads or changes the trusted directory or the ledger, or reaches the network.
- A run reports a stronger isolation mode than the one it applied.
- A sealed score reaches a supervisor, implementer or researcher before the protocol reveals it.
- A claim of improvement passes the finish gate without the required replication.
- A dashboard bound to loopback answers a request from another origin, serves a file outside its fixed list, or changes a run.
- A recipe archive writes outside its destination, or a file fetched from a rental chooses its own path on the control host.
- Nightshift deletes a rental that its ledger does not own, or creates one past the configured spending limit.
- The offline demo, result replay or default test command contacts a live model or GPU provider.
