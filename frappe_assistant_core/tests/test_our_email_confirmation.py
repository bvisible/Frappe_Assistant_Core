# //// Neoffice — added file (no upstream equivalent): the question before a send, on our draft-then-confirm e-mail flow.
"""
A client that can ask the user is made to ask before an e-mail goes out, whichever of our two tools sends it.

Upstream asks on its own send_email (test_tool_confirmation.py), which sends at once. Ours writes a draft unless
send_now is set, and confirm_send_email sends that draft.
"""

import frappe

from frappe_assistant_core.mcp.tool_adapter import build_tool_dict
from frappe_assistant_core.plugins.core.tools.confirm_send_email import ConfirmSendEmail
from frappe_assistant_core.plugins.core.tools.send_email import SendEmail
from frappe_assistant_core.tests.base_test import BaseAssistantTest


class TestOurEmailConfirmation(BaseAssistantTest):
    def draft(self, **values):
        return frappe.get_doc(
            {
                "doctype": "Communication",
                "communication_type": "Communication",
                "communication_medium": "Email",
                "sent_or_received": "Sent",
                "subject": "Q3 report",
                "content": "x",
                "recipients": "a@example.com, b@example.com",
                **values,
            }
        ).insert(ignore_permissions=True)

    def test_a_draft_is_written_without_a_question(self):
        arguments = {"recipient": "a@example.com", "subject": "s", "message": "x"}
        self.assertIsNone(SendEmail().confirmation(arguments))
        self.assertIsNone(SendEmail().confirmation({**arguments, "send_now": False}))

    def test_send_now_asks_and_names_every_addressee(self):
        question = SendEmail().confirmation(
            {
                "recipient": "a@example.com",
                "cc": "boss@example.com, c2@example.com",
                "bcc": "hidden@example.com",
                "subject": "Q3\nreport",
                "message": "x",
                "send_now": True,
            }
        )
        self.assertEqual(
            question,
            "Send the email 'Q3 report' to a@example.com, cc boss@example.com, c2@example.com, "
            "bcc hidden@example.com?",
        )

    def test_send_now_to_the_contact_of_a_document_names_the_document(self):
        question = SendEmail().confirmation(
            {
                "message": "x",
                "subject": "s",
                "send_now": True,
                "auto_find_recipient": True,
                "attach_document": {"doctype": "Sales Invoice", "name": "SINV-1"},
            }
        )
        self.assertIn("the contact of SINV-1", question)

    def test_a_long_list_is_capped(self):
        many = ", ".join(f"u{i}@example.com" for i in range(20))
        question = SendEmail().confirmation({"recipient": many, "subject": "s", "send_now": True})
        self.assertIn("u4@example.com and 15 more", question)
        self.assertNotIn("u5@example.com", question)

    def test_confirm_send_email_names_who_the_draft_goes_to(self):
        draft = self.draft(cc="boss@example.com")
        question = ConfirmSendEmail().confirmation({"communication_id": draft.name})
        self.assertEqual(
            question, "Send the email 'Q3 report' to a@example.com, b@example.com, cc boss@example.com?"
        )

    def test_confirm_send_email_asks_about_the_modified_draft(self):
        draft = self.draft()
        question = ConfirmSendEmail().confirmation(
            {"communication_id": draft.name, "modifications": {"recipients": "other@example.com"}}
        )
        self.assertIn("other@example.com", question)
        self.assertNotIn("a@example.com", question)

    def test_what_cannot_be_sent_is_not_asked(self):
        sent = self.draft()
        # As confirm_send_email leaves it: "Sent" is not an option of the field, it is written past the validation.
        sent.db_set("email_status", "Sent")
        for arguments in (
            None,
            "x",
            {},
            {"communication_id": 5},
            {"communication_id": "no such draft"},
            {"communication_id": sent.name},
        ):
            self.assertIsNone(ConfirmSendEmail().confirmation(arguments), arguments)

    def test_a_draft_the_user_may_not_read_is_not_described(self):
        draft = self.draft()
        with self.set_user("Guest"):
            self.assertIsNone(ConfirmSendEmail().confirmation({"communication_id": draft.name}))

    def test_the_button_says_send(self):
        self.assertEqual(build_tool_dict(SendEmail())["confirmationVerb"], "Send")
        self.assertEqual(build_tool_dict(ConfirmSendEmail())["confirmationVerb"], "Send")
