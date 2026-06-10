import { Form, Input, Select, Button, Space, Typography } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";

const { Title } = Typography;

const ROLE_OPTIONS = [
  { label: "Team admin", value: "team_admin" },
  { label: "Developer", value: "developer" },
  { label: "Viewer", value: "viewer" },
];

/**
 * Editable members table backed by a Form.List under the `members` field.
 *
 * Each row maps to a { email, role } TeamMember; roles gate RBAC on the gateway.
 */
export function MembersFormList() {
  return (
    <>
      <Title level={5}>Members</Title>
      <Form.List name="members">
        {(fields, { add, remove }) => (
          <>
            {fields.map(({ key, name, ...restField }) => (
              <Space key={key} align="baseline" style={{ display: "flex", marginBottom: 8 }}>
                <Form.Item
                  {...restField}
                  name={[name, "email"]}
                  rules={[{ required: true, type: "email", message: "Valid email required." }]}
                  style={{ marginBottom: 0, minWidth: 280 }}
                >
                  <Input placeholder="member@example.com" />
                </Form.Item>
                <Form.Item
                  {...restField}
                  name={[name, "role"]}
                  rules={[{ required: true }]}
                  style={{ marginBottom: 0, minWidth: 160 }}
                >
                  <Select options={ROLE_OPTIONS} placeholder="Role" />
                </Form.Item>
                <Button
                  type="text"
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => remove(name)}
                  aria-label="Remove member"
                />
              </Space>
            ))}
            <Form.Item>
              <Button
                type="dashed"
                onClick={() => add({ role: "viewer" })}
                icon={<PlusOutlined />}
                block
              >
                Add member
              </Button>
            </Form.Item>
          </>
        )}
      </Form.List>
    </>
  );
}
