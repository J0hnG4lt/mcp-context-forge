import { Show, TextField, BooleanField, TagField } from "@refinedev/antd";
import { useShow, useMany } from "@refinedev/core";
import { Typography, Descriptions, Table } from "antd";

import type { UpstreamServer, VirtualServer } from "../../types";

const { Title } = Typography;

export function ServerShow() {
  const { queryResult } = useShow<VirtualServer>();
  const { data, isLoading } = queryResult;
  const record = data?.data;

  const { data: upstreamsData } = useMany<UpstreamServer>({
    resource: "upstream-servers",
    ids: record?.upstream_ids ?? [],
    queryOptions: { enabled: Boolean(record?.upstream_ids?.length) },
  });

  return (
    <Show isLoading={isLoading}>
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="ID">
          <TextField value={record?.id} />
        </Descriptions.Item>
        <Descriptions.Item label="Name">
          <TextField value={record?.name} />
        </Descriptions.Item>
        <Descriptions.Item label="Slug">
          <TextField value={record?.slug} />
        </Descriptions.Item>
        <Descriptions.Item label="Description">
          <TextField value={record?.description} />
        </Descriptions.Item>
        <Descriptions.Item label="Team">
          <TextField value={record?.team_id} />
        </Descriptions.Item>
        <Descriptions.Item label="Owner">
          <TextField value={record?.owner_email} />
        </Descriptions.Item>
        <Descriptions.Item label="Visibility">
          <TagField value={record?.visibility} />
        </Descriptions.Item>
        <Descriptions.Item label="Enabled">
          <BooleanField value={record?.enabled} />
        </Descriptions.Item>
      </Descriptions>

      <Title level={5} style={{ marginTop: 24 }}>
        Attached upstreams
      </Title>
      <Table
        dataSource={upstreamsData?.data ?? []}
        rowKey="id"
        pagination={false}
        size="small"
      >
        <Table.Column dataIndex="name" title="Name" />
        <Table.Column dataIndex="transport" title="Transport" />
        <Table.Column dataIndex="url" title="URL" />
        <Table.Column dataIndex="auth_type" title="Auth" />
      </Table>
    </Show>
  );
}
