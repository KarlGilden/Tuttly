import { defaultAppPath, paths } from "../router/paths";

export const RETURN_DESTINATION_PARAM = "redirect_url";

const INTERNAL_ORIGIN = "https://langstore.invalid";
const UNSAFE_CHARACTERS = /[\\\u0000-\u001f\u007f]/;

function isSignInPath(pathname: string): boolean {
	return [paths.signIn, "/sign-in"].some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

export function validateReturnDestination(value: string | null): string {
	if (
		!value ||
		value.trim() !== value ||
		!value.startsWith("/") ||
		value.startsWith("//") ||
		UNSAFE_CHARACTERS.test(value)
	) {
		return defaultAppPath;
	}

	try {
		const destination = new URL(value, INTERNAL_ORIGIN);

		if (
			destination.origin !== INTERNAL_ORIGIN ||
			isSignInPath(destination.pathname)
		) {
			return defaultAppPath;
		}

		return `${destination.pathname}${destination.search}${destination.hash}`;
	} catch {
		return defaultAppPath;
	}
}

export function createSignInDestination(returnDestination: string): string {
	const search = new URLSearchParams({
		[RETURN_DESTINATION_PARAM]: validateReturnDestination(returnDestination),
	});

	return `${paths.signIn}?${search.toString()}`;
}
