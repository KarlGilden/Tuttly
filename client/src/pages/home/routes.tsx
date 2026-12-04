import type { RouteObject } from "react-router";
import { HomeGate } from "../../auth/HomeGate";
import { IsoBoundary } from "../../router/IsoBoundary";
import { HomePage } from "./HomePage";

export const homeRoute: RouteObject = {
  path: ":iso",
  Component: IsoBoundary,
  children: [{ Component: HomeGate, children: [{ index: true, Component: HomePage }] }],
};
