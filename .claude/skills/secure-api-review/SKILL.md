---
name: secure-api-review
description: "Apply the API security standard. Use whenever creating or modifying an external-facing endpoint, reviewing API code, or generating an OpenAPI spec."
---
# Secure API review

This is the playbook's example standard. Have your security lead confirm or replace it.

When you create or change an API endpoint:

1. Authentication: every endpoint requires the gateway JWT. No anonymous routes outside `/health`.
2. Input validation: validate request bodies against the OpenAPI schema and reject unknown fields.
3. Audit: every state-changing endpoint emits an audit event with actor, action, entity and timestamp.
4. Data classification: fields tagged `pii` in the schema never appear in logs or error messages.

In your summary, list each endpoint you touched with how it meets each of the four rules, citing file and line.
