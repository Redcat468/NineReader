import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit({
			// SPA : une coquille index.html, tout le reste est rendu côté navigateur
			adapter: adapter({ fallback: 'index.html', strict: false }),
			alias: { $lib: 'src/lib' }
		})
	],
	server: {
		// en dev (npm run dev), l'API est servie par le serveur Python
		proxy: { '/api': 'http://127.0.0.1:8420' }
	}
});
