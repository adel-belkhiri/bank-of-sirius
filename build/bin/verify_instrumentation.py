#!/usr/bin/python3
"""Exercise the local demo without writes and compare live UST events with Jaeger."""

from collections import Counter
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from urllib.parse import urlencode, urlsplit

import bt2


SERVICES = {
    "nginx": "opentelemetry_ust",
    "frontend": "otl_ust_python",
    "contacts": "otl_ust_python",
    "userservice": "otl_ust_python",
    "balance-reader": "otl_ust_java",
    "transaction-history": "otl_ust_java",
    "ledger-writer": "otl_ust_java",
}
PROVIDERS = ",".join(provider + ":*" for provider in sorted(set(SERVICES.values())))


def request(port, path, headers=None, body=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        connection.request("GET" if body is None else "POST", path, body, headers or {})
        response = connection.getresponse()
        return response, response.read()
    finally:
        connection.close()


def exercise():
    parents = {}

    def probe(port, path, expected, data=None, cookie=None):
        # Include both a leading zero and a high bit in the two halves of the ID.
        trace = "00" + secrets.token_hex(7) + "fe" + secrets.token_hex(7)
        parents[trace] = "fe" + secrets.token_hex(7)
        headers = {"traceparent": f"00-{trace}-{parents[trace]}-01"}
        if cookie:
            headers["Cookie"] = cookie
        if data:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            data = urlencode(data)
        response, body = request(port, path, headers, data)
        if response.status != expected:
            raise RuntimeError(f"Unexpected HTTP {response.status} from {port}{path}")
        return response, body

    probe(8080, "/z/health", 200)
    login, _ = probe(8080, "/login", 302, {"username": "testuser", "password": "password"})
    if urlsplit(login.getheader("Location", "")).path != "/home":
        raise RuntimeError("Seeded demo account login failed")
    cookie = SimpleCookie(login.getheader("Set-Cookie"))["token"].OutputString(attrs=[])
    _, body = probe(8080, "/home", 200, cookie=cookie)
    if b'id="current-balance"' not in body or b'transaction-date' not in body:
        raise RuntimeError("The demo dashboard did not load")
    # Exercise all three Java HTTP servers without creating a payment.
    for port in (8010, 8020, 8030):
        probe(port, "/trace-smoke", 404)
    return parents


def record():
    directory = Path(tempfile.mkdtemp(prefix="sirius-verify-"))
    session = directory.name

    def lttng(*args):
        # Do not change the user's current session in ~/.lttngrc.
        subprocess.run(["lttng", *args], check=True,
                       env=dict(os.environ, HOME=str(directory), LTTNG_HOME=str(directory)))

    lttng("create", session, "--output", str(directory / "trace"))
    try:
        lttng("enable-event", "--session", session, "--userspace", PROVIDERS)
        lttng("start", session)
        parents = exercise()
        lttng("stop", session)
    finally:
        lttng("destroy", session)
    return directory / "trace", parents


def native_events(directory, parents):
    starts, ends = {}, {}
    providers, services = {}, {}
    for message in bt2.TraceCollectionMessageIterator(str(directory)):
        if not hasattr(message, "event"):
            continue
        event = message.event
        fields = event.payload_field
        provider, name = event.name.split(":", 1)
        if provider == "opentelemetry_ust":
            trace = "%016x%016x" % (int(fields["trace_id_high"]), int(fields["trace_id_low"]))
            span = "%016x" % int(fields["span_id"])
        else:
            trace, span = str(fields["trace_id"]), str(fields["span_id"])
        if trace not in parents:
            continue
        key = (trace, span)
        if providers.setdefault(key, provider) != provider:
            raise RuntimeError(f"Different providers for {key}")
        if "service_name" in fields:
            services[key] = str(fields["service_name"])
        if name == "start_span":
            if key in starts:
                raise RuntimeError(f"Duplicate start for {key}")
            starts[key] = ("%016x" % int(fields["parent_span_id"]) if provider == "opentelemetry_ust"
                           else str(fields["parent_span_id"]))
        elif name == "end_span":
            if key in ends:
                raise RuntimeError(f"Duplicate end for {key}")
            ends[key] = services.get(key)
    if starts.keys() != ends.keys():
        raise RuntimeError(f"Unpaired spans: {starts.keys() ^ ends.keys()}")
    print("Matched native spans", dict(Counter(ends.values())))
    for key, service in ends.items():
        if SERVICES.get(service) != providers[key]:
            raise RuntimeError(f"Unexpected provider {providers[key]} for {service} on {key}")
    missing = SERVICES.keys() - set(ends.values())
    if missing:
        raise RuntimeError(f"Missing services: {missing}")
    return starts, ends


def compare_jaeger(parents, starts, ends):
    # Exporters batch independently. Wait until the complete trees arrive.
    deadline = time.monotonic() + 40
    while True:
        exported = {}
        for trace in parents:
            response, data = request(16686, "/api/traces/" + trace)
            if response.status == 404:
                continue
            if response.status != 200:
                raise RuntimeError(f"Jaeger returned HTTP {response.status}")
            for tree in json.loads(data)["data"]:
                for span in tree["spans"]:
                    service = tree["processes"][span["processID"]]["serviceName"]
                    parent = next((ref["spanID"] for ref in span["references"]
                                   if ref["refType"] == "CHILD_OF"), parents[trace])
                    exported[trace, span["spanID"].zfill(16)] = (service, parent.zfill(16))
        expected = {key: (service, starts[key]) for key, service in ends.items()}
        if expected == exported and {key[0] for key in expected} == parents.keys():
            print(f"Jaeger confirmed {len(expected)} span IDs, parents and services across {len(parents)} traces")
            return
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Native/Jaeger mismatch: {expected.items() ^ exported.items()}")
        time.sleep(2)


if __name__ == "__main__":
    path, roots = record()
    compare_jaeger(roots, *native_events(path, roots))
