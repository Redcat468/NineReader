<script lang="ts">
	import { goto } from '$app/navigation';
	import { Search, X, Library, BookOpen } from '@lucide/svelte';
	import { fade, scale } from 'svelte/transition';
	import Cover from './Cover.svelte';
	import { get, libelle, nomCourt, type Book, type Series } from './api';
	import { t, tp } from './i18n.svelte';

	let { open = $bindable(false) }: { open: boolean } = $props();

	let q = $state('');
	let res = $state<{ series: Series[]; books: Book[] }>({ series: [], books: [] });
	let sel = $state(0);
	let champ = $state<HTMLInputElement>();
	let minuteur: ReturnType<typeof setTimeout>;

	const items = $derived([
		...res.series.map((s) => ({ href: `/series/${s.id}`, cover: s.cover, color: s.color, t: s.name, s: tp(s.count, 'Série · {n} album', 'Série · {n} albums'), serie: true })),
		...res.books.map((b) => ({ href: `/book/${b.id}`, cover: b.id, color: b.color, t: b.kind === 'oneshot' ? nomCourt(b) : `${b.series} — ${libelle(b.label)}`, s: [b.title, b.writer].filter(Boolean).join(' · '), serie: false }))
	]);

	$effect(() => {
		const texte = q;
		clearTimeout(minuteur);
		if (!texte.trim()) {
			res = { series: [], books: [] };
			return;
		}
		minuteur = setTimeout(async () => {
			res = await get(`/api/search?q=${encodeURIComponent(texte)}`);
			sel = 0;
		}, 120);
	});

	$effect(() => {
		if (open) {
			q = '';
			setTimeout(() => champ?.focus(), 30);
		}
	});

	function choisir(i: number) {
		const it = items[i];
		if (!it) return;
		open = false;
		goto(it.href);
	}

	function touche(e: KeyboardEvent) {
		if (e.key === 'ArrowDown') {
			sel = Math.min(items.length - 1, sel + 1);
			e.preventDefault();
		} else if (e.key === 'ArrowUp') {
			sel = Math.max(0, sel - 1);
			e.preventDefault();
		} else if (e.key === 'Enter') choisir(sel);
		else if (e.key === 'Escape') open = false;
	}
</script>

{#if open}
	<div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm" transition:fade={{ duration: 150 }} onclick={() => (open = false)} role="presentation"></div>
	<div
		class="fixed inset-x-3 top-[10vh] z-50 mx-auto max-w-xl overflow-hidden rounded-2xl border border-line bg-panel/95 shadow-2xl backdrop-blur-xl"
		transition:scale={{ start: 0.96, duration: 180 }}
		role="dialog"
		aria-label={t('Recherche')}
	>
		<div class="flex items-center gap-3 border-b border-line px-4">
			<Search size={18} class="text-muted" />
			<input
				bind:this={champ}
				bind:value={q}
				onkeydown={touche}
				placeholder={t('Série, titre, auteur…')}
				class="h-14 flex-1 bg-transparent text-[15px] outline-none placeholder:text-dim"
			/>
			<button class="text-muted hover:text-fg" onclick={() => (open = false)} aria-label={t('Fermer')}><X size={18} /></button>
		</div>
		{#if items.length}
			<ul class="max-h-[60vh] overflow-y-auto p-2">
				{#each items as it, i (it.href)}
					<li>
						<button
							class="flex w-full items-center gap-3 rounded-xl p-2 text-left transition {i === sel ? 'bg-white/10' : 'hover:bg-white/5'}"
							onmouseenter={() => (sel = i)}
							onclick={() => choisir(i)}
						>
							<Cover id={it.cover} color={it.color} class="aspect-[2/3] w-9 shrink-0 rounded-md" />
							<div class="min-w-0 flex-1">
								<p class="truncate text-sm font-semibold">{it.t}</p>
								<p class="truncate text-xs text-muted">{it.s}</p>
							</div>
							{#if it.serie}<Library size={15} class="text-dim" />{:else}<BookOpen size={15} class="text-dim" />{/if}
						</button>
					</li>
				{/each}
			</ul>
		{:else if q.trim()}
			<p class="p-8 text-center text-sm text-muted">{t('Aucun résultat pour « {q} »', { q })}</p>
		{:else}
			<p class="p-6 text-center text-xs text-dim">{t('Saisir un terme pour chercher dans toute la bibliothèque')}</p>

		{/if}
	</div>
{/if}
