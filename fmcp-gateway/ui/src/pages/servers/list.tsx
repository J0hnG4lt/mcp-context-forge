import { List, useTable, EditButton, ShowButton, DeleteButton } from "@refinedev/antd";
import { Space, Table, Tag, Switch } from "antd";

import type { VirtualServer, Visibility } from "../../types";

const VISIBILITY_COLOR: Record<Visibility, string> = {
  private: "default",
  team: "blue",
  public: "green",
};

export function ServerList() {
  const { tableProps } = useTable<VirtualServer>({
    syncWithLocation: true,
    sorters: { initial: [{ field: "name", order: "asc" }] },
  });

  return (
    <List>
      <Table {...tableProps} rowKey="id">
        <Table.Column dataIndex="name" title="Name" sorter />
        <Table.Column dataIndex="slug" title="Slug" />
        <Table.Column dataIndex="description" title="Description" ellipsis />
        <Table.Column dataIndex="team_id" title="Team" />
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
        <Table.Column<VirtualServer>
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
