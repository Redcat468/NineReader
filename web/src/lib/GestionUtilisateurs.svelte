<script lang="ts">
	import { onMount } from 'svelte';
	import { Plus, Shield, BookOpen, KeyRound, Trash2, Pencil } from '@lucide/svelte';
	import Modal from './Modal.svelte';
	import { depuis, req } from './api';
	import { t } from './i18n.svelte';
	import { session } from './session.svelte';
	import { toasts } from './toast.svelte';

	interface U {
		id: number;
		name: string;
		role: 'admin' | 'reader';
		color: string;
		last_login: number | null;
		created: number;
	}
	const COULEURS = ['#e8b04b', '#e0605e', '#5fa8e8', '#6cc78f', '#b48be8', '#e88fc4', '#4fc6c0', '#f08a4b'];

	let liste = $state<U[]>([]);
	let edition = $state<{ id: number | null; name: string; role: 'admin' | 'reader'; color: string; pin: string } | null>(null);
	let ouvert = $state(false);
	let erreur = $state('');
	let suppression = $state<U | null>(null);
	let suppressionOuverte = $state(false);

	async function charger() {
		liste = (await req<U[]>('/api/users')).data;
	}
	onMount(charger);

	function nouveau() {
		edition = { id: null, name: '', role: 'reader', color: COULEURS[liste.length % COULEURS.length], pin: '' };
		erreur = '';
		ouvert = true;
	}
	function modifier(u: U) {
		edition = { id: u.id, name: u.name, role: u.role, color: u.color, pin: '' };
		erreur = '';
		ouvert = true;
	}

	const pinOk = $derived(!edition || (edition.id !== null && !edition.pin) || /^\d{4,8}$/.test(edition.pin));

	async function enregistrer() {
		if (!edition) return;
		const corps: Record<string, unknown> = { name: edition.name, role: edition.role, color: edition.color };
		if (edition.pin) corps.pin = edition.pin;
		const r = edition.id === null ? await req('/api/users', 'POST', corps) : await req(`/api/users/${edition.id}`, 'PATCH', corps);
		if (!r.ok) {
			erreur = t(r.data.error || r.data.detail || 'Échec');
			return;
		}
		ouvert = false;
		toasts.push(edition.id === null ? t('Profil créé') : t('Profil modifié'));
		charger();
	}

	async function supprimer() {
		if (!suppression) return;
		const r = await req(`/api/users/${suppression.id}`, 'DELETE');
		suppressionOuverte = false;
		if (!r.ok) toasts.push(t(r.data.error || r.data.detail || 'Échec'), 'error');
		charger();
	}
</script>

<div class="grid gap-6 md:grid-cols-[minmax(0,1fr)_300px]">
	<ul class="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-panel/60">
		{#each liste as u (u.id)}
			<li class="flex items-center gap-4 px-5 py-4">
				<span class="grid size-10 shrink-0 place-items-center rounded-xl font-display font-extrabold text-ink" style="background: {u.color}">{u.name.charAt(0).toUpperCase()}</span>
				<div class="min-w-0 flex-1">
					<p class="flex items-center gap-2 text-sm font-semibold">
						<span class="truncate">{u.name}</span>
						{#if u.id === session.user?.id}<span class="chip !py-0 !text-[10px]">{t('session en cours')}</span>{/if}
					</p>
					<p class="flex items-center gap-1.5 text-xs text-muted">
						{#if u.role === 'admin'}<Shield size={12} /> {t('Administrateur')}{:else}<BookOpen size={12} /> {t('Lecteur')}{/if}
						· {u.last_login ? t('connecté {quand}', { quand: depuis(u.last_login) }) : t('jamais connecté')}
					</p>
				</div>
				<button class="btn-icon !size-9" onclick={() => modifier(u)} aria-label={t('Modifier')}><Pencil size={15} /></button>
				{#if u.id !== session.user?.id}
					<button class="btn-icon !size-9 hover:!text-bad" onclick={() => { suppression = u; suppressionOuverte = true; }} aria-label={t('Supprimer')}><Trash2 size={15} /></button>
				{/if}
			</li>
		{/each}
	</ul>
	<div class="rounded-2xl border border-gold/25 bg-gold/[0.05] p-6">
		<KeyRound size={24} class="text-gold" />
		<h3 class="mt-3 font-bold">{t('Un profil par lecteur')}</h3>
		<p class="mt-1 text-xs leading-relaxed text-muted">
			{t('Chaque profil a sa progression de lecture et se connecte avec un code PIN, sur le web comme sur la tablette. Les lecteurs lisent ; les administrateurs gèrent aussi la bibliothèque.')}
		</p>
		<button class="btn-primary mt-5" onclick={nouveau}><Plus size={16} /> {t('Ajouter un profil')}</button>
	</div>
</div>

<Modal bind:open={ouvert} title={edition?.id === null ? t('Nouveau profil') : t('Modifier le profil')}>
	{#if edition}
		<div class="space-y-4">
			<label class="block text-sm"><span class="text-muted">{t('Nom')}</span>
				<input class="input mt-1 w-full" maxlength="40" bind:value={edition.name} /></label>
			<div class="text-sm">
				<span class="text-muted">{t('Couleur')}</span>
				<div class="mt-2 flex flex-wrap gap-2">
					{#each COULEURS as c (c)}
						<button class="size-8 rounded-full ring-white transition {edition.color === c ? 'ring-2 ring-offset-2 ring-offset-panel' : ''}" style="background: {c}" onclick={() => (edition!.color = c)} aria-label={c}></button>
					{/each}
				</div>
			</div>
			<div class="text-sm">
				<span class="text-muted">{t('Rôle')}</span>
				<div class="mt-2 grid grid-cols-2 gap-2">
					{#each [['reader', t('Lecteur'), t('Lit et suit sa progression')], ['admin', t('Administrateur'), t('Gère aussi la bibliothèque')]] as [k, l, d] (k)}
						<button class="rounded-xl border p-3 text-left transition {edition.role === k ? 'border-gold/60 bg-gold/10' : 'border-line hover:bg-white/5'}" onclick={() => (edition!.role = k as 'admin' | 'reader')}>
							<span class="block font-semibold">{l}</span><span class="text-xs text-muted">{d}</span>
						</button>
					{/each}
				</div>
			</div>
			<label class="block text-sm"><span class="text-muted">{edition.id === null ? t('PIN (4 à 8 chiffres)') : t('Nouveau PIN (laisser vide pour le garder)')}</span>
				<input class="input mt-1 w-full tracking-[0.4em]" type="password" inputmode="numeric" maxlength="8" bind:value={edition.pin} /></label>
			{#if erreur}<p class="text-xs text-bad">{erreur}</p>{/if}
		</div>
	{/if}
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (ouvert = false)}>{t('Annuler')}</button>
		<button class="btn-primary" disabled={!edition?.name.trim() || !pinOk || (edition?.id === null && !edition?.pin)} onclick={enregistrer}>{t('Enregistrer')}</button>
	{/snippet}
</Modal>

<Modal bind:open={suppressionOuverte} title={t('Supprimer « {nom} » ?', { nom: suppression?.name ?? '' })}>
	<p class="text-sm leading-relaxed text-muted">{t('Sa progression de lecture sera effacée. Les albums ne sont pas touchés.')}</p>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (suppressionOuverte = false)}>{t('Annuler')}</button>
		<button class="btn bg-bad text-white hover:bg-bad/80" onclick={supprimer}>{t('Supprimer')}</button>
	{/snippet}
</Modal>
