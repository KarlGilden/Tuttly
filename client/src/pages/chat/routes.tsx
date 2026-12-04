import type { RouteObject } from "react-router";
import { IsoBoundary } from "../../router/IsoBoundary";
import { ChatPage } from "./ChatPage";

export const chatRoute: RouteObject = {
	path: "/chat/:iso",
	Component: IsoBoundary,
	children: [{ index: true, Component: ChatPage }, { path: "sessions/:sessionId", Component: ChatPage }],
};
