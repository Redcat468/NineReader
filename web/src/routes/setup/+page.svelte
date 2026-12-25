<script lang="ts">
	import { onMount } from 'svelte';
	import { fly } from 'svelte/transition';
	import { ArrowLeft, ArrowRight, Check, Cpu, HardDrive, Library, LoaderCircle, MemoryStick, MonitorSmartphone, ShieldAlert, ShieldCheck, Sparkles, UserRound, Wifi } from '@lucide/svelte';
	import ReglagesBibliotheque from '$lib/ReglagesBibliotheque.svelte';
	import ModuleAmelioration from '$lib/ModuleAmelioration.svelte';
	import ModuleClaude from '$lib/ModuleClaude.svelte';
	import QR from '$lib/QR.svelte';
	import { req } from '$lib/api';
	import { i18n, t, type Langue } from '$lib/i18n.svelte';
	import { session } from '$lib/session.svelte';

	interface EtatSetup {
		lang: Langue;
		library: string | null;
		library_path: string;
		library_ok: boolean;
		version: string;
		needed: boolean;
		local: boolean;
	}
	interface Materiel {
		os: string;
		cpu: string;
		cores: number;
		ram_gb: number;
		disk_free_gb: number;
		gpus: { name: string; vram_mb: number; driver: string }[];
		enhance_recommended: boolean;
		enhance_reason: string;
	}
	interface Reseau {
		port: number;
		urls: string[];
		firewall_rule: boolean | null;
		apk: boolean;
	}

	const ETAPES = [
		{ k: 'bienvenue', l: () => t('Bienvenue'), i: Sparkles },
		{ k: 'bibliotheque', l: () => t('Bibliothèque'), i: Library },
		{ k: 'admin', l: () => t('Administrateur'), i: UserRound },
		{ k: 'materiel', l: () => t('Matériel'), i: Cpu },
		{ k: 'ingest', l: () => t('Ingest'), i: Sparkles },
		{ k: 'tablettes', l: () => t('Tablettes'), i: MonitorSmartphone }
	] as const;

	let etat = $state<EtatSetup | null>(null);
	let etape = $state(0);
	let materiel = $state<Materiel | null>(null);
	let reseau = $state<Reseau | null>(null);
	let code = $state<string | null>(null);

	// administrateur
	let nom = $state('');
	let pin = $state('');
	let pin2 = $state('');
	let erreur = $state('');
	let envoi = $state(false);

	async function charger() {
		etat = (await req<EtatSetup>('/api/setup')).data;
	}

	onMount(async () => {
		await charger();
		if (etat && !etat.needed && !session.user) {
			location.href = '/login';
			return;
		}
		const memo = Number(sessionStorage.getItem('nr-setup-step') || 0);
		// l'admin existe déjà (rechargement en cours d'assistant) : on reprend après cette étape
		etape = etat && !etat.needed ? Math.max(memo, 3) : Math.min(memo, 2);
	});

	$effect(() => {
		sessionStorage.setItem('nr-setup-step', String(etape));
		if (ETAPES[etape].k === 'materiel' && !materiel) req<Materiel>('/api/setup/hardware').then((r) => (materiel = r.data));
		if (ETAPES[etape].k === 'tablettes' && !reseau) req<Reseau>('/api/setup/network').then((r) => (reseau = r.data));
	});

	async function langue(l: Langue) {
		i18n.definir(l);
		if (etat?.needed) await req('/api/setup/language', 'POST', { lang: l });
	}

	async function creerAdmin() {
		erreur = '';
		if (pin !== pin2) {
			erreur = t('Les deux PIN ne correspondent pas');
			return;
		}
		envoi = true;
		const r = await req('/api/setup/admin', 'POST', { name: nom, pin });
		envoi = false;
		if (!r.ok) {
			erreur = r.data.error || r.data.detail ? t(r.data.error || r.data.detail) : t('Échec');
			return;
		}
		await session.charger();
		await charger();
		etape = 3;
	}

	async function nouveauCode() {
		code = (await req<{ code: string }>('/api/devices/pairing', 'POST')).data.code;
	}

	function terminer() {
		sessionStorage.removeItem('nr-setup-step');
		location.href = '/';
	}

	const peutSuivre = $derived(
		ETAPES[etape].k === 'bibliotheque' ? !!etat?.library_ok : ETAPES[etape].k === 'admin' ? !etat?.needed : true
	);
	const pinValide = $derived(/^\d{4,8}$/.test(pin) && pin === pin2 && nom.trim().length > 0);
	const urlApk = $derived(reseau?.urls[0] ? `${reseau.urls[0]}/api/v1/app/apk` : '');
</script>

<svelte:head><title>{t('Installation')} · NineReader</title></svelte:head>

<div class="relative min-h-dvh overflow-hidden px-5 py-10 sm:py-16">
	<div class="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(232,176,75,0.13),transparent_60%)]"></div>

	{#if etat && !etat.local && etat.needed}
		<div class="relative mx-auto max-w-md pt-24 text-center">
			<img src="/logo-mark.png" alt="" class="mx-auto size-16" />
			<h1 class="mt-5 font-display text-2xl font-extrabold">{t('Installation en cours')}</h1>
			<p class="mt-3 text-sm leading-relaxed text-muted">{t('Pour des raisons de sécurité, l’installation de NineReader se termine sur le PC serveur : ouvrir http://localhost:8420 sur ce PC.')}</p>
		</div>
	{:else if etat}
		<div class="relative mx-auto max-w-3xl">
			<div class="flex items-center gap-3">
				<img src="/logo-mark.png" alt="" class="size-10" />
				<span class="font-display text-xl font-extrabold tracking-tight">Nine<span class="text-gold">Reader</span></span>
				<span class="chip ml-auto">v{etat.version}</span>
			</div>

			<!-- étapes -->
			<ol class="mt-8 flex gap-1.5">
				{#each ETAPES as e, i (e.k)}
					<li class="flex-1">
						<div class="h-1 rounded-full transition-colors duration-500 {i <= etape ? 'bg-gold' : 'bg-white/10'}"></div>
						<p class="mt-2 hidden text-[11px] font-semibold tracking-wide uppercase sm:block {i === etape ? 'text-fg' : 'text-dim'}">{e.l()}</p>
					</li>
				{/each}
			</ol>

			{#key etape}
				<section class="mt-10" in:fly={{ x: 24, duration: 260 }}>
					{#if ETAPES[etape].k === 'bienvenue'}
						<p class="eyebrow">{t('Premier lancement')}</p>
						<h1 class="mt-2 font-display text-4xl font-extrabold sm:text-5xl">{t('Une bibliothèque de BD, chez soi.')}</h1>
						<p class="mt-4 max-w-xl leading-relaxed text-muted">
							{t('NineReader range les BD numériques, les sert sur le réseau local et les synchronise avec les tablettes. Quelques questions et c’est parti.')}
						</p>
						<p class="mt-8 text-sm font-semibold">{t('Langue')}</p>
						<div class="mt-3 flex gap-3">
							{#each [['fr', 'Français'], ['en', 'English']] as [k, l] (k)}
								<button class="rounded-2xl border px-6 py-4 text-left font-semibold transition {i18n.lang === k ? 'border-gold/60 bg-gold/10' : 'border-line hover:bg-white/5'}" onclick={() => langue(k as Langue)}>{l}</button>
							{/each}
						</div>
						<p class="mt-10 max-w-xl text-xs leading-relaxed text-dim">
							{t('NineReader ne fournit aucune œuvre : il sert à lire des exemplaires numérisés personnels, dans le cadre de la copie privée.')}
						</p>
					{:else if ETAPES[etape].k === 'bibliotheque'}
						<h2 class="font-display text-3xl font-extrabold">{t('Où sont les BD ?')}</h2>
						<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
							{t('Choisir le dossier de la bibliothèque (un disque externe convient très bien). NineReader y rangera les albums par série et y créera une inbox pour les nouveaux fichiers.')}
						</p>
						<div class="mt-6"><ReglagesBibliotheque /></div>
						{#if etat.library_ok}<p class="mt-4 flex items-center gap-2 text-sm text-ok"><Check size={16} /> {etat.library_path}</p>{/if}
					{:else if ETAPES[etape].k === 'admin'}
						<h2 class="font-display text-3xl font-extrabold">{t('Profil administrateur')}</h2>
						<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
							{t('L’administrateur gère la bibliothèque, l’inbox, les réglages et les autres profils. Chaque profil se connecte avec un code PIN, sur le web comme sur la tablette.')}
						</p>
						{#if etat.needed}
							<div class="mt-6 grid max-w-md gap-4">
								<label class="block text-sm"><span class="text-muted">{t('Prénom')}</span>
									<input class="input mt-1 w-full" maxlength="40" bind:value={nom} /></label>
								<label class="block text-sm"><span class="text-muted">{t('PIN (4 à 8 chiffres)')}</span>
									<input class="input mt-1 w-full tracking-[0.4em]" type="password" inputmode="numeric" maxlength="8" bind:value={pin} /></label>
								<label class="block text-sm"><span class="text-muted">{t('Confirmer le PIN')}</span>
									<input class="input mt-1 w-full tracking-[0.4em]" type="password" inputmode="numeric" maxlength="8" bind:value={pin2}
										onkeydown={(e) => e.key === 'Enter' && pinValide && creerAdmin()} /></label>
								{#if erreur}<p class="text-xs text-bad">{erreur}</p>{/if}
								<button class="btn-primary justify-self-start" disabled={!pinValide || envoi} onclick={creerAdmin}>
									{#if envoi}<LoaderCircle size={16} class="animate-spin" />{:else}<Check size={16} />{/if} {t('Créer le profil')}
								</button>
							</div>
						{:else}
							<p class="mt-6 flex items-center gap-2 text-sm text-ok"><Check size={16} /> {t('Profil créé : {nom}', { nom: session.user?.name ?? '' })}</p>
						{/if}
					{:else if ETAPES[etape].k === 'materiel'}
						<h2 class="font-display text-3xl font-extrabold">{t('Le PC serveur')}</h2>
						<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">{t('NineReader tourne sur n’importe quel PC. Une carte graphique NVIDIA permet en plus d’améliorer les scans basse définition.')}</p>
						{#if !materiel}
							<p class="mt-6 flex items-center gap-2 text-sm text-muted"><LoaderCircle size={15} class="animate-spin" /> {t('Analyse du matériel…')}</p>
						{:else}
							<div class="mt-6 grid gap-3 sm:grid-cols-2">
								<div class="flex items-center gap-3 rounded-2xl border border-line bg-panel/60 p-4"><Cpu size={18} class="text-gold" /><div class="min-w-0"><p class="truncate text-sm font-semibold">{materiel.cpu}</p><p class="text-xs text-muted">{t('{n} cœurs', { n: materiel.cores })} · {materiel.os}</p></div></div>
								<div class="flex items-center gap-3 rounded-2xl border border-line bg-panel/60 p-4"><MemoryStick size={18} class="text-gold" /><div><p class="text-sm font-semibold">{t('{n} Go de mémoire', { n: materiel.ram_gb })}</p><p class="text-xs text-muted">{t('{n} Go libres sur le disque', { n: materiel.disk_free_gb })}</p></div></div>
								<div class="flex items-center gap-3 rounded-2xl border border-line bg-panel/60 p-4 sm:col-span-2"><HardDrive size={18} class="text-gold" />
									<div class="min-w-0"><p class="text-sm font-semibold">{materiel.gpus.length ? materiel.gpus.map((g) => `${g.name} (${t('{n} Go', { n: Math.round(g.vram_mb / 1024) })})`).join(', ') : t('Pas de carte graphique NVIDIA')}</p>
										<p class="text-xs {materiel.enhance_recommended ? 'text-ok' : 'text-muted'}">{t(materiel.enhance_reason)}</p></div></div>
							</div>
							{#if materiel.enhance_recommended}<div class="mt-6"><ModuleAmelioration compact /></div>{/if}
						{/if}
					{:else if ETAPES[etape].k === 'ingest'}
						<h2 class="font-display text-3xl font-extrabold">{t('Faire entrer des albums')}</h2>
						<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
							{t('Les fichiers (CBZ, CBR, PDF…) se déposent dans l’inbox. Il est possible de renseigner série, tome et titre à la main, ou de laisser Claude Code les identifier. Ce module est facultatif et activable plus tard dans Gestion → Réglages.')}
						</p>
						<div class="mt-6"><ModuleClaude /></div>
					{:else if ETAPES[etape].k === 'tablettes'}
						<h2 class="font-display text-3xl font-extrabold">{t('Les tablettes')}</h2>
						<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
							{t('Installer l’app NineReader sur la tablette Android. Sur le même Wi-Fi, elle trouve le serveur toute seule ; il ne reste qu’à saisir un code d’appairage puis choisir son profil.')}
						</p>
						{#if !reseau}
							<p class="mt-6 flex items-center gap-2 text-sm text-muted"><LoaderCircle size={15} class="animate-spin" /> {t('Analyse du réseau…')}</p>
						{:else}
							<div class="mt-6 grid gap-4 sm:grid-cols-2">
								<div class="rounded-2xl border border-line bg-panel/60 p-5">
									<p class="flex items-center gap-2 text-sm font-semibold"><Wifi size={16} class="text-gold" /> {t('Adresse du serveur')}</p>
									{#each reseau.urls as u (u)}<p class="mt-2 font-mono text-sm text-gold">{u}</p>{/each}
									{#if reseau.firewall_rule === false}
										<p class="mt-4 flex items-start gap-2 text-xs text-warn"><ShieldAlert size={14} class="mt-0.5 shrink-0" /> {t('Le pare-feu Windows peut bloquer les tablettes. Relancer l’installeur en cochant « Autoriser sur le réseau privé », ou autoriser NineReader quand Windows le demande.')}</p>
									{:else if reseau.firewall_rule}
										<p class="mt-4 flex items-center gap-2 text-xs text-ok"><ShieldCheck size={14} /> {t('Pare-feu configuré pour le réseau privé')}</p>
									{/if}
									<button class="btn-ghost mt-5 w-full" onclick={nouveauCode}>{code ? t('Nouveau code') : t('Générer un code d’appairage')}</button>
									{#if code}<p class="mt-3 text-center font-display text-4xl font-extrabold tracking-[0.2em] text-gold tabular-nums">{code.slice(0, 3)} {code.slice(3)}</p><p class="text-center text-xs text-dim">{t('Valable 10 minutes')}</p>{/if}
								</div>
								<div class="flex flex-col items-center rounded-2xl border border-line bg-panel/60 p-5 text-center">
									<p class="text-sm font-semibold">{t('Télécharger l’app')}</p>
									{#if reseau.apk && urlApk}
										<div class="mt-4"><QR texte={urlApk} /></div>
										<p class="mt-3 text-xs text-muted">{t('Scanner ce code avec la tablette pour télécharger l’APK depuis ce serveur. Android demandera d’autoriser l’installation d’applications inconnues : c’est normal hors Play Store.')}</p>
									{:else}
										<p class="mt-4 text-xs text-muted">{t('Télécharger l’APK depuis la page des versions GitHub, ou ajouter le dépôt dans Obtainium.')}</p>
									{/if}
								</div>
							</div>
						{/if}
					{/if}
				</section>
			{/key}

			<div class="mt-12 flex items-center justify-between border-t border-line pt-6">
				<button class="btn-ghost {etape === 0 ? 'invisible' : ''}" onclick={() => (etape = Math.max(etat?.needed ? 0 : 3, etape - 1))}><ArrowLeft size={16} /> {t('Retour')}</button>
				{#if etape < ETAPES.length - 1}
					<button class="btn-primary" disabled={!peutSuivre} onclick={() => etape++}>{t('Continuer')} <ArrowRight size={16} /></button>
				{:else}
					<button class="btn-primary" onclick={terminer}><Check size={16} /> {t('Ouvrir la bibliothèque')}</button>
				{/if}
			</div>
		</div>
	{/if}
</div>
