import { Outlet, useParams } from "react-router";
import { DEFAULT_LANGUAGE_ISO } from "../constants";
import { NotFoundPage } from "../pages/not-found/NotFoundPage";

export function IsoBoundary() {
	const { iso } = useParams();

	if (iso !== DEFAULT_LANGUAGE_ISO) {
		return <NotFoundPage />;
	}

	return <Outlet />;
}
