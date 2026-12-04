export const queryKeys = {
	sessions: ["sessions"] as const,
	session: (id: string) => ["sessions", id] as const,
	COLLECTION: ["collection"],
	COLLECTIONS: ["collections"],
};

export const QUERY_KEYS = queryKeys;
