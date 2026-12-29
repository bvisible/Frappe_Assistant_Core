# //// Neoffice — added file (no upstream equivalent): the two reads of the usage page answer on Frappe 15 and 16.
# Frappe Assistant Core - AI Assistant integration for Frappe Framework
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""``get_usage_history`` and ``get_model_usage``: real rows, the session user's own, and no error swallowed."""

from unittest.mock import patch

import frappe

from frappe_assistant_core.chat.api.settings import mobile_usage
from frappe_assistant_core.tests.base_test import BaseAssistantTest


class TestMobileUsageReads(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        self.member = self.make_throwaway_user("usage-reads")
        self.other = self.make_throwaway_user("usage-reads-other")
        # Both functions catch every exception and answer an empty list: a refused query must fail here.
        self.logged = self.enterContext(patch.object(mobile_usage.frappe, "log_error"))

    def tearDown(self):
        frappe.set_user("Administrator")  # nosemgrep: frappe-setuser — restore the test default
        super().tearDown()

    def add(self, doctype, user, **values):
        doc = frappe.new_doc(doctype)
        doc.update({"name": frappe.generate_hash(length=12), "user": user, **values})
        doc.db_insert()

    def read(self, method):
        frappe.set_user(self.member)  # nosemgrep: frappe-setuser — act as the member who reads their usage
        answer = method()
        self.logged.assert_not_called()
        return answer

    def test_the_messages_of_the_member_are_counted_by_day(self):
        for user in (self.member, self.member, self.other):
            self.add("FAC Chat Message", user)
        self.assertEqual(
            self.read(mobile_usage.get_usage_history),
            [{"date": frappe.utils.nowdate(), "tokens_used": 0, "messages": 2}],
        )

    def test_the_tokens_of_the_member_are_added_up_by_model(self):
        for user, model, tokens in (
            (self.member, "model-a", 10),
            (self.member, "model-b", 60),
            (self.member, "model-a", 20),
            (self.member, None, 10),
            (self.other, "model-a", 500),
        ):
            self.add("FAC Chat Usage Log", user, model=model, tokens_total=tokens)
        rows = self.read(mobile_usage.get_model_usage)
        self.assertEqual(
            [(row["model_id"], row["tokens_used"], row["percentage"]) for row in rows],
            [("model-b", 60, 60.0), ("model-a", 30, 30.0), ("Unknown", 10, 10.0)],
        )
