<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import { BookOpen, Play, Download, ChevronLeft, ChevronRight, ExternalLink, Undo2, Check, ArrowLeft, Pencil, Sparkles, Trash2, RotateCcw, LoaderCircle, Wand2, X } from '@lucide/svelte';
	import PanneauAmelioration from '$lib/PanneauAmelioration.svelte';
	import Progression from '$lib/Progression.svelte';
	import { moduleAmelioration } from '$lib/amelioration.svelte';
	import Backdrop from '$lib/Backdrop.svelte';
	import Cover from '$lib/Cover.svelte';
	import EditForm from '$lib/EditForm.svelte';
	import Menu from '$lib/Menu.svelte';
	import { session } from '$lib/session.svelte';
	import MenuItem from '$lib/MenuItem.svelte';
	import Modal from '$lib/Modal.svelte';
	import { dateCourte, depuis, depuisLivre, depuisProposition, get, libelle, lu, nombre, pourcent, req, send, taille, tacheAmelioration, type Champs, type Proposition } from '$lib/api';
	import { t } from '$lib/i18n.svelte';
	import { toasts } from '$lib/toast.svelte';
	import { tri } from '$lib/tri.svelte';

	let { data } = $props();
	const b = $derived(data.book);
	const fini = $derived(lu(b));
	const pc = $derived(pourcent(b));

	const infos = $derived(
		[
			[t('Scénario'), b.writer],
			[t('Dessin'), b.penciller],
			[t('Couleurs'), b.colorist],
			[t('Éditeur'), b.publisher],
			[t('Année'), b.year ? String(b.year) : ''],
			[t('Genres'), b.genre],
			[t('Pages'), nombre(b.pages)],
			[t('Langue'), b.lang ? b.lang.toUpperCase() : ''],
			[t('Sens de lecture'), b.manga ? t('Droite → gauche (manga)') : ''],
			[t('Fichier'), `${b.filename} · ${taille(b.size)}`],
			[t('Ajouté'), depuis(b.added)]
		].filter(([, v]) => v)
	);

	// ------------------------------------------------------------ gestion
	let champs = $state<Champs>(depuisLivre(data.book));
	let enregistrement = $state(false);
	async function enregistrer(c: Champs) {
		enregistrement = true;
		const r = await req(`/api/books/${b.id}`, 'PATCH', c);
		enregistrement = false;
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Échec de la modification'), 'error');
		propOuverte = false;
		toasts.push(t('Modifications enregistrées — le fichier est mis à jour en arrière-plan'));
		invalidateAll();
	}
	$effect(() => {
		if (tri.termine) invalidateAll();
	});

	// réidentification par Claude
	let identOuverte = $state(false);
	let propOuverte = $state(false);
	let indice = $state('');
	let enAnalyse = $state(false);
	let proposition = $state<Proposition | null>(null);
	async function reidentifier() {
		const r = await req(`/api/books/${b.id}/identify`, 'POST', { hint: indice });
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Impossible de lancer l’analyse'), 'error');
		identOuverte = false;
		enAnalyse = true;
		tri.nouveauTri();
		const attente = setInterval(async () => {
			const p = await get<{ proposal: Proposition | null; running: boolean }>('/api/proposal');
			if (!p.running) {
				clearInterval(attente);
				enAnalyse = false;
				if (p.proposal) {
					proposition = p.proposal;
					champs = depuisProposition(p.proposal);
					propOuverte = true;
				} else toasts.push(t('Claude n’a pas pu identifier cet album'), 'error');
			}
		}, 1500);
	}

	let corbeilleOuverte = $state(false);
	async function corbeille() {
		await req(`/api/books/${b.id}/trash`, 'POST');
		corbeilleOuverte = false;
		toasts.push(t('Album mis à la corbeille (restaurable pendant 30 jours)'));
		goto(`/series/${b.series_id}`);
	}
	async function restaurer() {
		await req(`/api/books/${b.id}/restore`, 'POST');
		toasts.push(t('Album restauré'));
		setTimeout(() => invalidateAll(), 800);
	}

	// ------------------------------------------------------------ amélioration
	let ameliorationOuverte = $state(false);
	const tache = $derived(tacheAmelioration(moduleAmelioration.etat, b.id));
	$effect(() => moduleAmelioration.suivre(() => invalidateAll()));
	async function retirerAmelioration() {
		const r = await req(`/api/books/${b.id}/enhance/remove`, 'POST');
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Impossible de retirer l’amélioration'), 'error');
		toasts.push(t('Amélioration retirée : l’original est remis en bibliothèque'));
		setTimeout(() => invalidateAll(), 800);
	}
	async function annulerAmelioration() {
		await req(`/api/books/${b.id}/enhance/cancel`, 'POST');
		toasts.push(t('Annulation demandée'));
	}

	async function marquer(lire: boolean) {
		if (lire) await send(`/api/books/${b.id}/progress`, 'PUT', { page: b.pages - 1 });
		else await send(`/api/books/${b.id}/progress`, 'DELETE');
		invalidateAll();
	}
</script>

<svelte:head><title>{b.series} {libelle(b.label)} · NineReader</title></svelte:head>

<section class="relative isolate min-h-[70vh] overflow-hidden pt-24 pb-12">
	<Backdrop id={b.id} color={b.color} />
	{#if b.status && b.status !== 'active'}
		<div class="mx-5 mb-6 flex items-center justify-between gap-4 rounded-2xl border border-bad/30 bg-bad/10 px-5 py-3 text-sm sm:mx-10">
			<span>{b.status === 'trash' ? t('Cet album est dans la corbeille.') : t('Le fichier de cet album est introuvable.')}</span>
			{#if b.status === 'trash'}<button class="btn-ghost !py-1.5" onclick={restaurer}><RotateCcw size={15} /> {t('Restaurer')}</button>{/if}
		</div>
	{/if}
	<div class="px-5 sm:px-10">
		<a href="/series/{b.series_id}" class="inline-flex items-center gap-2 text-sm font-semibold text-muted transition hover:text-fg">
			<ArrowLeft size={16} /> {b.series}
		</a>
	</div>
	<div class="mt-6 flex flex-col gap-8 px-5 sm:flex-row sm:gap-12 sm:px-10">
		<div class="w-48 shrink-0 animate-fade-up sm:w-64 lg:w-72">
			<a href="/read/{b.id}" class="group relative block">
				<Cover id={b.id} alt={b.title || b.series} color={b.color} eager class="aspect-[2/3] rounded-2xl shadow-[0_30px_70px_-20px_rgba(0,0,0,0.9)] ring-1 ring-white/10" />
				<span class="absolute inset-0 grid place-items-center rounded-2xl bg-black/40 opacity-0 transition group-hover:opacity-100">
					<span class="grid size-16 place-items-center rounded-full bg-gold text-ink shadow-xl"><BookOpen size={26} /></span>
				</span>
				{#if pc > 0 && !fini}
					<div class="absolute inset-x-3 bottom-3 h-1.5 overflow-hidden rounded-full bg-black/60"><div class="h-full bg-gold" style:width="{pc}%"></div></div>
				{/if}
			</a>
		</div>

		<div class="max-w-3xl flex-1 animate-fade-up" style="animation-delay: 60ms">
			<div class="flex flex-wrap items-center gap-3">
				{#if b.label}<p class="eyebrow !text-gold">{libelle(b.label)}</p>{/if}
				{#if b.enhanced}
					<span class="inline-flex items-center gap-1 rounded-full bg-gold/15 px-2.5 py-0.5 text-[11px] font-semibold text-gold" title={t('Version améliorée le {date} — l’original est conservé', { date: dateCourte(b.enhanced.at) })}><Wand2 size={11} /> {t('Amélioré')}</span>
				{/if}
			</div>
			<h1 class="mt-2 text-4xl leading-[0.98] font-extrabold text-balance sm:text-5xl">{b.title || b.series}</h1>
			{#if b.title}<p class="mt-2 text-lg text-fg/70">{b.series}</p>{/if}

			<div class="mt-7 flex flex-wrap items-center gap-3">
				<a href="/read/{b.id}" class="btn-primary">
					{#if b.progress && !fini}<Play size={18} fill="currentColor" /> {t('Reprendre p. {n}', { n: b.progress.page + 1 })}{:else}<BookOpen size={18} /> {fini ? t('Relire') : t('Lire')}{/if}
				</a>
				<a href="/api/books/{b.id}/download" class="btn-ghost" download><Download size={18} /> {t('Télécharger')}</a>
				{#if fini || b.progress}
					<button class="btn-ghost" onclick={() => marquer(false)}><Undo2 size={17} /> {t('Non lu')}</button>
				{:else}
					<button class="btn-ghost" onclick={() => marquer(true)}><Check size={17} /> {t('Marquer lu')}</button>
				{/if}
				{#if session.admin}
				<a href="/book/{b.id}/edit" class="btn-ghost"><Pencil size={17} /> {t('Modifier')}</a>
				<Menu>
					<MenuItem icon={Pencil} label={t('Modifier les informations')} onclick={() => goto(`/book/${b.id}/edit`)} />
					<MenuItem icon={Sparkles} label={t('Réidentifier avec Claude')} onclick={() => (identOuverte = true)} />
					<MenuItem icon={Wand2} label={b.enhanced ? t('Refaire l’amélioration…') : t('Améliorer…')} onclick={() => (ameliorationOuverte = true)} />
					{#if b.enhanced}<MenuItem icon={Undo2} label={t('Retirer l’amélioration')} onclick={retirerAmelioration} />{/if}
					<MenuItem icon={Trash2} label={t('Mettre à la corbeille')} danger onclick={() => (corbeilleOuverte = true)} />
				</Menu>
				{/if}
			</div>
			{#if tache}
				<div class="mt-4 max-w-md rounded-xl border border-gold/30 bg-gold/[0.07] px-4 py-3">
					<div class="flex items-center justify-between gap-3 text-sm">
						<span class="flex items-center gap-2 font-semibold text-gold"><LoaderCircle size={15} class="animate-spin" /> {tache.status === 'pending' ? t('Amélioration en attente') : t('Amélioration en cours')}</span>
						<button class="flex items-center gap-1 text-xs text-muted hover:text-bad" onclick={annulerAmelioration}><X size={13} /> {t('Annuler')}</button>
					</div>
					<div class="mt-2"><Progression valeur={tache.progress} eta={tache.eta} attente={tache.status === 'pending'} detail={tache.detail} /></div>
				</div>
			{:else if b.enhanced}
				<div class="mt-4 flex max-w-md flex-wrap items-center gap-3 text-xs text-muted">
					<span>{t('Version améliorée (force {n} %) — l’original est conservé.', { n: Math.round(b.enhanced.force * 100) })}</span>
					<button class="btn-ghost !px-3 !py-1.5 !text-xs" onclick={retirerAmelioration}><Undo2 size={13} /> {t('Retirer l’amélioration')}</button>
				</div>
			{/if}
			{#if enAnalyse}
				<p class="mt-4 flex items-center gap-2 text-sm text-gold"><LoaderCircle size={16} class="animate-spin" /> {t('Claude analyse l’album…')} {tri.lignes.at(-1)?.text.replace(/^\S+ \S+\s+/, '') ?? ''}</p>
			{/if}

			{#if b.summary}
				<p class="mt-7 max-w-2xl text-[15px] leading-relaxed text-fg/80">{b.summary}</p>
			{/if}

			<dl class="mt-7 grid max-w-2xl grid-cols-[auto_1fr] gap-x-8 gap-y-2 border-t border-line pt-6 text-sm">
				{#each infos as [k, v] (k)}
					<dt class="text-muted">{k}</dt>
					<dd class="min-w-0 break-words capitalize-first">{v}</dd>
				{/each}
			</dl>
			{#if b.notes || b.web}
				<div class="mt-6 max-w-2xl rounded-xl border border-line bg-white/[0.03] p-4 text-xs leading-relaxed text-muted">
					{#if b.notes}<p>{b.notes}</p>{/if}
					{#if b.web}
						<a href={b.web} target="_blank" rel="noreferrer" class="mt-2 inline-flex items-center gap-1.5 font-semibold text-fg/80 hover:text-gold">
							{t('Source')} <ExternalLink size={12} />
						</a>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</section>

{#if b.siblings && b.siblings.length > 1}
	<section class="px-5 sm:px-10">
		<div class="mb-4 flex items-center justify-between">
			<h2 class="text-lg font-bold">{t('Dans la même série')}</h2>
			<div class="flex gap-2">
				<a href={b.prev ? `/book/${b.prev}` : undefined} class="btn-icon {b.prev ? '' : 'pointer-events-none opacity-30'}" aria-label={t('Album précédent')}><ChevronLeft size={18} /></a>
				<a href={b.next ? `/book/${b.next}` : undefined} class="btn-icon {b.next ? '' : 'pointer-events-none opacity-30'}" aria-label={t('Album suivant')}><ChevronRight size={18} /></a>
			</div>
		</div>
		<div class="no-scrollbar -mx-5 flex gap-4 overflow-x-auto px-5 pb-4 sm:-mx-10 sm:px-10">
			{#each b.siblings as x (x.id)}
				<a href="/book/{x.id}" class="group w-28 shrink-0 sm:w-32" aria-current={x.id === b.id ? 'page' : undefined}>
					<Cover id={x.id} alt={libelle(x.label)} class="aspect-[2/3] rounded-lg ring-1 transition {x.id === b.id ? 'ring-2 ring-gold' : 'ring-white/5 group-hover:ring-white/30'}" />
					<p class="mt-2 truncate text-xs font-semibold {x.id === b.id ? 'text-gold' : 'text-muted group-hover:text-fg'}">{libelle(x.label) || x.title}</p>
				</a>
			{/each}
		</div>
	</section>
{/if}

<style>
	.capitalize-first::first-letter {
		text-transform: uppercase;
	}
</style>

{#if session.admin}<PanneauAmelioration bind:open={ameliorationOuverte} book={b} onchange={() => invalidateAll()} />{/if}

<Modal bind:open={identOuverte} title={t('Réidentifier avec Claude')}>
	<p class="text-sm leading-relaxed text-muted">{t('Claude va réexaminer la couverture et chercher les informations en ligne. Rien n’est modifié tant que tu n’as pas validé sa proposition.')}</p>
	<label class="mt-5 block text-sm">
		<span class="mb-1.5 block text-xs font-semibold tracking-wide text-muted uppercase">{t('Indice (facultatif)')}</span>
		<input class="w-full rounded-xl border border-line bg-white/5 px-3 py-2.5 outline-none focus:border-gold/60" bind:value={indice} placeholder={t('ex. « c’est le tome 3 de la série Bouncer, édition Glénat »')} />
	</label>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (identOuverte = false)}>{t('Annuler')}</button>
		<button class="btn-primary" onclick={reidentifier} disabled={tri.actif}><Sparkles size={16} /> {t('Lancer l’analyse')}</button>
	{/snippet}
</Modal>

<Modal bind:open={propOuverte} title={t('Proposition de Claude')} wide>
	{#if proposition}
		<p class="mb-5 rounded-xl border border-line bg-white/[0.03] px-4 py-3 text-xs leading-relaxed text-muted">
			{t('Confiance {n} %', { n: Math.round(proposition.confiance * 100) })}{proposition.remarque ? ` — ${proposition.remarque}` : ''}
		</p>
	{/if}
	<EditForm bind:champs complet />
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (propOuverte = false)}>{t('Ignorer')}</button>
		<button class="btn-primary" disabled={enregistrement} onclick={() => enregistrer(champs)}><Check size={16} /> {t('Appliquer')}</button>
	{/snippet}
</Modal>

<Modal bind:open={corbeilleOuverte} title={t('Mettre à la corbeille ?')}>
	<p class="text-sm leading-relaxed text-muted">{t('« {nom} » sera retiré de la bibliothèque et des appareils. Il reste restaurable depuis Gestion → Corbeille pendant 30 jours.', { nom: b.title || b.series })}</p>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (corbeilleOuverte = false)}>{t('Annuler')}</button>
		<button class="btn bg-bad text-white hover:bg-bad/80" onclick={corbeille}><Trash2 size={16} /> {t('Mettre à la corbeille')}</button>

	{/snippet}
</Modal>
