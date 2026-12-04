import { Navigate, useParams, type RouteObject } from "react-router";
import { AuthShell } from "../auth/AuthShell";
import { HomeGate } from "../auth/HomeGate";
import { AppShell } from "../layouts/AppShell";
import { chatRoute } from "../pages/chat/routes";
import { HomePage } from "../pages/home/HomePage";
import { homeRoute } from "../pages/home/routes";
import { RouteErrorPage } from "../pages/not-found/RouteErrorPage";
import { notFoundRoute } from "../pages/not-found/routes";
import { signInRoute } from "../pages/sign-in/routes";
import { defaultAppPath } from "./paths";

function LegacySessionRedirect() {
  const { sessionId } = useParams();
  return <Navigate replace to={`${defaultAppPath}/sessions/${encodeURIComponent(sessionId!)}`} />;
}

export const appRoutes: RouteObject[] = [{
  path: "/",
  ErrorBoundary: RouteErrorPage,
  children: [
    { Component: HomeGate, children: [{ index: true, Component: HomePage }] },
    homeRoute,
    signInRoute,
    { path: "chat", element: <Navigate replace to={defaultAppPath} /> },
    { path: "sessions/:sessionId", Component: LegacySessionRedirect },
    { Component: AuthShell, children: [{ Component: AppShell, children: [chatRoute] }] },
    notFoundRoute,
  ],
}];
