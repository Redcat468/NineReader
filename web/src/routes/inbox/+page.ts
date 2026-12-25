import type { PageLoad } from './$types';
import { get, type Book, type InboxItem, type ReviewItem, type TriState } from '$lib/api';

export const load: PageLoad = async ({ fetch }) => {
	return await get<{ inbox: InboxItem[]; review: ReviewItem[]; overlaps: string; tri: TriState; recent: Book[]; claude: { installed: boolean; logged_in: boolean } }>('/api/inbox', fetch);
};
