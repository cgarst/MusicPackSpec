import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { sha256, bytesSource, openMpak } from '../src/core/index.js';
import { packDirToBytes, packDir, writeParts, openMpakFile, audioHashWarnings, readDir } from '../src/node/index.js';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const examples = fs.readdirSync(path.join(ROOT, 'examples'), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);

// Examples ship without score/audio files (copyright). Stage a copy with dummy files.
function stage(name) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-'));
  fs.cpSync(path.join(ROOT, 'examples', name), dir, { recursive: true });
  const m = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
  const put = (p, data) => { fs.mkdirSync(path.dirname(path.join(dir, p)), { recursive: true }); fs.writeFileSync(path.join(dir, p), data); };
  for (const t of m.scores) for (const x of [t, ...(t.alternates || [])]) put(x.path || x.externalPath, `dummy score for ${x.id} of ${name}\n`.repeat(50));
  for (const r of m.recordings || []) for (const s of [...r.sources, ...(r.stems || []).flatMap((st) => st.sources)]) if (s.type === 'file') put(s.path, Buffer.alloc(4096, 7));
  return dir;
}

for (const name of examples) {
  test(`example ${name} packs and reads back`, async () => {
    const bytes = await packDirToBytes(stage(name));
    const r = await openMpak(bytesSource(bytes));
    assert.deepEqual(r.warnings, []);
    assert.equal(r.manifest.format, 'mpak');
    assert.equal(await sha256(r.score), r.manifest.scores[0].sha256);
    for (const rec of r.manifest.recordings || []) {
      if (rec.syncFrom) assert.ok(r.sync(rec.id), `sync resolves for ${rec.id}`);
      for (const st of rec.stems || []) assert.ok(r.sync(st.id) || !Object.keys(rec.sync || {}).length, `a stem uses the sync of ${rec.id}`);
      for (const sid of Object.keys(rec.sync || {})) assert.ok(r.sync(rec.id, sid), `sync resolves for ${rec.id} and score ${sid}`);
    }
  });
}

test('output is reproducible', async () => {
  const dir = stage('enriched');
  assert.deepEqual(await packDirToBytes(dir), await packDirToBytes(dir));
});

test('audio entries are stored, score is deflated', async () => {
  const bytes = Buffer.from(await packDirToBytes(stage('enriched')));
  const r = await openMpak(bytesSource(bytes));
  assert.ok(!r.entries.includes('mimetype'));
  const method = (n) => bytes.readUInt16LE(bytes.indexOf(Buffer.from(n)) - 30 + 8);
  assert.equal(method('audio/r1.ogg'), 0);
  assert.equal(method('score/example.gp5'), 8);
});

test('a bundle written to disk opens by range, and the audio hash is checked by streaming', async () => {
  const dir = stage('enriched');
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-out-')), 'out.mpak');
  await writeParts(f, (await packDir(dir)).parts);
  const r = await openMpakFile(f);
  try {
    assert.deepEqual(r.warnings, []);
    assert.deepEqual(await audioHashWarnings(r), []);
  } finally { await r.close(); }
  // flip one audio byte: opening still works (audio is not read to open), and streaming the entry fails its CRC-32
  const bytes = fs.readFileSync(f);
  bytes[bytes.indexOf(Buffer.alloc(64, 7))] = 8;
  fs.writeFileSync(f, bytes);
  const r2 = await openMpakFile(f);
  try {
    assert.deepEqual(r2.warnings, []);
    await assert.rejects(() => audioHashWarnings(r2), /crc mismatch/);
  } finally { await r2.close(); }
});

test('readDir replaces placeholder hashes', async () => {
  const { manifest } = await readDir(stage('minimal'));
  assert.notEqual(manifest.scores[0].sha256, '0'.repeat(64));
});

test('externalPath is hashed on packDir, omitted from archive, and resolved on openMpakFile', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-ext-'));
  const pdf = Buffer.from('%PDF-1.4 multi-song book\n');
  fs.mkdirSync(path.join(dir, 'books'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'books/book.pdf'), pdf);
  fs.writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify({
    format: 'mpak',
    version: 1,
    scores: [{ id: 'main', externalPath: 'books/book.pdf', format: 'pdf', sha256: '0'.repeat(64), pages: 20, startPage: 4, endPage: 7 }],
  }));
  const { manifest, files } = await readDir(dir);
  assert.equal(manifest.scores[0].sha256, await sha256(pdf));
  assert.equal(files.has('books/book.pdf'), false);
  const out = path.join(dir, 'song.mpak');
  await writeParts(out, (await packDir(dir)).parts);
  const r = await openMpakFile(out);
  try {
    assert.deepEqual(r.warnings, []);
    assert.equal(r.entries.includes('books/book.pdf'), false);
    assert.deepEqual(Buffer.from(r.score), pdf);
  } finally { await r.close(); }
  // When external PDF is missing on disk, openMpakFile warns instead of throwing
  fs.unlinkSync(path.join(dir, 'books/book.pdf'));
  const rMissing = await openMpakFile(out);
  try {
    assert.equal(rMissing.score, null);
    assert.match(rMissing.warnings[0], /missing external score file/);
  } finally { await rMissing.close(); }
});

// Directory form (SPEC section 3.2)
test('a directory, its archive, and the directory unpacked from it hold the same files, byte for byte', async () => {
  const dir = stage('enriched');
  const archive = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-out-')), 'out.mpak');
  const back = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-back-')), 'dir');
  const cli = path.join(ROOT, 'reference/js/bin/mpak.js');
  assert.equal(spawnSync('node', [cli, 'pack', dir, archive]).status, 0);
  assert.equal(spawnSync('node', [cli, 'unpack', archive, back]).status, 0);
  const want = await readDir(dir), got = await readDir(back);
  assert.deepEqual([...got.files.keys()].sort(), [...want.files.keys()].sort());
  for (const [name, bytes] of want.files) assert.deepEqual(got.files.get(name), bytes, name);
  assert.deepEqual(got.manifest, want.manifest);
});

test('a symbolic link in a directory pack is refused, not followed', async (t) => {
  const dir = stage('enriched');
  const outside = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'mpak-secret-')), 'secret.txt');
  fs.writeFileSync(outside, 'not part of the pack');
  try { fs.symlinkSync(outside, path.join(dir, 'score', 'link.txt')); } catch { t.skip('symbolic links are not available here'); return; }
  await assert.rejects(readDir(dir), /symbolic link/);
});

test('a directory file with an unsafe name is refused', async () => {
  const dir = stage('enriched');
  fs.writeFileSync(path.join(dir, 'audio', 'bad\\name.ogg'), 'x');
  await assert.rejects(readDir(dir));
});
