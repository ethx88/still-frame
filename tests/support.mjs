import { mkdtemp } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
export const makeTemp = () => mkdtemp(join(tmpdir(),'stillframe-test-'));
export async function eventually(action,ms=7000) {
  const until = Date.now()+ms;
  while (Date.now() < until) {
    const result = await action();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve,100));
  }
  throw Error('Operation did not reach expected state within '+ms+' ms.');
}
