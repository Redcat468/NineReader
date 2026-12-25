<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { fade, slide } from 'svelte/transition';
	import { ListChecks, Trash2, Archive, Stethoscope, Smartphone, History, Settings, RotateCcw, LoaderCircle, CircleCheck, CircleAlert, Clock, RefreshCw, Wrench, ShieldCheck, Plus, X, Users } from '@lucide/svelte';
	import Cover from '$lib/Cover.svelte';
	import Modal from '$lib/Modal.svelte';
	import ReglagesBibliotheque from '$lib/ReglagesBibliotheque.svelte';
	import ModuleAmelioration from '$lib/ModuleAmelioration.svelte';
	import ModuleClaude from '$lib/ModuleClaude.svelte';
	import GestionUtilisateurs from '$lib/GestionUtilisateurs.svelte';
	import Progression from '$lib/Progression.svelte';
	import { depuis, get, libelle, req, taille, type Book, type Job } from '$lib/api';
	import { toasts } from '$lib/toast.svelte';
	import { tri } from '$lib/tri.svelte';
	import { i18n, t, tp } from '$lib/i18n.svelte';

	const onglets = [
		{ k: 'jobs', l: () => t('Tâches'), i: ListChecks },
		{ k: 'trash', l: () => t('Corbeille'), i: Trash2 },
		{ k: 'originals', l: () => t('Originaux'), i: Archive },
		{ k: 'health', l: () => t('Maintenance'), i: Stethoscope },
		{ k: 'users', l: () => t('Utilisateurs'), i: Users },
		{ k: 'devices', l: () => t('Appareils'), i: Smartphone },
		{ k: 'history', l: () => t('Historique'), i: History },
		{ k: 'settings', l: () => t('Réglages'), i: Settings }
	] as const;
	type Onglet = (typeof onglets)[number]['k'];
	let onglet = $state<Onglet>((page.url.searchParams.get('t') as Onglet) || 'jobs');
	function choisir(k: Onglet) {
		onglet = k;
		goto(`?t=${k}`, { replaceState: true, noScroll: true, keepFocus: true });
		charger();
	}

	let taches = $state<Job[]>([]);
	let corbeille = $state<Book[]>([]);
	let originaux = $state<{ name: string; count: number; size: number; files: string[] }[]>([]);
	let appareils = $state<{ id: string; name: string; created: number; last_seen: number }[]>([]);
	let histo = $state<{ id: number; ts: number; action: string; detail: string }[]>([]);
	let etat = $state<{ last: number | null; alert: string; errors: string[]; rev: number } | null>(null);
	let code = $state<{ code: string; expires: number } | null>(null);
	let confirmer = $state<{ titre: string; texte: string; action: () => Promise<void> } | null>(null);
	let confirmOuvert = $state(false);

	async function charger() {
		if (onglet === 'jobs') taches = (await get<{ jobs: Job[] }>('/api/jobs')).jobs;
		if (onglet === 'trash') corbeille = await get('/api/trash');
		if (onglet === 'originals') originaux = await get('/api/originals');
		if (onglet === 'devices') appareils = await get('/api/devices');
		if (onglet === 'history') histo = await get('/api/history');
		if (onglet === 'health' || onglet === 'jobs') {
			etat = await get('/api/library/status');
			taches = (await get<{ jobs: Job[] }>('/api/jobs')).jobs;
		}
	}
	// ---------------------------------------------------------------- historique
	const CATEGORIES: Record<string, string[]> = {
		fichiers: ['bibliothèque changée', 'ajout', 'renommage', 'déplacement', 'déplacement détecté', 'métadonnées écrites', 'identifiant réécrit', 'modification', 'renommage de série', 'fusion de séries', 'résumé de série', 'retrouvé', 'disparu'],
		tri: ['mis de côté (à vérifier)', "retiré de l'inbox", 'écarté', 'tri suspendu', 'originaux supprimés'],
		corbeille: ['corbeille', 'restauration', 'suppression définitive'],
		appareils: ['appareil appairé', 'appareil révoqué']
	};
	const FILTRES = $derived<[string, string][]>([['tout', t('Tout')], ['fichiers', t('Fichiers & métadonnées')], ['tri', t('Inbox & tri')], ['corbeille', t('Corbeille')], ['appareils', t('Appareils')]]);
	let filtre = $state('tout');
	const histoFiltre = $derived(filtre === 'tout' ? histo : histo.filter((h) => CATEGORIES[filtre]?.includes(h.action)));
	function couleur(a: string) {
		if (['suppression définitive', 'disparu', 'tri suspendu'].includes(a)) return 'bg-bad/15 text-bad';
		if (['corbeille', 'mis de côté (à vérifier)', 'écarté', 'originaux supprimés', "retiré de l'inbox", 'appareil révoqué'].includes(a)) return 'bg-warn/15 text-warn';
		if (['ajout', 'restauration', 'retrouvé', 'appareil appairé'].includes(a)) return 'bg-ok/15 text-ok';
		return 'bg-white/8 text-fg/85';
	}
	const dateHeure = (ts: number) =>
		new Date(ts * 1000).toLocaleString(i18n.locale, { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' });

	onMount(() => {
		charger();
		const minuteur = setInterval(() => (onglet === 'jobs' || onglet === 'health' || tri.occupe) && charger(), 1500);
		return () => clearInterval(minuteur);
	});
	$effect(() => {
		if (tri.termine) charger();
	});

	function demander(titre: string, texte: string, action: () => Promise<void>) {
		confirmer = { titre, texte, action };
		confirmOuvert = true;
	}
	async function lancer(url: string, msg: string, method = 'POST') {
		await req(url, method);
		toasts.push(msg, 'info');
		setTimeout(charger, 400);
	}

	const derniereVerif = $derived(taches.find((j) => j.type === 'verification' && j.status === 'done'));
	const rapport = $derived(derniereVerif?.result as { verifies: number; corrompus: string[]; sans_uuid: string[]; mal_ranges: string[]; introuvables: string[] } | undefined);
	const totalCorbeille = $derived(corbeille.reduce((n, b) => n + (b.size || 0), 0));
	const totalOriginaux = $derived(originaux.reduce((n, o) => n + o.size, 0));
	const restant = (t: number) => Math.max(0, Math.ceil(30 - (Date.now() / 1000 - t) / 86400));

</script>

<svelte:head><title>{t('Gestion')} · NineReader</title></svelte:head>

<div class="px-5 pt-28 sm:px-10">
	<div class="animate-fade-up">
		<p class="eyebrow">{t('Gestion')}</p>
		<h1 class="mt-1 text-4xl font-extrabold sm:text-5xl">{t('La bibliothèque, sous contrôle')}</h1>
		<p class="mt-2 max-w-2xl text-sm text-muted">{t('Toutes les opérations sur les fichiers passent par ici : NineReader range, renomme et supprime pour toi. Rien n’est jamais détruit sans passer par la corbeille.')}</p>
	</div>

	<div class="no-scrollbar mt-8 flex gap-1 overflow-x-auto border-b border-line">
		{#each onglets as o (o.k)}
			<button onclick={() => choisir(o.k)} class="relative flex shrink-0 items-center gap-2 px-4 py-3 text-sm font-semibold transition {onglet === o.k ? 'text-white' : 'text-muted hover:text-fg'}">
				<o.i size={16} /> {o.l()}
				{#if o.k === 'jobs' && tri.occupe}<span class="size-1.5 animate-pulse rounded-full bg-gold"></span>{/if}
				{#if onglet === o.k}<span class="absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-gold" transition:fade={{ duration: 120 }}></span>{/if}
			</button>
		{/each}
	</div>

	<div class="mt-8 max-w-5xl">
		{#if onglet === 'jobs'}
			{#if !taches.length}
				<p class="py-16 text-center text-sm text-muted">{t('Aucune tâche depuis le démarrage du serveur.')}</p>
			{/if}
			<ul class="space-y-2">
				{#each taches as j (j.id)}
					<li class="rounded-2xl border border-line bg-panel/60 px-5 py-4" transition:slide={{ duration: 180 }}>
						<div class="flex items-center gap-3">
							{#if j.status === 'running'}<LoaderCircle size={18} class="animate-spin text-gold" />
							{:else if j.status === 'pending'}<Clock size={18} class="text-dim" />
							{:else if j.status === 'done'}<CircleCheck size={18} class="text-ok" />
							{:else}<CircleAlert size={18} class="text-bad" />{/if}
							<span class="flex-1 text-sm font-semibold">{t(j.label)}</span>
							<span class="text-xs text-dim">{depuis(j.created)}</span>
						</div>
						{#if j.status === 'running'}
							<div class="mt-3"><Progression valeur={j.progress} eta={j.eta} detail={j.detail} /></div>
						{/if}
						{#if j.error}<p class="mt-2 text-xs text-bad">{t(j.error)}</p>{/if}
					</li>
				{/each}
			</ul>
		{:else if onglet === 'trash'}
			<div class="mb-5 flex flex-wrap items-center justify-between gap-3">
				<p class="text-sm text-muted">{tp(corbeille.length, '{n} album · {taille} — purgé automatiquement après 30 jours.', '{n} albums · {taille} — purgés automatiquement après 30 jours.', { taille: taille(totalCorbeille) })}</p>
				{#if corbeille.some((b) => b.status === 'trash')}
					<button class="btn bg-bad/90 text-white hover:bg-bad" onclick={() => demander(t('Vider la corbeille ?'), t('Les albums seront supprimés définitivement du disque. Impossible de revenir en arrière.'), () => lancer('/api/trash/empty', t('Vidage de la corbeille…')))}><Trash2 size={16} /> {t('Vider la corbeille')}</button>
				{/if}
			</div>
			{#if !corbeille.length}<p class="py-16 text-center text-sm text-muted">{t('La corbeille est vide.')}</p>{/if}
			<ul class="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-panel/60">
				{#each corbeille as b (b.id)}
					<li class="flex items-center gap-4 px-4 py-3" transition:slide={{ duration: 180 }}>
						<Cover id={b.id} color={b.color} class="aspect-[2/3] w-10 shrink-0 rounded-md" />
						<div class="min-w-0 flex-1">
							<p class="truncate text-sm font-semibold">{b.series}{b.label ? ` — ${libelle(b.label)}` : ''}{b.title ? ` · ${b.title}` : ''}</p>
							<p class="text-xs text-muted">{b.status === 'missing' ? t('Fichier introuvable') : t('Supprimé {quand} · purge dans {n} j', { quand: depuis(b.trashed_at ?? 0), n: restant(b.trashed_at ?? 0) })} · {taille(b.size)}</p>
						</div>
						{#if b.status === 'trash'}
							<button class="btn-ghost !px-3.5 !py-1.5 !text-xs" onclick={() => lancer(`/api/books/${b.id}/restore`, t('Restauration…'))}><RotateCcw size={13} /> {t('Restaurer')}</button>
						{/if}
						<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-bad" onclick={() => demander(t('Supprimer définitivement ?'), t('« {nom} » sera effacé du disque.', { nom: `${b.series} ${libelle(b.label)}`.trim() }), () => lancer(`/api/books/${b.id}`, t('Suppression…'), 'DELETE'))}><X size={13} /> {t('Supprimer')}</button>
					</li>
				{/each}
			</ul>
		{:else if onglet === 'originals'}
			<div class="mb-5 flex flex-wrap items-center justify-between gap-3">
				<p class="max-w-2xl text-sm text-muted">{t('Fichiers d’origine conservés après conversion en CBZ ({taille}). Une fois les albums vérifiés, tu peux les supprimer pour libérer de la place.', { taille: taille(totalOriginaux) })}</p>
				{#if originaux.length}
					<button class="btn bg-bad/90 text-white hover:bg-bad" onclick={() => demander(t('Supprimer tous les originaux ?'), t('{taille} seront libérés. Les CBZ de la bibliothèque ne sont pas touchés.', { taille: taille(totalOriginaux) }), () => lancer('/api/originals', t('Suppression des originaux…'), 'DELETE'))}><Trash2 size={16} /> {t('Tout supprimer')}</button>
				{/if}
			</div>
			{#if !originaux.length}<p class="py-16 text-center text-sm text-muted">{t('Aucun original conservé.')}</p>{/if}
			<ul class="space-y-2">
				{#each originaux as o (o.name)}
					<li class="rounded-2xl border border-line bg-panel/60 px-5 py-4">
						<div class="flex items-center gap-3">
							<Archive size={17} class="text-muted" />
							<span class="flex-1 text-sm font-semibold">{o.name}</span>
							<span class="text-xs text-muted">{tp(o.count, '{n} fichier', '{n} fichiers')} · {taille(o.size)}</span>
							<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-bad" onclick={() => demander(t('Supprimer « {nom} » ?', { nom: o.name }), `${tp(o.count, '{n} fichier', '{n} fichiers')}, ${taille(o.size)}.`, () => lancer(`/api/originals?name=${encodeURIComponent(o.name)}`, t('Suppression…'), 'DELETE'))}><X size={13} /> {t('Supprimer')}</button>
						</div>
						<p class="mt-2 line-clamp-2 text-xs text-dim">{o.files.join(' · ')}</p>
					</li>
				{/each}
			</ul>
		{:else if onglet === 'health'}
			{#if etat?.alert}
				<div class="mb-5 flex items-start gap-3 rounded-2xl border border-bad/30 bg-bad/10 px-5 py-4 text-sm"><CircleAlert size={18} class="mt-0.5 shrink-0 text-bad" /> {t(etat.alert)}</div>
			{/if}
			<div class="grid gap-4 md:grid-cols-3">
				<div class="rounded-2xl border border-line bg-panel/60 p-5">
					<RefreshCw size={20} class="text-gold" />
					<h3 class="mt-3 font-bold">{t('Analyser la bibliothèque')}</h3>
					<p class="mt-1 text-xs leading-relaxed text-muted">{t('Détecte les fichiers ajoutés, déplacés ou disparus. Automatique toutes les 10 minutes.')}</p>
					<p class="mt-2 text-xs text-dim">{t('Dernière analyse : {quand}', { quand: etat?.last ? depuis(etat.last) : '—' })}</p>
					<button class="btn-ghost mt-4 w-full" onclick={() => lancer('/api/library/scan', t('Analyse lancée'))}>{t('Analyser maintenant')}</button>
				</div>
				<div class="rounded-2xl border border-line bg-panel/60 p-5">
					<ShieldCheck size={20} class="text-gold" />
					<h3 class="mt-3 font-bold">{t('Vérifier l’intégrité')}</h3>
					<p class="mt-1 text-xs leading-relaxed text-muted">{t('Teste chaque archive (CRC), son identifiant et son emplacement. Quelques minutes sur le disque USB.')}</p>
					<button class="btn-ghost mt-4 w-full" onclick={() => lancer('/api/maintenance/check', t('Vérification lancée'))}>{t('Lancer la vérification')}</button>
				</div>
				<div class="rounded-2xl border border-line bg-panel/60 p-5">
					<Wrench size={20} class="text-gold" />
					<h3 class="mt-3 font-bold">{t('Tout ranger')}</h3>
					<p class="mt-1 text-xs leading-relaxed text-muted">{t('Remet chaque album à son emplacement et son nom canoniques, réinscrit les identifiants manquants.')}</p>
					<button class="btn-ghost mt-4 w-full" onclick={() => demander(t('Ranger toute la bibliothèque ?'), t('Les fichiers mal nommés ou mal placés seront renommés/déplacés.'), () => lancer('/api/maintenance/fix', t('Rangement lancé')))}>{t('Ranger')}</button>
				</div>
			</div>
			{#if rapport}
				<div class="mt-6 rounded-2xl border border-line bg-panel/60 p-5" transition:slide>
					<h3 class="flex items-center gap-2 font-bold">
						{#if !rapport.corrompus.length && !rapport.sans_uuid.length && !rapport.mal_ranges.length && !rapport.introuvables.length}<CircleCheck size={18} class="text-ok" /> {t('Tout est en ordre')}{:else}<CircleAlert size={18} class="text-warn" /> {t('Points à corriger')}{/if}
						<span class="ml-auto text-xs font-normal text-dim">{tp(rapport.verifies, '{n} album vérifié', '{n} albums vérifiés')} · {depuis(derniereVerif!.finished ?? 0)}</span>
					</h3>
					{#each [[t('Archives corrompues'), rapport.corrompus], [t('Sans identifiant'), rapport.sans_uuid], [t('Mal rangés'), rapport.mal_ranges], [t('Introuvables'), rapport.introuvables]] as [titre, l] (titre)}
						{#if (l as string[]).length}
							<p class="mt-4 text-xs font-semibold tracking-wide text-muted uppercase">{titre} ({(l as string[]).length})</p>
							<ul class="mt-1 space-y-0.5 font-mono text-[11px] text-white/60">{#each l as string[] as x (x)}<li class="truncate">{x}</li>{/each}</ul>
						{/if}
					{/each}
				</div>
			{/if}
		{:else if onglet === 'users'}
			<GestionUtilisateurs />
		{:else if onglet === 'devices'}
			<div class="grid gap-6 md:grid-cols-[minmax(0,1fr)_320px]">
				<div>
					{#if !appareils.length}<p class="py-12 text-center text-sm text-muted">{t('Aucun appareil appairé.')}</p>{/if}
					<ul class="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-panel/60">
						{#each appareils as a (a.id)}
							<li class="flex items-center gap-4 px-5 py-4">
								<Smartphone size={20} class="text-muted" />
								<div class="flex-1">
									<p class="text-sm font-semibold">{a.name}</p>
									<p class="text-xs text-muted">{t('Vu {vu} · appairé {quand}', { vu: depuis(a.last_seen), quand: depuis(a.created) })}</p>
								</div>
								<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-bad" onclick={() => demander(t('Révoquer « {nom} » ?', { nom: a.name }), t('L’appareil devra être appairé à nouveau pour se synchroniser.'), async () => { await req(`/api/devices/${a.id}`, 'DELETE'); charger(); })}>{t('Révoquer')}</button>
							</li>
						{/each}
					</ul>
				</div>
				<div class="rounded-2xl border border-gold/25 bg-gold/[0.05] p-6 text-center">
					<Smartphone size={26} class="mx-auto text-gold" />
					<h3 class="mt-3 font-bold">{t('Ajouter un appareil')}</h3>
					<p class="mt-1 text-xs leading-relaxed text-muted">{t('Ouvre NineReader sur la tablette : le serveur est détecté automatiquement. Saisis ensuite ce code.')}</p>
					{#if code}
						<p class="mt-5 font-display text-5xl font-extrabold tracking-[0.2em] text-gold tabular-nums" in:fade>{code.code.slice(0, 3)} {code.code.slice(3)}</p>
						<p class="mt-2 text-xs text-dim">{t('Valable 10 minutes')}</p>
					{/if}
					<button class="btn-primary mt-5" onclick={async () => { code = (await req('/api/devices/pairing', 'POST')).data; }}><Plus size={16} /> {code ? t('Nouveau code') : t('Générer un code')}</button>
				</div>
			</div>
		{:else if onglet === 'history'}
			<div class="mb-4 flex flex-wrap gap-2">
				{#each FILTRES as [k, l] (k)}
					<button class="chip transition {filtre === k ? '!border-gold/60 !text-gold' : 'hover:text-fg'}" onclick={() => (filtre = k)}>{l}</button>
				{/each}
			</div>
			<ul class="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-panel/60">
				{#each histoFiltre as h (h.id)}
					<li class="flex flex-col gap-1 px-5 py-3 text-sm sm:flex-row sm:items-start sm:gap-4">
						<span class="w-36 shrink-0 text-xs text-dim tabular-nums" title={depuis(h.ts)}>{dateHeure(h.ts)}</span>
						<span class="w-52 shrink-0"><span class="inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold {couleur(h.action)}">{t(h.action)}</span></span>
						<span class="min-w-0 flex-1 break-words text-muted">{h.detail}</span>
					</li>
				{/each}
			</ul>
			{#if !histoFiltre.length}<p class="py-16 text-center text-sm text-muted">{t('Aucune opération enregistrée.')}</p>{/if}
		{:else if onglet === 'settings'}
			<ReglagesBibliotheque />
			<h2 class="mt-10 mb-1 font-display text-xl font-bold">{t('Ingest')}</h2>
			<p class="mb-4 text-sm text-muted">{t('L’ingest manuel est toujours disponible dans l’inbox. L’identification automatique est un module complémentaire.')}</p>
			<ModuleClaude />
			<h2 class="mt-10 mb-4 font-display text-xl font-bold">{t('Amélioration des scans')}</h2>
			<ModuleAmelioration />
		{/if}
	</div>
</div>

<Modal bind:open={confirmOuvert} title={confirmer?.titre ?? ''}>
	<p class="text-sm leading-relaxed text-muted">{confirmer?.texte}</p>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (confirmOuvert = false)}>{t('Annuler')}</button>
		<button class="btn bg-bad text-white hover:bg-bad/80" onclick={async () => { confirmOuvert = false; await confirmer?.action(); }}>{t('Confirmer')}</button>
	{/snippet}
</Modal>
