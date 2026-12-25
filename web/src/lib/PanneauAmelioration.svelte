<script lang="ts">
	import { Wand2, LoaderCircle, Eye, ZoomIn, ZoomOut, Undo2, AlertTriangle, RefreshCw, Info } from '@lucide/svelte';
	import Modal from './Modal.svelte';
	import ModuleAmelioration from './ModuleAmelioration.svelte';
	import Progression from './Progression.svelte';
	import { moduleAmelioration as m } from './amelioration.svelte';
	import { duree, Estimateur, libelle, nombre, req, taille, type Apercu, type EtatApercu } from './api';
	import { t } from './i18n.svelte';
	import { toasts } from './toast.svelte';

	type Livre = { id: string; series: string; label: string; title: string; pages: number; enhanced?: { force: number } | null };
	let { open = $bindable(false), book, onchange }: { open: boolean; book: Livre | null; onchange?: () => void } = $props();

	const ANCRES = $derived([
		{ v: 0, nom: t('Original'), aide: t('Le scan tel quel, simplement agrandi.') },
		{ v: 1 / 3, nom: t('Fidèle'), aide: t('IllustrationJaNai seul : nettoie le JPEG, garde le grain et le trait.') },
		{ v: 2 / 3, nom: t('Recommandé'), aide: t('Mélange JaNai + Real-ESRGAN : la recette validée.') },
		{ v: 1, nom: t('Net'), aide: t('Real-ESRGAN seul : le plus franc, peut lisser la texture.') }
	]);

	let apercu = $state<Apercu | null>(null);
	let chargement = $state(false);
	let erreur = $state('');
	// avancement : d'abord le calcul par le module (serveur), puis la réception des images
	let calcul = $state<EtatApercu | null>(null);
	let reception = $state<{ recu: number; total: number; eta: number | null } | null>(null);
	let urlsObjets: string[] = [];
	let generation = 0;
	let force = $state(2 / 3);
	let courante = $state(0);
	let voirOriginal = $state(false);
	let zoom = $state(false);
	let envoi = $state(false);

	const etat = $derived(m.etat);
	const pret = $derived(!!etat?.installed);
	const planche = $derived(apercu?.pages[courante] ?? null);
	const nomForce = $derived(ANCRES.reduce((a, b) => (Math.abs(b.v - force) < Math.abs(a.v - force) ? b : a)));
	// deux calques suffisent : entre deux ancrages, on mélange les deux images voisines
	const calques = $derived.by(() => {
		const s = force * 3;
		if (s <= 1) return { bas: 'original' as const, haut: 'janai' as const, opacite: s };
		return { bas: 'janai' as const, haut: 'esrgan' as const, opacite: (s - 1) / 2 };
	});

	$effect(() => m.suivre());

	// à l'ouverture (et une fois le module prêt) : calcule les planches de test
	let pour = $state<string | null>(null);
	$effect(() => {
		if (open && book && pret && pour !== book.id) charger();
		if (!open && pour !== null) {
			pour = null;
			reinitialiser();
		}
	});

	function reinitialiser() {
		generation++; // invalide les suivis en cours
		urlsObjets.forEach((u) => URL.revokeObjectURL(u));
		urlsObjets = [];
		apercu = null;
		calcul = null;
		reception = null;
		chargement = false;
	}

	const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

	async function charger() {
		if (!book) return;
		reinitialiser();
		const g = generation;
		const id = book.id;
		pour = id;
		chargement = true;
		erreur = '';
		courante = 0;
		try {
			// 1. calcul des planches par le module (suivi toutes les 0,5 s)
			let r = await req<EtatApercu & { detail?: string }>(`/api/books/${id}/enhance/preview`, 'POST');
			let echecs = 0;
			while (g === generation) {
				if (!r.ok) {
					if (r.status === 503 || r.status === 404 || ++echecs > 6) throw new Error(t(r.data.detail ?? 'Le module n’a pas pu traiter les planches.'));
				} else {
					echecs = 0;
					calcul = r.data;
					if (r.data.status === 'error') throw new Error(t(r.data.error || 'Le module a échoué.'));
					if (r.data.status === 'done' && r.data.result) break;
					if (r.data.status === 'idle') throw new Error(t('Le calcul a été interrompu (serveur redémarré ?).'));
				}
				await pause(500);
				if (g !== generation) return;
				r = await req<EtatApercu & { detail?: string }>(`/api/books/${id}/enhance/preview`).catch(() => ({ ok: false, status: 0, data: {} as EtatApercu & { detail?: string } }));
			}
			if (g !== generation || !calcul?.result) return;
			// 2. réception des images : tout est chargé avant affichage (plus de planche vide)
			const res = await recevoir(calcul.result, g);
			if (g !== generation || !res) return;
			apercu = res;
			force = res.enhanced?.force ?? res.default_force;
		} catch (e) {
			if (g === generation) erreur = e instanceof Error ? e.message : String(e);
		} finally {
			if (g === generation) chargement = false;
		}
	}

	/** Télécharge les images de l'aperçu en suivant les octets reçus ; renvoie l'aperçu avec des URL locales. */
	async function recevoir(a: Apercu, g: number): Promise<Apercu | null> {
		const cles = ['thumb', 'original', 'janai', 'esrgan'] as const;
		const liste = a.pages.flatMap((p) => cles.map((k) => ({ p, k, url: p.images[k] })));
		const estim = new Estimateur();
		const etat = { recu: 0, total: Math.max(1, a.bytes + a.pages.length * 40_000), eta: null as number | null };
		estim.noter(0);
		reception = { ...etat };
		let dernier = 0;
		const maj = (force = false) => {
			const maintenant = performance.now();
			if (!force && maintenant - dernier < 200) return;
			dernier = maintenant;
			const pr = Math.min(1, etat.recu / etat.total);
			estim.noter(pr);
			reception = { recu: etat.recu, total: etat.total, eta: estim.restant(pr) };
		};
		const blobs = new Map<string, string>();
		// 4 téléchargements en parallèle : assez pour saturer le réseau local sans tout bloquer
		let i = 0;
		const ouvrier = async () => {
			while (i < liste.length && g === generation) {
				const item = liste[i++];
				const rep = await fetch(item.url);
				if (!rep.ok || !rep.body) throw new Error(t('Image d’aperçu introuvable ({code})', { code: rep.status }));
				const lecteur = rep.body.getReader();
				const morceaux: Uint8Array[] = [];
				for (;;) {
					const { done, value } = await lecteur.read();
					if (done) break;
					morceaux.push(value);
					etat.recu += value.length;
					maj();
				}
				const u = URL.createObjectURL(new Blob(morceaux as BlobPart[], { type: 'image/jpeg' }));
				urlsObjets.push(u);
				blobs.set(item.url, u);
			}
		};
		await Promise.all([ouvrier(), ouvrier(), ouvrier(), ouvrier()]);
		if (g !== generation) return null;
		etat.total = etat.recu;
		maj(true);
		// décodage avant affichage : évite le flash d'une planche vide
		const pages = a.pages.map((p) => ({ ...p, images: Object.fromEntries(cles.map((k) => [k, blobs.get(p.images[k]) ?? p.images[k]])) as typeof p.images }));
		await Promise.all(
			pages.slice(0, 1).flatMap((p) => cles.map((k) => { const im = new Image(); im.src = p.images[k]; return im.decode().catch(() => {}); }))
		);
		return { ...a, pages };
	}

	const PHASES = $derived<Record<string, string>>({
		demarrage: t('Démarrage du module (chargement de PyTorch)'),
		envoi: t('Envoi de l’album au module'),
		modeles: t('Chargement des modèles sur la carte graphique')
	});
	const libelleCalcul = $derived(
		!calcul || calcul.status !== 'running'
			? t('Préparation…')
			: calcul.phase === 'planche'
				? t('Calcul de la planche {n} / {total}', { n: Math.min((calcul.done ?? 0) + 1, calcul.total ?? 1), total: calcul.total ?? '' })
				: PHASES[calcul.phase ?? ''] ?? t('Préparation…')
	);

	async function lancer() {
		if (!book) return;
		envoi = true;
		const r = await req(`/api/books/${book.id}/enhance`, 'POST', { force });
		envoi = false;
		if (!r.ok) return toasts.push(t(r.data.detail ?? 'Impossible de lancer l’amélioration'), 'error');
		toasts.push(t('Amélioration lancée (≈ {duree}) — l’original est conservé', { duree: duree(apercu?.estimate ?? 0) }));
		open = false;
		m.rafraichir();
		onchange?.();
	}

	async function retirer() {
		if (!book) return;
		const r = await req(`/api/books/${book.id}/enhance/remove`, 'POST');
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Impossible de retirer l’amélioration'), 'error');
		toasts.push(t('Amélioration retirée : l’original est remis en bibliothèque'));
		open = false;
		setTimeout(() => onchange?.(), 800);
	}

	function touche(e: KeyboardEvent) {
		if (!open || !apercu) return;
		if (e.key === ' ' && !(e.target instanceof HTMLInputElement && e.target.type !== 'range')) {
			e.preventDefault();
			voirOriginal = e.type === 'keydown';
		} else if (e.type === 'keydown' && e.key === 'ArrowRight' && !(e.target instanceof HTMLInputElement)) courante = (courante + 1) % apercu.pages.length;
		else if (e.type === 'keydown' && e.key === 'ArrowLeft' && !(e.target instanceof HTMLInputElement)) courante = (courante + apercu.pages.length - 1) % apercu.pages.length;
	}
</script>

<svelte:window onkeydown={touche} onkeyup={touche} />

<Modal bind:open title={t('Améliorer « {nom} »', { nom: book ? `${book.series}${book.label ? ' ' + libelle(book.label) : ''}` : '' })} large>
	{#if !etat}
		<p class="flex items-center gap-2 text-sm text-muted"><LoaderCircle size={16} class="animate-spin" /> {t('Vérification du module…')}</p>
	{:else if !pret}
		<p class="mb-4 text-sm leading-relaxed text-muted">{t('L’amélioration passe par un module complémentaire qui n’est pas encore installé. Une fois installé, ce panneau te montrera quelques planches de l’album avant/après pour choisir le réglage.')}</p>
		<ModuleAmelioration compact />
	{:else if chargement}
		<div class="grid min-h-[50vh] place-items-center">
			<div class="w-full max-w-md">
				<p class="mb-5 flex items-center justify-center gap-2 text-sm font-semibold"><Wand2 size={16} class="text-gold" /> {t('Préparation des planches de test')}</p>
				{#if reception}
					<Progression taille="md" valeur={reception.recu / reception.total} eta={reception.eta} libelle={t('Réception des images')} detail="{taille(reception.recu)} / {taille(reception.total)}" />
				{:else}
					<Progression
						taille="md"
						valeur={calcul?.status === 'running' ? (calcul.progress ?? 0) : null}
						eta={calcul?.status === 'running' ? calcul.eta : null}
						libelle={libelleCalcul}
						detail={t('4 planches réparties dans l’album, calculées avec les trois variantes')} />
				{/if}
			</div>
		</div>
	{:else if erreur}
		<div class="flex items-start gap-3 rounded-xl border border-bad/30 bg-bad/10 p-4 text-sm">
			<AlertTriangle size={18} class="mt-0.5 shrink-0 text-bad" />
			<div class="min-w-0 flex-1 whitespace-pre-wrap">{erreur}</div>
			<button class="btn-ghost !px-3 !py-1.5 !text-xs" onclick={charger}><RefreshCw size={13} /> {t('Réessayer')}</button>
		</div>
	{:else if apercu && planche}
		<div class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_260px]">
			<!-- visionneuse -->
			<div class="relative overflow-hidden rounded-2xl bg-black/50">
				<div class="h-[62vh] {zoom ? 'overflow-auto' : 'flex items-center justify-center'}">
					<div class="relative {zoom ? 'w-max' : 'h-full w-fit'}">
						<img src={planche.images[calques.bas]} alt="" class="block {zoom ? 'max-w-none' : 'h-full w-auto'}" draggable="false" />
						<img src={planche.images[calques.haut]} alt="" class="absolute inset-0 block size-full max-w-none" style:opacity={calques.opacite} draggable="false" />
						<img src={planche.images.original} alt={t('Planche {n}', { n: planche.n + 1 })} class="absolute inset-0 block size-full max-w-none transition-opacity duration-75" style:opacity={voirOriginal ? 1 : 0} draggable="false" />
					</div>
				</div>
				<div class="absolute top-3 left-3 rounded-full bg-black/70 px-3 py-1 text-xs font-semibold {voirOriginal ? 'text-fg' : 'text-gold'}">
					{voirOriginal ? t('Original') : t('Amélioré · {nom}', { nom: nomForce.nom })}
				</div>
				<div class="absolute top-3 right-3 flex gap-2">
					<button
						class="btn-icon !size-9 bg-black/70"
						title={t('Maintenir pour voir l’original (ou maintenir Espace)')}
						aria-label={t('Voir l’original')}
						onpointerdown={() => (voirOriginal = true)}
						onpointerup={() => (voirOriginal = false)}
						onpointerleave={() => (voirOriginal = false)}><Eye size={16} /></button>
					<button class="btn-icon !size-9 bg-black/70" title={zoom ? t('Ajuster à la fenêtre') : t('Taille réelle')} aria-label={t('Zoom')} onclick={() => (zoom = !zoom)}>
						{#if zoom}<ZoomOut size={16} />{:else}<ZoomIn size={16} />{/if}
					</button>
				</div>
			</div>

			<!-- réglages -->
			<div class="flex flex-col gap-5">
				<div>
					<p class="mb-2 text-[0.72rem] font-semibold tracking-wide text-muted uppercase">{t('Planches de test')}</p>
					<div class="grid grid-cols-4 gap-2">
						{#each apercu.pages as p, i (p.n)}
							<button class="overflow-hidden rounded-lg ring-2 transition {i === courante ? 'ring-gold' : 'ring-transparent hover:ring-white/30'}" onclick={() => (courante = i)} aria-label={t('Planche {n}', { n: p.n + 1 })}>
								<img src={p.images.thumb} alt="" class="aspect-[2/3] w-full object-cover" />
							</button>
						{/each}
					</div>
					<p class="mt-2 text-[11px] text-dim">{t('Planche {n} / {total} · ← → pour changer', { n: planche.n + 1, total: apercu.total })}</p>
				</div>

				<div>
					<div class="mb-2 flex items-baseline justify-between">
						<p class="text-[0.72rem] font-semibold tracking-wide text-muted uppercase">{t('Force')}</p>
						<p class="text-sm font-semibold text-gold">{nomForce.nom}</p>
					</div>
					<input type="range" min="0" max="1" step="0.01" bind:value={force} class="w-full accent-[var(--color-gold)]" aria-label={t('Force de l’amélioration')} />
					<div class="mt-1 flex justify-between text-[10px] text-dim">
						{#each ANCRES as a (a.nom)}<button class="hover:text-fg {nomForce === a ? 'text-fg' : ''}" onclick={() => (force = a.v)}>{a.nom}</button>{/each}
					</div>
					<p class="mt-3 text-xs leading-relaxed text-muted">{nomForce.aide}</p>
				</div>

				{#if apercu.all_hd}
					<div class="flex gap-2 rounded-xl border border-warn/30 bg-warn/10 p-3 text-xs leading-relaxed text-warn">
						<Info size={14} class="mt-0.5 shrink-0" />
						<p>{t('Ces planches sont déjà en haute définition (≥ 2 600 px de haut) : l’amélioration les laisserait telles quelles. Inutile de traiter cet album.')}</p>
					</div>
				{/if}
				<div class="rounded-xl border border-line bg-white/[0.03] p-3 text-xs leading-relaxed text-muted">
					{#if planche.skipped}
						<p class="text-warn">{t('Cette planche est déjà en haute définition : elle restera telle quelle.')}</p>
					{:else}
						<p>{t('Planche :')} {nombre(planche.source[0])} × {nombre(planche.source[1])} → <span class="text-fg">{nombre(planche.width)} × {nombre(planche.height)}</span></p>
					{/if}
					<p class="mt-1">{t('Album : {n} planches', { n: nombre(apercu.total) })} · ≈ <span class="text-fg">{duree(apercu.estimate)}</span></p>
					<p class="mt-1">{t('Taille : {taille} → environ ×2 à ×3', { taille: taille(apercu.size) })}</p>
					<p class="mt-2 text-dim">{t('Maintiens')} <kbd class="rounded bg-white/10 px-1">{t('Espace')}</kbd> {t('ou l’œil pour comparer avec l’original.')}</p>
				</div>
			</div>
		</div>
	{/if}

	{#snippet actions()}
		{#if book?.enhanced}
			<button class="btn-ghost mr-auto" onclick={retirer}><Undo2 size={16} /> {t('Retirer l’amélioration')}</button>
		{/if}
		<button class="btn-ghost" onclick={() => (open = false)}>{t('Annuler')}</button>
		{#if pret}
			<button class="btn-primary" disabled={!apercu || envoi || apercu.all_hd} onclick={lancer}>
				{#if envoi}<LoaderCircle size={16} class="animate-spin" />{:else}<Wand2 size={16} />{/if}
				{book?.enhanced ? t('Refaire l’amélioration') : t('Améliorer l’album')}

			</button>
		{/if}
	{/snippet}
</Modal>
