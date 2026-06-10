import { Edit, useForm, useSelect } from "@refinedev/antd";
import { Form, Input, Select, Switch } from "antd";

import type { Team, UpstreamServer, VirtualServer } from "../../types";

const VISIBILITY_OPTIONS = [
  { label: "Private", value: "private" },
  { label: "Team", value: "team" },
  { label: "Public", value: "public" },
];

export function ServerEdit() {
  const { formProps, saveButtonProps, queryResult } = useForm<VirtualServer>();
  const record = queryResult?.data?.data;

  const { selectProps: teamSelectProps } = useSelect<Team>({
    resource: "teams",
    optionLabel: "name",
    optionValue: "id",
    defaultValue: record?.team_id,
  });

  const { selectProps: upstreamSelectProps } = useSelect<UpstreamServer>({
    resource: "upstream-servers",
    optionLabel: "name",
    optionValue: "id",
    defaultValue: record?.upstream_ids,
  });

  return (
    <Edit saveButtonProps={saveButtonProps}>
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item label="Slug" name="slug" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item label="Description" name="description">
          <Input.TextArea rows={3} />
        </Form.Item>
        <Form.Item label="Team" name="team_id">
          <Select {...teamSelectProps} allowClear placeholder="Owning team" />
        </Form.Item>
        <Form.Item label="Visibility" name="visibility" rules={[{ required: true }]}>
          <Select options={VISIBILITY_OPTIONS} />
        </Form.Item>
        <Form.Item label="Enabled" name="enabled" valuePropName="checked">
          <Switch />
        </Form.Item>

        <Form.Item label="Attached upstreams" name="upstream_ids">
          <Select
            {...upstreamSelectProps}
            mode="multiple"
            allowClear
            placeholder="Select upstream servers to federate"
          />
        </Form.Item>
      </Form>
    </Edit>
  );
}
