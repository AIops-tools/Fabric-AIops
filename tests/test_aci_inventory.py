"""Strict APIC paging semantics and port-state evidence, without a live APIC."""
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from typer.testing import CliRunner

from fabric_aiops.connection import FabricApiError
from fabric_aiops.ops import aci_inventory as inv
from fabric_aiops.platform import ACI, get_platform

DN = "topology/pod-1/node-101/sys/phys-[eth1/10]"


def row(cls, attrs, children=None):
    return {cls: {"attributes": attrs, "children": children or []}}


def port(admin="up", oper="up"):
    return row("l1PhysIf", {"dn": DN, "id": "eth1/10", "adminSt": admin, "speed": "inherit"},
               [row("ethpmPhysIf", {"rn": "phys", "operSt": oper, "operSpeed": "10G"})])


class APIC:
    def __init__(self, rows=None):
        self.target = SimpleNamespace(platform_obj=get_platform(ACI))
        self.rows = rows if rows is not None else [port()]
        self.calls = []
        self.fail = None
        self.counter = "18446744073709551615"

    def get(self, path, params=None):
        self.calls.append((path, params))
        path = unquote(path)
        params = params or {}
        cls = params.get("target-subtree-class")
        if cls in inv.COUNTER_CLASSES:
            if cls == self.fail:
                raise FabricApiError("denied", status_code=403)
            data = [row(cls, {"dn": DN + "/dbgEtherStats", "cRCAlignErrors": self.counter})]
        elif path == "/api/node/class/fabricNode.json":
            assert params.get("query-target-filter") == 'eq(fabricNode.role,"leaf")'
            data = [row("fabricNode", {"dn": f"topology/pod-1/node-{n}", "role": "leaf"})
                    for n in range(101, 106)]
        elif path == "/api/mo/topology/pod-1/node-101/sys.json":
            assert cls == "l1PhysIf"
            assert params["rsp-subtree-class"] == "ethpmPhysIf"
            data = self.rows
        elif path == f"/api/mo/{DN}.json":
            data = self.rows
        elif any(path.endswith("/" + rn + ".json") for rn in inv.HISTORY_OBJECTS.values()):
            cls = next(c for c, rn in inv.HISTORY_OBJECTS.items()
                       if path.endswith("/" + rn + ".json"))
            data = [row(cls, {"dn": path.removeprefix("/api/mo/").removesuffix(".json"),
                              "crcCountCum": "0", "repIntvStart": "synthetic-start",
                              "repIntvEnd": "synthetic-end"})]
        else:
            raise AssertionError((path, params))
        size = int(params.get("page-size", len(data) or 1))
        page = int(params.get("page", 0))
        return {"imdata": data[page * size:(page + 1) * size], "totalCount": str(len(data))}


def test_nodes_paging_does_not_skip_and_probes_next_page():
    conn = APIC()
    ids = []
    page = 1
    while page:
        out = inv.nodes(conn, role="leaf", page=page, limit=2)
        ids.extend(r["dn"] for r in out["items"])
        assert all(r["serial"] is None for r in out["items"])
        page = out["nextPage"]
    assert len(ids) == len(set(ids)) == 5
    assert len(conn.calls) == 5
    assert {q["page-size"] for _, q in conn.calls} == {"2"}


@pytest.mark.parametrize("admin,oper,status", [
    ("down", "down", "admin-down"), ("up", "down", "link-down"),
    ("up", "up", "up"), (None, "up", "unknown"), ("up", None, "unknown")])
def test_state_is_based_on_both_sources(admin, oper, status):
    out = inv.interfaces(APIC([port(admin, oper)]), 1, 101)
    item = out["items"][0]
    assert item["status"] == status
    assert item["operSpeed"] == "10G"
    assert item["configuredSpeed"] == "inherit"


def test_missing_operational_child_is_unknown():
    out = inv.interfaces(APIC([row("l1PhysIf", {"dn": DN, "adminSt": "up"})]), 1, 101)
    assert out["items"][0]["status"] == "unknown"
    assert out["items"][0]["operSpeed"] is None


def test_counter_errors_are_visible_and_big_integers_keep_exact_strings():
    conn = APIC()
    conn.fail = "rmonIfOut"
    out = inv.interface(conn, 1, 101, "eth1/10")
    assert out["counters"]["rmonEtherStats"]["items"][0]["cRCAlignErrors"] == conn.counter
    assert out["counters"]["rmonIfOut"]["items"] is None
    assert out["counters"]["rmonIfOut"]["error"]
    assert "%2F" in conn.calls[0][0] and "%5B" in conn.calls[0][0]


def test_not_visible_port_does_not_probe_counters_or_claim_down():
    conn = APIC([])
    out = inv.interface(conn, 1, 101, "eth1/10")
    assert out["port"] is None and out["counters"] is None
    assert len(conn.calls) == 1


@pytest.mark.parametrize("kwargs", [{"page": 0}, {"limit": 101}, {"limit": True}, {"role": "bad"}])
def test_invalid_paging_rejected_before_io(kwargs):
    conn = APIC()
    with pytest.raises(ValueError):
        inv.nodes(conn, **kwargs)
    assert conn.calls == []


@pytest.mark.parametrize("name", ["../eth1/1", "eth1/1?foo", "vpc-policy", "eth1/1]/../x"])
def test_unsafe_or_logical_port_rejected(name):
    conn = APIC()
    with pytest.raises(ValueError):
        inv.interface(conn, 1, 101, name)
    assert conn.calls == []


def test_probe_failure_does_not_claim_complete():
    conn = APIC()
    original = conn.get
    def get(path, params=None):
        if params and params.get("page") == "1":
            raise FabricApiError("probe failed")
        return original(path, params)
    conn.get = get
    with pytest.raises(FabricApiError):
        inv.nodes(conn, role="leaf", limit=2)


def test_malformed_rows_do_not_become_empty_inventory():
    with pytest.raises(FabricApiError):
        inv.interfaces(APIC([{"wrong": {"attributes": {}}}]), 1, 101)


def test_cli_and_governed_mcp_share_reads(monkeypatch):
    from fabric_aiops.cli import aci as cli
    from fabric_aiops.cli import app
    from fabric_aiops.mcp_server.tools import aci as mcp
    conn = APIC()
    monkeypatch.setattr(cli, "get_connection", lambda target=None: (conn, None))
    monkeypatch.setattr(mcp, "_get_connection", lambda target=None: conn)
    for args in (["nodes", "--role", "leaf"], ["interfaces", "1", "101"],
                 ["interface", "1", "101", "eth1/10"]):
        result = CliRunner().invoke(app, ["aci", *args])
        assert result.exit_code == 0, result.output
    assert mcp.aci_interface_get(1, 101, "eth1/10")["port"]["status"] == "up"
    assert mcp.aci_nodes_list(role="leaf")["returned"] == 5
    assert mcp.aci_interfaces_list(1, 101)["returned"] == 1


def test_non_aci_target_is_rejected_before_any_io():
    conn = APIC()
    conn.target.platform_obj = get_platform("meraki")
    for fn in (lambda: inv.nodes(conn), lambda: inv.interfaces(conn, 1, 101),
               lambda: inv.interface(conn, 1, 101, "eth1/10")):
        with pytest.raises(ValueError):
            fn()
    assert conn.calls == []


def test_detail_rejects_wrong_port_response():
    conn = APIC([row("l1PhysIf", {"dn": DN.replace("eth1/10", "eth1/20")})])
    with pytest.raises(FabricApiError, match="different physical port"):
        inv.interface(conn, 1, 101, "eth1/10")


def test_history_preserves_native_interval_and_zero_without_merging_rmon():
    conn = APIC()
    original = conn.get
    def get(path, params=None):
        for cls, rn in inv.HISTORY_OBJECTS.items():
            if unquote(path).endswith("/" + rn + ".json"):
                return {"imdata": [row(cls, {"dn": DN + "/" + rn,
                    "repIntvStart": "2026-12-09T11:09:58-03:00",
                    "repIntvEnd": "2026-12-09T11:14:48-03:00",
                    "crcCountCum": "0", "anyErrorPer": "18446744073709551615"})]}
        return original(path, params)
    conn.get = get
    out = inv.interface(conn, 1, 101, "eth1/10")
    for value in out["historicalStatistics"].values():
        assert value["available"] is True
        assert value["native"]["crcCountCum"] == "0"
        assert value["native"]["anyErrorPer"] == "18446744073709551615"
        assert value["native"]["repIntvStart"].endswith("-03:00")
    assert set(out["counters"]) == set(inv.COUNTER_CLASSES)


@pytest.mark.parametrize("failure", ["empty", "denied", "wrong-dn", "wrong-class"])
def test_history_unavailable_never_becomes_zero(failure):
    conn = APIC()
    original = conn.get
    def get(path, params=None):
        if any(unquote(path).endswith("/" + rn + ".json") for rn in inv.HISTORY_OBJECTS.values()):
            if failure == "denied":
                raise FabricApiError("denied", status_code=403)
            if failure == "empty":
                return {"imdata": []}
            cls = next(c for c, rn in inv.HISTORY_OBJECTS.items()
                       if unquote(path).endswith("/" + rn + ".json"))
            return {"imdata": [row("wrong" if failure == "wrong-class" else cls,
                                   {"dn": "another-interface"})]}
        return original(path, params)
    conn.get = get
    out = inv.interface(conn, 1, 101, "eth1/10")
    for value in out["historicalStatistics"].values():
        assert value["native"] is None and value["available"] is False
        assert bool(value["error"]) == (failure != "empty")
    assert out["port"]["status"] == "up"
