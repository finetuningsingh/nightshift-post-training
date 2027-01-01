"""Vast adapter checks. Runs in the documented offline CPU container.
Untrusted test values are data passed to functions, never shell input.
"""

import unittest
from unittest.mock import Mock
from nightshift.lab.gpu_vast import VastProvider, LABEL_PREFIX
from nightshift.lab.contracts import (
    CreateAmbiguous,
    CreateRejected,
    GpuProvider,
    OwnershipError,
    ProviderUnavailable,
    Shape,
    owner_tag_of_key,
    BudgetSpec,
    Quote,
    BudgetExhausted,
)
from nightshift.lab.gpu_rentals import RentalManager
from nightshift.lab.model_server import GpuTicker, _gpu_cap_minutes
from tests.support.lab_fake_gpu import FakeMeter
from pathlib import Path

KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITestKey"
SHAPE = Shape("a100", 1, 8, 200)
OFFER = {
    "gpu_name": "A100 SXM4",
    "num_gpus": 1,
    "gpu_ram": 81920,
    "disk_space": 300,
    "cuda_max_good": 13.0,
    "id": 42,
    "dph_total": 1.2,
    "cpu_cores_effective": 8,
    "inet_down_cost": 0.002,
    "inet_up_cost": 0.004,
}
ROW = {
    "id": 123,
    "label": LABEL_PREFIX + owner_tag_of_key(KEY),
    "actual_status": "running",
    "start_date": 1793846000,
    "ssh_host": "ssh.example.test",
    "ssh_port": 2222,
}


class VastTests(unittest.TestCase):
    def setUp(self):
        self.p = VastProvider("TEST_VAST_TOKEN", 42)
        self.p._call = Mock(side_effect=self.reply)
        self.list_doc = {"instances": [dict(ROW)]}
        self.offer_doc = {"offers": [dict(OFFER)]}
        self.create_doc = {"success": True, "new_contract": 123}
        self.attach_doc = {"success": True}

    def reply(self, method, path, body=None):
        if path.startswith("/api/v1/instances"):
            return 200, self.list_doc
        if path == "/api/v0/bundles/":
            return 200, self.offer_doc
        if method == "PUT":
            return 200, self.create_doc
        if path.endswith("/ssh/"):
            return 200, self.attach_doc
        if method == "DELETE":
            return 200, {"success": True}
        raise AssertionError((method, path))

    def test_image_override_requires_a_digest(self):
        for tag in ("training:latest", "training@sha256:abc", "training@sha256:" + "0" * 64 + "\n"):
            with self.assertRaises(ProviderUnavailable):
                VastProvider("TEST_VAST_TOKEN", 42, image=tag)
        image = "registry.example:5000/training@sha256:" + "1" * 64
        self.assertEqual(VastProvider("TEST_VAST_TOKEN", 42, image=image).image, image)

    def test_protocol_and_no_credential_repr(self):
        self.assertIsInstance(self.p, GpuProvider)
        self.assertIn("offer_id=42", repr(self.p))

    def test_quote_includes_allocated_storage_and_transfer_reserve(self):
        q = self.p.quote(SHAPE)
        self.assertEqual(q.usd_per_hour, 1.2)
        self.assertAlmostEqual(q.fixed_usd, 0.232)
        self.assertEqual(self.p._call.call_args.args[2]["allocated_storage"], 200)

    def test_quote_refuses_missing_offer_or_unknown_fee(self):
        self.offer_doc = {"offers": []}
        with self.assertRaises(ProviderUnavailable):
            self.p.quote(SHAPE)
        self.offer_doc = {"offers": [dict(OFFER)]}
        del self.offer_doc["offers"][0]["inet_down_cost"]
        with self.assertRaises(ProviderUnavailable):
            self.p.quote(SHAPE)

    def test_quote_refuses_negative_or_nonfinite_prices(self):
        for value in (-1, float("nan"), True):
            self.offer_doc = {"offers": [dict(OFFER, dph_total=value)]}
            with self.assertRaises(ProviderUnavailable):
                self.p.quote(SHAPE)

    def test_no_cpu_or_gpu_substitution(self):
        with self.assertRaises(ProviderUnavailable):
            self.p.quote(Shape("h100", 1, 8, 200))
        self.offer_doc = {"offers": [dict(OFFER, cpu_cores_effective=4)]}
        with self.assertRaises(ProviderUnavailable):
            self.p.quote(SHAPE)

    def test_list_returns_stable_id_key_marker_and_ssh(self):
        i = self.p.list_instances()[0]
        self.assertEqual(
            (i.handle, i.owner_tag, i.host, i.port, i.user),
            ("123", owner_tag_of_key(KEY), "ssh.example.test", 2222, "root"),
        )
        self.assertEqual(i.status, "RUNNING")

    def test_foreign_rows_are_unowned_and_cannot_be_deleted(self):
        self.list_doc = {"instances": [dict(ROW, label="someone-elses-run")]}
        self.assertIsNone(self.p.list_instances()[0].owner_tag)
        with self.assertRaises(OwnershipError):
            self.p.delete("123", owner_tag_of_key(KEY))
        self.assertFalse(any(c.args[0] == "DELETE" for c in self.p._call.call_args_list))

    def test_malformed_list_raises_and_exists_returns_unknown(self):
        self.list_doc = {"instances": [{"id": True}]}
        with self.assertRaises(ProviderUnavailable):
            self.p.list_instances()
        self.assertIsNone(self.p.exists("123"))

    def test_create_labels_by_fresh_key_and_explicitly_attaches_it(self):
        receipt = self.p.create(SHAPE, KEY)
        self.assertEqual(receipt.handle, "123")
        put = next(c for c in self.p._call.call_args_list if c.args[0] == "PUT")
        self.assertEqual(put.args[2]["label"], ROW["label"])
        self.assertRegex(put.args[2]["image"], r"^pytorch/pytorch@sha256:[a-f0-9]{64}\Z")
        self.assertEqual(
            self.p._call.call_args.args,
            ("POST", "/api/v0/instances/123/ssh/", {"ssh_key": KEY}),
        )

    def test_refusal_and_ambiguous_create_are_distinct_and_never_retried(self):
        original = self.p._call.side_effect
        for status, exception in [(400, CreateRejected), (503, CreateAmbiguous)]:
            self.p._call.reset_mock()
            self.p._call.side_effect = lambda method, path, body=None: (
                (status, {}) if method == "PUT" else original(method, path, body)
            )
            with self.assertRaises(exception):
                self.p.create(SHAPE, KEY)
            self.assertEqual(sum(c.args[0] == "PUT" for c in self.p._call.call_args_list), 1)

    def test_price_increase_requires_new_admission_before_create(self):
        self.p.quote(SHAPE)
        self.offer_doc["offers"][0]["dph_total"] = 2
        with self.assertRaises(CreateRejected):
            self.p.create(SHAPE, KEY)
        self.assertFalse(any(c.args[0] == "PUT" for c in self.p._call.call_args_list))

    def test_inconsistent_create_receipt_does_not_claim_nothing_exists(self):
        self.create_doc = {"success": False, "new_contract": 123}
        with self.assertRaises(CreateAmbiguous):
            self.p.create(SHAPE, KEY)

    def test_failed_ssh_attachment_is_ambiguous_because_instance_exists(self):
        self.attach_doc = {"success": False}
        with self.assertRaises(CreateAmbiguous):
            self.p.create(SHAPE, KEY)

    def test_recovery_needs_one_new_matching_marker(self):
        tag = owner_tag_of_key(KEY)
        self.assertEqual(self.p.find_created(set(), SHAPE, 1793846000, tag), "123")
        self.assertIsNone(self.p.find_created({"123"}, SHAPE, 1793846000, tag))
        self.list_doc["instances"].append(dict(ROW, id=124))
        self.assertIsNone(self.p.find_created(set(), SHAPE, 1793846000, tag))

    def test_delete_is_exact_owned_and_idempotent(self):
        self.p.delete("123", owner_tag_of_key(KEY))
        self.assertEqual(self.p._call.call_args.args, ("DELETE", "/api/v0/instances/123/"))
        self.list_doc = {"instances": []}
        self.p._call.reset_mock()
        self.p.delete("123", owner_tag_of_key(KEY))
        self.assertFalse(any(c.args[0] == "DELETE" for c in self.p._call.call_args_list))


class FeeBudgetTests(unittest.TestCase):
    def meter(self, dollars=1.5):
        return FakeMeter(
            BudgetSpec(
                researcher_tokens=100,
                gpu_minutes=120,
                dollars=dollars,
                wall_seconds=7200,
            )
        )

    def test_fixed_fee_is_reserved_before_the_time_cap_is_computed(self):
        p = Mock()
        p.quote.return_value = Quote(6, 0.5, True, "test")
        m = RentalManager(Path("/tmp/unused"), p, clock=lambda: 0, max_cap_hours=1)
        self.assertEqual(_gpu_cap_minutes(m, SHAPE, 120, self.meter()), 10)
        self.assertEqual(_gpu_cap_minutes(m, SHAPE, 120, None), 60)
        with self.assertRaises(BudgetExhausted):
            _gpu_cap_minutes(m, SHAPE, 120, self.meter(0.4))

    def test_fixed_fee_is_charged_exactly_once_by_the_ticker(self):
        meter = self.meter()
        clock = [1000.0]
        ticker = GpuTicker(meter, "r1", 6, lambda: clock[0], 1000, lambda: None, fixed_usd=0.5)
        ticker.poll_once()
        ticker.poll_once()
        clock[0] = 1061
        ticker.poll_once()
        self.assertAlmostEqual(meter.usage().gpu_usd, 0.7)
        self.assertEqual(meter.usage().gpu_minutes, 2)
