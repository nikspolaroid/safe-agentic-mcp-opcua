"""Thin asyncua client for the cell (safety layer 1 lives in how it connects).

In production the gateway connects with its own certificate and a user whose OPC UA role
allows only reads and the listed methods (see docs/iec62443-mapping.md). The simulator
accepts anonymous connections so the project runs out of the box.
"""

from __future__ import annotations

from typing import Any

from asyncua import Client, ua

from .sim import NAMESPACE


class CellClient:
    def __init__(self, url: str, username: str | None = None, password: str | None = None):
        self.url = url
        self.client = Client(url=url, timeout=5)
        if username:
            self.client.set_user(username)
            self.client.set_password(password or "")
        self.idx: int | None = None

    async def __aenter__(self) -> CellClient:
        await self.client.connect()
        self.idx = await self.client.get_namespace_index(NAMESPACE)
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.client.disconnect()

    async def _machine(self, name: str):
        return await self.client.nodes.objects.get_child([f"{self.idx}:Machines", f"{self.idx}:{name}"])

    async def list_machines(self) -> list[str]:
        folder = await self.client.nodes.objects.get_child([f"{self.idx}:Machines"])
        return [(await n.read_browse_name()).Name for n in await folder.get_children()]

    async def read(self, machine: str, variable: str) -> Any:
        node = await (await self._machine(machine)).get_child([f"{self.idx}:{variable}"])
        return await node.read_value()

    async def status(self, machine: str) -> dict[str, Any]:
        obj = await self._machine(machine)
        desc = (await obj.read_description()).Text
        out: dict[str, Any] = {"machine": machine}
        for var, unit in [("State", None), ("Speed", "rpm"), ("SpeedSetpoint", "rpm"),
                          ("Temperature", "degC"), ("AlarmMessage", None)]:
            node = await obj.get_child([f"{self.idx}:{var}"])
            dv = await node.read_data_value()
            out[var] = {
                "value": dv.Value.Value,
                "unit": unit,
                "status": dv.StatusCode.name,
                "timestamp": dv.SourceTimestamp.isoformat() if dv.SourceTimestamp else None,
            }
        out["description"] = desc
        return out

    async def call(self, machine: str, method: str, *args: float) -> str:
        obj = await self._machine(machine)
        m = await obj.get_child([f"{self.idx}:{method}"])
        variants = [ua.Variant(float(a), ua.VariantType.Double) for a in args]
        return str(await obj.call_method(m, *variants))
