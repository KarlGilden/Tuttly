import { UserButton } from "@clerk/react";
import { Outlet } from "react-router";

export function AppShell() {
  return (
    <>
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-7">
          <span className="font-display text-2xl font-semibold">Tuttly</span>
          <UserButton />
        </div>
      </header>
      <Outlet />
    </>
  );
}
