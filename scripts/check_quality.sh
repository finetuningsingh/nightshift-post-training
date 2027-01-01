#!/usr/bin/env bash
# The build installs the tools from docker/ci. This stage needs no network.
set -euo pipefail

actionlint .github/workflows/ci.yml
shfmt -i 2 -ci -d scripts/*.sh
shellcheck scripts/*.sh
# The optional training payloads include scripts that source shared files.
# Preserve the historical recipe text and flag errors and warnings here.
find nightshift -type f -name '*.sh' -exec shellcheck --severity=warning {} +
ruff format --check .
ruff check --select E9,F .
# Bandit rules for dynamic code, unsafe deserialization, shell invocation,
# insecure temporary paths, TLS verification and SQL/template injection.
ruff check --select S102,S103,S108,S301,S302,S307,S324,S501,S506,S602,S608,S609,S610,S611,S701,S702 nightshift scripts examples
mypy nightshift examples scripts/check_docs.py scripts/check_source.py scripts/check_dist.py scripts/replay_results.py
