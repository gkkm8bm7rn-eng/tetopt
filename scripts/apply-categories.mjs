import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const updater = fileURLToPath(new URL('./update-categories.py', import.meta.url));
execFileSync('python3', [updater], { stdio: 'inherit' });
