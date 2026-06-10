import { Show, TextField, BooleanField, TagField } from "@refinedev/antd";
import { useShow } from "@refinedev/core";
import { Descriptions } from "antd";

import type { UpstreamServer } from "../../types";

export function UpstreamShow() {
  const { queryResult } = useShow<UpstreamServer>();
  const { data, isLoading } = queryResult;
  const record = data?.data;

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
        <Descriptions.Item label="Transport">
          <TagField value={record?.transport} />
        </Descriptions.Item>
        <Descriptions.Item label="URL">
          <TextField value={record?.url} />
        </Descriptions.Item>
        <Descriptions.Item label="Auth type">
          <TagField value={record?.auth_type} />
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
    </Show>
  );
}
