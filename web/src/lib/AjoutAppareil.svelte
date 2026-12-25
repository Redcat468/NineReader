<script lang="ts">
	import { onDestroy } from 'svelte';
	import { fade } from 'svelte/transition';
	import { CircleCheck, Download, ExternalLink, LoaderCircle, RefreshCw, ShieldAlert, Wifi } from '@lucide/svelte';
	import Modal from './Modal.svelte';
	import QR from './QR.svelte';
	import { get, req } from './api';
	import { t } from './i18n.svelte';

	let { open = $bindable(false), onapparie }: { open: boolean; onapparie?: () => void } = $props();

	type Reseau = { urls: string[]; firewall_rule: boolean | null; apk: boolean };
	let reseau = $state<Reseau | null>(null);
	let code = $state<{ code: string; expires: number } | null>(null);
	let reste = $state(0);
	let apparie = $state<string | null>(null);
	let nbInitial = -1;
	let minuteur: ReturnType<typeof setInterval> | undefined;
	let veille: ReturnType<typeof setInterval> | undefined;

	const RELEASES = 'https://github.com/Redcat468/NineReader/releases/latest';
	const urlApk = $derived(reseau?.urls[0] ? `${reseau.urls[0]}/api/v1/app/apk` : '');
	const mmss = $derived(`${Math.floor(reste / 60)}:${String(reste % 60).padStart(2, '0')}`);

	async function nouveauCode() {
		code = (await req<{ code: string; expires: number }>('/api/devices/pairing', 'POST')).data;
	}

	async function ouvrir() {
		apparie = null;
		reseau = null;
		code = null;
		const [r, appareils] = await Promise.all([get<Reseau>('/api/setup/network'), get<{ name: string }[]>('/api/devices'), nouveauCode()]);
		reseau = r;
		nbInitial = appareils.length;
		clearInterval(minuteur);
		clearInterval(veille);
		minuteur = setInterval(() => {
			reste = code ? Math.max(0, Math.round(code.expires - Date.now() / 1000)) : 0;
		}, 1000);
		// guette l'appairage pour confirmer en direct
		veille = setInterval(async () => {
			const liste = await get<{ name: string; created: number }[]>('/api/devices').catch(() => null);
			if (liste && nbInitial >= 0 && liste.length > nbInitial) {
				apparie = [...liste].sort((a, b) => b.created - a.created)[0]?.name ?? '';
				clearInterval(veille);
				onapparie?.();
			}
		}, 3000);
	}

	function fermer() {
		clearInterval(minuteur);
		clearInterval(veille);
	}

	$effect(() => {
		if (open) ouvrir();
		else fermer();
	});
	onDestroy(fermer);
</script>

<Modal bind:open title={t('Ajouter un appareil')} wide>
	{#if apparie !== null}
		<div class="py-10 text-center" in:fade>
			<CircleCheck size={48} class="mx-auto text-ok" />
			<p class="mt-4 font-display text-xl font-bold">{t('Tablette associée')}</p>
			<p class="mt-1 text-sm text-muted">{apparie}</p>
			<p class="mx-auto mt-4 max-w-sm text-sm text-muted">{t('Il ne reste plus qu’à choisir son profil et saisir son PIN sur la tablette. La bibliothèque se synchronise aussitôt.')}</p>
			<button class="btn-primary mt-6" onclick={() => (open = false)}>{t('Terminé')}</button>
		</div>
	{:else}
		<ol class="space-y-6">
			<li class="grid gap-5 sm:grid-cols-[auto_minmax(0,1fr)]">
				<div class="flex flex-col items-center">
					{#if !reseau}
						<div class="grid size-[168px] place-items-center rounded-xl bg-white/5"><LoaderCircle size={22} class="animate-spin text-muted" /></div>
					{:else if reseau.apk && urlApk}
						<QR texte={urlApk} />
					{:else}
						<QR texte={RELEASES} />
						<p class="mt-2 max-w-[168px] text-center text-[11px] leading-snug text-dim">{t('Page de téléchargement GitHub (aucun APK publié sur ce serveur)')}</p>
					{/if}
				</div>
				<div>
					<p class="flex items-center gap-2 font-semibold"><span class="etape">1</span> {t('Installer l’app sur la tablette')}</p>
					<ul class="mt-2 space-y-1.5 text-sm leading-relaxed text-muted">
						{#if reseau?.apk}
							<li>{t('Scanner ce QR code avec l’appareil photo de la tablette : l’APK se télécharge directement depuis ce serveur, sur le réseau local.')}</li>
						{:else if reseau}
							<li>{t('Scanner ce QR code avec la tablette pour ouvrir la page de téléchargement et récupérer le fichier NineReader-….apk.')}</li>
						{/if}
						<li>{t('Ouvrir le fichier téléchargé. Android demande d’autoriser l’installation d’applications inconnues pour le navigateur : c’est normal pour une app installée hors Play Store, accepter pour cette source.')}</li>
						<li>
							{t('Sinon, télécharger l’APK depuis les versions GitHub, ou ajouter le dépôt dans Obtainium pour des mises à jour automatiques.')}
							<a class="ml-1 inline-flex items-center gap-1 text-gold hover:underline" href={RELEASES} target="_blank" rel="noreferrer"><Download size={13} /> GitHub <ExternalLink size={11} /></a>
						</li>
						<li class="text-dim">{t('Android 10 ou plus récent. L’app déjà installée ? Passer à l’étape 2.')}</li>
					</ul>
				</div>
			</li>

			<li>
				<p class="flex items-center gap-2 font-semibold"><span class="etape">2</span> {t('Ouvrir NineReader sur le même Wi-Fi')}</p>
				<p class="mt-2 text-sm leading-relaxed text-muted">{t('La tablette détecte le serveur toute seule. Si elle ne le trouve pas, choisir « Saisir l’adresse manuellement » :')}</p>
				{#if reseau}
					<p class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
						<Wifi size={15} class="text-gold" />
						{#each reseau.urls as u (u)}<span class="font-mono text-sm text-gold">{u.replace('http://', '')}</span>{/each}
					</p>
					{#if reseau.firewall_rule === false}
						<p class="mt-3 flex items-start gap-2 text-xs text-warn"><ShieldAlert size={14} class="mt-0.5 shrink-0" /> {t('Le pare-feu Windows peut bloquer les tablettes. Relancer l’installeur en cochant « Autoriser sur le réseau privé », ou autoriser NineReader quand Windows le demande.')}</p>
					{/if}
				{/if}
			</li>

			<li>
				<p class="flex items-center gap-2 font-semibold"><span class="etape">3</span> {t('Saisir ce code sur la tablette')}</p>
				<div class="mt-3 flex flex-wrap items-center gap-5">
					{#if code}
						<p class="font-display text-5xl font-extrabold tracking-[0.2em] text-gold tabular-nums" in:fade>{code.code.slice(0, 3)} {code.code.slice(3)}</p>
						<div class="text-xs text-muted">
							{#if reste > 0}
								<p>{t('Valable encore {temps}', { temps: mmss })}</p>
							{:else}
								<p class="text-warn">{t('Code expiré')}</p>
							{/if}
							<button class="mt-1 inline-flex items-center gap-1 text-gold hover:underline" onclick={nouveauCode}><RefreshCw size={12} /> {t('Nouveau code')}</button>
						</div>
					{:else}
						<LoaderCircle size={22} class="animate-spin text-muted" />
					{/if}
				</div>
			</li>

			<li>
				<p class="flex items-center gap-2 font-semibold"><span class="etape">4</span> {t('Choisir son profil')}</p>
				<p class="mt-2 text-sm leading-relaxed text-muted">{t('Chaque lecteur choisit son profil et saisit son PIN : sa progression le suit. Les albums téléchargés restent sur la tablette pour lire hors ligne.')}</p>
				<p class="mt-3 flex items-center gap-2 text-xs text-dim"><LoaderCircle size={12} class="animate-spin" /> {t('En attente de la tablette…')}</p>
			</li>
		</ol>
	{/if}
</Modal>

<style>
	.etape {
		display: inline-grid;
		place-items: center;
		width: 1.5rem;
		height: 1.5rem;
		border-radius: 9999px;
		background: rgb(232 176 75 / 0.15);
		color: rgb(232 176 75);
		font-size: 0.75rem;
		font-weight: 800;
	}
</style>
