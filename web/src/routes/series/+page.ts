import type { PageLoad } from './$types';
import { get, type Series } from '$lib/api';

export const load: PageLoad = async ({ fetch }) => {
	return { series: await get<Series[]>('/api/series', fetch) };
};
