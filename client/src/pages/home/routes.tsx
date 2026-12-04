import type { RouteObject } from "react-router";
import { HomeGate } from "../../auth/HomeGate";
import { HomePage } from "./HomePage";

export const homeRoute: RouteObject = {
  Component: HomeGate,
  children: [{ index: true, Component: HomePage }],
};
