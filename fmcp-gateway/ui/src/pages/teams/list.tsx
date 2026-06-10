import { List, useTable, EditButton, DeleteButton } from "@refinedev/antd";
import { Space, Table } from "antd";

import type { Team } from "../../types";

export function TeamList() {
  const { tableProps } = useTable<Team>({
    syncWithLocation: true,
    sorters: { initial: [{ field: "name", order: "asc" }] },
  });

  return (
    <List>
      <Table {...tableProps} rowKey="id">
        <Table.Column dataIndex="name" title="Name" sorter />
        <Table.Column dataIndex="slug" title="Slug" />
        <Table.Column<Team>
          title="Members"
          dataIndex="members"
          render={(_, record) => record.members?.length ?? 0}
        />
        <Table.Column<Team>
          title="Actions"
          dataIndex="actions"
          render={(_, record) => (
            <Space>
              <EditButton hideText size="small" recordItemId={record.id} />
              <DeleteButton hideText size="small" recordItemId={record.id} />
            </Space>
          )}
        />
      </Table>
    </List>
  );
}
