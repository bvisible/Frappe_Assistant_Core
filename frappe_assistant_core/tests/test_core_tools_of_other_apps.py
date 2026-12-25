# //// Neoffice — added file (no upstream equivalent): the tools an installed app adds to the core set.
# Frappe Assistant Core - AI Assistant integration for Frappe Framework
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

"""
An installed app can add one tool to the core set, through the hook `assistant_core_tools`.

Upstream serves the tools of other apps (`assistant_tools`) only with the plugin `custom_tools` on, which opens
every one of them at once. A tool of the new hook follows the core plugin and its own configuration instead, and
`assistant_tools` keeps waiting for `custom_tools`.
"""

import unittest
from unittest.mock import MagicMock, patch

import frappe

from frappe_assistant_core.core.base_tool import BaseTool
from frappe_assistant_core.core.tool_registry import ToolRegistry
from frappe_assistant_core.utils.migration_hooks import _get_external_tools_for_sync


class CoreTool(BaseTool):
    def __init__(self):
        super().__init__()
        self.name = "app_core_tool"
        self.description = "A tool an app adds to the core set"
        self.source_app = "some_app"
        self.inputSchema = {"type": "object", "properties": {}}

    def execute(self, arguments):
        return {}


class PluginTool(CoreTool):
    def __init__(self):
        super().__init__()
        self.name = "app_plugin_tool"


HOOKS = {
    "assistant_core_tools": [f"{__name__}.CoreTool"],
    "assistant_tools": [f"{__name__}.PluginTool"],
}


class TestCoreToolsOfOtherApps(unittest.TestCase):
    def setUp(self):
        real_get_hooks = frappe.get_hooks

        def get_hooks(hook=None, *args, **kwargs):
            return list(HOOKS[hook]) if hook in HOOKS else real_get_hooks(hook, *args, **kwargs)

        patcher = patch.object(frappe, "get_hooks", side_effect=get_hooks)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tools_with(self, *plugins):
        manager = MagicMock()
        manager.get_enabled_plugins.return_value = set(plugins)
        manager.get_all_tools.return_value = {}
        with patch("frappe_assistant_core.core.tool_registry.get_plugin_manager", return_value=manager):
            registry = ToolRegistry()
            registry.logger = MagicMock()
            infos = registry._get_all_tool_infos()
        return {name: info.plugin_name for name, info in infos.items()}, registry

    def test_a_core_tool_of_an_app_is_served_without_the_custom_tools_plugin(self):
        self.assertEqual(self.tools_with("core")[0], {"app_core_tool": "core"})

    def test_the_other_tools_still_wait_for_the_custom_tools_plugin(self):
        self.assertEqual(
            self.tools_with("core", "custom_tools")[0],
            {"app_core_tool": "core", "app_plugin_tool": "custom_tools"},
        )

    def test_without_the_core_plugin_no_core_tool_is_served(self):
        self.assertEqual(self.tools_with()[0], {})
        self.assertEqual(self.tools_with("custom_tools")[0], {"app_plugin_tool": "custom_tools"})

    def test_a_core_tool_that_does_not_load_is_a_warning_and_stops_nothing(self):
        with patch.dict(HOOKS, {"assistant_core_tools": ["some_app.nowhere.Tool", f"{__name__}.CoreTool"]}):
            tools, registry = self.tools_with("core")
        self.assertEqual(tools, {"app_core_tool": "core"})
        registry.logger.warning.assert_called_once()
        self.assertIn("some_app.nowhere.Tool", registry.logger.warning.call_args.args[0])

    def test_both_kinds_get_a_configuration_row_at_the_next_migrate(self):
        self.assertEqual(set(_get_external_tools_for_sync()), {"app_core_tool", "app_plugin_tool"})


if __name__ == "__main__":
    unittest.main()
