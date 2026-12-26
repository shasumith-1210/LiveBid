import { defineConfig } from 'vite';

// Same-origin proxy in development so auth cookies work.
const proxy = { '/api': 'http://127.0.0.1:5000', '/socket.io': { target: 'http://127.0.0.1:5000', ws: true } };
export default defineConfig({ server: { proxy }, preview: { proxy } });
