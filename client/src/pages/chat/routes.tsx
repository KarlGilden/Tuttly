import type { RouteObject } from "react-router";
import { ChatPage } from "./ChatPage";

export const chatRoute: RouteObject = {
	path: "chat",
	children: [{ index: true, Component: ChatPage }, { path: ":sessionId", Component: ChatPage }],
};
