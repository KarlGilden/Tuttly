enum SupportedLanguageIso {
	EN = "en",
	ES = "es",
	DE = "de",
}

export const DEFAULT_LANGUAGE_ISO = SupportedLanguageIso.DE;

export const ISO_NAME_MAPPING = {
	[SupportedLanguageIso.DE]: "German",
	[SupportedLanguageIso.EN]: "English",
	[SupportedLanguageIso.ES]: "Spanish",
};

export const isSupportedLanguageIso = (
	iso: string,
): iso is SupportedLanguageIso => {
	return Object.values(SupportedLanguageIso).includes(
		iso as SupportedLanguageIso,
	);
};
