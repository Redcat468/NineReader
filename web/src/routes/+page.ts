import type { PageLoad } from './$types';
import { get, type Home, type Series } from '$lib/api';

export const load: PageLoad = async ({ fetch }) => {
	const [home, series] = await Promise.all([get<Home>('/api/home', fetch), get<Series[]>('/api/series', fetch)]);
	return { home, series };
};
