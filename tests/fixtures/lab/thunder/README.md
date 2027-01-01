Synthetic fixtures for `tests/test_lab_gpu_thunder.py`.

Every file in this directory is independently authored minimal synthetic test data modeled on the Thunder Compute REST API endpoint paths and JSON field shapes exercised by `nightshift.lab.gpu_thunder`.

* `synthetic_contract.json` lists the five API paths, HTTP methods, and minimal field schemas that `ThunderProvider` relies on.
* `pricing.json` holds invented hourly and resource rates for quote arithmetic tests.
* `status.json`, `list_*.json`, `create_201.json`, and `error_400.json` hold synthetic response payloads using documentation-range IP addresses, synthetic instance identifiers, and fake SSH public keys.
