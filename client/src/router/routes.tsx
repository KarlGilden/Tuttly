import { Navigate, useLocation, useParams, type RouteObject } from "react-router";
import { AuthShell } from "../auth/AuthShell";
import { DEFAULT_LANGUAGE_ISO } from "../constants";
import { AppShell } from "../layouts/AppShell";
import { chatRoute } from "../pages/chat/routes";
import { homeRoute } from "../pages/home/routes";
import { RouteErrorPage } from "../pages/not-found/RouteErrorPage";
import { notFoundRoute } from "../pages/not-found/routes";
import { signInRoute } from "../pages/sign-in/routes";
import { IsoBoundary } from "./IsoBoundary";
import { paths } from "./paths";

function LegacyChatRedirect() {
  const { iso = DEFAULT_LANGUAGE_ISO, sessionId } = useParams();
  const { search, hash } = useLocation();
  const pathname = sessionId ? paths.conversation(iso, sessionId) : paths.chat(iso);
  return <Navigate replace to={{ pathname, search, hash }} />;
}

function LegacySignInRedirect() {
  const { pathname, search, hash } = useLocation();
  return <Navigate replace to={{ pathname: paths.home + pathname, search, hash }} />;
}

export const appRoutes: RouteObject[] = [{
  path: "/",
  ErrorBoundary: RouteErrorPage,
  children: [
    { index: true, element: <Navigate replace to={paths.home} /> },
    {
      path: ":iso",
      Component: IsoBoundary,
      children: [
        homeRoute,
        signInRoute,
        { Component: AuthShell, children: [{ Component: AppShell, children: [chatRoute] }] },
      ],
    },
    { path: "chat/:iso?", Component: LegacyChatRedirect },
    { path: "chat/:iso/sessions/:sessionId", Component: LegacyChatRedirect },
    { path: "sessions/:sessionId", Component: LegacyChatRedirect },
    { path: "sign-in/*", Component: LegacySignInRedirect },
    notFoundRoute,
  ],
}];
