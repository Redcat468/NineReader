<script lang="ts">
	import '../app.css';
	import { page } from '$app/state';
	import { onNavigate } from '$app/navigation';
	import { Search as Loupe, Inbox, Sparkles, Settings2, LoaderCircle } from '@lucide/svelte';
	import Toasts from '$lib/Toasts.svelte';
	import Search from '$lib/Search.svelte';
	import { tri } from '$lib/tri.svelte';
	import { restant } from '$lib/api';

	let { children } = $props();
	let recherche = $state(false);
	let defile = $state(false);

	const lecteur = $derived(page.url.pathname.startsWith('/read/'));

	$effect(() => tri.connecter());

	// transitions de page fluides (View Transitions API quand le navigateur la supporte)
	onNavigate((nav) => {
		if (!document.startViewTransition || nav.from?.url.pathname === nav.to?.url.pathname) return;
		return new Promise((resolve) => {
			document.startViewTransition(async () => {
				resolve();
				await nav.complete;
			});
		});
	});

	function clavier(e: KeyboardEvent) {
		const cible = e.target as HTMLElement;
		const saisie = cible.tagName === 'INPUT' || cible.tagName === 'TEXTAREA';
		if ((e.key === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !saisie && !lecteur)) {
			e.preventDefault();
			recherche = true;
		}
	}

	const liens = [
		{ href: '/', label: 'Accueil' },
		{ href: '/series', label: 'Bibliothèque' },
		{ href: '/manage', label: 'Gestion' }
	];
	const actif = (href: string) =>
		href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(href) || (href === '/series' && page.url.pathname.startsWith('/book'));
</script>

<svelte:window onkeydown={clavier} onscroll={() => (defile = window.scrollY > 10)} />

{#if !lecteur}
	<header
		class="fixed inset-x-0 top-0 z-40 transition duration-300 {defile
			? 'border-b border-line bg-ink/75 backdrop-blur-xl'
			: 'border-b border-transparent bg-gradient-to-b from-black/60 to-transparent'}"
	>
		<nav class="flex h-16 items-center gap-2 px-5 sm:gap-6 sm:px-10">
			<a href="/" class="mr-2 flex items-center gap-2.5" aria-label="NineReader — accueil">
				<img src="/logo-mark.png" alt="" class="size-8" />
				<span class="hidden font-display text-lg font-extrabold tracking-tight sm:inline">Nine<span class="text-gold">Reader</span></span>
			</a>
			{#each liens as l (l.href)}
				<a
					href={l.href}
					class="relative py-1 text-sm font-semibold transition {actif(l.href) ? 'text-white' : 'text-muted hover:text-fg'}"
				>
					{l.label}
					{#if actif(l.href)}<span class="absolute inset-x-0 -bottom-1 h-0.5 rounded-full bg-gold"></span>{/if}
				</a>
			{/each}
			<div class="flex-1"></div>
			{#if tri.occupe && tri.job}
				<a href="/manage" class="hidden max-w-64 items-center gap-2 rounded-full bg-white/5 px-3 py-1.5 text-xs text-muted md:flex" title={tri.job.detail}>
					<LoaderCircle size={14} class="shrink-0 animate-spin text-gold" />
					<span class="truncate">{tri.job.label}</span>
					<span class="text-gold tabular-nums">{Math.round(tri.job.progress * 100)} %</span>
					{#if tri.job.eta != null}<span class="shrink-0 text-dim tabular-nums">{restant(tri.job.eta)}</span>{/if}
				</a>
			{/if}
			<button
				onclick={() => (recherche = true)}
				class="flex h-10 items-center gap-2.5 rounded-full border border-line bg-white/5 px-3.5 text-sm text-muted transition hover:border-white/20 hover:text-fg sm:w-64"
			>
				<Loupe size={16} />
				<span class="hidden flex-1 text-left sm:inline">Rechercher</span>
				<kbd class="hidden rounded border border-line px-1.5 text-[10px] font-semibold sm:inline">Ctrl K</kbd>
			</button>
			<a
				href="/inbox"
				class="relative flex h-10 items-center gap-2 rounded-full px-3.5 text-sm font-semibold transition {actif('/inbox')
					? 'bg-gold text-ink'
					: 'bg-white/8 text-fg hover:bg-white/14'}"
			>
				{#if tri.actif}
					<Sparkles size={16} class="animate-pulse" />
					<span class="hidden sm:inline">Tri en cours…</span>
				{:else}
					<Inbox size={16} />
					<span class="hidden sm:inline">Inbox</span>
				{/if}
				{#if tri.actif}
					<span class="absolute -top-0.5 -right-0.5 size-2.5 animate-ping rounded-full bg-gold"></span>
				{/if}
			</a>
		</nav>
	</header>
{/if}

<main class={lecteur ? '' : 'pb-16'}>
	{@render children()}
</main>

<Search bind:open={recherche} />
<Toasts />
