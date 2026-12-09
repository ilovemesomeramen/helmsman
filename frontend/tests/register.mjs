// Lets plain Node (with --experimental-strip-types) resolve the extensionless TS imports Vite uses.
import { register } from 'node:module';
register('./resolve-ts.mjs', import.meta.url);
