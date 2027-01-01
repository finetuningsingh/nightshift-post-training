"""Vast rental provider, using the REST paths of the installed official Vast SDK.

A fixed offer is selected by the operator before a trial. Rates include the requested
storage allocation and an explicit transfer reserve. No credential enters a URL,
recipe, worker or exception. Ownership uses the stable create receipt plus the
per-session SSH-key hash in the label; recovery refuses multiple matching labels.
Unlike Thunder, Vast does not expose attached SSH keys in its instance listing.
"""

from __future__ import annotations
import math
import re
import time
from nightshift.lab.contracts import (
    CreateAmbiguous,
    CreateReceipt,
    CreateRejected,
    GpuInstance,
    OwnershipError,
    ProviderUnavailable,
    Quote,
    owner_tag_of_key,
)
from nightshift.lab.gpu_thunder import ThunderProvider, _Transport

LABEL_PREFIX = "nightshift-key-"
# pytorch/pytorch:2.5.1-cuda12.4-cudnn9-devel, Linux amd64.
DEFAULT_IMAGE = "pytorch/pytorch@sha256:14611869895df612b7b07227d5925f30ec3cd6673bad58ce3d84ed107950e014"


class VastProvider(ThunderProvider):
    name = "vast"

    def __init__(
        self,
        api_token_env: str,
        offer_id: int,
        base_url: str = "https://console.vast.ai",
        *,
        timeout: float = 30.0,
        download_gb: float = 100.0,
        upload_gb: float = 8.0,
        image: str = DEFAULT_IMAGE,
    ):
        super().__init__(api_token_env, base_url, timeout=timeout)
        if isinstance(offer_id, bool) or not isinstance(offer_id, int) or offer_id <= 0:
            raise ProviderUnavailable("offer_id must be a positive integer")
        if not isinstance(image, str) or not re.fullmatch(r"[^@\s]+@sha256:[a-f0-9]{64}", image):
            raise ProviderUnavailable("a GPU image must include its sha256 digest")
        for x in (download_gb, upload_gb):
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
                raise ProviderUnavailable("transfer reserves must be finite nonnegative GB")
        self.offer_id, self.download_gb, self.upload_gb, self.image = (
            offer_id,
            float(download_gb),
            float(upload_gb),
            image,
        )

    def __repr__(self):
        return f"VastProvider(token_env={self.api_token_env!r}, offer_id={self.offer_id})"

    def _read(self, method, path, body=None):
        try:
            status, doc = self._call(method, path, body)
        except _Transport:
            raise ProviderUnavailable("Vast request failed; outcome unavailable") from None
        if status != 200 or not isinstance(doc, dict):
            raise ProviderUnavailable(f"Vast read failed (HTTP {status})")
        return doc

    @staticmethod
    def _number(row, key):
        v = row.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ProviderUnavailable(f"Vast response has invalid {key}")
        return float(v)

    def quote(self, shape):
        if shape.gpu.lower() not in ("a100", "a100xl") or shape.num_gpus != 1:
            raise ProviderUnavailable("this Vast route is scoped to one 80GB A100")
        q = {
            "verified": {"eq": True},
            "rentable": {"eq": True},
            "rented": {"eq": False},
            "num_gpus": {"eq": 1},
            "gpu_ram": {"gte": 79000},
            "disk_space": {"gte": shape.disk_gb},
            "gpu_name": {"in": ["A100 SXM4", "A100 PCIE"]},
            "reliability": {"gte": 0.97},
            "cuda_max_good": {"gte": 13.0},
            "type": "on-demand",
            "allocated_storage": shape.disk_gb,
            "order": [["dph_total", "asc"]],
            "limit": 500,
        }
        rows = self._read("POST", "/api/v0/bundles/", q).get("offers")
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise ProviderUnavailable("Vast offers are malformed")
        row = next((r for r in rows if r.get("id") == self.offer_id), None)
        if row is None:
            raise ProviderUnavailable("the frozen Vast offer is no longer available")
        if (
            self._number(row, "cuda_max_good") < 13.0
            or self._number(row, "gpu_ram") < 79000
            or self._number(row, "disk_space") < shape.disk_gb
            or row.get("num_gpus") != 1
            or row.get("gpu_name") not in ("A100 SXM4", "A100 PCIE")
        ):
            raise ProviderUnavailable("the frozen Vast offer is incompatible with the pinned CUDA13 A100 stack")
        if self._number(row, "cpu_cores_effective") < shape.vcpus:
            raise ProviderUnavailable("the frozen Vast offer has too few CPUs")
        rate = self._number(row, "dph_total")
        fixed = self.download_gb * self._number(row, "inet_down_cost") + self.upload_gb * self._number(
            row, "inet_up_cost"
        )
        result = Quote(
            rate,
            fixed,
            True,
            f"vast offer {self.offer_id}; disk {shape.disk_gb}GB; transfer reserve {self.download_gb:g}GB down/{self.upload_gb:g}GB up",
        )
        self._last_quote = result
        return result

    def _rows(self):
        rows = self._read("GET", "/api/v1/instances/?owner=me").get("instances")
        if not isinstance(rows, list) or any(
            not isinstance(r, dict) or isinstance(r.get("id"), bool) or not isinstance(r.get("id"), int) or r["id"] <= 0
            for r in rows
        ):
            raise ProviderUnavailable("Vast instance list is malformed")
        return rows

    @staticmethod
    def _tag(row):
        label = row.get("label", "")
        m = re.fullmatch(LABEL_PREFIX + r"([0-9a-f]{16})", label) if isinstance(label, str) else None
        return m.group(1) if m else None

    def _instance(self, row):
        created = row.get("start_date") or row.get("create_date") or 0
        if (
            not isinstance(created, (int, float))
            or isinstance(created, bool)
            or not math.isfinite(created)
            or created < 0
        ):
            raise ProviderUnavailable("Vast instance timestamp is malformed")
        host = row.get("ssh_host")
        port = row.get("ssh_port")
        if not isinstance(host, str) or not host:
            host = None
        if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
            port = None
        return GpuInstance(
            str(row["id"]),
            str(row.get("actual_status", "")).upper(),
            None,
            float(created),
            self._tag(row),
            host,
            port,
            "root",
        )

    def list_instances(self):
        return [self._instance(r) for r in self._rows()]

    def exists(self, handle):
        try:
            return any(str(r["id"]) == handle for r in self._rows())
        except ProviderUnavailable:
            return None

    def find_created(self, before, shape, attempt_epoch, owner_tag):
        hits = [
            i.handle
            for i in self.list_instances()
            if i.handle not in before
            and i.owner_tag == owner_tag
            and (i.created_epoch == 0 or i.created_epoch >= attempt_epoch - 120)
        ]
        return hits[0] if len(hits) == 1 else None

    def create(self, shape, ssh_public_key):
        tag = owner_tag_of_key(ssh_public_key)
        admitted = getattr(self, "_last_quote", None)
        current = self.quote(shape)
        if admitted is not None and (
            current.usd_per_hour > admitted.usd_per_hour or current.fixed_usd > admitted.fixed_usd
        ):
            raise CreateRejected("Vast price increased after admission; obtain a new budget check")
        body = {
            "client_id": "me",
            "image": self.image,
            "disk": shape.disk_gb,
            "label": LABEL_PREFIX + tag,
            "runtype": "ssh_proxy",
            "env": {},
            "cancel_unavail": True,
        }
        attempt = time.time()
        try:
            status, doc = self._call("PUT", f"/api/v0/asks/{self.offer_id}/", body)
        except _Transport:
            raise CreateAmbiguous("Vast create outcome unknown; reconcile by SSH-key marker") from None
        if 400 <= status < 500 and status not in (408, 425, 429):
            raise CreateRejected(f"Vast create refused (HTTP {status})")
        if status not in (200, 201) or not isinstance(doc, dict):
            raise CreateAmbiguous(f"Vast create outcome unknown (HTTP {status})")
        ident = doc.get("new_contract")
        if doc.get("success") is not True:
            if doc.get("success") is False and not ident:
                raise CreateRejected("Vast create returned success=false")
            raise CreateAmbiguous("Vast create has an inconsistent or missing success receipt")
        if not isinstance(ident, int) or isinstance(ident, bool) or ident <= 0:
            return CreateReceipt(None, attempt)
        # Passing a key in create did not attach it in the first live attempt.
        # A failed attachment is AMBIGUOUS, because the paid instance already exists.
        try:
            status, attached = self._call("POST", f"/api/v0/instances/{ident}/ssh/", {"ssh_key": ssh_public_key})
        except _Transport:
            raise CreateAmbiguous("Vast instance exists but SSH attachment outcome is unknown") from None
        if status not in (200, 201) or not isinstance(attached, dict) or attached.get("success") is not True:
            raise CreateAmbiguous("Vast instance exists but SSH attachment was not confirmed")
        return CreateReceipt(str(ident), attempt)

    def delete(self, handle, expect_tag):
        if not isinstance(handle, str) or not handle.isdecimal():
            raise OwnershipError("Vast handle must be an exact numeric instance ID")
        row = next((r for r in self._rows() if str(r["id"]) == handle), None)
        if row is None:
            return
        if not expect_tag or self._tag(row) != expect_tag:
            raise OwnershipError("Vast ownership marker differs; refusing deletion")
        try:
            status, doc = self._call("DELETE", f"/api/v0/instances/{handle}/")
        except _Transport:
            raise ProviderUnavailable("Vast deletion outcome unknown") from None
        if status not in (200, 204) or (
            status == 200 and (not isinstance(doc, dict) or doc.get("success") is not True)
        ):
            raise ProviderUnavailable(f"Vast deletion not confirmed (HTTP {status})")
