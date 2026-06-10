import { List, useTable, EditButton, ShowButton, DeleteButton } from "@refinedev/antd";
import { Space, Table, Tag, Switch } from "antd";

import type { UpstreamServer, Visibility } from "../../types";

const VISIBILITY_COLOR: Record<Visibility, string> = {
  private: "default",
  team: "blue",
  public: "green",
};

export function UpstreamList() {
  const { tableProps } = useTable<UpstreamServer>({
    syncWithLocation: true,
    sorters: { initial: [{ field: "name", order: "asc" }] },
  });

  return (
    <List>
      <Table {...tableProps} rowKey="id">
        <Table.Column dataIndex="name" title="Name" sorter />
        <Table.Column dataIndex="slug" title="Slug" />
        <Table.Column
          dataIndex="transport"
          title="Transport"
          render={(value: string) => <Tag>{value}</Tag>}
        />
        <Table.Column dataIndex="url" title="URL" ellipsis />
        <Table.Column
          dataIndex="auth_type"
          title="Auth"
          render={(value: string) => <Tag color="purple">{value}</Tag>}
        />
        <Table.Column
          dataIndex="visibility"
          title="Visibility"
          render={(value: Visibility) => (
            <Tag color={VISIBILITY_COLOR[value]}>{value}</Tag>
          )}
        />
        <Table.Column
          dataIndex="enabled"
          title="Enabled"
          render={(value: boolean) => <Switch checked={value} disabled size="small" />}
        />
        <Table.Column<UpstreamServer>
          title="Actions"
          dataIndex="actions"
          render={(_, record) => (
            <Space>
              <ShowButton hideText size="small" recordItemId={record.id} />
              <EditButton hideText size="small" recordItemId={record.id} />
              <DeleteButton hideText size="small" recordItemId={record.id} />
            </Space>
          )}
        />
      </Table>
    </List>
  );
}
