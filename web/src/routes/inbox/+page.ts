import type { PageLoad } from './$types';
import { get, type InboxItem, type ReviewItem, type TriState } from '$lib/api';

export const load: PageLoad = async ({ fetch }) => {
	return await get<{ inbox: InboxItem[]; review: ReviewItem[]; overlaps: string; tri: TriState }>('/api/inbox', fetch);
};
