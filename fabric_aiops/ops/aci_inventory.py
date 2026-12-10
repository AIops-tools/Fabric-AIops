"""Bounded ACI inventory and physical-port reads; no inferred vPC membership."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from fabric_aiops.connection import FabricApiError
from fabric_aiops.ops import aci_mit as mit
from fabric_aiops.ops._util import clean
from fabric_aiops.ops.aci_common import aci_get, require_aci

COUNTER_CLASSES = ("rmonEtherStats", "rmonDot3Stats", "rmonEgrCounters", "rmonIfOut")
HISTORY_OBJECTS = {
    "eqptIngrErrPktsHist5min": "HDeqptIngrErrPkts5min-0",
    "eqptIngrTotalHist5min": "HDeqptIngrTotal5min-0",
    "eqptEgrTotalHist5min": "HDeqptEgrTotal5min-0",
}
NOTE = (
    "Not a reachability test or an atomic snapshot. Missing state/counters are unknown, "
    "not zero. operSpeed while operSt is not up is not negotiated speed. "
    "Counters retain native APIC string values and do not establish a current "
    "rate or root cause. vPC/port-channel/FEX member mapping is not performed."
)


def _positive(value: int, name: str, maximum: int = 2147483647) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer between 1 and {maximum}.")
    return value


def _mo(dn: str) -> str:
    # Encode the complete validated DN as one URL component, including bracketed '/'.
    return f"/api/mo/{quote(mit.validate_dn(dn), safe='')}.json"


def _rows(payload: dict, cls: str) -> list[dict]:
    rows = payload["imdata"]
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {cls}
                or not isinstance(row[cls], dict)
                or not isinstance(row[cls].get("attributes"), dict)):
            raise FabricApiError(f"APIC returned malformed {cls} rows; inventory is unknown.")
    return rows


def _page(conn: Any, path: str, cls: str, params: dict, page: int, limit: int) -> dict:
    _positive(page, "page")
    _positive(limit, "limit", 100)
    query = {**params, "order-by": f"{cls}.dn|asc", "page": str(page - 1),
             "page-size": str(limit)}
    payload = aci_get(conn, path, query)
    rows = _rows(payload, cls)
    if len(rows) > limit:
        raise FabricApiError("APIC ignored page-size; refusing an unbounded inventory.")
    # Do not trust totalCount as proof of completeness. Probe with the SAME page size.
    more = False
    if len(rows) == limit:
        probe = aci_get(conn, path, {**query, "page": str(page)})
        more = bool(_rows(probe, cls))
    return {"items": rows, "returned": len(rows), "limit": limit, "page": page,
            "truncated": more, "nextPage": page + 1 if more else None,
            "serverReportedTotal": mit.total_count(payload), "note": NOTE}


def nodes(conn: Any, *, role: str | None = None, page: int = 1, limit: int = 20) -> dict:
    require_aci(conn)
    if role is not None and role not in ("leaf", "spine", "controller"):
        raise ValueError("role must be leaf, spine or controller.")
    params = {"query-target-filter": mit.eq_filter("fabricNode", "role", role)} if role else {}
    result = _page(conn, mit.class_path("fabricNode"), "fabricNode", params, page, limit)
    result["items"] = [
        {"dn": mit.opt(row["fabricNode"]["attributes"], "dn"),
         **{k: mit.opt(row["fabricNode"]["attributes"], k)
            for k in ("id", "name", "role", "model", "serial", "fabricSt")},
         "native": row["fabricNode"]["attributes"]}
        for row in result["items"]
    ]
    return clean(result)


def _system(pod: int, node: int) -> str:
    return f"topology/pod-{_positive(pod, 'pod')}/node-{_positive(node, 'node')}/sys"


def _port(row: dict) -> dict:
    objs = mit.flatten({"imdata": [row]})
    root = mit.of_class(objs, "l1PhysIf")[0]
    operational = mit.children_of(objs, root["dn"], "ethpmPhysIf")
    if len(operational) > 1:
        raise FabricApiError("APIC returned multiple operational states for one port.")
    a = root["attrs"]
    op = operational[0]["attrs"] if operational else {}
    admin, oper = mit.opt(a, "adminSt"), mit.opt(op, "operSt")
    status = "unknown"
    if admin == "down":
        status = "admin-down"
    elif admin == "up" and oper in ("up", "down"):
        status = "up" if oper == "up" else "link-down"
    return {"dn": root["dn"], "id": mit.opt(a, "id"), "adminSt": admin,
            "operSt": oper, "operStQual": mit.opt(op, "operStQual"),
            "operSpeed": mit.opt(op, "operSpeed"), "configuredSpeed": mit.opt(a, "speed"),
            "status": status, "native": a, "operationalNative": op if operational else None}


def interfaces(conn: Any, pod: int, node: int, *, page: int = 1, limit: int = 20) -> dict:
    require_aci(conn)
    path = _mo(_system(pod, node))
    params = {"query-target": "subtree", "target-subtree-class": "l1PhysIf",
              "rsp-subtree": "children", "rsp-subtree-class": "ethpmPhysIf"}
    result = _page(conn, path, "l1PhysIf", params, page, limit)
    result["items"] = [_port(row) for row in result["items"]]
    return clean(result)


def interface(conn: Any, pod: int, node: int, interface_id: str) -> dict:
    require_aci(conn)
    if (not isinstance(interface_id, str)
            or not re.fullmatch(r"eth[1-9]\d*(?:/[1-9]\d*){1,2}", interface_id)):
        raise ValueError("interface_id must be a physical port such as eth1/10 or eth1/1/1.")
    dn = f"{_system(pod, node)}/phys-[{interface_id}]"
    payload = aci_get(conn, _mo(dn), {
        "rsp-subtree": "children", "rsp-subtree-class": "ethpmPhysIf"})
    rows = _rows(payload, "l1PhysIf")
    if not rows:
        return {"dn": dn, "port": None, "counters": None, "historicalStatistics": None,
                "note": "Port does not exist or is not visible to this account; state is unknown."}
    if len(rows) != 1 or rows[0]["l1PhysIf"]["attributes"].get("dn") != dn:
        raise FabricApiError("APIC returned a different physical port than requested.")
    counters = {}
    for cls in COUNTER_CLASSES:
        # Each probe fails independently and visibly; unavailable is never zero.
        try:
            result = _page(conn, _mo(dn), cls,
                           {"query-target": "subtree", "target-subtree-class": cls}, 1, 20)
            result["items"] = [r[cls]["attributes"] for r in result["items"]]
            result["available"] = bool(result["items"])
            result["error"] = None
            counters[cls] = result
        except FabricApiError:
            counters[cls] = {"items": None, "available": False, "error":
                             "Counter probe failed; check APIC support and account visibility.",
                             "returned": None, "limit": 20, "truncated": None}
    history = {}
    for cls, rn in HISTORY_OBJECTS.items():
        requested_dn = f"{dn}/{rn}"
        try:
            payload = aci_get(conn, _mo(requested_dn))
            entries = _rows(payload, cls)
            if len(entries) > 1:
                raise FabricApiError("Multiple rows for one historical statistics DN.")
            attrs = entries[0][cls]["attributes"] if entries else None
            if attrs is not None and attrs.get("dn") != requested_dn:
                raise FabricApiError("Historical statistics DN does not match the requested port.")
            history[cls] = {"requestedDn": requested_dn, "available": bool(entries),
                            "native": attrs, "error": None}
        except FabricApiError:
            history[cls] = {"requestedDn": requested_dn, "available": False,
                            "native": None, "error":
                            "History probe failed; check APIC support and account visibility."}
    return clean({"dn": dn, "port": _port(rows[0]), "counters": counters,
                  "historicalStatistics": history, "historyNote":
                  "Separate five-minute historical objects, not RMON counters. Preserve native "
                  "interval boundaries; repeated reads may cover the same interval. Missing "
                  "fields are unknown, not zero. No rate, egress-drop total or statistics-clear "
                  "time is inferred. MCP identity visibility is not yet live-verified.",
                  "note": NOTE})
