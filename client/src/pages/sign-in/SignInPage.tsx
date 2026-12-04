import { SignIn } from "@clerk/react";
import { Navigate, useSearchParams } from "react-router";
import { paths } from "../../router/paths";
import {
	RETURN_DESTINATION_PARAM,
	createSignInDestination,
	validateReturnDestination,
} from "../../auth/return-destination";
import { useSession } from "../../auth/useSession";

export function SignInPage() {
	const session = useSession();
	const [searchParams] = useSearchParams();
	const requestedDestination = searchParams.get(RETURN_DESTINATION_PARAM);
	const returnDestination = requestedDestination === null
		? paths.home
		: validateReturnDestination(requestedDestination);

	if (!session.isLoaded) {
		return (
			<main className="grid min-h-dvh place-items-center bg-background px-5 text-foreground">
				<p className="text-sm text-muted-foreground" role="status">
					Preparing sign in&hellip;
				</p>
			</main>
		);
	}

	if (session.isSignedIn) {
		return <Navigate replace to={returnDestination} />;
	}

	if (
		requestedDestination !== null &&
		requestedDestination !== returnDestination
	) {
		return <Navigate replace to={createSignInDestination(returnDestination)} />;
	}

	return (
		<main className="min-h-dvh bg-background px-5 py-6 text-foreground sm:px-8">
			<div className="mx-auto max-w-6xl">
				<span className="font-display text-xl font-semibold tracking-tight">
					Tuttly
				</span>
			</div>

			<div className="mx-auto grid max-w-6xl items-center gap-12 py-14 lg:grid-cols-[minmax(0,1fr)_minmax(22rem,0.7fr)] lg:py-24">
				<section aria-labelledby="sign-in-heading">
					<h1 id="sign-in-heading" className="font-display text-4xl font-semibold tracking-tight">
						Sign in to practise German
					</h1>
					<p className="mt-4 text-lg text-muted-foreground">Start a conversation or return to a saved session.</p>
				</section>

				<div className="flex justify-center lg:justify-end">
					<SignIn
						fallbackRedirectUrl={returnDestination}
						forceRedirectUrl={returnDestination}
						path={paths.signIn}
						routing="path"
						signUpForceRedirectUrl={returnDestination}
					/>
				</div>
			</div>
		</main>
	);
}
