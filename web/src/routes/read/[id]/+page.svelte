<script lang="ts">
	import { goto } from '$app/navigation';
	import { X, Maximize, Minimize, ChevronLeft, ChevronRight, MoveHorizontal, MoveVertical, ArrowLeftRight, ImageUp, Sparkles } from '@lucide/svelte';
	import { toasts } from '$lib/toast.svelte';
	import { fade } from 'svelte/transition';
	import Cover from '$lib/Cover.svelte';
	import { session } from '$lib/session.svelte';
	import { get, libelle, nomCourt, pageUrl, send, type Book } from '$lib/api';
	import { t } from '$lib/i18n.svelte';

	let { data } = $props();
	const b = $derived(data.book);

	let n = $state(0);
	let ui = $state(true);
	let ajustement = $state<'ecran' | 'largeur'>((typeof localStorage !== 'undefined' && (localStorage.getItem('cb-fit') as 'ecran' | 'largeur')) || 'ecran');
	let rtl = $state(false);
	// album amélioré : on peut revenir à la version d'origine (mémorisé pour tous les albums)
	let original = $state(typeof localStorage !== 'undefined' && localStorage.getItem('cb-original') === '1');
	const versionOrigine = $derived(!!b.enhanced && original);
	let plein = $state(false);
	let charge = $state(false);
	let suivant = $state<Book | null>(null);
	let zone: HTMLDivElement;

	// (re)initialisation quand on change d'album
	$effect(() => {
		n = data.start;
		rtl = !!data.book.manga;
		suivant = null;
		if (data.book.next) get<Book>(`/api/books/${data.book.next}`).then((x) => (suivant = x));
	});

	const fin = $derived(n >= b.pages);

	// Pages téléchargées ET décodées à l'avance : la page affichée reste à l'écran jusqu'à ce que la
	// suivante soit prête, puis bascule instantanément (pas de flash noir entre deux pages).
	const decodees = new Map<string, { img: HTMLImageElement; pret: Promise<void> }>();
	function preparer(url: string): Promise<void> {
		let e = decodees.get(url);
		if (e) {
			decodees.delete(url);
			decodees.set(url, e); // le plus récent en dernier (LRU)
			return e.pret;
		}
		const img = new Image();
		img.decoding = 'async';
		img.src = url;
		e = { img, pret: img.decode().catch(() => {}) };
		decodees.set(url, e);
		while (decodees.size > 8) decodees.delete(decodees.keys().next().value!);
		return e.pret;
	}

	let affichee = $state<string | null>(null);
	let lent = $state(false);
	let generation = 0;
	$effect(() => {
		if (n >= b.pages) return;
		const orig = versionOrigine;
		const url = pageUrl(b.id, n, orig);
		const g = ++generation;
		charge = false;
		const minuteurLent = setTimeout(() => g === generation && (lent = true), 250);
		preparer(url).then(() => {
			if (g !== generation) return;
			clearTimeout(minuteurLent);
			affichee = url;
			charge = true;
			lent = false;
			zone?.scrollTo({ top: 0 });
		});
		// voisines : les 3 suivantes et la précédente
		for (const i of [n + 1, n + 2, n + 3, n - 1]) if (i >= 0 && i < b.pages) preparer(pageUrl(b.id, i, orig));
		return () => clearTimeout(minuteurLent);
	});

	// sauvegarde de la progression (anti-rebond)
	let minuteurSave: ReturnType<typeof setTimeout>;
	$effect(() => {
		const page = Math.min(n, b.pages - 1);
		const id = b.id;
		clearTimeout(minuteurSave);
		minuteurSave = setTimeout(() => send(`/api/books/${id}/progress`, 'PUT', { page }), 600);
	});

	// masquage automatique des contrôles
	let minuteurUi: ReturnType<typeof setTimeout>;
	function reveiller() {
		ui = true;
		clearTimeout(minuteurUi);
		minuteurUi = setTimeout(() => (ui = false), 2800);
	}
	$effect(() => {
		reveiller();
		return () => clearTimeout(minuteurUi);
	});

	function aller(i: number) {
		const cible = Math.max(0, Math.min(b.pages, i));
		if (cible !== n) n = cible;
	}
	const avancer = () => aller(n + 1);
	const reculer = () => aller(n - 1);

	function quitter() {
		if (document.fullscreenElement) document.exitFullscreen();
		goto(`/book/${b.id}`);
	}

	function clavier(e: KeyboardEvent) {
		const droite = rtl ? reculer : avancer;
		const gauche = rtl ? avancer : reculer;
		if (e.key === 'ArrowRight' || e.key === 'PageDown') droite();
		else if (e.key === 'ArrowLeft' || e.key === 'PageUp') gauche();
		else if (e.key === ' ') {
			if (ajustement === 'largeur' && zone && zone.scrollTop + zone.clientHeight < zone.scrollHeight - 4) return;
			e.preventDefault();
			e.shiftKey ? reculer() : avancer();
		} else if (e.key === 'Home') aller(0);
		else if (e.key === 'End') aller(b.pages - 1);
		else if (e.key === 'f' || e.key === 'F') pleinEcran();
		else if ((e.key === 'a' || e.key === 'A') && b.enhanced) basculerAmelioration();
		else if (e.key === 'Escape' && !document.fullscreenElement) quitter();
		else return;
		reveiller();
	}

	function clic(e: MouseEvent) {
		const x = e.clientX / window.innerWidth;
		if (x < 0.3) (rtl ? avancer : reculer)();
		else if (x > 0.7) (rtl ? reculer : avancer)();
		else {
			ui = !ui;
			clearTimeout(minuteurUi);
		}
	}

	// balayage tactile
	let x0 = 0, y0 = 0;
	function debutToucher(e: TouchEvent) {
		x0 = e.touches[0].clientX;
		y0 = e.touches[0].clientY;
	}
	function finToucher(e: TouchEvent) {
		const dx = e.changedTouches[0].clientX - x0;
		const dy = e.changedTouches[0].clientY - y0;
		if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5 && (window.visualViewport?.scale ?? 1) <= 1.01) {
			(dx < 0) !== rtl ? avancer() : reculer();
		}
	}

	async function pleinEcran() {
		if (document.fullscreenElement) await document.exitFullscreen();
		else await document.documentElement.requestFullscreen();
	}

	function basculerAmelioration() {
		original = !original;
		localStorage.setItem('cb-original', original ? '1' : '0');
		toasts.push(original ? t('Version d’origine') : t('Version améliorée'));
	}

	function changerAjustement() {
		ajustement = ajustement === 'ecran' ? 'largeur' : 'ecran';
		localStorage.setItem('cb-fit', ajustement);
	}

	const pcLecture = $derived(Math.round((Math.min(n + 1, b.pages) / b.pages) * 100));
</script>

<svelte:head><title>{nomCourt(b)} — {b.series} · {t('Lecture')}</title></svelte:head>
<svelte:window onkeydown={clavier} onmousemove={reveiller} />
<svelte:document onfullscreenchange={() => (plein = !!document.fullscreenElement)} />

<div class="fixed inset-0 bg-black select-none {ui ? '' : 'cursor-none'}">
	<!-- page -->
	<div
		bind:this={zone}
		class="absolute inset-0 {ajustement === 'largeur' ? 'overflow-y-auto' : 'overflow-hidden'}"
		onclick={clic}
		ontouchstart={debutToucher}
		ontouchend={finToucher}
		role="presentation"
	>
		{#if !fin}
			{#if affichee}
				<img
					src={affichee}
					alt={t('Page {n}', { n: n + 1 })}
					draggable="false"
					decoding="sync"
					class="mx-auto {ajustement === 'ecran' ? 'size-full object-contain' : 'h-auto w-full max-w-[1400px]'}"
				/>
			{/if}
			{#if !charge && (lent || !affichee)}
				<div class="pointer-events-none absolute inset-0 grid place-items-center"><div class="size-8 animate-spin rounded-full border-2 border-white/15 border-t-gold"></div></div>
			{/if}
		{:else}
			<!-- fin de l'album -->
			<div class="grid size-full place-items-center p-6" transition:fade>
				<div class="max-w-md text-center" role="presentation" onclick={(e) => e.stopPropagation()}>
					<p class="eyebrow">{t('Fin de l’album')}</p>
					<h2 class="mt-2 text-3xl font-extrabold">{nomCourt(b)}</h2>
					{#if suivant}
						<a href="/read/{suivant.id}?page=0" class="group mt-8 flex items-center gap-4 rounded-2xl border border-line bg-white/5 p-3 text-left transition hover:bg-white/10">
							<Cover id={suivant.id} color={suivant.color} class="aspect-[2/3] w-20 shrink-0 rounded-lg" />
							<div class="min-w-0">
								<p class="eyebrow !text-gold">{t('À suivre')}</p>
								<p class="mt-1 truncate font-display text-lg font-bold">{nomCourt(suivant)}</p>
								{#if suivant.title && suivant.kind !== 'oneshot'}<p class="truncate text-sm text-muted">{suivant.title}</p>{/if}
							</div>
						</a>
					{/if}
					<div class="mt-6 flex justify-center gap-3">
						<button class="btn-ghost" onclick={() => aller(b.pages - 1)}><ChevronLeft size={17} /> {t('Dernière page')}</button>
						<a class="btn-ghost" href="/series/{b.series_id}">{t('Voir la série')}</a>
					</div>
				</div>
			</div>
		{/if}
	</div>

	<!-- barre du haut -->
	{#if ui}
		<div class="pointer-events-none absolute inset-x-0 top-0 bg-gradient-to-b from-black/85 to-transparent pb-10" transition:fade={{ duration: 180 }}>
			<div class="pointer-events-auto flex items-center gap-3 px-4 pt-3 sm:px-6">
				<button class="btn-icon" onclick={quitter} aria-label={t('Fermer le lecteur')}><X size={19} /></button>
				<div class="min-w-0 flex-1">
					<p class="truncate font-display font-bold">{b.series}</p>
					<p class="truncate text-xs text-white/60">{[b.kind === 'oneshot' ? '' : libelle(b.label), b.title].filter(Boolean).join(' · ')}</p>
				</div>
				{#if session.admin}<button class="btn-icon" title={t('Utiliser cette page comme couverture')} aria-label={t('Définir comme couverture')}
					onclick={async () => { await send(`/api/books/${b.id}/cover`, 'POST', { page: n }); toasts.push(t('Couverture mise à jour')); }}><ImageUp size={17} /></button>{/if}
				{#if b.enhanced}
					<button class="btn-icon {versionOrigine ? '' : '!bg-gold !text-ink'}" onclick={basculerAmelioration}
						title={versionOrigine ? t('Afficher la version améliorée (A)') : t('Afficher la version d’origine (A)')}
						aria-label={t('Activer ou désactiver l’amélioration')} aria-pressed={!versionOrigine}><Sparkles size={17} /></button>
				{/if}
				<button class="btn-icon {rtl ? '!bg-gold !text-ink' : ''}" onclick={() => (rtl = !rtl)} title={t('Sens de lecture (manga)')} aria-label={t('Inverser le sens de lecture')}><ArrowLeftRight size={17} /></button>
				<button class="btn-icon" onclick={changerAjustement} title={ajustement === 'ecran' ? t('Ajuster à la largeur') : t('Ajuster à l’écran')} aria-label={t('Changer l’ajustement')}>
					{#if ajustement === 'ecran'}<MoveHorizontal size={17} />{:else}<MoveVertical size={17} />{/if}
				</button>
				<button class="btn-icon" onclick={pleinEcran} aria-label={t('Plein écran')}>
					{#if plein}<Minimize size={17} />{:else}<Maximize size={17} />{/if}
				</button>
			</div>
		</div>

		<!-- barre du bas -->
		<div class="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent pt-12" transition:fade={{ duration: 180 }}>
			<div class="pointer-events-auto flex items-center gap-4 px-4 pb-5 sm:px-6" dir={rtl ? 'rtl' : 'ltr'}>
				<button class="btn-icon shrink-0" onclick={reculer} disabled={n === 0} aria-label={t('Page précédente')}>
					{#if rtl}<ChevronRight size={18} />{:else}<ChevronLeft size={18} />{/if}
				</button>
				<input
					type="range"
					min="0"
					max={b.pages - 1}
					value={Math.min(n, b.pages - 1)}
					oninput={(e) => aller(Number((e.target as HTMLInputElement).value))}
					class="lecteur-range flex-1"
					style="--pc: {pcLecture}%"
					aria-label={t('Aller à la page')}
				/>
				<span class="w-20 shrink-0 text-center text-xs font-semibold text-white/75 tabular-nums" dir="ltr">{Math.min(n + 1, b.pages)} / {b.pages}</span>
				<button class="btn-icon shrink-0" onclick={avancer} disabled={fin} aria-label={t('Page suivante')}
>
					{#if rtl}<ChevronLeft size={18} />{:else}<ChevronRight size={18} />{/if}
				</button>
			</div>
		</div>
	{/if}
</div>

<style>
	.lecteur-range {
		appearance: none;
		height: 4px;
		border-radius: 99px;
		background: linear-gradient(to right, var(--color-gold) var(--pc), rgb(255 255 255 / 0.2) var(--pc));
		cursor: pointer;
	}
	.lecteur-range[dir='rtl'],
	:global([dir='rtl']) > .lecteur-range {
		background: linear-gradient(to left, var(--color-gold) var(--pc), rgb(255 255 255 / 0.2) var(--pc));
	}
	.lecteur-range::-webkit-slider-thumb {
		appearance: none;
		width: 16px;
		height: 16px;
		border-radius: 50%;
		background: white;
		box-shadow: 0 2px 8px rgb(0 0 0 / 0.5);
	}
	.lecteur-range::-moz-range-thumb {
		width: 16px;
		height: 16px;
		border: 0;
		border-radius: 50%;
		background: white;
	}
</style>
