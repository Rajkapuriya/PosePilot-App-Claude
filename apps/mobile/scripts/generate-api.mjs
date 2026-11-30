// Regenerates typed API models from the backend OpenAPI document.
// openapi-typescript runs via npx in an isolated cache: it declares a TypeScript 5 peer
// dependency, while this app uses TypeScript 6, and it is only needed at codegen time.
import { execSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const backend = path.join(root, 'backend');
const spec = path.join(root, 'packages/api-schema/openapi.json');
const out = path.join(root, 'apps/mobile/src/services/api/schema.ts');

execSync(`uv run python -m app.cli export-openapi --out "${spec}"`, { cwd: backend, stdio: 'inherit' });
execSync(`npx --yes openapi-typescript@7.13.0 "${spec}" -o "${out}"`, { stdio: 'inherit' });
