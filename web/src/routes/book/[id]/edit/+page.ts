import type { PageLoad } from './$types';
import { get, type Book } from '$lib/api';

export const load: PageLoad = async ({ fetch, params }) => {
	return { book: await get<Book>(`/api/books/${params.id}`, fetch) };
};
