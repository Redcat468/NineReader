import { redirect } from '@sveltejs/kit';
import { session } from '$lib/session.svelte';

export const ssr = false;
export const prerender = false;

const LIBRES = ['/login', '/setup'];

export async function load({ url, fetch }) {
	const e = await session.charger(fetch);
	const p = url.pathname;
	if (e.setup && p !== '/setup') redirect(307, '/setup');
	if (!e.setup && !e.user && !LIBRES.includes(p)) redirect(307, `/login?next=${encodeURIComponent(p + url.search)}`);
	if (e.user && e.user.role !== 'admin' && (p.startsWith('/inbox') || p.startsWith('/manage') || p.endsWith('/edit'))) redirect(307, '/');
	return { session: e };
}
