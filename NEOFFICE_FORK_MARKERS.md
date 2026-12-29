<!-- //// Neoffice — added file (no upstream equivalent). -->

# Neoffice fork markers

What this fork changes, why, and what must survive the next merge of upstream. The changes themselves carry a
`//// Neoffice` comment where they stand:

```bash
grep -rn "////" .          # every divergence that lives in code
```

Upstream: `buildswithpaul/Frappe_Assistant_Core`, line `main` (its releases). Base of the divergence: tag **`v3.4.1`**
(`635f7d30`, 2026-11-29), merged whole on 2026-12-25.

Where it runs: one site only, our own server, which serves the MCP endpoint and nothing else of the app (the chat is
off). Frappe 15. Upstream supports Frappe 15 and 16 from the same branch: **no shim of ours is needed for Frappe 15**.

## Merge record

| Date | From | To | Commits | Conflicts |
| --- | --- | --- | --- | --- |
| 2026-12-25 | `v3.3.0` | `v3.4.1` | 711 | `api/fac_endpoint.py`, `plugins/core/tools/send_email.py` |
| 2026-11-13 | `v3.2.1` | `v3.3.0` | | |
| 2026-10-24 | | `v3.2.1` | | |

### 2026-12-25: v3.4.1

- `api/fac_endpoint.py`: upstream adds the MCP task methods to `_REGISTRY_METHODS`, next to our `_is_desk_user`. Both kept.
- `send_email.py`: upstream asks the user before a send (`confirmation()`), on its own contract: a `recipients` list, sent
  at once. Ours takes `recipient` and writes a draft unless `send_now` is set. Its question is carried to our flow:
  `send_email` asks only with `send_now`, `confirm_send_email` asks when the draft goes out. Upstream's five tests of its
  own contract are skipped with the reason; `tests/test_our_email_confirmation.py` holds ours.
- Security, GHSA-98j6-f84w-wq7v: `search_link` and `search_doctype`, which only this fork still lists, go through the same
  `SearchTools` as `search_documents` and are closed by upstream's fix. Held by
  `tests/test_our_search_tools_and_hidden_fields.py`, seen red on 3.3.0 and green on 3.4.1.
- New plugin `migration` (16 tools): upstream's patch `v3_2.move_migration_tools_to_their_plugin` switches it **on** at every
  site. A site that wants the core set only switches it off after the migration.

## What we change

| Where | What | Until |
| --- | --- | --- |
| `api/fac_endpoint.py` | a portal account never reaches the MCP server (`_is_desk_user`) | upstream checks the user type |
| `utils/neoffice_guard.py`, `hooks.py` (`auth_hooks`) | a portal account reaches no other endpoint of the app | upstream gates them on the user type |
| `assistant_audit_log.py` | the audit statistics ask for the read right | upstream asks for it |
| `plugins/core/plugin.py` | five tool names more: `confirm_send_email`, `modify_email_draft`, `search_doctype`, `search_link`, `submit_document` | no client calls the last three by name |
| `plugins/core/tools/send_email.py`, `confirm_send_email.py`, `modify_email_draft.py` | draft, then confirm, then send | upstream has a draft step |
| `core/tool_registry.py`, `utils/migration_hooks.py` | hook `assistant_core_tools`: an app adds one tool to the core set | upstream lets an app register one tool by itself |
| `core/base_tool.py` | `_sanitize_data` survives a value that contains itself | upstream does |
| `chat/api/settings/mobile_usage.py` | the two reads of the usage page go through the query builder: Frappe 16 refuses SQL functions as strings in `fields` | upstream does |
| `www/copilot.py` | the directory `www/copilot/` is removed: it made `/sitemap.xml` answer 500 | upstream restructures `www/copilot` |

## Contracts

Read by `fork_contracts.py` of `bvisible/neoffice-ci` on every push: `present`, every file must hold the pattern;
`absent`, none may.

| Contract | Rule | Pattern | Why |
| --- | --- | --- | --- |
| `frappe_assistant_core/api/fac_endpoint.py` | present | `if not _is_desk_user\(authenticated_user\) or not _check_assistant_enabled` | #2664: `assistant_enabled` defaults to 1 for every account, a portal customer opened the MCP server. |
| `frappe_assistant_core/hooks.py` | present | `^auth_hooks = \["frappe_assistant_core\.utils\.neoffice_guard\.refuse_website_users_on_fac_endpoints"\]` | A portal account reaches no endpoint of the app but the MCP one, which refuses it itself. |
| `frappe_assistant_core/assistant_core/doctype/assistant_audit_log/assistant_audit_log.py` | present | `//// Neoffice` | The audit statistics answered any signed-in account. |
| `frappe_assistant_core/plugins/core/plugin.py` | present | `^\s+"confirm_send_email",$` | Our draft-then-confirm e-mail flow has two tools of its own. |
| `frappe_assistant_core/plugins/core/plugin.py` | present | `^\s+"modify_email_draft",$` | Our draft-then-confirm e-mail flow has two tools of its own. |
| `frappe_assistant_core/plugins/core/plugin.py` | present | `^\s+"search_doctype",$` | #1838: the MCP clients still call this tool by name; upstream folded it away. |
| `frappe_assistant_core/plugins/core/plugin.py` | present | `^\s+"search_link",$` | #1838: the MCP clients still call this tool by name; upstream folded it away. |
| `frappe_assistant_core/plugins/core/plugin.py` | present | `^\s+"submit_document",$` | #1838: the MCP clients still call this tool by name; upstream folded it away. |
| `frappe_assistant_core/plugins/core/tools/confirm_send_email.py` | present | `def confirmation\(self` | Merge of 25.12.2026: a client that can ask the user asks before our draft goes out. |
| `frappe_assistant_core/core/tool_registry.py` | present | `get_hooks\("assistant_core_tools"\)` | An app of ours adds one tool to the core set without opening every tool of every app. |
| `frappe_assistant_core/www/copilot/*` | absent | `.` | #1838: a directory next to `copilot.py` made `/sitemap.xml` answer 500 on every site that runs the app. |
