import { Form, Input, Alert } from "antd";
import type { FormInstance } from "antd";

import type { AuthType } from "../../types";

interface AuthFieldsProps {
  /** Pass the form instance so the secret inputs can react to auth_type. */
  form: FormInstance;
  /** True on the edit form — secrets are write-only and never returned by the API. */
  isEdit?: boolean;
}

/**
 * Conditional credential inputs driven by the selected `auth_type`.
 *
 * Secrets are write-only: the API never returns stored credentials, so on the
 * edit form these inputs start empty and are only sent when the operator
 * deliberately enters a new value (rotation).
 */
export function AuthFields({ form, isEdit }: AuthFieldsProps) {
  // Form.useWatch re-renders this section when the auth_type select changes.
  const authType = Form.useWatch<AuthType>("auth_type", form);

  if (!authType || authType === "none" || authType === "passthrough") {
    if (authType === "passthrough") {
      return (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="Passthrough auth forwards the caller's bearer token to the upstream. No credentials are stored."
        />
      );
    }
    return null;
  }

  const writeOnlyHint = isEdit
    ? "Leave blank to keep the existing secret; enter a value to rotate it."
    : undefined;

  if (authType === "bearer") {
    return (
      <Form.Item label="Bearer token" name="auth_token" extra={writeOnlyHint}>
        <Input.Password placeholder="Upstream API bearer token" autoComplete="off" />
      </Form.Item>
    );
  }

  if (authType === "oauth") {
    return (
      <>
        <Form.Item label="Client ID" name="oauth_client_id">
          <Input autoComplete="off" />
        </Form.Item>
        <Form.Item label="Client secret" name="oauth_client_secret" extra={writeOnlyHint}>
          <Input.Password autoComplete="off" />
        </Form.Item>
        <Form.Item label="Token URL" name="oauth_token_url">
          <Input placeholder="https://idp.example.com/oauth2/token" />
        </Form.Item>
        <Form.Item label="Scopes" name="oauth_scopes">
          <Input placeholder="read write" />
        </Form.Item>
      </>
    );
  }

  // auth_type === "headers" — arbitrary header injection (e.g. X-Api-Key).
  return (
    <Form.Item label="Custom headers (JSON)" name="auth_headers" extra={writeOnlyHint}>
      <Input.TextArea
        rows={4}
        placeholder={'{ "X-Api-Key": "..." }'}
        autoComplete="off"
      />
    </Form.Item>
  );
}
