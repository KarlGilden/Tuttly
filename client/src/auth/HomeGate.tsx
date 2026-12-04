import { Navigate, Outlet } from "react-router";
import { defaultAppPath } from "../router/paths";
import { useSession } from "./useSession";

export function HomeGate() {
  const { isLoaded, isSignedIn } = useSession();
  if (!isLoaded) return <p role="status" className="p-8 text-muted-foreground">Checking your session&hellip;</p>;
  return isSignedIn ? <Navigate replace to={defaultAppPath} /> : <Outlet />;
}
