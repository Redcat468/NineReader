import type { PageLoad } from './$types';
import { get, type Book } from '$lib/api';

export const load: PageLoad = async ({ fetch, params, url }) => {
	const book = await get<Book>(`/api/books/${params.id}`, fetch);
	const p = url.searchParams.get('page');
	let start = p !== null ? Number(p) : (book.progress?.page ?? 0);
	if (book.progress && book.progress.page >= book.pages - 1 && p === null) start = 0; // déjà lu : on relit depuis le début
	return { book, start: Math.max(0, Math.min(book.pages - 1, start || 0)) };
};
