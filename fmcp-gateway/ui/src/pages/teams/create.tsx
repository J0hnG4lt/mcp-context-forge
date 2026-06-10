import { Create, useForm } from "@refinedev/antd";
import { Form, Input } from "antd";

import type { Team } from "../../types";
import { MembersFormList } from "./MembersFormList";

export function TeamCreate() {
  const { formProps, saveButtonProps } = useForm<Team>();

  return (
    <Create saveButtonProps={saveButtonProps}>
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input placeholder="Platform Team" />
        </Form.Item>
        <Form.Item
          label="Slug"
          name="slug"
          rules={[
            { required: true },
            { pattern: /^[a-z0-9-]+$/, message: "Lowercase, numbers and dashes only." },
          ]}
        >
          <Input placeholder="platform-team" />
        </Form.Item>

        <MembersFormList />
      </Form>
    </Create>
  );
}
