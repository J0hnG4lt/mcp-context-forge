import { Create, useForm, useSelect } from "@refinedev/antd";
import { Form, Input, Select, Switch } from "antd";

import type { Team, UpstreamServer } from "../../types";
import { AuthFields } from "./AuthFields";

const TRANSPORT_OPTIONS = [
  { label: "Streamable HTTP", value: "http" },
  { label: "SSE", value: "sse" },
  { label: "stdio", value: "stdio" },
];

const VISIBILITY_OPTIONS = [
  { label: "Private", value: "private" },
  { label: "Team", value: "team" },
  { label: "Public", value: "public" },
];

const AUTH_OPTIONS = [
  { label: "None", value: "none" },
  { label: "Bearer", value: "bearer" },
  { label: "OAuth 2.0", value: "oauth" },
  { label: "Custom headers", value: "headers" },
  { label: "Passthrough", value: "passthrough" },
];

export function UpstreamCreate() {
  const { formProps, saveButtonProps, form } = useForm<UpstreamServer>();

  const { selectProps: teamSelectProps } = useSelect<Team>({
    resource: "teams",
    optionLabel: "name",
    optionValue: "id",
  });

  return (
    <Create saveButtonProps={saveButtonProps}>
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input placeholder="Git MCP Server" />
        </Form.Item>
        <Form.Item
          label="Slug"
          name="slug"
          rules={[
            { required: true },
            { pattern: /^[a-z0-9-]+$/, message: "Lowercase, numbers and dashes only." },
          ]}
        >
          <Input placeholder="git-mcp" />
        </Form.Item>
        <Form.Item label="Description" name="description">
          <Input.TextArea rows={2} />
        </Form.Item>
        <Form.Item
          label="Transport"
          name="transport"
          initialValue="http"
          rules={[{ required: true }]}
        >
          <Select options={TRANSPORT_OPTIONS} />
        </Form.Item>
        <Form.Item
          label="URL"
          name="url"
          rules={[{ required: true, type: "url", message: "Enter a valid URL." }]}
        >
          <Input placeholder="https://upstream.example.com/mcp" />
        </Form.Item>
        <Form.Item label="Team" name="team_id">
          <Select {...teamSelectProps} allowClear placeholder="Owning team" />
        </Form.Item>
        <Form.Item
          label="Visibility"
          name="visibility"
          initialValue="private"
          rules={[{ required: true }]}
        >
          <Select options={VISIBILITY_OPTIONS} />
        </Form.Item>
        <Form.Item
          label="Auth type"
          name="auth_type"
          initialValue="none"
          rules={[{ required: true }]}
        >
          <Select options={AUTH_OPTIONS} />
        </Form.Item>

        <AuthFields form={form} />

        <Form.Item label="Enabled" name="enabled" valuePropName="checked" initialValue={true}>
          <Switch />
        </Form.Item>
      </Form>
    </Create>
  );
}
