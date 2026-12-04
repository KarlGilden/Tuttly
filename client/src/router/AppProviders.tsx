import { ClerkProvider, useAuth } from "@clerk/react";
import { useState, type ReactNode } from "react";
import { defaultAppPath, paths } from "./paths";
import { env } from "../config/env";
import { router } from "./router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const pushRoute = (destination: string) => router.navigate(destination);

const replaceRoute = (destination: string) =>
	router.navigate(destination, { replace: true });

function SessionQueries({ children }: { children: ReactNode }) {
	const [queryClient] = useState(() => new QueryClient({
		defaultOptions: {
			queries: {
				staleTime: 1000 * 60 * 5,
				refetchOnWindowFocus: false,
				retry: 1,
			},
		},
	}));
	return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}

function AuthenticatedCache({ children }: { children: ReactNode }) {
  const { sessionId } = useAuth();
  return <SessionQueries key={sessionId}>{children}</SessionQueries>;
}

export function AppProviders({ children }: { children: ReactNode }) {
	return (
		<ClerkProvider
			appearance={{ variables: { fontFamily: "var(--font-body)" } }}
			publishableKey={env.clerkPublishableKey}
			routerPush={pushRoute}
			routerReplace={replaceRoute}
			afterSignOutUrl={paths.home}
			signInUrl={paths.signIn}
			signInFallbackRedirectUrl={defaultAppPath}
			signUpFallbackRedirectUrl={defaultAppPath}
		>
			<AuthenticatedCache>{children}</AuthenticatedCache>
		</ClerkProvider>
	);
}
