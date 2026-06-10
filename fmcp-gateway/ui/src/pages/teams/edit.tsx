import { Edit, useForm } from "@refinedev/antd";
import { Form, Input } from "antd";

import type { Team } from "../../types";
import { MembersFormList } from "./MembersFormList";

export function TeamEdit() {
  const { formProps, saveButtonProps } = useForm<Team>();

  return (
    <Edit saveButtonProps={saveButtonProps}>
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item label="Slug" name="slug" rules={[{ required: true }]}>
          <Input />
        </Form.Item>

        <MembersFormList />
      </Form>
    </Edit>
  );
}
