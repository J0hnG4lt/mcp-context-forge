import { List, useTable, DateField } from "@refinedev/antd";
import { useUpdate, useInvalidate } from "@refinedev/core";
import { Table, Tag, Button, Popconfirm, Space } from "antd";

import type { Token } from "../../types";

export function TokenList() {
  const { tableProps } = useTable<Token>({
    syncWithLocation: true,
    sorters: { initial: [{ field: "created_at", order: "desc" }] },
  });

  const { mutate, isLoading } = useUpdate();
  const invalidate = useInvalidate();

  const revoke = (id: string) => {
    // Revocation is a state transition, not a delete — the row stays for audit.
    mutate(
      {
        resource: "tokens",
        id,
        values: { revoked: true },
        successNotification: { type: "success", message: "Token revoked" },
      },
      {
        onSuccess: () => invalidate({ resource: "tokens", invalidates: ["list"] }),
      },
    );
  };

  return (
    <List>
      <Table {...tableProps} rowKey="id">
        <Table.Column dataIndex="name" title="Name" />
        <Table.Column
          dataIndex="created_at"
          title="Created"
          render={(value?: string) => (value ? <DateField value={value} /> : "—")}
        />
        <Table.Column
          dataIndex="expires_at"
          title="Expires"
          render={(value?: string) => (value ? <DateField value={value} /> : "Never")}
        />
        <Table.Column<Token>
          dataIndex="revoked"
          title="Status"
          render={(value: boolean) =>
            value ? <Tag color="red">Revoked</Tag> : <Tag color="green">Active</Tag>
          }
        />
        <Table.Column<Token>
          title="Actions"
          dataIndex="actions"
          render={(_, record) => (
            <Space>
              <Popconfirm
                title="Revoke this token?"
                description="Any client using it will immediately lose access."
                okText="Revoke"
                okButtonProps={{ danger: true }}
                onConfirm={() => revoke(record.id)}
                disabled={record.revoked}
              >
                <Button danger size="small" disabled={record.revoked} loading={isLoading}>
                  Revoke
                </Button>
              </Popconfirm>
            </Space>
          )}
        />
      </Table>
    </List>
  );
}
