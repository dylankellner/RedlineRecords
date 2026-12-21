/* Encrypted pack files (.a18), made and opened in the browser with the built-in Web Crypto API.
 *
 * Format: "A18PACK1" (8 bytes) | flags (1 byte, bit 0 = gzip) | salt (16) | iv (12) | AES-256-GCM ciphertext and tag.
 * The key comes from the engagement passphrase with PBKDF2-SHA-256 (600,000 rounds). The 37-byte header is
 * authenticated as additional data, so changing any byte of the file, or using the wrong passphrase, is refused.
 * The server only ever sees packs unencrypted, over HTTPS, so its own checks (engagement, fingerprints) still apply.
 */
const PACK_MAGIC = new TextEncoder().encode("A18PACK1");
const PACK_HEADER = 37;
const PACK_ROUNDS = 600000;
const PHRASE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // no 0/O or 1/I, so it can be read out over the phone

/** A new engagement passphrase: 24 characters (120 bits), shown in groups of 4. */
function newPassphrase() {
  const bytes = crypto.getRandomValues(new Uint8Array(24));
  const chars = Array.from(bytes, b => PHRASE_LETTERS[b % 32]).join("");
  return chars.match(/.{4}/g).join("-");
}
/** Spaces, dashes and case don't matter when typing a passphrase back in. */
const normalisePhrase = phrase => String(phrase || "").toUpperCase().replace(/[^A-Z0-9]/g, "");

function joinBytes(...parts) {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
}
async function streamThrough(bytes, transform) {
  return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(transform)).arrayBuffer());
}
async function packKey(phrase, salt) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(normalisePhrase(phrase)), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt, iterations: PACK_ROUNDS }, base,
    { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
}
function isSealedPack(bytes) {
  return bytes.length > PACK_HEADER && PACK_MAGIC.every((b, i) => bytes[i] === b);
}
/** Compresses (optionally) and encrypts a pack. */
async function sealPack(bytes, phrase, compress = true) {
  if (normalisePhrase(phrase).length < 16) throw new Error("The passphrase is too short.");
  const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const header = joinBytes(PACK_MAGIC, Uint8Array.of(compress ? 1 : 0), salt, iv);
  const body = compress ? await streamThrough(bytes, new CompressionStream("gzip")) : bytes;
  const key = await packKey(phrase, salt);
  return joinBytes(header, new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: header }, key, body)));
}
/** Decrypts and decompresses a pack. Throws a plain-language error for a wrong passphrase or a changed file. */
async function openPack(bytes, phrase) {
  if (!isSealedPack(bytes)) throw new Error("This isn't an Assure18 pack.");
  const header = bytes.slice(0, PACK_HEADER), flags = bytes[8];
  const key = await packKey(phrase, bytes.slice(9, 25));
  let plain;
  try {
    plain = new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes.slice(25, PACK_HEADER), additionalData: header },
      key, bytes.slice(PACK_HEADER)));
  } catch {
    throw new Error("That passphrase didn't open this pack. Check it with the sender. If it's right, the file was changed or damaged on the way.");
  }
  return flags & 1 ? streamThrough(plain, new DecompressionStream("gzip")) : plain;
}
