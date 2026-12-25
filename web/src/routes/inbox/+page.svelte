<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { Sparkles, Square, Upload, FileArchive, Folder, FileText, AlertTriangle, ChevronDown, FlaskConical, Inbox as InboxIcon, CheckCircle2, Terminal, Check, Pencil, Trash2, Replace, X, PenLine, LoaderCircle, Wand2, Library } from '@lucide/svelte';
	import Cover from '$lib/Cover.svelte';
	import PanneauAmelioration from '$lib/PanneauAmelioration.svelte';
	import Progression from '$lib/Progression.svelte';
	import { moduleAmelioration } from '$lib/amelioration.svelte';
	import EditForm from '$lib/EditForm.svelte';
	import Modal from '$lib/Modal.svelte';
	import { toasts } from '$lib/toast.svelte';
	import { slide, fade } from 'svelte/transition';
	import { champsVides, libelle, depuis, depuisProposition, Estimateur, req, send, taille, tacheAmelioration, versProposition, type Book, type Champs, type ReviewItem } from '$lib/api';
	import { tri } from '$lib/tri.svelte';
	import { t, tp } from '$lib/i18n.svelte';

	let { data } = $props();

	let console_: HTMLDivElement | undefined = $state();
	let suivre = $state(true);
	let erreur = $state('');
	let survol = $state(false);
	let envois = $state<{ nom: string; pc: number; eta: number | null; ok?: boolean; err?: string }[]>([]);
	let ouvert = $state<string | null>(null);
	let maintenant = $state(Date.now());

	const enCours = $derived(tri.actif);
	const etat = $derived(tri.state);

	$effect(() => {
		const minuteur = setInterval(() => (maintenant = Date.now()), 1000);
		return () => clearInterval(minuteur);
	});

	// rafraîchit les listes pendant et après un tri
	$effect(() => {
		if (!enCours) return;
		const minuteur = setInterval(() => invalidateAll(), 4000);
		return () => clearInterval(minuteur);
	});
	$effect(() => {
		if (tri.termine) invalidateAll();
	});

	// défilement automatique du journal
	$effect(() => {
		tri.lignes.length;
		if (suivre && console_) requestAnimationFrame(() => console_!.scrollTo({ top: console_!.scrollHeight, behavior: 'smooth' }));
	});

	async function lancer(simulation = false) {
		erreur = '';
		tri.nouveauTri();
		const r = await send('/api/tri/start', 'POST', { simulation });
		if (!r.ok) erreur = t(r.error ?? 'Impossible de lancer le tri.');
	}

	async function arreter() {
		await send('/api/tri/stop');
	}

	function duree(debut: number | null, fin: number | null) {
		if (!debut) return '';
		const s = Math.max(0, Math.round((fin ? fin * 1000 : maintenant) / 1000 - debut));
		return s < 60 ? t('{n} s', { n: s }) : t('{m} min {s} s', { m: Math.floor(s / 60), s: String(s % 60).padStart(2, '0') });
	}

	// ---------------------------------------------------------------- dépôt de fichiers
	const EXT = ['.cbz', '.zip', '.cbr', '.rar', '.cb7', '.7z', '.pdf'];
	let selecteur: HTMLInputElement;

	function deposer(fichiers: FileList | File[]) {
		for (const f of Array.from(fichiers)) {
			const ok = EXT.some((e) => f.name.toLowerCase().endsWith(e));
			const item = $state({ nom: f.name, pc: 0, eta: null as number | null, ok: undefined as boolean | undefined, err: ok ? undefined : t('Format non pris en charge') });
			const estim = new Estimateur();
			estim.noter(0);
			envois.unshift(item);
			if (!ok) continue;
			const fd = new FormData();
			fd.append('fichiers', f, f.name);
			const xhr = new XMLHttpRequest();
			xhr.upload.onprogress = (e) => {
				if (!e.lengthComputable) return;
				const p = e.loaded / e.total;
				estim.noter(p);
				item.pc = Math.round(p * 100);
				item.eta = estim.restant(p);
			};
			xhr.onload = () => {
				item.ok = xhr.status === 200;
				item.pc = 100;
				if (!item.ok) item.err = t('Erreur {code}', { code: xhr.status });
				invalidateAll();
			};
			xhr.onerror = () => (item.err = t('Envoi interrompu'));
			xhr.open('POST', '/api/inbox/upload');
			xhr.send(fd);
		}
	}

	// ---------------------------------------------------------------- à vérifier
	let cible = $state<ReviewItem | null>(null);
	let editionOuverte = $state(false);
	let identOuverte = $state(false);
	let indice = $state('');
	const vide = champsVides;
	let champs = $state<Champs>(vide(''));

	function corriger(r: ReviewItem) {
		cible = r;
		champs = r.proposal ? depuisProposition(r.proposal) : vide(r.name);
		editionOuverte = true;
	}
	async function ranger(r: ReviewItem, meta: unknown, hint = '', replace: string | null = null) {
		tri.nouveauTri();
		const res = await req('/api/review/file', 'POST', { id: r.id, meta, hint, replace });
		if (!res.ok) return toasts.push(t(res.data.error ?? 'Impossible de lancer le rangement'), 'error');
		toasts.push(meta ? t('Rangement en cours…') : t('Claude réexamine le fichier…'), 'info');
		invalidateAll();
	}
	async function ecarter(r: ReviewItem) {
		await req('/api/review/discard', 'POST', { id: r.id });
		toasts.push(t('Fichier écarté (conservé dans les originaux jusqu’à purge)'));
		invalidateAll();
	}
	// module Claude Code installé et connecté ? sinon l'inbox propose l'ingest manuel
	const claudePret = $derived(!data.claude || (data.claude.installed && data.claude.logged_in));

	// ---------------------------------------------------------------- ingest manuel (sans IA)
	let manuelOuvert = $state(false);
	let manuelFichier = $state('');
	let manuelChamps = $state<Champs>(champsVides(''));
	let enchainer = $state(true);
	let manuelEnvoi = $state(false);
	const enFile = $derived(new Set(data.tri?.queued ?? []));
	// pendant une analyse par Claude, l'inbox est en cours de traitement : pas d'ingest manuel en parallèle
	const manuelBloque = $derived(enCours && etat?.mode !== 'manuel');
	const libres = $derived(data.inbox.filter((f) => !enFile.has(f.name)));

	function ingestManuel(nom?: string) {
		manuelFichier = nom ?? libres[0]?.name ?? '';
		manuelChamps = champsVides(manuelFichier);
		manuelOuvert = true;
	}
	function changerFichier(nom: string) {
		manuelFichier = nom;
		const devine = champsVides(nom);
		// garde la série et les champs communs déjà saisis, met à jour numéro et titre
		manuelChamps = { ...manuelChamps, number: devine.number ?? manuelChamps.number, title: '' };
	}
	async function validerManuel() {
		manuelEnvoi = true;
		const nom = manuelFichier;
		const r = await req('/api/inbox/manual', 'POST', { name: nom, meta: versProposition(manuelChamps) });
		manuelEnvoi = false;
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Impossible de lancer le rangement'), 'error');
		if (!r.data.queued) tri.nouveauTri();
		toasts.push(r.data.queued ? t('« {nom} » ajouté à la file ({n} en attente)', { nom, n: r.data.queued }) : t('Rangement de « {nom} »…', { nom }), 'info');
		const suivant = libres.filter((f) => f.name !== nom)[0];
		if (enchainer && suivant) {
			const n = manuelChamps.number;
			manuelFichier = suivant.name;
			const devine = champsVides(suivant.name);
			manuelChamps = { ...manuelChamps, number: devine.number ?? (n != null ? n + 1 : null), number_end: null, title: '', summary: '' };
		} else manuelOuvert = false;
		invalidateAll();
	}

	async function retirer(nom: string) {
		await req(`/api/inbox/${encodeURIComponent(nom)}`, 'DELETE');
		invalidateAll();
	}

	function classeLigne(ligne: string) {
		const m = ligne.replace(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+/, '');
		if (m.startsWith('•')) return 'text-white font-semibold mt-2';
		if (m.includes('À VÉRIFIER') || m.includes('serait mis')) return 'text-warn';
		if (m.includes('!!') || m.toLowerCase().includes('erreur')) return 'text-bad';
		if (m.startsWith('Terminé') || m.startsWith('Rien à trier')) return 'text-gold font-semibold mt-2';
		if (m.includes('->')) return 'text-ok';
		if (m.includes('CHEVAUCHEMENT') || m.includes('chevauche')) return 'text-warn';
		return 'text-white/55';
	}
	const heure = (ligne: string) => ligne.match(/^\d{4}-\d\d-\d\d (\d\d:\d\d:\d\d)/)?.[1] ?? '';
	const texte = (ligne: string) => ligne.replace(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+/, '');

	// ---------------------------------------------------------------- albums ingérés → amélioration
	let aAmeliorer = $state<Book | null>(null);
	let ameliorationOuverte = $state(false);
	$effect(() => moduleAmelioration.suivre(() => invalidateAll()));
	function ameliorer(b: Book) {
		aAmeliorer = b;
		ameliorationOuverte = true;
	}

	const fichiersTraites = $derived(tri.lignes.filter((l) => texte(l.text).startsWith('•')).length);

	// avancement du tri : fichiers analysés / fichiers présents au lancement (ETA côté navigateur)
	let triTotal = $state(0);
	let triEstim: Estimateur | null = null;
	let triEta = $state<number | null>(null);
	$effect(() => {
		if (enCours && !triEstim) {
			triTotal = Math.max(1, data.inbox.length);
			triEstim = new Estimateur();
			triEstim.noter(0);
		} else if (!enCours && triEstim) {
			triEstim = null;
			triEta = null;
		}
	});
	const triProgres = $derived(enCours ? Math.min(0.99, fichiersTraites / Math.max(1, triTotal)) : 0);
	$effect(() => {
		if (!triEstim) return;
		triEstim.noter(triProgres);
		triEta = triEstim.restant(triProgres);
		const i = setInterval(() => triEstim && (triEta = triEstim.restant(triProgres)), 3000);
		return () => clearInterval(i);
	});
</script>

<svelte:head><title>{t('Inbox')} · NineReader</title></svelte:head>

<svelte:window
	ondragover={(e) => {
		e.preventDefault();
		survol = true;
	}}
	ondragleave={(e) => {
		if (!e.relatedTarget) survol = false;
	}}
	ondrop={(e) => {
		e.preventDefault();
		survol = false;
		if (e.dataTransfer?.files.length) deposer(e.dataTransfer.files);
	}}
/>

{#if survol}
	<div class="pointer-events-none fixed inset-0 z-50 grid place-items-center bg-ink/85 backdrop-blur-md" transition:fade={{ duration: 120 }}>
		<div class="rounded-3xl border-2 border-dashed border-gold/70 px-16 py-14 text-center">
			<Upload size={40} class="mx-auto text-gold" />
			<p class="mt-4 font-display text-2xl font-bold">{t('Relâcher pour déposer dans l’inbox')}</p>
			<p class="mt-1 text-sm text-muted">CBZ, CBR, PDF, ZIP, RAR, 7Z</p>
		</div>
	</div>
{/if}

<div class="relative isolate overflow-hidden px-5 pt-28 pb-10 sm:px-10">
	<div class="pointer-events-none absolute -top-40 left-1/2 -z-10 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-gold/[0.07] blur-3xl"></div>

	<!-- en-tête + action principale -->
	<div class="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
		<div class="animate-fade-up">
			<p class="eyebrow">{t('Inbox')}</p>
			<h1 class="mt-1 text-4xl font-extrabold sm:text-5xl">{t('Analyser & ranger')}</h1>
			<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
				{#if claudePret}
					{t('Claude Code identifie chaque BD déposée, récupère ses infos, la convertit en CBZ et la range dans sa série. Les cas douteux sont mis de côté pour vérification.')}
				{:else}
					{t('Déposer les BD ici puis renseigner série, tome et titre avec l’ingest manuel : NineReader les convertit en CBZ et les range dans leur série.')}
				{/if}
			</p>
			{#if !claudePret}
				<a href="/manage?t=settings" class="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-gold hover:underline">
					<Sparkles size={13} /> {data.claude?.installed ? t('Connecter Claude Code pour identifier automatiquement') : t('Installer le module Claude Code pour identifier automatiquement')}
				</a>
			{/if}
		</div>
		<div class="flex flex-wrap items-center gap-3 animate-fade-up" style="animation-delay: 60ms">
			{#if enCours}
				<div class="flex items-center gap-3 rounded-full border border-gold/30 bg-gold/10 py-2 pr-2 pl-5">
					<span class="relative flex size-2.5"><span class="absolute inline-flex size-full animate-ping rounded-full bg-gold opacity-75"></span><span class="relative inline-flex size-2.5 rounded-full bg-gold"></span></span>
					<span class="text-sm font-semibold text-gold">
						{etat?.external ? t('Tri lancé depuis le bureau…') : etat?.mode === 'simulation' ? t('Simulation en cours') : t('Analyse en cours')}
						{#if !etat?.external}<span class="ml-1 font-normal text-gold/70 tabular-nums">· {duree(etat?.started ?? null, null)}</span>{/if}
					</span>
					{#if !etat?.external}
						<button class="btn bg-white/10 !px-4 !py-2 text-fg hover:bg-bad/80" onclick={arreter}><Square size={14} fill="currentColor" /> {t('Arrêter')}</button>
					{/if}
				</div>
			{:else}
				<button class={claudePret ? 'btn-ghost' : 'btn-primary !px-7 !py-3.5 !text-base'} onclick={() => ingestManuel()} title={t('Saisir les informations à la main, sans IA')} disabled={!libres.length}>
					<PenLine size={17} /> {t('Ingest manuel')}
				</button>
				{#if claudePret}
				<button class="btn-ghost" onclick={() => lancer(true)} title={t('Identifie sans rien déplacer')} disabled={!data.inbox.length}>
					<FlaskConical size={17} /> {t('Simulation')}
				</button>
				<button class="btn-primary group !px-7 !py-3.5 !text-base" onclick={() => lancer(false)}>
					<Sparkles size={19} class="transition group-hover:rotate-12" /> {t('Analyser l’inbox')}
				</button>
				{/if}
			{/if}
		</div>
	</div>
	{#if erreur}<p class="mt-4 text-sm text-bad" transition:slide>{erreur}</p>{/if}

	<div class="mt-10 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
		<!-- colonne gauche : inbox + dépôt -->
		<div class="space-y-6">
			<button
				onclick={() => selecteur.click()}
				class="group flex w-full items-center gap-4 rounded-2xl border border-dashed border-white/15 bg-white/[0.02] p-5 text-left transition hover:border-gold/50 hover:bg-gold/[0.04]"
			>
				<span class="grid size-12 shrink-0 place-items-center rounded-xl bg-white/5 text-muted transition group-hover:bg-gold group-hover:text-ink"><Upload size={20} /></span>
				<span>
					<span class="block text-sm font-semibold">{t('Déposer des BD')}</span>
					<span class="block text-xs text-muted">{t('Glisser des fichiers n’importe où sur la page, ou cliquer ici')}</span>
				</span>
			</button>
			<input bind:this={selecteur} type="file" multiple accept={EXT.join(',')} class="hidden" onchange={(e) => deposer((e.target as HTMLInputElement).files ?? [])} />

			{#if envois.length}
				<ul class="space-y-2" transition:slide>
					{#each envois.slice(0, 8) as e, i (i + e.nom)}
						<li class="rounded-xl bg-panel px-4 py-3 text-xs">
							<div class="flex items-center justify-between gap-3">
								<span class="truncate font-medium">{e.nom}</span>
								<span class="shrink-0 {e.err ? 'text-bad' : e.ok ? 'text-ok' : 'text-muted'}">{e.err ?? (e.ok ? t('Déposé') : e.pc >= 100 ? t('Enregistrement…') : t('Envoi'))}</span>
							</div>
							{#if !e.err && !e.ok}<div class="mt-2"><Progression taille="xs" valeur={e.pc / 100} eta={e.eta} /></div>{/if}
						</li>
					{/each}
				</ul>
			{/if}

			<div class="rounded-2xl border border-line bg-panel/60">
				<div class="flex items-center justify-between border-b border-line px-5 py-4">
					<h2 class="flex items-center gap-2 font-display font-bold"><InboxIcon size={17} class="text-gold" /> {t('En attente')}</h2>
					<span class="text-xs text-muted">{tp(data.inbox.length, '{n} élément', '{n} éléments')}</span>
				</div>
				{#if data.inbox.length}
					<ul class="max-h-[420px] divide-y divide-line overflow-y-auto">
						{#each data.inbox as f (f.name)}
							<li class="flex items-center gap-3 px-5 py-3" transition:slide={{ duration: 200 }}>
								{#if f.dir}<Folder size={17} class="shrink-0 text-muted" />{:else}<FileArchive size={17} class="shrink-0 text-muted" />{/if}
								<span class="min-w-0 flex-1 truncate text-sm" title={f.name}>{f.name}</span>
								<span class="shrink-0 text-xs text-dim tabular-nums">{taille(f.size)}</span>
								{#if enFile.has(f.name)}
									<span class="flex shrink-0 items-center gap-1 rounded-full bg-gold/10 px-2 py-0.5 text-[11px] font-semibold text-gold"><LoaderCircle size={11} class="animate-spin" /> {t('En file')}</span>
								{:else}
									<button class="flex shrink-0 items-center gap-1 rounded-full border border-line px-2.5 py-0.5 text-[11px] font-semibold text-muted transition hover:border-gold/50 hover:text-fg disabled:opacity-30" title={t('Ingest manuel : saisir les informations à la main')} onclick={() => ingestManuel(f.name)} disabled={manuelBloque}><PenLine size={11} /> {t('Manuel')}</button>
									<button class="shrink-0 text-dim transition hover:text-bad" title={t('Retirer de l’inbox')} aria-label={t('Retirer')} onclick={() => retirer(f.name)} disabled={enCours}><X size={15} /></button>
								{/if}
							</li>
						{/each}
					</ul>
				{:else}
					<div class="px-5 py-12 text-center">
						<CheckCircle2 size={28} class="mx-auto text-ok/70" />
						<p class="mt-3 text-sm font-semibold">{t('Inbox vide')}</p>
						<p class="mt-1 text-xs text-muted">{t('Tout est rangé. Déposer de nouvelles BD pour les analyser.')}</p>
					</div>
				{/if}
			</div>
		</div>

		<!-- colonne droite : journal en direct -->
		<div class="flex min-h-[420px] flex-col overflow-hidden rounded-2xl border border-line bg-[#07070a]">
			<div class="flex items-center justify-between border-b border-line px-5 py-4">
				<h2 class="flex items-center gap-2 font-display font-bold"><Terminal size={17} class="text-gold" /> {t('Journal')}</h2>
				<div class="flex items-center gap-4 text-xs text-muted">
					{#if fichiersTraites}<span>{tp(fichiersTraites, '{n} fichier analysé', '{n} fichiers analysés')}</span>{/if}
					{#if etat?.finished && !enCours}<span>{depuis(etat.finished)} · {duree(etat.started, etat.finished)}</span>{/if}
					<label class="flex cursor-pointer items-center gap-1.5"><input type="checkbox" bind:checked={suivre} class="accent-[var(--color-gold)]" /> {t('Suivre')}</label>
				</div>
			</div>
			{#if enCours && !etat?.external}
				<div class="border-b border-line px-5 py-3">
					<Progression valeur={triProgres} eta={fichiersTraites ? triEta : null} libelle={tp(triTotal, 'Analyse par Claude : {fait} / {n} fichier', 'Analyse par Claude : {fait} / {n} fichiers', { fait: fichiersTraites })} />
				</div>
			{/if}
			<div bind:this={console_} class="max-h-[560px] flex-1 overflow-y-auto px-5 py-4 font-mono text-[12.5px] leading-relaxed">
				{#if tri.lignes.length}
					{#each tri.lignes as l (l.n)}
						<div class="flex gap-3 {classeLigne(l.text)}" in:fade={{ duration: 200 }}>
							<span class="w-16 shrink-0 text-white/25 tabular-nums">{heure(l.text)}</span>
							<span class="min-w-0 break-words whitespace-pre-wrap">{texte(l.text)}</span>
						</div>
					{/each}
					{#if enCours}<div class="mt-2 ml-[76px] h-4 w-2 animate-pulse bg-gold/80"></div>{/if}
				{:else}
					<div class="grid h-full place-items-center text-center text-white/35">
						<div>
							<Sparkles size={26} class="mx-auto opacity-50" />
							<p class="mt-3 font-sans text-sm">{t('Le suivi du tri s’affichera ici en direct.')}</p>
						</div>
					</div>
				{/if}
			</div>
			{#if etat?.summary && !enCours}
				<div class="border-t border-line bg-gold/[0.06] px-5 py-3 text-sm font-semibold text-gold" transition:slide>{t(etat.summary)}</div>
			{/if}
		</div>
	</div>

	<!-- albums ingérés : dernière étape, amélioration éventuelle -->
	<section class="mt-12">
		<h2 class="flex items-center gap-2.5 text-xl font-bold"><Library size={20} class="text-gold" /> {t('Ingérés récemment')} <span class="text-sm font-medium text-dim">{data.recent.length}</span></h2>
		<p class="mt-1 text-sm text-muted">{t('Albums entrés dans la bibliothèque ces 14 derniers jours. Un scan un peu mou ? « Améliorer » montre un avant/après sur quelques planches avant de traiter l’album.')}</p>
		{#if data.recent.length}
			<ul class="mt-5 max-h-[520px] divide-y divide-line overflow-y-auto rounded-2xl border border-line bg-panel/60">
				{#each data.recent as b (b.id)}
					{@const tache = tacheAmelioration(moduleAmelioration.etat, b.id)}
					<li class="flex items-center gap-4 px-4 py-2.5">
						<a href="/book/{b.id}" class="w-7 shrink-0"><Cover id={b.id} alt={libelle(b.label)} color={b.color} class="aspect-[2/3] rounded" /></a>
						<a href="/book/{b.id}" class="min-w-0 flex-1 hover:text-gold">
							<p class="truncate text-sm font-semibold">{b.series}{b.label ? ` · ${libelle(b.label)}` : ''}</p>
							<p class="truncate text-xs text-muted">{b.title || b.filename}</p>
						</a>
						<span class="hidden shrink-0 text-xs text-dim tabular-nums sm:block">{t('{n} p.', { n: b.pages })} · {taille(b.size)}</span>
						<span class="hidden w-28 shrink-0 text-right text-xs text-dim md:block">{depuis(b.added)}</span>
						<div class="flex w-40 shrink-0 justify-end">
							{#if tache}
								<div class="w-full" title={t(tache.detail)}>
									<Progression taille="xs" valeur={tache.progress} eta={tache.eta} attente={tache.status === 'pending'} />
								</div>
							{:else if b.enhanced}
								<button class="flex items-center gap-1 rounded-full bg-gold/15 px-2.5 py-1 text-[11px] font-semibold text-gold transition hover:bg-gold/25" onclick={() => ameliorer(b)} title={t('Version améliorée — cliquer pour revoir ou retirer')}><Wand2 size={11} /> {t('Amélioré')}</button>
							{:else}
								<button class="flex items-center gap-1 rounded-full border border-line px-3 py-1 text-[11px] font-semibold text-muted transition hover:border-gold/50 hover:text-fg" onclick={() => ameliorer(b)}><Wand2 size={11} /> {t('Améliorer')}</button>
							{/if}
						</div>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="mt-5 rounded-2xl border border-line bg-panel/60 px-5 py-8 text-center text-sm text-muted">{t('Aucun album ingéré ces 14 derniers jours.')}</p>
		{/if}
	</section>

	<!-- à vérifier -->
	{#if data.review.length || data.overlaps}
		<section class="mt-12">
			<h2 class="flex items-center gap-2.5 text-xl font-bold"><AlertTriangle size={20} class="text-warn" /> {t('À vérifier')} <span class="text-sm font-medium text-dim">{data.review.length}</span></h2>
			<p class="mt-1 text-sm text-muted">{t('Ces fichiers n’ont pas pu être rangés automatiquement. Valider la proposition de Claude, la corriger, ou relancer l’identification avec un indice.')}</p>
			<div class="mt-5 grid gap-3 xl:grid-cols-2">
				{#each data.review as r (r.id)}
					<div class="rounded-2xl border border-line bg-panel/60 p-4" transition:slide>
						<div class="flex items-start gap-3">
							<FileText size={18} class="mt-0.5 shrink-0 text-warn" />
							<div class="min-w-0 flex-1">
								<p class="truncate text-sm font-semibold" title={r.name}>{r.name}</p>
								<p class="mt-1 text-xs leading-relaxed text-muted">{r.reason || t('Raison inconnue')}</p>
								{#if r.proposal}
									<p class="mt-2 text-xs"><span class="text-dim">{t('Proposition :')}</span> <span class="font-semibold text-fg/90">{r.proposal.serie}{r.proposal.tome != null ? ` — ${t('T{n}', { n: r.proposal.tome })}` : ''}{r.proposal.titre ? ` — ${r.proposal.titre}` : ''}</span> <span class="text-dim">({Math.round((r.proposal.confiance ?? 0) * 100)} %)</span></p>
								{/if}
								<p class="mt-1 text-[11px] text-dim">{taille(r.size)} · {depuis(r.mtime)}</p>
							</div>
						</div>
						<div class="mt-3 flex flex-wrap items-center gap-2">
							{#if r.duplicate && r.existing && r.proposal}
								<button class="btn-primary !px-3.5 !py-1.5 !text-xs" disabled={enCours} onclick={() => ranger(r, r.proposal, '', r.existing)}><Replace size={13} /> {t('Remplacer l’existant')}</button>
								<a class="btn-ghost !px-3.5 !py-1.5 !text-xs" href="/book/{r.existing}">{t('Voir l’existant')}</a>
							{:else if r.proposal}
								<button class="btn-primary !px-3.5 !py-1.5 !text-xs" disabled={enCours} onclick={() => ranger(r, r.proposal)}><Check size={13} /> {t('Ranger tel que proposé')}</button>
							{/if}
							<button class="btn-ghost !px-3.5 !py-1.5 !text-xs" disabled={enCours} onclick={() => corriger(r)}><Pencil size={13} /> {t('Corriger et ranger')}</button>
							<button class="btn-ghost !px-3.5 !py-1.5 !text-xs" disabled={enCours} onclick={() => { cible = r; indice = ''; identOuverte = true; }}><Sparkles size={13} /> {t('Réidentifier')}</button>
							<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-bad" onclick={() => ecarter(r)}><Trash2 size={13} /> {t('Écarter')}</button>
							{#if r.report}
								<button class="btn ml-auto !px-3 !py-1.5 !text-xs text-muted hover:text-fg" onclick={() => (ouvert = ouvert === r.id ? null : r.id)}>
									{t('Détails')} <ChevronDown size={13} class="transition {ouvert === r.id ? 'rotate-180' : ''}" />
								</button>
							{/if}
						</div>
						{#if ouvert === r.id}
							<pre class="mt-3 max-h-72 overflow-auto rounded-xl bg-black/40 p-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-white/60" transition:slide>{r.report}</pre>
						{/if}
					</div>
				{/each}
			</div>
			{#if data.overlaps}
				<div class="mt-4 rounded-2xl border border-line bg-panel/60 p-4">
					<div class="flex items-center justify-between gap-3">
						<p class="text-sm font-semibold">{t('Intégrales et tomes en double')}</p>
						<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-fg" onclick={async () => { await req('/api/overlaps', 'DELETE'); invalidateAll(); }}>{t('Marquer comme vu')}</button>
					</div>
					<pre class="mt-3 max-h-72 overflow-auto font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-white/60">{data.overlaps}</pre>
				</div>
			{/if}
		</section>
	{/if}

<PanneauAmelioration bind:open={ameliorationOuverte} book={aAmeliorer} onchange={() => invalidateAll()} />

<Modal bind:open={editionOuverte} title={t('Corriger et ranger')} wide>
	<p class="mb-5 truncate text-xs text-muted">{cible?.name}</p>
	<EditForm bind:champs complet />
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (editionOuverte = false)}>{t('Annuler')}</button>
		<button class="btn-primary" disabled={!champs.series.trim()} onclick={() => { editionOuverte = false; ranger(cible!, versProposition(champs)); }}><Check size={16} /> {t('Ranger')}</button>
	{/snippet}
</Modal>

<Modal bind:open={manuelOuvert} title={t('Ingest manuel')} wide>
	<p class="mb-4 text-xs leading-relaxed text-muted">{t('Aucune IA : le fichier est converti en CBZ, reçoit ces informations (ComicInfo) et est rangé dans sa série.')}</p>
	<label class="mb-6 block text-sm">
		<span class="mb-1.5 block text-[0.72rem] font-semibold tracking-wide text-muted uppercase">{t('Fichier de l’inbox')}</span>
		<select class="w-full rounded-xl border border-line bg-white/5 px-3 py-2.5 outline-none focus:border-gold/60" value={manuelFichier} onchange={(e) => changerFichier(e.currentTarget.value)}>
			{#each libres as f (f.name)}<option value={f.name} class="bg-panel">{f.name} · {taille(f.size)}</option>{/each}
		</select>
	</label>
	<EditForm bind:champs={manuelChamps} complet />
	{#snippet actions()}
		<label class="mr-auto flex cursor-pointer items-center gap-2 text-xs text-muted">
			<input type="checkbox" class="accent-[var(--color-gold)]" bind:checked={enchainer} /> {t('Enchaîner avec le fichier suivant')}
		</label>
		<button class="btn-ghost" onclick={() => (manuelOuvert = false)}>{t('Fermer')}</button>
		<button class="btn-primary" disabled={manuelEnvoi || manuelBloque || !manuelFichier || !manuelChamps.series.trim()} onclick={validerManuel}>
			{#if manuelEnvoi}<LoaderCircle size={16} class="animate-spin" />{:else}<Check size={16} />{/if} {t('Ranger')}
		</button>
	{/snippet}
</Modal>

<Modal bind:open={identOuverte} title={t('Réidentifier avec Claude')}>
	<p class="mb-4 truncate text-xs text-muted">{cible?.name}</p>
	<input class="w-full rounded-xl border border-line bg-white/5 px-3 py-2.5 text-sm outline-none focus:border-gold/60" bind:value={indice} placeholder={t('Indice : « Long John Silver tome 2, Dargaud »')} />
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (identOuverte = false)}>{t('Annuler')}</button>
		<button class="btn-primary" onclick={() => { identOuverte = false; ranger(cible!, null, indice); }}><Sparkles size={16} /> {t('Relancer')}</button>

	{/snippet}
</Modal>
</div>
