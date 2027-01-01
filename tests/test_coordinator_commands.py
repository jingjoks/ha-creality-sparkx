"""Dependency-free tests of the coordinator's actual command method.

Extract only this method so Home Assistant and networking packages are not
required. No printer connections are opened.
"""

import ast
import json
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "creality_sparkx"
    / "coordinator.py"
)


def load_send_command():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    coordinator = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef)
        and node.name == "CrealitySparkXCoordinator"
    )
    method = next(
        node for node in coordinator.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == "async_send_command"
    )
    namespace = {
        "Any": object,
        "json": json,
        "_LOGGER": logging.getLogger("test_coordinator_commands"),
        "ConnectionClosed": type("ConnectionClosed", (Exception,), {}),
        "WebSocketException": type("WebSocketException", (Exception,), {}),
    }
    exec(
        compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), "exec"),
        namespace,
    )
    return namespace["async_send_command"]


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_light_commands_use_set_envelope_without_mutating_values(self):
        send_command = load_send_command()
        for value in (0, 1):
            with self.subTest(lightSw=value):
                values = {"lightSw": value}
                socket = SimpleNamespace(send=AsyncMock())
                result = await send_command(SimpleNamespace(_ws=socket), values)

                self.assertTrue(result)
                socket.send.assert_awaited_once_with(
                    json.dumps({"method": "set", "params": {"lightSw": value}})
                )
                self.assertEqual(values, {"lightSw": value})

    async def test_disconnected_command_returns_false_and_warns(self):
        with self.assertLogs("test_coordinator_commands", level="WARNING"):
            result = await load_send_command()(
                SimpleNamespace(_ws=None), {"lightSw": 0}
            )
        self.assertFalse(result)

    async def test_send_error_returns_false_and_warns(self):
        socket = SimpleNamespace(send=AsyncMock(side_effect=OSError("send failed")))
        with self.assertLogs("test_coordinator_commands", level="WARNING"):
            result = await load_send_command()(
                SimpleNamespace(_ws=socket), {"lightSw": 1}
            )
        self.assertFalse(result)
        socket.send.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
