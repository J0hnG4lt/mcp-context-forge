import React from "react";

import { Authenticated, Refine } from "@refinedev/core";
import {
  ErrorComponent,
  ThemedLayoutV2,
  useNotificationProvider,
  AuthPage,
} from "@refinedev/antd";
import {
  CatchAllNavigate,
  DocumentTitleHandler,
  NavigateToResource,
  UnsavedChangesNotifier,
} from "@refinedev/react-router";
import routerBindings from "@refinedev/react-router";
import {
  ApiOutlined,
  CloudServerOutlined,
  KeyOutlined,
  TeamOutlined,
} from "@ant-design/icons";
import { App as AntdApp, ConfigProvider } from "antd";
import { BrowserRouter, Outlet, Route, Routes } from "react-router";

import "@refinedev/antd/dist/reset.css";

import { authProvider } from "./authProvider";
import { dataProvider } from "./dataProvider";
import { userManager } from "./oidc";

import { ServerList, ServerCreate, ServerEdit, ServerShow } from "./pages/servers";
import {
  UpstreamList,
  UpstreamCreate,
  UpstreamEdit,
  UpstreamShow,
} from "./pages/upstreams";
import { TeamList, TeamCreate, TeamEdit } from "./pages/teams";
import { TokenList, TokenCreate } from "./pages/tokens";

/** Completes the Okta Authorization Code + PKCE exchange and returns home. */
function OidcCallback() {
  React.useEffect(() => {
    userManager
      .signinRedirectCallback()
      .catch(() => undefined)
      .finally(() => {
        window.location.replace("/");
      });
  }, []);
  return <div style={{ padding: 24 }}>Completing sign-in…</div>;
}

export default function App() {
  return (
    <BrowserRouter>
      <ConfigProvider>
        <AntdApp>
          <Refine
            dataProvider={dataProvider}
            authProvider={authProvider}
            routerProvider={routerBindings}
            notificationProvider={useNotificationProvider}
            resources={[
              {
                name: "virtual-servers",
                list: "/virtual-servers",
                create: "/virtual-servers/create",
                edit: "/virtual-servers/edit/:id",
                show: "/virtual-servers/show/:id",
                meta: { label: "Virtual Servers", icon: <ApiOutlined /> },
              },
              {
                name: "upstream-servers",
                list: "/upstream-servers",
                create: "/upstream-servers/create",
                edit: "/upstream-servers/edit/:id",
                show: "/upstream-servers/show/:id",
                meta: { label: "Upstream Servers", icon: <CloudServerOutlined /> },
              },
              {
                name: "teams",
                list: "/teams",
                create: "/teams/create",
                edit: "/teams/edit/:id",
                meta: { label: "Teams", icon: <TeamOutlined /> },
              },
              {
                name: "tokens",
                list: "/tokens",
                create: "/tokens/create",
                meta: { label: "API Tokens", icon: <KeyOutlined /> },
              },
            ]}
            options={{
              syncWithLocation: true,
              warnWhenUnsavedChanges: true,
              title: { text: "FastMCP Gateway" },
            }}
          >
            <Routes>
              {/* OIDC redirect handler — outside the authenticated guard. */}
              <Route path="/callback" element={<OidcCallback />} />

              <Route
                element={
                  <Authenticated
                    key="authenticated-routes"
                    fallback={<CatchAllNavigate to="/login" />}
                  >
                    <ThemedLayoutV2>
                      <Outlet />
                    </ThemedLayoutV2>
                  </Authenticated>
                }
              >
                <Route
                  index
                  element={<NavigateToResource resource="virtual-servers" />}
                />

                <Route path="/virtual-servers">
                  <Route index element={<ServerList />} />
                  <Route path="create" element={<ServerCreate />} />
                  <Route path="edit/:id" element={<ServerEdit />} />
                  <Route path="show/:id" element={<ServerShow />} />
                </Route>

                <Route path="/upstream-servers">
                  <Route index element={<UpstreamList />} />
                  <Route path="create" element={<UpstreamCreate />} />
                  <Route path="edit/:id" element={<UpstreamEdit />} />
                  <Route path="show/:id" element={<UpstreamShow />} />
                </Route>

                <Route path="/teams">
                  <Route index element={<TeamList />} />
                  <Route path="create" element={<TeamCreate />} />
                  <Route path="edit/:id" element={<TeamEdit />} />
                </Route>

                <Route path="/tokens">
                  <Route index element={<TokenList />} />
                  <Route path="create" element={<TokenCreate />} />
                </Route>

                <Route path="*" element={<ErrorComponent />} />
              </Route>

              <Route
                element={
                  <Authenticated key="auth-pages" fallback={<Outlet />}>
                    <NavigateToResource resource="virtual-servers" />
                  </Authenticated>
                }
              >
                <Route
                  path="/login"
                  element={
                    <AuthPage
                      type="login"
                      title="FastMCP Gateway Admin"
                      formProps={{ initialValues: {} }}
                    />
                  }
                />
              </Route>
            </Routes>

            <UnsavedChangesNotifier />
            <DocumentTitleHandler />
          </Refine>
        </AntdApp>
      </ConfigProvider>
    </BrowserRouter>
  );
}
