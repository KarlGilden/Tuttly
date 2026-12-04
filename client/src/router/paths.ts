import { DEFAULT_LANGUAGE_ISO } from "../constants";

const languageHome = (iso: string) => `/${encodeURIComponent(iso)}`;
const chat = (iso: string) => `${languageHome(iso)}/chat`;

export const paths = {
	home: languageHome(DEFAULT_LANGUAGE_ISO),
	signIn: `${languageHome(DEFAULT_LANGUAGE_ISO)}/sign-in`,
	chat,
	conversation: (iso: string, id: string) => `${chat(iso)}/${encodeURIComponent(id)}`,
} as const;

export const defaultAppPath = paths.chat(DEFAULT_LANGUAGE_ISO);
