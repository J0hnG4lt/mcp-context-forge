import { useState } from "react";

import { Create, useForm } from "@refinedev/antd";
import { useNavigation } from "@refinedev/core";
import {
  Form,
  Input,
  InputNumber,
  Modal,
  Typography,
  Alert,
  Button,
  App as AntdApp,
} from "antd";
import { CopyOutlined } from "@ant-design/icons";

import type { Token, TokenCreateResponse } from "../../types";

const { Paragraph, Text } = Typography;

export function TokenCreate() {
  const { list } = useNavigation();
  const { message } = AntdApp.useApp();
  const [plaintext, setPlaintext] = useState<string | null>(null);

  // Stay on the page after submit so we can surface the one-time token modal.
  const { formProps, saveButtonProps } = useForm<Token, Error, { name: string; ttl_days?: number }>({
    resource: "tokens",
    action: "create",
    redirect: false,
    onMutationSuccess: (data) => {
      const created = data?.data as TokenCreateResponse | undefined;
      if (created?.token) {
        setPlaintext(created.token);
      }
    },
  });

  const copy = async () => {
    if (!plaintext) return;
    await navigator.clipboard.writeText(plaintext);
    message.success("Token copied to clipboard");
  };

  const dismiss = () => {
    // Once dismissed the plaintext is gone forever — send the operator to the list.
    setPlaintext(null);
    list("tokens");
  };

  return (
    <Create saveButtonProps={saveButtonProps} title="Create API token">
      <Form {...formProps} layout="vertical">
        <Form.Item label="Name" name="name" rules={[{ required: true }]}>
          <Input placeholder="CI deploy token" />
        </Form.Item>
        <Form.Item
          label="Expires in (days)"
          name="ttl_days"
          extra="Leave blank for a non-expiring token."
        >
          <InputNumber min={1} max={3650} style={{ width: "100%" }} />
        </Form.Item>
      </Form>

      <Modal
        open={plaintext !== null}
        title="Copy your token now"
        closable={false}
        maskClosable={false}
        footer={[
          <Button key="copy" icon={<CopyOutlined />} onClick={copy}>
            Copy
          </Button>,
          <Button key="done" type="primary" onClick={dismiss}>
            Done
          </Button>,
        ]}
      >
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message="This token is shown only once. It cannot be retrieved again after you close this dialog."
        />
        <Paragraph>
          <Text code copyable={{ text: plaintext ?? "" }} style={{ wordBreak: "break-all" }}>
            {plaintext}
          </Text>
        </Paragraph>
      </Modal>
    </Create>
  );
}
