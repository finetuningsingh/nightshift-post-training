---
type: reference
title: Model protocols
description: How the optional chat and Responses clients treat calls, state and tokens.
timestamp: 2027-01-01T17:44:00Z
---

# Model protocols

The Glimmer studies used the Muse Code runtime. The general-purpose task runner also has optional model API clients. No API is needed to replay the results or run the scripted exercise.

## Chat Completions versus Responses

The default runner uses `MetaChatClient`. A role configured with `api = "responses"` uses `MetaResponsesClient`. This second client remains **untested against the real service**. Its [implementation](../nightshift/models/responses.py) documents the assumptions checked with the [local test server](../tests/support/fake_meta_server.py).

The Responses client requests `store=false` and may carry `reasoning.encrypted_content` between turns. The client treats these items as opaque state and discards them on restart. This request setting cannot determine a provider's logging or retention policy. Review the provider's terms before sharing any input. The `allow_partner_responses` option changes which endpoints may receive a request. Leave it off unless you understand and trust the destination.

The [price table](../nightshift/models/pricing.py) records historical assumptions in US dollars per million tokens. It uses the Spark 1.3 rate for unknown models. Confirm current rates and spending limits with the provider before any live call.

A successful response from a test double only verifies the local protocol handling. Available models, quotas, prices and accepted request fields can change. Review the [security model](security.md) before enabling an external provider.
