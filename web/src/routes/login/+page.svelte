<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { fade, fly } from 'svelte/transition';
	import { ArrowLeft, Delete, LoaderCircle, Lock } from '@lucide/svelte';
	import { t } from '$lib/i18n.svelte';
	import type { Profil } from '$lib/session.svelte';

	let profils = $state<Profil[] | null>(null);
	let choisi = $state<Profil | null>(null);
	let pin = $state('');
	let erreur = $state('');
	let envoi = $state(false);
	let secoue = $state(false);

	onMount(async () => {
		profils = await (await fetch('/api/auth/users')).json();
		const dernier = Number(localStorage.getItem('nr-last-user'));
		if (profils?.length === 1) choisi = profils[0];
		else if (dernier) choisi = profils?.find((p) => p.id === dernier) ?? null;
	});

	const initiale = (n: string) => n.trim().charAt(0).toUpperCase();

	function choisir(p: Profil) {
		choisi = p;
		pin = '';
		erreur = '';
	}

	function taper(c: string) {
		if (envoi || pin.length >= 8) return;
		erreur = '';
		pin += c;
	}

	async function valider() {
		if (!choisi || pin.length < 4 || envoi) return;
		envoi = true;
		const r = await fetch('/api/auth/login', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ user: choisi.id, pin })
		});
		const d = await r.json().catch(() => ({}));
		envoi = false;
		if (r.ok) {
			localStorage.setItem('nr-last-user', String(choisi.id));
			localStorage.setItem(`nr-pin-len-${choisi.id}`, String(pin.length));
			const suite = page.url.searchParams.get('next');
			location.href = suite && suite.startsWith('/') && !suite.startsWith('//') ? suite : '/';
			return;
		}
		pin = '';
		secoue = true;
		setTimeout(() => (secoue = false), 450);
		if (r.status === 429) erreur = t('Trop d’essais : nouvel essai possible dans {n} s', { n: d.retry ?? 60 });
		else if (r.status === 403)
			erreur = d.remaining ? t('PIN incorrect · encore {n} essai(s) avant blocage', { n: d.remaining }) : t('PIN incorrect');
		else erreur = d.error ? t(d.error) : t('Connexion impossible');
	}

	function clavier(e: KeyboardEvent) {
		if (!choisi) return;
		if (/^\d$/.test(e.key)) taper(e.key);
		else if (e.key === 'Backspace') pin = pin.slice(0, -1);
		else if (e.key === 'Enter') valider();
		else if (e.key === 'Escape') choisi = null;
	}

	// validation automatique quand le PIN atteint la longueur de la dernière connexion réussie
	$effect(() => {
		const n = Number(localStorage.getItem(`nr-pin-len-${choisi?.id}`) || 0);
		if (n && pin.length === n) valider();
	});
</script>

<svelte:head><title>{t('Connexion')} · NineReader</title></svelte:head>
<svelte:window onkeydown={clavier} />

<div class="relative grid min-h-dvh place-items-center overflow-hidden px-5 py-16">
	<div class="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(232,176,75,0.12),transparent_60%)]"></div>

	<div class="relative w-full max-w-3xl text-center">
		<img src="/logo-mark.png" alt="" class="mx-auto size-16" />
		<h1 class="mt-5 font-display text-3xl font-extrabold sm:text-4xl">
			{#if choisi}{t('Bonjour {nom}', { nom: choisi.name })}{:else}{t('Qui lit ?')}{/if}
		</h1>

		{#if !profils}
			<LoaderCircle class="mx-auto mt-12 animate-spin text-muted" />
		{:else if !choisi}
			<ul class="mt-12 flex flex-wrap justify-center gap-6 sm:gap-8" in:fade={{ duration: 150 }}>
				{#each profils as p (p.id)}
					<li>
						<button class="group flex w-28 flex-col items-center gap-3" onclick={() => choisir(p)}>
							<span
								class="grid size-24 place-items-center rounded-3xl font-display text-4xl font-extrabold text-ink shadow-lg ring-0 ring-white/80 transition duration-200 group-hover:-translate-y-1 group-hover:ring-4 group-focus-visible:ring-4"
								style="background: {p.color}">{initiale(p.name)}</span
							>
							<span class="max-w-full truncate text-sm font-semibold text-muted transition group-hover:text-fg">{p.name}</span>
						</button>
					</li>
				{/each}
			</ul>
			{#if !profils.length}<p class="mt-10 text-sm text-muted">{t('Aucun profil : l’installation est à terminer sur le PC serveur.')}</p>{/if}
		{:else}
			<div class="mx-auto mt-10 w-72" in:fly={{ y: 12, duration: 200 }}>
				<div class="flex items-center justify-center gap-3">
					<span class="grid size-12 place-items-center rounded-2xl font-display text-xl font-extrabold text-ink" style="background: {choisi.color}">{initiale(choisi.name)}</span>
					<span class="flex items-center gap-1.5 text-sm text-muted"><Lock size={14} /> {t('Saisir le PIN')}</span>
				</div>

				<div class="mt-7 flex h-5 justify-center gap-3 {secoue ? 'animate-shake' : ''}" aria-live="polite" aria-label={t('{n} chiffre(s) saisi(s)', { n: pin.length })}>
					{#each Array(Math.max(4, pin.length)) as _, i (i)}
						<span class="size-3.5 rounded-full transition {i < pin.length ? 'scale-110 bg-gold' : 'bg-white/15'}"></span>
					{/each}
				</div>
				<p class="mt-3 h-5 text-xs text-bad">{erreur}</p>

				<div class="mt-4 grid grid-cols-3 gap-3">
					{#each ['1', '2', '3', '4', '5', '6', '7', '8', '9'] as c (c)}
						<button class="pave" onclick={() => taper(c)} disabled={envoi}>{c}</button>
					{/each}
					<button class="pave !text-muted" onclick={() => (pin = pin.slice(0, -1))} aria-label={t('Effacer')}><Delete size={20} class="mx-auto" /></button>
					<button class="pave" onclick={() => taper('0')} disabled={envoi}>0</button>
					<button class="pave !bg-gold !text-ink disabled:opacity-40" onclick={valider} disabled={pin.length < 4 || envoi} aria-label={t('Valider')}>
						{#if envoi}<LoaderCircle size={20} class="mx-auto animate-spin" />{:else}OK{/if}
					</button>
				</div>

				{#if profils.length > 1}
					<button class="mt-8 inline-flex items-center gap-1.5 text-sm text-muted transition hover:text-fg" onclick={() => (choisi = null)}>
						<ArrowLeft size={15} /> {t('Changer de profil')}
					</button>
				{/if}
			</div>
		{/if}
	</div>
</div>

<style>
	.pave {
		height: 4rem;
		border-radius: 1.1rem;
		background: rgb(255 255 255 / 0.06);
		font-family: var(--font-display);
		font-size: 1.5rem;
		font-weight: 700;
		transition: background 0.15s, transform 0.1s;
	}
	.pave:hover {
		background: rgb(255 255 255 / 0.11);
	}
	.pave:active {
		transform: scale(0.95);
	}
	@keyframes shake {
		10%, 90% { transform: translateX(-2px); }
		20%, 80% { transform: translateX(4px); }
		30%, 50%, 70% { transform: translateX(-7px); }
		40%, 60% { transform: translateX(7px); }
	}
	.animate-shake {
		animation: shake 0.42s;
	}
</style>
