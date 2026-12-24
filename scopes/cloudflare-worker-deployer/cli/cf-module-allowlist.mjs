import { realpathSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { sep } from 'node:path';
import { fileURLToPath } from 'node:url';

export function installModuleAllowlist(entrypoint, roots) {
  const entry = realpathSync(entrypoint);
  const allowed = roots.map((root) => realpathSync(root));
  if (!allowed.length) throw new Error('Missing module roots');
  registerHooks({
    resolve(specifier, context, nextResolve) {
      const result = nextResolve(specifier, context);
      if (result.url.startsWith('node:')) return result;
      if (!result.url.startsWith('file:')) throw new Error('Unexpected module');
      const path = realpathSync(fileURLToPath(result.url));
      if (path === entry || allowed.some((root) => path === root || path.startsWith(`${root}${sep}`))) return result;
      throw new Error('Unexpected module');
    },
  });
}
