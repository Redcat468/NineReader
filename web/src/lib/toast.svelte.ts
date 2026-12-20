export interface Toast {
	id: number;
	text: string;
	kind: 'ok' | 'error' | 'info';
}

class Toasts {
	list = $state<Toast[]>([]);
	private n = 0;
	push(text: string, kind: Toast['kind'] = 'ok', ms = 3500) {
		const id = ++this.n;
		this.list.push({ id, text, kind });
		setTimeout(() => (this.list = this.list.filter((t) => t.id !== id)), ms);
	}
}

export const toasts = new Toasts();
