import { Create, useForm, useSelect } from "@refinedev/antd";
import { Form, Input, Select, Switch } from "antd";

import type { Team, UpstreamServer, VirtualServer } from "../../types";

const VISIBILITY_OPTIONS = [
  { label: "Private", value: "private" },
  { label: "Team", value: "team" },
  { label: "Public", value: "public" },
];

export function ServerCreate() {
  const { formProps, saveButtonProps } = useForm<VirtualServer>();

  const { selectProps: teamSelectProps } = useSelect<Team>({
    resource: "teams",
    optionLabel: "name",
    optionValue: "id",
  });

  const { selectProps: upstreamSelectProps } = useSelect<UpstreamServer>({
    resource: "upstream-servers",
    optionLabel: "name",
    optionValue: "id",
  });

  return (
    <Create saveButtonProps={saveButtonProps}>
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input placeholder="Production Gateway" />
        </Form.Item>
        <Form.Item
          label="Slug"
          name="slug"
          rules={[
            { required: true },
            {
              pattern: /^[a-z0-9-]+$/,
              message: "Lowercase letters, numbers and dashes only.",
            },
          ]}
        >
          <Input placeholder="production-gateway" />
        </Form.Item>
        <Form.Item label="Description" name="description">
          <Input.TextArea rows={3} />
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
        <Form.Item label="Enabled" name="enabled" valuePropName="checked" initialValue={true}>
          <Switch />
        </Form.Item>

        {/* Upstream attachment — virtual servers expose tools from one or more upstreams. */}
        <Form.Item label="Attached upstreams" name="upstream_ids">
          <Select
            {...upstreamSelectProps}
            mode="multiple"
            allowClear
            placeholder="Select upstream servers to federate"
          />
        </Form.Item>
      </Form>
    </Create>
  );
}
