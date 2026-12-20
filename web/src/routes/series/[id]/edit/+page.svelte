<script lang="ts">
	import { goto } from '$app/navigation';
	import { ArrowLeft, Check, LoaderCircle, Pencil, Merge } from '@lucide/svelte';
	import Cover from '$lib/Cover.svelte';
	import Modal from '$lib/Modal.svelte';
	import { req, type Book, type Kind } from '$lib/api';
	import { toasts } from '$lib/toast.svelte';

	let { data } = $props();
	const s = data.series;
	const livres: Book[] = [...(s.books ?? [])].sort(
		(a, b) => ['integrale', 'tome', 'hs', 'oneshot'].indexOf(a.kind) - ['integrale', 'tome', 'hs', 'oneshot'].indexOf(b.kind) || (a.number ?? 0) - (b.number ?? 0)
	);

	// ---------------------------------------------------------------- série
	let nom = $state(s.name);
	let resume = $state(s.summary ?? '');

	// ---------------------------------------------------------------- champs communs
	type Commun = 'writer' | 'penciller' | 'colorist' | 'publisher' | 'genre' | 'lang';
	const COMMUNS: [Commun, string, string][] = [
		['writer', 'Scénario', 'Séparés par des virgules'],
		['penciller', 'Dessin', ''],
		['colorist', 'Couleurs', ''],
		['publisher', 'Éditeur', ''],
		['genre', 'Genres', 'western, aventure'],
		['lang', 'Langue', 'fr']
	];
	/** valeur partagée par tous les albums, sinon null (valeurs différentes) */
	function partage<K extends keyof Book>(k: K): string | null {
		const v = new Set(livres.map((b) => String(b[k] ?? '')));
		return v.size === 1 ? [...v][0] : null;
	}
	const depart = Object.fromEntries(COMMUNS.map(([k]) => [k, partage(k) ?? ''])) as Record<Commun, string>;
	const differents = Object.fromEntries(COMMUNS.map(([k]) => [k, partage(k) === null])) as Record<Commun, boolean>;
	let commun = $state<Record<Commun, string>>({ ...depart });
	const mangaDepart = partage('manga');
	let manga = $state<'' | '0' | '1'>(mangaDepart === null ? '' : mangaDepart === '1' ? '1' : '0');

	// ---------------------------------------------------------------- albums
	type Ligne = { kind: Kind; number: number | null; number_end: number | null; title: string; year: number | null };
	const ligne = (b: Book): Ligne => ({ kind: b.kind, number: b.number, number_end: b.number_end ?? null, title: b.title ?? '', year: b.year });
	let lignes = $state<Record<string, Ligne>>(Object.fromEntries(livres.map((b) => [b.id, ligne(b)])));
	const num = (v: string) => (v.trim() === '' ? null : Number(v.replace(',', '.')));
	const types: [Kind, string][] = [['tome', 'Tome'], ['integrale', 'Intégrale'], ['hs', 'Hors-série'], ['oneshot', 'One-shot']];

	// ---------------------------------------------------------------- différences à envoyer
	const diff = $derived.by(() => {
		const out: Record<string, unknown> = {};
		if (nom.trim() && nom.trim() !== s.name) out.name = nom.trim();
		if (resume.trim() !== (s.summary ?? '').trim()) out.summary = resume.trim() || null;
		const c: Record<string, unknown> = {};
		for (const [k] of COMMUNS) if (commun[k].trim() !== depart[k] && !(differents[k] && commun[k].trim() === '')) c[k] = commun[k].trim();
		if (manga !== '' && manga !== (mangaDepart === null ? '' : mangaDepart === '1' ? '1' : '0')) c.manga = manga === '1';
		if (Object.keys(c).length) out.common = c;
		const albums: Record<string, Partial<Ligne>> = {};
		for (const b of livres) {
			const a = ligne(b), n = lignes[b.id], d: Partial<Ligne> = {};
			for (const k of Object.keys(a) as (keyof Ligne)[]) if ((a[k] ?? '') !== (n[k] ?? '')) (d as Record<string, unknown>)[k] = n[k];
			if (Object.keys(d).length) albums[b.id] = d;
		}
		if (Object.keys(albums).length) out.books = albums;
		return out;
	});
	const modifie = $derived(Object.keys(diff).length > 0);
	const nbAlbums = $derived(Object.keys((diff.books as object) ?? {}).length);

	let envoi = $state(false);
	let conflit = $state(false);
	async function enregistrer(fusion = false) {
		envoi = true;
		const r = await req(`/api/series/${s.id}`, 'PATCH', { ...diff, merge: fusion });
		envoi = false;
		if (r.status === 409 && r.data.error === 'conflict') return (conflit = true);
		if (!r.ok) return toasts.push(r.data.error ?? 'Échec de la modification', 'error');
		conflit = false;
		toasts.push('Série mise à jour — les fichiers sont renommés et réécrits en arrière-plan');
		goto(`/series/${r.data.id ?? s.id}`, { invalidateAll: true });
	}
</script>

<svelte:head><title>Modifier · {s.name} · NineReader</title></svelte:head>
<svelte:window onkeydown={(e) => (e.ctrlKey || e.metaKey) && e.key === 's' && (e.preventDefault(), modifie && !envoi && enregistrer())} />

<div class="mx-auto max-w-6xl px-5 pt-24 pb-32 sm:px-10">
	<a href="/series/{s.id}" class="inline-flex items-center gap-2 text-sm font-semibold text-muted transition hover:text-fg"><ArrowLeft size={16} /> Retour à la série</a>
	<div class="mt-6 flex items-end gap-6">
		<Cover id={s.cover} alt={s.name} color={s.color} class="aspect-[2/3] w-24 shrink-0 rounded-xl ring-1 ring-white/10" />
		<div class="min-w-0">
			<p class="eyebrow">Modifier la série</p>
			<h1 class="mt-1 truncate text-3xl font-extrabold">{s.name}</h1>
			<p class="mt-1 text-xs text-dim">{s.count} album{s.count > 1 ? 's' : ''}</p>
		</div>
	</div>

	<section class="card mt-10">
		<h2 class="sec">Série</h2>
		<div class="grid gap-4 sm:grid-cols-2">
			<label class="sm:col-span-2">
				<span class="lbl">Nom</span>
				<input class="inp" bind:value={nom} />
				<span class="mt-1.5 block text-xs text-dim">Renommer la série renomme son dossier et tous ses fichiers. Un nom déjà pris propose de fusionner les deux séries.</span>
			</label>
			<label class="sm:col-span-2">
				<span class="lbl">Résumé de la série</span>
				<textarea class="inp min-h-28 resize-y leading-relaxed" bind:value={resume} placeholder="Vide : le résumé du premier album est utilisé"></textarea>
			</label>
		</div>
	</section>

	<section class="card mt-6">
		<h2 class="sec">Appliquer à tous les albums</h2>
		<p class="-mt-2 mb-5 text-xs text-muted">Seuls les champs que tu modifies sont appliqués. « Valeurs différentes » : laisse vide pour garder la valeur de chaque album.</p>
		<div class="grid gap-4 sm:grid-cols-3">
			{#each COMMUNS as [k, l, ph] (k)}
				<label>
					<span class="lbl">{l}</span>
					<input class="inp" bind:value={commun[k]} placeholder={differents[k] ? 'Valeurs différentes' : ph} />
				</label>
			{/each}
			<label>
				<span class="lbl">Sens de lecture</span>
				<select class="inp" bind:value={manga}>
					{#if mangaDepart === null}<option value="">Valeurs différentes</option>{/if}
					<option value="0">Gauche → droite</option>
					<option value="1">Droite → gauche (manga)</option>
				</select>
			</label>
		</div>
	</section>

	<section class="card mt-6 !px-0 !pb-2">
		<h2 class="sec px-6 sm:px-8">Albums</h2>
		<div class="overflow-x-auto">
			<table class="w-full min-w-[760px] text-sm">
				<thead>
					<tr class="text-left text-[11px] font-semibold tracking-wide text-muted uppercase">
						<th class="py-2 pr-3 pl-6 sm:pl-8">Type</th><th class="px-2 py-2 w-24">N°</th><th class="px-2 py-2 w-24">Au n°</th>
						<th class="px-2 py-2">Titre</th><th class="px-2 py-2 w-24">Année</th><th class="py-2 pr-6 pl-2 sm:pr-8"></th>
					</tr>
				</thead>
				<tbody>
					{#each livres as b (b.id)}
						{@const l = lignes[b.id]}
						<tr class="border-t border-line">
							<td class="py-2 pr-3 pl-6 sm:pl-8">
								<select class="inp !py-1.5" bind:value={l.kind}>{#each types as [k, t] (k)}<option value={k}>{t}</option>{/each}</select>
							</td>
							<td class="px-2 py-2"><input class="inp !py-1.5" inputmode="decimal" disabled={l.kind === 'oneshot'} value={l.number ?? ''} oninput={(e) => (l.number = num(e.currentTarget.value))} /></td>
							<td class="px-2 py-2"><input class="inp !py-1.5" inputmode="decimal" disabled={l.kind !== 'integrale'} value={l.number_end ?? ''} oninput={(e) => (l.number_end = num(e.currentTarget.value))} /></td>
							<td class="px-2 py-2"><input class="inp !py-1.5" bind:value={l.title} /></td>
							<td class="px-2 py-2"><input class="inp !py-1.5" inputmode="numeric" value={l.year ?? ''} oninput={(e) => (l.year = num(e.currentTarget.value))} /></td>
							<td class="py-2 pr-6 pl-2 text-right sm:pr-8">
								<a href="/book/{b.id}/edit" class="btn-icon !size-8" title="Tous les champs de cet album" aria-label="Modifier l'album"><Pencil size={14} /></a>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</section>
</div>

<div class="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-ink/85 backdrop-blur-xl">
	<div class="mx-auto flex max-w-6xl items-center justify-end gap-3 px-5 py-4 sm:px-10">
		{#if modifie}
			<span class="mr-auto text-xs text-gold">
				Modifications non enregistrées{diff.common ? ' · champs communs' : ''}{nbAlbums ? ` · ${nbAlbums} album${nbAlbums > 1 ? 's' : ''}` : ''}
			</span>
		{/if}
		<a href="/series/{s.id}" class="btn-ghost">Annuler</a>
		<button class="btn-primary" disabled={!modifie || envoi || !nom.trim()} onclick={() => enregistrer()}>
			{#if envoi}<LoaderCircle size={16} class="animate-spin" />{:else}<Check size={16} />{/if} Enregistrer
		</button>
	</div>
</div>

<Modal bind:open={conflit} title="Une série porte déjà ce nom">
	<p class="text-sm leading-relaxed text-muted">« {nom} » existe déjà. Fusionner déplace tous les albums de « {s.name} » dans cette série (les autres modifications sont appliquées aussi).</p>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (conflit = false)}>Annuler</button>
		<button class="btn-primary" onclick={() => enregistrer(true)}><Merge size={16} /> Fusionner</button>
	{/snippet}
</Modal>

<style>
	.card {
		border-radius: 1.5rem;
		border: 1px solid var(--color-line);
		background: color-mix(in oklab, var(--color-panel) 60%, transparent);
		padding: 1.5rem;
	}
	@media (min-width: 640px) {
		.card {
			padding: 2rem;
		}
	}
	.sec {
		margin-bottom: 1rem;
		font-family: var(--font-display);
		font-size: 1.05rem;
		font-weight: 700;
	}
	.lbl {
		display: block;
		margin-bottom: 0.35rem;
		font-size: 0.72rem;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--color-muted);
	}
	.inp {
		width: 100%;
		border-radius: 0.75rem;
		border: 1px solid var(--color-line);
		background: rgb(255 255 255 / 0.04);
		padding: 0.6rem 0.8rem;
		color: var(--color-fg);
		outline: none;
		transition: border-color 0.15s;
	}
	.inp:focus {
		border-color: color-mix(in oklab, var(--color-gold) 70%, transparent);
	}
	.inp:disabled {
		opacity: 0.3;
	}
	select.inp option {
		background: var(--color-panel);
	}
</style>
