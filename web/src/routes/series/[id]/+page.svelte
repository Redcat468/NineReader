<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import { BookOpen, Play, RotateCcw, Pencil, FileText, Trash2, Merge, BookX } from '@lucide/svelte';
	import Menu from '$lib/Menu.svelte';
	import { session } from '$lib/session.svelte';
	import MenuItem from '$lib/MenuItem.svelte';
	import Modal from '$lib/Modal.svelte';
	import { arreterLecture, req } from '$lib/api';
	import { toasts } from '$lib/toast.svelte';
	import { tri } from '$lib/tri.svelte';
	import { t, tp } from '$lib/i18n.svelte';
	import Backdrop from '$lib/Backdrop.svelte';
	import BookCard from '$lib/BookCard.svelte';
	import Cover from '$lib/Cover.svelte';
	import { annees, KIND_TITRES, lu, nombre, nomCourt, type Kind } from '$lib/api';

	let { data } = $props();
	const s = $derived(data.series);
	const livres = $derived(s.books ?? []);

	const groupes = $derived.by(() => {
		const ordre: Kind[] = ['integrale', 'tome', 'oneshot', 'hs'];
		return ordre
			.map((k) => ({ k, titre: KIND_TITRES[k], livres: livres.filter((b) => b.kind === k) }))
			.filter((g) => g.livres.length);
	});

	// Bouton principal : reprendre l'album en cours, sinon le premier non lu
	const suivant = $derived(
		livres.find((b) => b.progress && !lu(b)) ?? groupes.flatMap((g) => g.livres).find((b) => !lu(b)) ?? livres[0]
	);
	const enCours = $derived(!!suivant?.progress && !lu(suivant));

	async function arreter() {
		const r = await arreterLecture(s.id);
		if (r.ok) {
			toasts.push(t('« {nom} » retirée de « Reprendre la lecture ». Relis un album pour l’y remettre.', { nom: s.name }), 'info');
			invalidateAll();
		} else toasts.push(t('Impossible de modifier la série'), 'error');
	}
	let resumeOuvert = $state(false);

	$effect(() => {
		if (tri.termine) invalidateAll();
	});

	// renommage / fusion
	let renommer = $state(false);
	let nouveauNom = $state('');
	let conflit = $state(false);
	async function validerNom(fusion = false) {
		const r = await req(`/api/series/${s.id}`, 'PATCH', { name: nouveauNom, merge: fusion });
		if (r.status === 409) return (conflit = true);
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Échec'), 'error');
		renommer = false;
		conflit = false;
		toasts.push(fusion ? t('Séries fusionnées — fichiers déplacés en arrière-plan') : t('Série renommée — fichiers mis à jour en arrière-plan'));
		if (r.data.id !== s.id) goto(`/series/${r.data.id}`);
		else invalidateAll();
	}

	let resumeEdition = $state(false);
	let resumeTexte = $state('');
	async function validerResume(vide = false) {
		await req(`/api/series/${s.id}`, 'PATCH', { summary: vide ? null : resumeTexte });
		resumeEdition = false;
		invalidateAll();
	}

	let corbeille = $state(false);
	async function toutALaCorbeille() {
		await req(`/api/series/${s.id}/trash`, 'POST');
		toasts.push(t('« {nom} » mise à la corbeille', { nom: s.name }));
		goto('/series');
	}
</script>

<svelte:head><title>{s.name} · NineReader</title></svelte:head>

<section class="relative isolate overflow-hidden pt-28 pb-10">
	<Backdrop id={s.cover} color={s.color} />
	<div class="flex flex-col gap-8 px-5 sm:flex-row sm:items-end sm:gap-10 sm:px-10">
		<div class="w-40 shrink-0 animate-fade-up sm:w-56 lg:w-64">
			<Cover id={s.cover} alt={s.name} color={s.color} eager class="aspect-[2/3] rounded-2xl shadow-[0_30px_70px_-20px_rgba(0,0,0,0.9)] ring-1 ring-white/10" />
		</div>
		<div class="max-w-3xl flex-1 animate-fade-up" style="animation-delay: 60ms">
			<p class="eyebrow">{t('Série')}</p>
			<h1 class="mt-2 text-4xl leading-[0.95] font-extrabold text-balance sm:text-6xl">{s.name}</h1>
			<div class="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-fg/80">
				{#if annees(s)}<span>{annees(s)}</span><span class="text-dim">•</span>{/if}
				<span>{tp(s.count, '{n} album', '{n} albums')}</span>
				<span class="text-dim">•</span><span>{tp(s.pages, '{n} page', '{n} pages', { n: nombre(s.pages) })}</span>
				{#if s.publisher.length}<span class="text-dim">•</span><span>{s.publisher.join(', ')}</span>{/if}
			</div>
			{#if s.genres.length}
				<div class="mt-4 flex flex-wrap gap-2">
					{#each s.genres as g (g)}<a href="/series?genre={encodeURIComponent(g)}" class="chip capitalize transition hover:border-white/25 hover:text-fg">{g}</a>{/each}
				</div>
			{/if}
			{#if s.summary}
				<button class="mt-5 block text-left" onclick={() => (resumeOuvert = !resumeOuvert)}>
					<p class="max-w-2xl text-[15px] leading-relaxed text-fg/75 {resumeOuvert ? '' : 'line-clamp-3'}">{s.summary}</p>
				</button>
			{/if}
			<dl class="mt-5 grid max-w-2xl grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
				{#if s.writers.length}<dt class="text-muted">{t('Scénario')}</dt><dd>{s.writers.join(', ')}</dd>{/if}
				{#if s.artists.length}<dt class="text-muted">{t('Dessin')}</dt><dd>{s.artists.join(', ')}</dd>{/if}
			</dl>
			{#if suivant}
				<div class="mt-7 flex flex-wrap items-center gap-3">
					<a href="/read/{suivant.id}" class="btn-primary">
						{#if enCours}<Play size={18} fill="currentColor" /> {t('Reprendre {nom}', { nom: nomCourt(suivant) })}{:else}<BookOpen size={18} /> {t('Lire {nom}', { nom: nomCourt(suivant) })}{/if}
					</a>
					{#if session.admin}<a href="/series/{s.id}/edit" class="btn-ghost"><Pencil size={17} /> {t('Modifier')}</a>{/if}
					{#if session.admin || s.in_progress}
					<Menu>
						{#if s.in_progress}<MenuItem icon={BookX} label={t('Arrêter de lire')} onclick={arreter} />{/if}
						{#if session.admin}
						<MenuItem icon={Pencil} label={t('Modifier la série et ses albums')} onclick={() => goto(`/series/${s.id}/edit`)} />
						<MenuItem icon={Pencil} label={t('Renommer la série')} onclick={() => { nouveauNom = s.name; conflit = false; renommer = true; }} />
						<MenuItem icon={Merge} label={t('Fusionner avec une autre série')} onclick={() => { nouveauNom = ''; conflit = false; renommer = true; }} />
						<MenuItem icon={FileText} label={t('Modifier le résumé')} onclick={() => { resumeTexte = s.summary; resumeEdition = true; }} />
						<MenuItem icon={Trash2} label={t('Mettre toute la série à la corbeille')} danger onclick={() => (corbeille = true)} />
						{/if}
					</Menu>
					{/if}
					{#if s.read}
						<span class="flex items-center gap-1.5 text-xs text-muted"><RotateCcw size={13} /> {tp(s.read, '{n}/{total} lu', '{n}/{total} lus', { total: s.count })}</span>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</section>

<div class="space-y-12 px-5 pt-4 sm:px-10">
	{#each groupes as g (g.k)}
		<section>
			{#if groupes.length > 1}
				<h2 class="mb-5 flex items-baseline gap-3 text-xl font-bold">
					{g.titre} <span class="text-sm font-medium text-dim">{g.livres.length}</span>
				</h2>
			{/if}
			<div class="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-x-5 gap-y-8 sm:grid-cols-[repeat(auto-fill,minmax(165px,1fr))]">
				{#each g.livres as b, i (b.id)}
					<div class="animate-fade-up" style="animation-delay: {Math.min(i, 20) * 30}ms"><BookCard book={b} /></div>
				{/each}
			</div>
		</section>
	{/each}
</div>

<Modal bind:open={renommer} title={t('Renommer ou fusionner')}>
	<p class="text-sm text-muted">{t('Le dossier, les noms de fichiers et les métadonnées de chaque album sont mis à jour automatiquement. Indique le nom d’une série existante pour fusionner les deux.')}</p>
	<input class="mt-4 w-full rounded-xl border border-line bg-white/5 px-3 py-2.5 outline-none focus:border-gold/60" bind:value={nouveauNom} list="nr-noms" placeholder={t('Nom de la série')} />
	<datalist id="nr-noms">{#await fetch('/api/series-names').then((r) => r.json()) then noms}{#each noms as n (n)}<option value={n}></option>{/each}{/await}</datalist>
	{#if conflit}
		<p class="mt-4 rounded-xl border border-gold/30 bg-gold/10 px-4 py-3 text-sm text-gold">{tp(s.count, 'La série « {cible} » existe déjà. Fusionner y déplacera l’album de « {nom} ».', 'La série « {cible} » existe déjà. Fusionner y déplacera les {n} albums de « {nom} ».', { cible: nouveauNom, nom: s.name })}</p>
	{/if}
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (renommer = false)}>{t('Annuler')}</button>
		{#if conflit}
			<button class="btn-primary" onclick={() => validerNom(true)}><Merge size={16} /> {t('Fusionner')}</button>
		{:else}
			<button class="btn-primary" disabled={!nouveauNom.trim() || nouveauNom.trim() === s.name} onclick={() => validerNom()}>{t('Valider')}</button>
		{/if}
	{/snippet}
</Modal>

<Modal bind:open={resumeEdition} title={t('Résumé de la série')} wide>
	<textarea class="min-h-48 w-full resize-y rounded-xl border border-line bg-white/5 px-4 py-3 text-sm leading-relaxed outline-none focus:border-gold/60" bind:value={resumeTexte}></textarea>
	{#snippet actions()}
		{#if s.custom_summary}<button class="btn-ghost mr-auto" onclick={() => validerResume(true)}>{t('Revenir au résumé du tome 1')}</button>{/if}
		<button class="btn-ghost" onclick={() => (resumeEdition = false)}>{t('Annuler')}</button>
		<button class="btn-primary" onclick={() => validerResume()}>{t('Enregistrer')}</button>
	{/snippet}
</Modal>

<Modal bind:open={corbeille} title={t('Mettre la série à la corbeille ?')}>
	<p class="text-sm leading-relaxed text-muted">{tp(s.count, 'L’album de « {nom} » sera retiré de la bibliothèque et des appareils, restaurable pendant 30 jours depuis Gestion → Corbeille.', 'Les {n} albums de « {nom} » seront retirés de la bibliothèque et des appareils, restaurables pendant 30 jours depuis Gestion → Corbeille.', { nom: s.name })}</p>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (corbeille = false)}>{t('Annuler')}</button>
		<button class="btn bg-bad text-white hover:bg-bad/80" onclick={toutALaCorbeille}><Trash2 size={16} /> {t('Tout mettre à la corbeille')}</button>

	{/snippet}
</Modal>
