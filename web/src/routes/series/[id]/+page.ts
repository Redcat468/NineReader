import type { PageLoad } from './$types';
import { get, type Series } from '$lib/api';

export const load: PageLoad = async ({ fetch, params }) => {
	return { series: await get<Series>(`/api/series/${params.id}`, fetch) };
};
