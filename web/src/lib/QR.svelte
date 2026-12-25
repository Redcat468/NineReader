<script lang="ts">
	import qrcode from 'qrcode-generator';

	let { texte, taille = 168 }: { texte: string; taille?: number } = $props();

	// modules du QR code dessinés en SVG (net à toutes les tailles, sans dépendance réseau)
	const chemin = $derived.by(() => {
		const q = qrcode(0, 'M');
		q.addData(texte);
		q.make();
		const n = q.getModuleCount();
		let d = '';
		for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) d += `M${x},${y}h1v1h-1z`;
		return { d, n };
	});
</script>

<svg viewBox="-2 -2 {chemin.n + 4} {chemin.n + 4}" width={taille} height={taille} class="rounded-xl bg-white" role="img" aria-label={texte}>
	<path d={chemin.d} fill="#0a0a0d" />
</svg>
