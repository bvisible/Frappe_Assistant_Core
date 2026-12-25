# //// Neoffice — added file (no upstream equivalent): GHSA-98j6-f84w-wq7v on the two search tools only our fork lists.
"""
search_link and search_doctype do not give away a field the user may not read (GHSA-98j6-f84w-wq7v).

Upstream checks the filters of search_documents. Our fork also lists the two former tools, so the same check is held
on them here: a field above the user's permlevel, and a field kept as sensitive, are neither shown nor filtered on.
"""

import json

import frappe

from frappe_assistant_core.plugins.core.tools.get_document import DocumentGet
from frappe_assistant_core.plugins.core.tools.search_doctype import SearchDoctype
from frappe_assistant_core.plugins.core.tools.search_documents import SearchDocuments
from frappe_assistant_core.plugins.core.tools.search_link import SearchLink
from frappe_assistant_core.tests.base_test import BaseAssistantTest

USER = "fac-our-search@example.com"
SAVEPOINT = "fac_our_search"
SECRET = "ZQXHIDDEN98J6"
HIDDEN = {"description": ["like", f"%{SECRET}%"]}
ACCOUNTANT = "fac-our-search-accountant@example.com"
IBAN = "CH9300762011623852957"


class TestOurSearchToolsAndHiddenFields(BaseAssistantTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for email, roles in ((USER, ["Assistant User"]), (ACCOUNTANT, ["Assistant User", "Accounts Manager"])):
            if not frappe.db.exists("User", email):
                user = frappe.new_doc("User")
                user.update({"email": email, "first_name": "FAC our search", "send_welcome_email": 0})
                for role in roles:
                    user.append("roles", {"role": role})
                user.insert(ignore_permissions=True)
        cls.todo = frappe.get_doc(
            {
                "doctype": "ToDo",
                "description": f"Board pay review {SECRET}",
                "allocated_to": USER,
                "assigned_by": USER,
            }
        ).insert(ignore_permissions=True)

    def setUp(self):
        super().setUp()
        frappe.db.savepoint(SAVEPOINT)

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point=SAVEPOINT)
        frappe.clear_cache(doctype="ToDo")
        super().tearDown()

    def hide_the_description(self):
        # What Customize Form writes when a manager raises a field's level: no role of the user reads level 1.
        frappe.make_property_setter(
            {
                "doctype": "ToDo",
                "fieldname": "description",
                "property": "permlevel",
                "value": 1,
                "property_type": "Int",
            },
            validate_fields_for_doctype=False,
        )
        frappe.clear_cache(doctype="ToDo")

    def run_as_user(self, tool, **arguments):
        frappe.set_user(USER)
        return tool.execute({"doctype": "ToDo", **arguments})

    def names(self, result):
        return [row.get("name") or row.get("value") for row in result.get("results") or []]

    def test_the_user_finds_the_record_while_the_field_is_readable(self):
        self.assertIn(self.todo.name, self.names(self.run_as_user(SearchLink(), query="", filters=HIDDEN)))
        self.assertIn(self.todo.name, self.names(self.run_as_user(SearchDoctype(), query=SECRET)))

    def test_search_link_refuses_a_filter_on_a_hidden_field(self):
        self.hide_the_description()
        # A right guess and a wrong one must read alike: telling them apart is how the value came out.
        right = self.run_as_user(SearchLink(), query="", filters=HIDDEN)
        wrong = self.run_as_user(SearchLink(), query="", filters={"description": ["like", "%no such value%"]})
        for result in (right, wrong):
            self.assertFalse(result.get("success"), result)
            self.assertIn("description", result.get("error", ""))
        self.assertEqual(right["error"], wrong["error"])

    def test_search_link_neither_matches_nor_shows_a_hidden_field(self):
        self.hide_the_description()
        self.assertEqual(self.names(self.run_as_user(SearchLink(), query=SECRET, filters={})), [])
        by_name = self.run_as_user(SearchLink(), query=self.todo.name, filters={})
        self.assertIn(self.todo.name, self.names(by_name))
        self.assertNotIn(SECRET, json.dumps(by_name, default=str))

    def test_search_doctype_neither_matches_nor_shows_a_hidden_field(self):
        self.hide_the_description()
        self.assertNotIn(self.todo.name, self.names(self.run_as_user(SearchDoctype(), query=SECRET)))
        by_name = self.run_as_user(SearchDoctype(), query=self.todo.name)
        self.assertIn(self.todo.name, self.names(by_name))
        self.assertNotIn(SECRET, json.dumps(by_name, default=str))

    def test_search_documents_refuses_the_same_filter_in_both_modes(self):
        self.hide_the_description()
        for purpose in ("documents", "link_value"):
            result = self.run_as_user(SearchDocuments(), query="", purpose=purpose, filters=HIDDEN)
            self.assertFalse(result.get("success"), (purpose, result))

    def test_get_document_leaves_out_a_hidden_field(self):
        self.hide_the_description()
        result = self.run_as_user(DocumentGet(), name=self.todo.name)
        self.assertTrue(result.get("success"), result)
        self.assertNotIn(SECRET, json.dumps(result, default=str))

    def test_an_iban_cannot_be_guessed_through_a_filter(self):
        if not frappe.db.exists("DocType", "Bank Account"):
            self.skipTest("Bank Account not available (ERPNext not installed)")
        frappe.get_doc({"doctype": "Bank", "bank_name": "FAC Our Search Bank"}).insert(ignore_permissions=True)
        account = frappe.get_doc(
            {
                "doctype": "Bank Account",
                "account_name": "FAC Our Search",
                "bank": "FAC Our Search Bank",
                "iban": IBAN,
            }
        ).insert(ignore_permissions=True)
        frappe.set_user(ACCOUNTANT)
        self.assertTrue(frappe.has_permission("Bank Account", "read", account.name))
        for tool, purpose in ((SearchLink(), {}), (SearchDocuments(), {}), (SearchDocuments(), {"purpose": "link_value"})):
            result = tool.execute(
                {"doctype": "Bank Account", "query": "", "filters": {"iban": ["like", "CH93%"]}, **purpose}
            )
            self.assertNotIn(account.name, self.names(result), (tool.name, purpose, result))
            self.assertFalse(result.get("success"), (tool.name, purpose, result))
