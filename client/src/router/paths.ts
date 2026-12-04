import { DEFAULT_LANGUAGE_ISO } from "../constants";

export const paths = {
	home: "/",
	languageHome: (iso: string) => `/${encodeURIComponent(iso)}`,
	signIn: "/sign-in",
	chat: (iso: string) => `/chat/${encodeURIComponent(iso)}`,
} as const;

export const defaultAppPath = paths.chat(DEFAULT_LANGUAGE_ISO);
